"""German to English for listing descriptions, with a dedicated translation model instead of the LLM.

The model is Argos Translate's German-English package (an OPUS-MT model converted for CTranslate2). Only
the two small libraries that run it are used (ctranslate2, sentencepiece; requirements-translation.txt),
not the argostranslate package itself, which also installs PyTorch (about 1 GB) just to split sentences.
The settings follow argostranslate's own (beam size 4, length penalty 0.2), so the output is the same.

Why not the LLM: qwen3:8b sometimes returned a casual German description unchanged, and took 20 to 60
seconds; this model translates every sentence in a few seconds and adds nothing.

    .venv/bin/python -m app.translate_local install    # download the model once (about 160 MB)
    .venv/bin/python -m app.translate_local "Das Zimmer ist ab sofort frei."

Without the libraries or the model, available() is False and app/llm.py translates with the LLM instead.
"""

import io
import re
import sys
import threading
import zipfile

from .config import MODEL_DIR

try:
    import ctranslate2
    import sentencepiece
except ImportError:  # optional (requirements-translation.txt)
    ctranslate2 = sentencepiece = None

MODEL_PATH = MODEL_DIR / "translate-de_en"
DOWNLOAD_URL = "https://argos-net.com/v1/translate-de_en-1_3.argosmodel"

# Swiss words the model doesn't know, in standard German first ("Znacht" came out as "Christmas").
SWISS_GERMAN = [
    (r"\b(\d)er[- ]?WG\b", r"Wohngemeinschaft mit \1 Personen"),
    (r"\bWG\b(?!-)", "Wohngemeinschaft"),
    (r"\bRennvelos?\b", "Rennrad"),
    (r"\bVelos\b", "Fahrräder"),
    (r"\bVelo\b", "Fahrrad"),
    (r"\bZnacht\b", "Abendessen"),
    (r"\bZmittag\b", "Mittagessen"),
    (r"\bZmorgen?\b", "Frühstück"),
    (r"\bNK\b", "Nebenkosten"),
    (r"\bper sofort\b", "ab sofort"),
]
_SWISS = [(re.compile(pattern), replacement) for pattern, replacement in SWISS_GERMAN]
# A list item's marker ("*   ", "- ", "• ", "1. "), kept as it is.
_BULLET = re.compile(r"^(\s*(?:[*+\-•·]|\d{1,2}[.)])\s+)")
# Smileys and emoji at the end of a line: the model drops them, so they are put back afterwards.
_TRAILING = re.compile(r"((?:\s*(?:[:;]-?[)(DPp]|[☀-➿⭐️‍\U0001F300-\U0001FAFF]+))+)\s*$")
# Sentence ends inside a line, so long lines go to the model sentence by sentence.
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-ZÄÖÜ0-9\"„(])")

# Is a line already English (bilingual listings)? Stricter than app/text.detect_language, whose short
# German word list took "ab Anfang November wird in unserer WG ein Zimmer frei" for English.
_EN = set("the a an and is are to of for with you your we our this that it in on at be will can have has from".split())
_DE = set("der die das den dem des und ist sind wird werden ein eine einer einen eines nicht mit für auf ab bei zu "
          "von vom im zum zur sich sie ich wir du ihr unser unsere unserer mein meine es auch oder aber noch sehr".split())


def german_words(text: str) -> int:
    """How many German function words a text has (also used to check the LLM's translation, app/llm.py)."""
    return sum(word in _DE for word in re.findall(r"[a-zäöüß]+", (text or "").lower()))


def _is_english(line: str) -> bool:
    words = re.findall(r"[a-zäöüß]+", line.lower())
    english = sum(word in _EN for word in words)
    german = sum(word in _DE for word in words)
    return english >= 2 and german == 0 and not re.search(r"[äöüß]", line.lower())


_lock = threading.Lock()
_model: dict = {}


def available() -> bool:
    return ctranslate2 is not None and (MODEL_PATH / "model" / "model.bin").exists() and (MODEL_PATH / "sentencepiece.model").exists()


def _load():
    if not _model:
        _model["translator"] = ctranslate2.Translator(str(MODEL_PATH / "model"), device="cpu", compute_type="auto", inter_threads=1)
        _model["tokenizer"] = sentencepiece.SentencePieceProcessor(model_file=str(MODEL_PATH / "sentencepiece.model"))
    return _model["translator"], _model["tokenizer"]


def _plain(line: str) -> str:
    """Flatfox's Markdown out (bold, italics, escapes); the line's words stay."""
    line = re.sub(r"\*\*(.+?)\*\*|__(.+?)__", lambda m: m.group(1) or m.group(2), line)
    line = re.sub(r"(^|[\s(])[_*]([^_*\n]+?)[_*](?=[\s).,!?:;]|$)", r"\1\2", line)
    return re.sub(r"\\([*_#\\[\]()-])", r"\1", line)


def translate(text: str) -> str | None:
    """The text in English, line by line, so paragraphs and lists keep their shape. Lines already in
    English (bilingual listings) stay as they are. None if the model isn't available or fails."""
    if not available():
        return None
    lines = (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    jobs = []  # (line index, prefix, sentences, suffix)
    out = list(lines)
    for index, raw in enumerate(lines):
        line = _plain(raw.rstrip())
        bullet = _BULLET.match(line)
        prefix = "• " if bullet and not re.match(r"\s*\d", bullet.group(1)) else (bullet.group(1).strip() + " " if bullet else "")
        body = line[bullet.end():] if bullet else line
        trailing = _TRAILING.search(body)
        suffix = trailing.group(1) if trailing else ""
        body = body[:trailing.start()] if trailing else body
        if not re.search(r"[A-Za-zÄÖÜäöü]{2}", body) or _is_english(body):
            out[index] = prefix + body.strip() + suffix if body.strip() or suffix else raw.strip()
            continue
        for pattern, replacement in _SWISS:
            body = pattern.sub(replacement, body)
        jobs.append((index, prefix, [part for part in _SENTENCE_END.split(body.strip()) if part], suffix))
    if not jobs:
        return "\n".join(out)
    sentences = [sentence for _, _, parts, _ in jobs for sentence in parts]
    try:
        with _lock:
            translator, tokenizer = _load()
            results = translator.translate_batch(
                [tokenizer.encode(sentence, out_type=str) for sentence in sentences],
                replace_unknowns=True, max_batch_size=32, batch_type="tokens", beam_size=4, num_hypotheses=1, length_penalty=0.2,
            )
            # Only SentencePiece's own space marker becomes a space (argostranslate also turns "_" into
            # spaces, which would break e-mail addresses and links).
            translated = [tokenizer.decode_pieces(result.hypotheses[0]).replace("▁", " ").strip() for result in results]
    except Exception:
        return None
    position = 0
    for index, prefix, parts, suffix in jobs:
        out[index] = prefix + " ".join(translated[position:position + len(parts)]) + suffix
        position += len(parts)
    return "\n".join(out)


def install() -> None:
    """Download the model once into MODEL_DIR/translate-de_en (the .argosmodel file is a zip)."""
    import httpx

    print(f"Downloading {DOWNLOAD_URL} …")
    response = httpx.get(DOWNLOAD_URL, follow_redirects=True, timeout=600)
    response.raise_for_status()
    MODEL_PATH.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        for member in archive.infolist():
            parts = member.filename.split("/", 1)  # "translate-de_en-1_3/model/model.bin" -> "model/model.bin"
            name = parts[1] if len(parts) == 2 else ""
            if member.is_dir() or not (name == "sentencepiece.model" or name.startswith("model/")):
                continue
            target = MODEL_PATH / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(member))
    print(f"Installed in {MODEL_PATH}" if available() else "Something is missing: check the download.")


if __name__ == "__main__":
    if sys.argv[1:] == ["install"]:
        install()
    elif ctranslate2 is None:
        print("Install the libraries first: .venv/bin/pip install -r requirements-translation.txt")
    else:
        print(translate(" ".join(sys.argv[1:])) or "(model not installed: python -m app.translate_local install)")
