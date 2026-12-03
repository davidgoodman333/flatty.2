"""Text generation with a local LLM through Ollama (http://127.0.0.1:11434).

The model runs on this machine; nothing is sent to an external API. If Ollama is not
running, a template is used instead so the app keeps working.
"""

import hashlib
import re
import threading
from contextlib import contextmanager

try:
    import httpx
except ImportError:
    httpx = None

from .config import OLLAMA_MODEL, OLLAMA_URL
from .geo import school_name
from . import translate_local
from .translations import is_already_english, translate_property_title

_TRANSLATION_CACHE: dict[str, str] = {}

# --- People first --------------------------------------------------------------------
# Ollama works on several requests at once (OLLAMA_NUM_PARALLEL, set by start-online.sh). The
# background jobs (app/llm_worker.py) wait while anyone is waiting for an e-mail, a summary, a
# translation or a pasted listing, so those get the graphics chip's full speed.
_people_waiting = 0
_people_lock = threading.Lock()
_nobody_waiting = threading.Event()
_nobody_waiting.set()


@contextmanager
def for_a_person():
    """Wrap AI work that someone is waiting for."""
    global _people_waiting
    with _people_lock:
        _people_waiting += 1
        _nobody_waiting.clear()
    try:
        yield
    finally:
        with _people_lock:
            _people_waiting -= 1
            if not _people_waiting:
                _nobody_waiting.set()


def wait_for_people(stop: threading.Event) -> None:
    """Block a background job until nobody is waiting for the AI (or the worker is stopped)."""
    while not _nobody_waiting.wait(timeout=1):
        if stop.is_set():
            return


def is_english_title(title: str) -> bool:
    return is_already_english(title)


def fallback_translate_title(title: str) -> str:
    """Glossary and pattern-based translation for Swiss rental titles when Ollama is offline."""
    return translate_property_title(title)


def _translate_title_llm(title: str) -> str:
    """Translates a rental title to natural English via the local Ollama LLM."""
    if httpx is None:
        raise RuntimeError("httpx is not installed")
    system = (
        "You translate Swiss rental listing titles from German or French into natural, concise English. "
        "Rules: Output ONLY the translated title, plain text, single line, no quotes, no commentary, no markdown. "
        "Real-estate terms: WG -> Shared flat, WG-Zimmer -> Room in shared flat, X-Zimmer-Wohnung -> X-room apartment, "
        "Altbau -> Period apartment, Attika -> Penthouse apartment, Möbliert -> Furnished, "
        "Nachmieter gesucht -> Replacement tenant wanted, per sofort -> available immediately, befristet -> temporary. "
        "Preserve Swiss neighbourhood names unchanged (Breitenrain, Länggasse, Mattenhof, Lorraine, Kirchenfeld, "
        "Bümpliz, Weissenbühl, Monbijou, Bern, Altstadt). Keep room numbers unchanged."
    )
    response = httpx.post(
        f"{OLLAMA_URL}/api/chat",
        json={
            "model": OLLAMA_MODEL,
            "stream": False,
            "think": False,
            "options": {"temperature": 0.1, "num_predict": 60},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": title}],
        },
        timeout=8,
    )
    response.raise_for_status()
    text = response.json()["message"]["content"]
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    text = re.sub(r"^(?:translation|english|title):\s*", "", text, flags=re.IGNORECASE)
    text = text.strip().strip('"\'`').strip()
    return text


def translate_title(title: str) -> str:
    """Translates a German listing title to English.

    Uses Ollama (local LLM) when running; falls back to the deterministic real-estate glossary
    so the app remains fully functional and compliant with local-only guidelines.
    """
    if not title or not title.strip():
        return ""
    clean = title.strip()
    if clean in _TRANSLATION_CACHE:
        return _TRANSLATION_CACHE[clean]
    if is_english_title(clean):
        _TRANSLATION_CACHE[clean] = clean
        return clean

    translated = ""
    if available():
        try:
            translated = _translate_title_llm(clean)
        except Exception:
            translated = ""

    if not translated or len(translated) > len(clean) * 3:
        translated = fallback_translate_title(clean)

    _TRANSLATION_CACHE[clean] = translated
    return translated


_QUICK_CACHE: dict[str, str] = {}


def quick_title(title: str | None) -> str:
    """Instant English title for lists: the glossary, never the LLM (a search shows hundreds of
    listings, and one LLM call per title would block it for minutes)."""
    clean = (title or "").strip()
    if clean not in _QUICK_CACHE:
        _QUICK_CACHE[clean] = clean if not clean or is_english_title(clean) else fallback_translate_title(clean)
    return _QUICK_CACHE[clean]


def best_title(title: str) -> str | None:
    """LLM translation of one title for the background worker (app/llm_worker.py).
    None means Ollama can't be reached right now, so the worker should try again later."""
    clean = title.strip()
    if is_english_title(clean):
        return clean
    try:
        translated = _translate_title_llm(clean)
    except Exception:
        return None
    return translated if translated and len(translated) <= len(clean) * 3 else fallback_translate_title(clean)


def available() -> bool:
    if httpx is None:
        return False
    try:
        tags = httpx.get(f"{OLLAMA_URL}/api/tags", timeout=2).json()
        return any(model["name"] == OLLAMA_MODEL for model in tags.get("models", []))
    except (getattr(httpx, "HTTPError", Exception), ValueError, Exception):
        return False


def _chat(system: str, user: str, max_tokens: int = 500, timeout: float = 120) -> str:
    if httpx is None:
        raise RuntimeError("httpx is not installed")
    response = httpx.post(
        f"{OLLAMA_URL}/api/chat",
        json={
            "model": OLLAMA_MODEL,
            "stream": False,
            "think": False,
            "options": {"temperature": 0.2, "num_predict": max_tokens},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        },
        timeout=timeout,
    )
    response.raise_for_status()
    text = response.json()["message"]["content"]
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    text = re.sub(r"^\s*\[[^\]]{1,40}\]\s*$", "", text, flags=re.MULTILINE)  # drop "[Name]"-style lines
    text = re.sub(r"[ \t]+$", "", text, flags=re.MULTILINE)  # Markdown line breaks ("  ") at line ends
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _natural(items: list[str], german: bool = False) -> str:
    items = [item for item in items if item]
    joiner = " und " if german else " and "
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])}{joiner}{items[-1]}" if items else ""


EMAIL_LANGUAGES = ("English", "German")
GREETING = {"English": "Hello,", "German": "Guten Tag"}
CLOSING = {"English": "Kind regards", "German": "Freundliche Grüsse"}
# The request for a viewing is fixed: the small local model sometimes garbles this sentence in German.
VIEWING = {
    "English": "I would be glad to come for a viewing and can send you my documents.",
    "German": "Gerne komme ich für eine Besichtigung vorbei und sende Ihnen meine Unterlagen.",
}
CLOSING_LINE = re.compile(
    r"\s*(kind regards|best regards|warm regards|regards|sincerely|yours sincerely|yours faithfully|"
    r"freundliche gr[üu]sse|mit freundlichen gr[üu]ssen|beste gr[üu]sse|liebe gr[üu]sse|herzliche gr[üu]sse)\b",
    re.IGNORECASE,
)

LANGUAGES_DE = {
    "English": "Englisch", "German": "Deutsch", "French": "Französisch", "Italian": "Italienisch",
    "Albanian": "Albanisch", "Arabic": "Arabisch", "Bengali": "Bengalisch", "Bosnian": "Bosnisch",
    "Bulgarian": "Bulgarisch", "Croatian": "Kroatisch", "Czech": "Tschechisch", "Danish": "Dänisch",
    "Dutch": "Niederländisch", "Finnish": "Finnisch", "Greek": "Griechisch", "Hebrew": "Hebräisch",
    "Hindi": "Hindi", "Hungarian": "Ungarisch", "Indonesian": "Indonesisch", "Japanese": "Japanisch",
    "Korean": "Koreanisch", "Mandarin": "Mandarin", "Norwegian": "Norwegisch", "Persian": "Persisch",
    "Polish": "Polnisch", "Portuguese": "Portugiesisch", "Romanian": "Rumänisch", "Russian": "Russisch",
    "Serbian": "Serbisch", "Slovak": "Slowakisch", "Spanish": "Spanisch", "Swedish": "Schwedisch",
    "Tamil": "Tamil", "Thai": "Thailändisch", "Turkish": "Türkisch", "Ukrainian": "Ukrainisch",
    "Urdu": "Urdu", "Vietnamese": "Vietnamesisch",
}

# "Ich komme …" for the German template (used only when Ollama is off). German needs the
# right article, so countries that aren't listed are simply left out of the sentence.
ORIGIN_DE = {
    "Switzerland": "aus der Schweiz", "Germany": "aus Deutschland", "Austria": "aus Österreich",
    "France": "aus Frankreich", "Italy": "aus Italien", "Spain": "aus Spanien", "Portugal": "aus Portugal",
    "United Kingdom": "aus Grossbritannien", "Ireland": "aus Irland", "Netherlands": "aus den Niederlanden",
    "Belgium": "aus Belgien", "Luxembourg": "aus Luxemburg", "Liechtenstein": "aus Liechtenstein",
    "Denmark": "aus Dänemark", "Sweden": "aus Schweden", "Norway": "aus Norwegen", "Finland": "aus Finnland",
    "Iceland": "aus Island", "Poland": "aus Polen", "Czechia": "aus Tschechien", "Slovakia": "aus der Slowakei",
    "Hungary": "aus Ungarn", "Romania": "aus Rumänien", "Bulgaria": "aus Bulgarien", "Greece": "aus Griechenland",
    "Croatia": "aus Kroatien", "Slovenia": "aus Slowenien", "Serbia": "aus Serbien",
    "Bosnia and Herzegovina": "aus Bosnien und Herzegowina", "Montenegro": "aus Montenegro",
    "North Macedonia": "aus Nordmazedonien", "Albania": "aus Albanien", "Kosovo": "aus dem Kosovo",
    "Ukraine": "aus der Ukraine", "Russia": "aus Russland", "Belarus": "aus Belarus", "Moldova": "aus Moldau",
    "Estonia": "aus Estland", "Latvia": "aus Lettland", "Lithuania": "aus Litauen", "Turkey": "aus der Türkei",
    "Cyprus": "aus Zypern", "Malta": "aus Malta", "Georgia": "aus Georgien", "Armenia": "aus Armenien",
    "United States": "aus den USA", "Canada": "aus Kanada", "Mexico": "aus Mexiko", "Brazil": "aus Brasilien",
    "Argentina": "aus Argentinien", "Chile": "aus Chile", "Colombia": "aus Kolumbien", "Peru": "aus Peru",
    "China": "aus China", "India": "aus Indien", "Japan": "aus Japan", "South Korea": "aus Südkorea",
    "Taiwan": "aus Taiwan", "Hong Kong": "aus Hongkong", "Singapore": "aus Singapur", "Vietnam": "aus Vietnam",
    "Thailand": "aus Thailand", "Indonesia": "aus Indonesien", "Malaysia": "aus Malaysia",
    "Philippines": "von den Philippinen", "Pakistan": "aus Pakistan", "Bangladesh": "aus Bangladesch",
    "Sri Lanka": "aus Sri Lanka", "Nepal": "aus Nepal", "Iran": "aus dem Iran", "Iraq": "aus dem Irak",
    "Israel": "aus Israel", "Lebanon": "aus dem Libanon", "Syria": "aus Syrien", "Egypt": "aus Ägypten",
    "Morocco": "aus Marokko", "Tunisia": "aus Tunesien", "Algeria": "aus Algerien", "Nigeria": "aus Nigeria",
    "Ghana": "aus Ghana", "Kenya": "aus Kenia", "Ethiopia": "aus Äthiopien", "South Africa": "aus Südafrika",
    "Australia": "aus Australien", "New Zealand": "aus Neuseeland",
}

FIRST_PERSON = {
    "English": {
        "hasGuarantor": "I have a guarantor who lives in Switzerland.",
        "hasViewingPerson": "Someone can attend a viewing on my behalf.",
        "hasResidencePermit": "I have a Swiss residence permit.",
        "hasSwissBank": "I have a Swiss bank account.",
        "hasSwissNumber": "I have a Swiss phone number.",
    },
    "German": {
        "hasGuarantor": "Eine Person mit Wohnsitz in der Schweiz bürgt für mich.",
        "hasViewingPerson": "Eine Vertrauensperson kann die Wohnung an meiner Stelle besichtigen.",
        "hasResidencePermit": "Ich habe eine Schweizer Aufenthaltsbewilligung.",
        "hasSwissBank": "Ich habe ein Schweizer Bankkonto.",
        "hasSwissNumber": "Ich habe eine Schweizer Telefonnummer.",
    },
}


def _name(profile: dict) -> str:
    return " ".join((profile.get("name") or "").split())[:80]


def _country(profile: dict) -> str:
    country = (profile.get("country") or "").strip()
    return "" if country == "Other" else country


def _profile_facts(profile: dict, german: bool = False) -> list[str]:
    school = school_name(profile.get("destination"), german)
    if german:
        school = re.sub(r"^(an der|am)\s+", "", school)  # the bare name; the model adds the preposition
    facts = [
        f"Name: {_name(profile)}" if _name(profile) else "",
        f"From: {_country(profile)}" if _country(profile) else "",
        f"Studies at: {school}" if school else "Studies in Bern",
        f"Languages: {_natural(profile.get('languages') or ['English'])}",
    ]
    for key, label in (
        ("hasGuarantor", "Guarantor living in Switzerland: yes"),
        ("hasViewingPerson", "Someone who can attend viewings on the applicant's behalf: yes"),
        ("hasResidencePermit", "Swiss residence permit: yes"),
        ("hasSwissBank", "Swiss bank account: yes"),
        ("hasSwissNumber", "Swiss phone number: yes"),
    ):
        if profile.get(key) == "yes":
            facts.append(label)
    return [fact for fact in facts if fact]


def _age(profile: dict) -> str:
    age = str(profile.get("age") or "").strip()
    return age if age.isdigit() and 16 <= int(age) <= 99 else ""


def _about_me(profile: dict) -> str:
    return " ".join(str(profile.get("aboutMe") or "").split())[:300]


def _core_facts(profile: dict, german: bool = False) -> list[str]:
    """The applicant facts for the opening paragraph of the web app's e-mail (parts="core").
    Left out on purpose: the Swiss phone number (no effect, landlord interview E01); the guarantor and viewing
    person, which the web app adds itself as exact sentences (src/emailParts.ts); the permit and bank account,
    which the web app's e-mail doesn't name (it offers any documents the landlord needs instead). Given to the
    model, the permit led it to invent facts such as how long the applicant has lived here.
    The languages too: the landlord said they make no difference (E01), and user test T09 asked to leave
    out what has nothing to do with applying. They still count for the reply chance."""
    school = school_name(profile.get("destination"), german)
    if german:
        school = re.sub(r"^(an der|am)\s+", "", school)
    facts = [
        f"Name: {_name(profile)}" if _name(profile) else "",
        f"Age: {_age(profile)}" if _age(profile) else "",
        f"From: {_country(profile)}" if _country(profile) else "",
        f"Studies at: {school}" if school else "Studies in Bern",
        f"Self-description: {_about_me(profile)}" if _about_me(profile) else "",
    ]
    return [fact for fact in facts if fact]


def _core_missing(text: str, profile: dict, german: bool) -> list[str]:
    """Which of the facts that must be in the opening are not: first name, age and country."""
    lowered = text.lower()
    missing = []
    name = _name(profile)
    if name and name.split()[0].lower() not in lowered:
        missing.append("name")
    age = _age(profile)
    if age and age not in text:
        missing.append("age")
    country = _country(profile)
    if country:
        # German: the country's name as in ORIGIN_DE ("aus Kroatien" -> "kroatien"); not listed: not checked.
        word = re.sub(r"^(aus|von)\s+(der|den|dem)?\s*", "", ORIGIN_DE.get(country, "")) if german else country
        if word and word.lower() not in lowered:
            missing.append("country")
    return missing


GREETING_START = re.compile(
    r"^(hello|hi|dear [^,\n]*|good (morning|afternoon|day)|guten tag|sehr geehrte[^,\n]*|gr[üu]ezi|hallo)\s*[,!]?\s*",
    re.IGNORECASE,
)


def _core_body(text: str) -> str:
    """The model's text as ONE paragraph, without a greeting or closing it may have written anyway."""
    lines = [line.strip() for line in text.strip().splitlines() if line.strip()]
    for index, line in enumerate(lines):
        if CLOSING_LINE.match(line):
            lines = lines[:index]
            break
    if lines:
        match = GREETING_START.match(lines[0])
        if match:
            lines[0] = lines[0][match.end():].strip()
    text = " ".join(line for line in lines if line)
    # No "plain text" rule in the prompt any more: Markdown the model adds anyway is taken out here.
    return re.sub(r"\*\*|__|(?<!\w)[*_](?=\S)|(?<=\S)[*_](?!\w)|^[-*•]\s+", "", text).strip()


def _core_shape(body: str, listing: dict, language: str) -> str:
    """Greeting, then one paragraph: Flatty's sentence about the listing and the model's sentences about the student."""
    return f"{GREETING[language]}\n\n{interest_sentence(listing, language)} {body}".rstrip()


def template_core_email(listing: dict, profile: dict, language: str) -> str:
    """Greeting, the opening paragraph and the closing, without the local AI. The web app adds the
    rest (dates, tips, contact details, viewing) as fixed sentences."""
    german = language == "German"
    name, country, age = _name(profile), _country(profile), _age(profile)
    school = school_name(profile.get("destination"), german)
    if german:
        origin = ORIGIN_DE.get(country, "")
        who = _natural([part for part in [f"ich heisse {name}" if name else "",
                                          (f"bin {age}" if name else f"ich bin {age}") if age else "",
                                          (f"komme {origin}" if name or age else f"ich komme {origin}") if origin else ""] if part], german=True)
        sentences = [
            interest_sentence(listing, language),
            (who[0].upper() + who[1:] + ".") if who else "",
            f"Ich studiere {school}." if school else "Ich studiere in Bern.",
        ]
    else:
        who = _natural([part for part in [f"I'm {name}" if name else "", f"I'm {age}" if age else "",
                                          f"from {country}" if country else ""] if part])
        sentences = [
            interest_sentence(listing, language),
            (who + ".") if who else "",
            f"I'm studying at {school}." if school else "I'm studying in Bern.",
        ]
    body = " ".join(sentence for sentence in sentences if sentence)
    return sign(f"{GREETING[language]}\n\n{body}", language, name)


def _email_title(listing: dict, language: str) -> str:
    """The landlord's own title for a German e-mail, the English one otherwise."""
    return (listing.get("originalTitle") or listing.get("title")) if language == "German" else listing.get("title")


# The web app's e-mail names the listing by its type and area, not by its title (expert review E01, pairs
# 2, 3, 8 and 10: the copied title brought typos, capitals and odd phrases into the e-mail; paper, Section
# 5.4). Bern's quarters mostly take an article in German ("in der Länggasse", "im Mattenhof").
AREA_NAMES = {"Old Town": ("the Old Town", "der Altstadt"), "Berne": ("Bern", "Bern")}
AREA_ARTICLE_DE = {
    "Länggasse": "der", "Lorraine": "der", "Schosshalde": "der", "Elfenau": "der", "Felsenau": "der",
    "Mattenhof": "im", "Monbijou": "im", "Breitenrain": "im", "Kirchenfeld": "im", "Wankdorf": "im", "Weissenbühl": "im",
}


def listing_phrase(listing: dict, language: str) -> str:
    """'your 3.5-room flat in Länggasse' / 'Ihre 3.5-Zimmer-Wohnung in der Länggasse' (accusative, after 'für')."""
    german = language == "German"
    area = " ".join(str(listing.get("area") or listing.get("city") or "Bern").split())
    if area in AREA_NAMES:
        place = f"in {AREA_NAMES[area][1 if german else 0]}"
    elif german and AREA_ARTICLE_DE.get(area) == "im":
        place = f"im {area}"
    elif german and AREA_ARTICLE_DE.get(area):
        place = f"in {AREA_ARTICLE_DE[area]} {area}"
    else:
        place = f"in {area}"
    rooms = listing.get("rooms")
    count = f"{rooms:g}" if isinstance(rooms, (int, float)) and rooms > 0 else ""
    kind = listing.get("kind")
    if german:
        thing = {"Room": "das Zimmer", "Studio": "Ihr Studio", "House": "Ihr Haus"}.get(kind) or (f"Ihre {count}-Zimmer-Wohnung" if count else "Ihre Wohnung")
    else:
        thing = {"Room": "the room", "Studio": "your studio", "House": "your house"}.get(kind) or (f"your {count}-room flat" if count else "your flat")
    return f"{thing} {place}"


def interest_sentence(listing: dict, language: str) -> str:
    phrase = listing_phrase(listing, language)
    return f"Ich interessiere mich sehr für {phrase}." if language == "German" else f"I'm really interested in {phrase}."


# Sentences the small model adds on its own: the listing again (Flatty writes that sentence itself), and
# feelings or wishes the student never gave. E01 wanted no reasons for liking the flat, and S02 said
# "you can tell when it reads as AI". Dropped unless the student's own sentence says the same.
INTEREST_AGAIN = re.compile(
    r"interest(ed)? in (your|the|this)\b|interessiere mich (sehr )?für|interessiert an\b|\binserat\b|\blisting\b|\banzeige\b",
    re.IGNORECASE,
)
FILLER = re.compile(
    r"look(ing)? forward|feels? like (a )?home|feel at home|possibility of (living|moving)|would love to (live|move|call)|"
    r"can'?t wait|excited (to|about)|perfect (place|fit|home)|dream (flat|home|apartment)|"
    r"freue mich (sehr )?(auf|darauf|über)|wie (zu ?hause|daheim)|zu ?hause fühlen|würde mich (sehr )?freuen|"
    r"perfekte[nrs]? (Ort|Wohnung|Zuhause)|Traumwohnung|kann es kaum erwarten",
    re.IGNORECASE,
)


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part.strip()]


def _drop_extras(body: str, about_me: str) -> str:
    """The model's paragraph without a sentence about the listing and without invented feelings or wishes."""
    kept = []
    for sentence in _sentences(body):
        if INTEREST_AGAIN.search(sentence):
            continue
        match = FILLER.search(sentence)
        if match and not FILLER.search(about_me):
            continue
        # A sentence saying again what an earlier one said ("…, und studiere an der BFH. Ich studiere an der BFH.").
        core = re.sub(r"^(ich|i'm|i am|i)\s+", "", sentence.lower().rstrip(".!? "))
        if kept and core and core in " ".join(kept).lower():
            continue
        kept.append(sentence)
    return " ".join(kept)


def _listing_facts(listing: dict, email_language: str | None = None) -> str:
    title = listing.get("title")
    orig = listing.get("originalTitle")
    if email_language:
        title_line = f"Title: {_email_title(listing, email_language)}"
    else:
        title_line = f"Title: {title} (Original listing title: {orig})" if orig and orig != title else f"Title: {title}"
    return (
        f"{title_line}\nArea: {listing.get('area')}, {listing.get('city') or 'Bern'}\n"
        f"Rent: {listing.get('rent')} per month\nSize: {listing.get('meta')}\n"
        f"Available from: {listing.get('movingDate') or 'not stated'}\nListing language: {listing.get('language')}"
    )


def email_language(listing: dict, profile: dict) -> str:
    """Default e-mail language: the listing's, if it is German; otherwise English."""
    return "German" if listing.get("language") == "German" else "English"


def sign(text: str, language: str, name: str) -> str:
    """End the e-mail with the standard closing and the student's name, replacing whatever
    the model wrote there (it sometimes invents a name or leaves a placeholder)."""
    lines = text.rstrip().splitlines()
    for index in range(len(lines) - 1, max(len(lines) - 6, -1), -1):
        if CLOSING_LINE.match(lines[index]):
            lines = lines[:index]
            break
    body = "\n".join(lines).rstrip()
    return f"{body}\n\n{CLOSING[language]}" + (f"\n{name}" if name else "")


def template_email(listing: dict, profile: dict, language: str | None = None) -> str:
    language = language if language in EMAIL_LANGUAGES else email_language(listing, profile)
    german = language == "German"
    name, country = _name(profile), _country(profile)
    school = school_name(profile.get("destination"), german)
    extras = [sentence for key, sentence in FIRST_PERSON[language].items() if profile.get(key) == "yes"]
    speaks = profile.get("languages") or ["English"]
    title = _email_title(listing, language)
    if german:
        origin = ORIGIN_DE.get(country, "")
        study = f"studiere {school}" if school else "studiere in Bern"
        intro = [
            f"Ich interessiere mich für Ihr Inserat «{title}» ({listing.get('area')}).",
            f"Ich heisse {name}." if name else "",
            f"Ich komme {origin} und {study}." if origin else f"Ich {study}.",
        ]
        about = f"Ich spreche {_natural([LANGUAGES_DE.get(item, item) for item in speaks], german=True)}."
        ask = VIEWING[language]
    else:
        study = f"study at {school}" if school else "study in Bern"
        intro = [
            f"I am interested in your listing “{title}” in {listing.get('area')}.",
            f"My name is {name}." if name else "",
            f"I am from {country} and {study}." if country else f"I {study}.",
        ]
        about = f"I speak {_natural(speaks)}."
        ask = VIEWING[language]
    lines = [
        GREETING[language],
        "",
        " ".join(sentence for sentence in intro if sentence),
        "",
        " ".join([about, *extras]),
        ask,
    ]
    return sign("\n".join(lines), language, name)


def template_summary(listing: dict) -> str:
    facts = (listing.get("notes") or []) + (listing.get("reasons") or [])
    reasons = "; ".join(f"{r['title'].lower()} ({r['detail']})" for r in facts[:4])
    flags = listing.get("riskFlags") or []
    risk = f"Warning signs: {'; '.join(flags).lower()}." if flags else "No warning signs were found in the text."
    return " ".join(part for part in [
        f"{listing.get('title')} in {listing.get('area')}. {listing.get('meta')} for {listing.get('rent')} per month.",
        f"{reasons.capitalize()}." if reasons else "",
        risk,
        f"A reply from the landlord is {(listing.get('replyLabel') or 'not rated').lower()}; risk {listing.get('risk')} %.",
    ] if part)


def translate_email(text: str, source: str, target: str, listing: dict | None = None) -> dict | None:
    """Translates an e-mail the student has edited into the other e-mail language, keeping their
    changes. None if the local model isn't running (a template can't translate free text)."""
    if source not in EMAIL_LANGUAGES or target not in EMAIL_LANGUAGES or source == target or not available():
        return None
    listing = listing or {}
    titles = ""
    if listing.get("kind") and listing.get("area"):
        # The web app's e-mail names the listing by type and area (listing_phrase); the extension sends only the title.
        titles = (
            f"If the e-mail names the listing, call it '{listing_phrase(listing, target)}' in the {target} version "
            f"(it is '{listing_phrase(listing, source)}' in the {source} version). "
        )
    elif listing.get("title"):
        titles = (
            f"If the e-mail names the listing, call it '{_email_title(listing, target)}' in the {target} version "
            f"(it is '{_email_title(listing, source)}' in the {source} version). "
        )
    system = (
        f"You translate a rental application e-mail from {source} into {target}. The student wrote or edited it "
        "themselves, so keep exactly what it says: translate every sentence, add nothing, leave nothing out, and keep "
        "names, numbers, dates, the paragraphs, the greeting and the closing in the same places. "
        + titles
        + ("Write Swiss Standard German: 'ss', never 'ß'; address the landlord formally with 'Sie'. " if target == "German" else "")
        + "Output only the translated e-mail as plain text, with no comments, no subject line and no quotes around it."
    )
    try:
        translated = _chat(system, text)
    except (httpx.HTTPError, KeyError, ValueError):
        return None
    if target == "German":
        translated = translated.replace("ß", "ss")
    if not translated:
        return None
    return {"text": _keep_fixed_sentences(text, translated, source, target), "engine": OLLAMA_MODEL, "language": target}


# The listing description in English, on request ("Translate into English" on the listing page). Long texts
# go in parts of whole paragraphs, so no answer is cut off at the model's output limit. Kept in memory only,
# never stored: the text is the landlord's (backend/LEGAL.md).
DESCRIPTION_PART = 1500  # characters per request
_description_cache: dict[str, str] = {}


def _description_parts(text: str) -> list[str]:
    parts, current = [], ""
    for paragraph in re.split(r"\n\s*\n", text.strip()):
        while len(paragraph) > DESCRIPTION_PART:  # one very long paragraph: cut at a line or sentence end
            cut = max(paragraph.rfind("\n", 0, DESCRIPTION_PART), paragraph.rfind(". ", 0, DESCRIPTION_PART))
            cut = cut + 1 if cut > 0 else DESCRIPTION_PART
            if current:
                parts.append(current)
                current = ""
            parts.append(paragraph[:cut].strip())
            paragraph = paragraph[cut:].strip()
        if current and len(current) + len(paragraph) + 2 > DESCRIPTION_PART:
            parts.append(current)
            current = paragraph
        else:
            current = f"{current}\n\n{paragraph}" if current else paragraph
    if current:
        parts.append(current)
    return [part for part in parts if part]


def translate_description(text: str) -> dict | None:
    """The description in English: {"text", "engine"}, or None if it couldn't be translated.

    First the dedicated translation model (app/translate_local.py: a few seconds, every sentence), then,
    if that isn't installed, the local LLM. The LLM's answer is checked: qwen3:8b sometimes returned a
    casual German text unchanged, so a part that is still German is asked once more, and if it still is,
    nothing is shown rather than German passed off as a translation."""
    text = (text or "").strip()
    if not text:
        return {"text": "", "engine": "none"}
    key = hashlib.sha256(text.encode("utf-8")).hexdigest()
    if key in _description_cache:
        return _description_cache[key]
    result = None
    if translate_local.available():
        translated = translate_local.translate(text)
        if translated is not None:
            result = {"text": translated, "engine": "argos-de-en"}
    if result is None:
        result = _translate_description_llm(text)
    if result is None:
        return None
    if len(_description_cache) > 200:
        _description_cache.clear()
    _description_cache[key] = result
    return result


def _still_german(source: str, translated: str) -> bool:
    before = translate_local.german_words(source)
    return before >= 3 and translate_local.german_words(translated) * 2 >= before


def _translate_description_llm(text: str) -> dict | None:
    if not available():
        return None
    system = (
        "You translate a rental listing from Switzerland into English for an international student. Translate every "
        "sentence; add nothing, leave nothing out and don't summarise. Keep the line breaks, lists, numbers, prices, "
        "dates, addresses, names and contact details exactly as they are, and leave parts that are already in English "
        "unchanged. Keep Swiss rental terms understandable: 'Nebenkosten' = 'additional costs (Nebenkosten)', 'Nachmieter' = "
        "'someone to take over the lease', 'Untermiete' = 'sublet', 'Wochenaufenthalter' = 'someone who stays here only "
        "on weekdays', 'WG' = 'shared flat'; a four-digit number such as 3006 is a postcode. "
        "Output only the translation, with no comments and no quotes around it."
    )
    translated = []
    try:
        for part in _description_parts(text):
            answer = _chat(system, part, max_tokens=1600, timeout=300)
            if _still_german(part, answer):
                answer = _chat(system, part, max_tokens=1600, timeout=300)
                if _still_german(part, answer):
                    return None
            translated.append(answer)
    except (httpx.HTTPError, KeyError, ValueError):
        return None
    return {"text": "\n\n".join(part for part in translated if part), "engine": OLLAMA_MODEL}


VIEWING_WORD = {"English": "viewing", "German": "Besichtigung"}


def _keep_fixed_sentences(original: str, translated: str, source: str, target: str) -> str:
    """Where the student left Flatty's greeting, viewing sentence or closing unchanged, use the fixed
    wording in the translation too (the small model sometimes garbles the German viewing sentence)."""
    original_lines = [line.strip() for line in original.splitlines()]
    lines = translated.splitlines()
    if original_lines and original_lines[0] == GREETING[source] and lines:
        lines[0] = GREETING[target]
    if VIEWING[source] in original_lines:
        matches = [i for i, line in enumerate(lines) if VIEWING_WORD[target].lower() in line.lower()]
        # Only a line that is just this one sentence, so nothing else the student wrote is lost.
        if len(matches) == 1 and not re.search(r"[.!?]\s+\S", lines[matches[0]].strip()):
            lines[matches[0]] = VIEWING[target]
    if CLOSING[source] in original_lines:
        for i in range(len(lines) - 1, max(len(lines) - 6, -1), -1):
            if CLOSING_LINE.match(lines[i]):
                lines[i] = CLOSING[target]
                break
    return "\n".join(lines)


def generate(kind: str, listing: dict, profile: dict, language: str | None = None, parts: str = "full") -> dict:
    """E-mails come in English or German (`language`; default: the listing's language if it is
    German, otherwise English). The reply says which language was written.

    parts="full" (the default; the Chrome extension and backend/experiments use it): the whole e-mail.
    parts="core" (the web app): only the greeting, the opening paragraph about the applicant and the
    closing. The web app adds the move-in date, the tips, the contact details and the viewing sentence
    itself, as fixed sentences in both languages, so the local AI never sees a phone number or e-mail."""
    if kind in ("title", "translate"):
        orig = listing.get("originalTitle") or listing.get("title") or ""
        trans = translate_title(orig)
        engine = OLLAMA_MODEL if available() else "template"
        return {"text": trans, "engine": engine}

    core = kind == "email" and parts == "core"
    if kind == "email":
        language = language if language in EMAIL_LANGUAGES else email_language(listing, profile)
        text = template_core_email(listing, profile, language) if core else template_email(listing, profile, language)
        fallback = {"text": text, "engine": "template", "language": language}
    else:
        fallback = {"text": template_summary(listing), "engine": "template"}
    if not available():
        return fallback

    if core:
        german = language == "German"
        name = _name(profile)
        about = _about_me(profile)
        # After the landlord interview (E01): say who you are with every fact given, and nothing the student
        # didn't give (no reasons for liking the flat, no feelings or wishes). The sentence about the listing is
        # Flatty's (interest_sentence: type and area, not the title): the model starts with it so the paragraph
        # flows, and it is then replaced by the exact one (_drop_extras, _core_shape).
        starter = (f"Ich heisse {name}" if name else "Ich bin") if german else (f"I'm {name}" if name else "I'm")
        system = (
            "You write one paragraph of a rental application e-mail in which an international student in Bern, Switzerland, "
            "introduces themselves to a landlord or the people in a shared flat. The applicant sends it themselves, so write "
            "in the first person ('I'), never about the applicant in the third person, and never guess the applicant's gender. "
            f"Write in {language}"
            + (" (Swiss Standard German: write 'ss', never 'ß'; address the landlord with 'Sie')" if german else "") + ". "
            "Tone: warm, relaxed and natural, like a friendly student; polite but not stiff"
            + (", with contractions such as I'm and I'd" if not german else "") + ". "
            f"Start with exactly this sentence: '{interest_sentence(listing, language)}' "
            f"Then write two or three sentences about the applicant. The first begins with '{starter}' and gives "
            + ("their age and where they are from" if name else "their age and where they are from, as far as given")
            + f", joined with '{'und' if german else 'and'}'. The next says what they study"
            + ("; then say what the self-description says, in the first person and in your own words (never copy the word "
               "'self-description')" if about else "") + ". "
            "Use every applicant fact once and add nothing that is not in the list: no feelings, hopes or wishes (such as "
            "looking forward to living there, feeling at home or nice flatmates), no reasons for liking the flat, and no move-in "
            "date, length of stay, where or since when the applicant lives, permits, bank accounts, contact details, smoking, "
            "pets, hobbies, guarantor, viewings, documents or thanks: those are added separately. Never mention which "
            "languages the applicant speaks. Write no greeting and no closing. "
            + ("Write 'Ich studiere an …', never 'Student' or 'Studentin'. " if german else "")
            + "No subject line, no placeholders in brackets."
        )
        user = "Applicant:\n" + "\n".join(f"- {fact}" for fact in _core_facts(profile, german))
    elif kind == "email":
        german = language == "German"
        name = _name(profile)
        system = (
            "You write short, polite rental application e-mails for international students in Bern, Switzerland. "
            "The applicant sends the e-mail themselves, so write it in the first person ('I'), never about the applicant "
            "in the third person, and never guess the applicant's gender. "
            f"Write in {language}"
            + (" (Swiss Standard German: write 'ss', never 'ß'; address the landlord formally with 'Sie')" if german else "") + ". "
            f"Structure: the greeting '{GREETING[language]}'; one sentence saying you are interested in this specific listing "
            "(name its title and area); one to three sentences introducing the applicant that state the applicant facts and nothing else"
            + (", beginning with their name" if name else "") + f"; then exactly this sentence as its own paragraph: '{VIEWING[language]}'; "
            f"then the closing line '{CLOSING[language]}'. Write nothing after the closing line: no name, no signature. "
            "Use every applicant fact once. If there are only a few facts, keep the e-mail short: never add wishes, "
            "preferences, flatmates, hobbies, language skills or anything else that is not in the facts. "
            "Never invent documents, income, names, dates or facts, and do not suggest a day or time for the viewing. "
            + ("Write 'Ich studiere an …', never 'Student' or 'Studentin'. " if german else "Write 'I study at …'. ")
            + "No subject line, no placeholders in brackets. Put an empty line between the greeting, each paragraph and "
            "the closing. Maximum 130 words. Plain text."
        )
        user = (
            f"Listing:\n{_listing_facts(listing, language)}\n\nApplicant:\n"
            + "\n".join(f"- {fact}" for fact in _profile_facts(profile, german))
        )
    else:
        system = (
            "You summarise apartment listings for international students in Bern. English, plain text, "
            "at most 90 words. Use only the facts given. Mention warning signs if there are any."
        )
        user = (
            f"{_listing_facts(listing)}\nWill the landlord reply: {listing.get('replyLabel')}\n"
            f"Scam risk: {listing.get('risk')} %\n"
            # No facts (or the user test's group B, which sees only the level): no line, so nothing is hinted at.
            + (f"What affects the reply likelihood: {[r['title'] + ' - ' + r['detail'] for r in listing['reasons']]}\n"
               if listing.get("reasons") else "")
            + f"Compared with the student's preferences: {[r['title'] + ' - ' + r['detail'] for r in listing.get('notes') or []]}\n"
            f"Warning signs: {listing.get('riskFlags') or 'none'}"
        )
    try:
        text = _chat(system, user)
    except (httpx.HTTPError, KeyError, ValueError):
        return fallback
    if kind != "email":
        return {"text": text, "engine": OLLAMA_MODEL}
    if german:
        text = text.replace("ß", "ss")  # Swiss Standard German
    if core:
        body = _drop_extras(_core_body(text), _about_me(profile))
        # The small model sometimes drops a fact: one more try, then the template, which always has them all.
        if not body or _core_missing(body, profile, german):
            try:
                again = _chat(system, user)
                retry = _drop_extras(_core_body(again.replace("ß", "ss") if german else again), _about_me(profile))
            except (httpx.HTTPError, KeyError, ValueError):
                retry = ""
            if retry and not _core_missing(retry, profile, german):
                body = retry
            else:
                return {"text": template_core_email(listing, profile, language), "engine": "template-check", "language": language}
        text = _core_shape(body, listing, language)
    return {"text": sign(text, language, name), "engine": OLLAMA_MODEL, "language": language}
