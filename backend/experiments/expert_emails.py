"""E-mails for the expert review (paper, Sections 4.4 and 4.5): 10 German listings, five
profiles (P1 and P2 follow S01 and S02, P3 to P5 are made up), three messages per listing.
The expert compares messages 2 and 3; message 1 is only evaluated by the authors.

  1 Haiku                listing only
  2 Haiku with details   listing and profile
  3 Flatty with details  Flatty's own e-mail function (app/llm.py, local qwen3:8b)

Run from backend/:
  .venv/bin/python -m experiments.expert_emails cases    pick listings, assign profiles (once)
  .venv/bin/python -m experiments.expert_emails flatty   needs Ollama with qwen3:8b
  .venv/bin/python -m experiments.expert_emails haiku    needs the Claude command line, logged in
  .venv/bin/python -m experiments.expert_emails pdf      writes Expert_applications.pdf (pdf blind: no names on page 1 either)

The data folder is git-ignored and the PDF is outside the repository, because listing texts must
not be re-published (backend/LEGAL.md). Finished e-mails are never generated again; delete the JSON file to start over.
"""
import html
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from app import db, llm
from app.matching import card
from app.ml.features import market_stats
from app.ml.models import QualityModel
from experiments.chatbot_sheet import about_me
from experiments.run import pasted_listing, production_prompt

OUT = Path(__file__).resolve().parents[3] / "FinalSubmission" / "interviews" / "Completed" / "Expert"
DATA = Path(__file__).parent / "data" / "expert"  # git-ignored
SEED = 20261201
HAIKU_MODEL = "claude-haiku-5-5"
HAIKU_SYSTEM = "You are a helpful assistant."
REQUEST = "Write an application e-mail in German for this flat."
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

BFH, UNI = "BFH (Bern University of Applied Sciences)", "University of Bern"
PROFILES = {  # Table 5 of the paper
    "P1": {"country": "Belgium", "destination": BFH, "languages": ["Dutch", "English"]},
    "P2": {"country": "Sweden", "destination": BFH, "languages": ["Swedish", "English"], "hasViewingPerson": "yes"},  # follows S02
    "P3": {"country": "India", "destination": BFH, "languages": ["Hindi", "English"],
           "hasResidencePermit": "yes", "hasSwissNumber": "yes"},
    "P4": {"country": "Poland", "destination": UNI, "languages": ["Polish", "English", "German"],
           "hasResidencePermit": "yes", "hasSwissNumber": "yes", "hasSwissBank": "yes"},
    "P5": {"country": "France", "destination": BFH, "languages": ["French", "English"],
           "hasGuarantor": "yes", "hasViewingPerson": "yes"},
}
FACTS = {"hasGuarantor": "guarantor", "hasViewingPerson": "person for viewings", "hasResidencePermit": "residence permit",
         "hasSwissBank": "bank account", "hasSwissNumber": "phone number"}

CONTACT = re.compile(r"[\w.+-]+@[\w-]+\.\w+|(?:\+41|0041|\b0)\s?\d{2}[\s.]?\d{3}[\s.]?\d{2}[\s.]?\d{2}")
EXCLUDE = re.compile(r"\bWG\b|WG-|Mitbewohn|Nachmieter|Untermiet|untervermiet|befrist|Kurzzeit|Wochenaufenth|"
                     r"Assistenz|nur für|English below|temporär|Hotel", re.I)


def load(name):
    path = DATA / f"{name}.json"
    return json.loads(path.read_text()) if path.exists() else {}


def save(name, value):
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / f"{name}.json").write_text(json.dumps(value, ensure_ascii=False, indent=1))


# --- 10 listings and their profiles ------------------------------------------------------

def eligible(raw: dict) -> bool:
    """A whole flat a landlord or agency rents out: up to 2.5 rooms, up to CHF 1,700, no contact data."""
    text = f"{raw.get('title')} {raw.get('description') or ''}"
    return (raw["source"] == "flatfox" and raw.get("active", 1) and 500 <= (raw.get("price") or 0) <= 1700
            and raw.get("category") == "APARTMENT" and raw.get("object_type") not in ("SINGLE_ROOM", "FURNISHED_FLAT")
            and raw.get("rooms") is not None and raw["rooms"] <= 2.5 and not raw.get("is_temporary")
            and len(raw.get("description") or "") >= 250 and (raw.get("moving_date") or "2027") >= "2026-12-01"
            and not CONTACT.search(text) and not EXCLUDE.search(text))


def make_cases():
    if load("cases"):
        sys.exit("data/cases.json exists already.")
    with db.connect() as conn:
        listings = db.all_listings(conn)
    market, quality = market_stats(listings), QualityModel()
    pool = {"private": [], "agency": []}
    for raw in sorted(listings, key=lambda item: item["id"]):
        if eligible(raw) and card(raw, {"budget": 2500}, market, quality, enforce_budget=False)["language"] == "German":
            pool["private" if raw.get("is_private") else "agency"].append(raw)
    print({kind: len(items) for kind, items in pool.items()}, "eligible listings")

    rng, cases = random.Random(SEED), []
    for kind, items in pool.items():  # five of each kind, one listing per agency, one per profile
        rng.shuffle(items)
        chosen, agencies = [], set()
        for raw in items:
            agency = raw.get("agency") or raw["id"]
            if agency not in agencies and len(chosen) < 5:
                agencies.add(agency)
                chosen.append(raw)
        keys = list(PROFILES)
        rng.shuffle(keys)
        for key, raw in zip(keys, chosen):
            profile = {"budget": 2500, "areas": [], "priorities": [], "apartmentTypes": [], "name": "", **PROFILES[key]}
            cases.append({"profile_key": key, "kind": kind, "profile": profile, "description": raw["description"],
                          "listing": card(raw, profile, market, quality, enforce_budget=False)})
    rng.shuffle(cases)
    cases.sort(key=lambda case: case["profile_key"])  # P1 gets listings 1 and 2, P2 gets 3 and 4, ...
    orders = [["flatty", "details"]] * 5 + [["details", "flatty"]] * 5  # Flatty is A in five of ten pairs
    rng.shuffle(orders)
    for number, (case, order) in enumerate(zip(cases, orders), 1):
        case.update(number=number, order=order)
    save("cases", cases)
    for case in cases:
        print(case["number"], case["profile_key"], case["kind"], case["listing"]["originalTitle"])


# --- Generation --------------------------------------------------------------------------

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def run_flatty():
    done = load("flatty")
    for case in load("cases"):
        key = str(case["number"])
        if key in done:
            continue
        started = time.time()
        result = llm.generate("email", case["listing"], case["profile"])
        if result["engine"] == "template":
            sys.exit("Ollama did not answer: this is the fallback template, not an AI e-mail. Nothing saved.")
        system, user = production_prompt(case, "email")
        done[key] = {**result, "time": now(), "seconds": round(time.time() - started, 1), "system": system, "user": user}
        save("flatty", done)
        print(key, result["engine"], len(result["text"].split()), "words")


def haiku(prompt: str) -> dict:
    """One request in a new session of the Claude command line: no tools, no project context, first answer."""
    command = ["claude", "-p", "--model", HAIKU_MODEL, "--system-prompt", HAIKU_SYSTEM, "--tools", "", "--safe-mode",
               "--strict-mcp-config", "--setting-sources", "", "--no-session-persistence", "--output-format", "json"]
    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
    env.update(CLAUDE_CODE_SIMPLE_SYSTEM_PROMPT="1", CLAUDE_CODE_DISABLE_ATTACHMENTS="1")
    with tempfile.TemporaryDirectory() as empty:
        run = subprocess.run(command, input=prompt, capture_output=True, text=True, cwd=empty, env=env, timeout=300)
    if run.returncode:
        sys.exit(f"Claude error: {(run.stderr or run.stdout)[:400]}")
    data = json.loads(run.stdout)
    models = list(data.get("modelUsage") or {})
    if data.get("is_error") or models != [HAIKU_MODEL]:
        sys.exit(f"Claude error or other model {models}: {str(data.get('result'))[:400]}")
    return {"text": data["result"].strip(), "model": models[0], "time": now(), "system": HAIKU_SYSTEM, "prompt": prompt}


def run_haiku():
    done = load("haiku")
    for case in load("cases"):
        simple = f"{REQUEST}\n\n{pasted_listing(case)}"
        for variant, prompt in (("simple", simple), ("details", f"{simple}\n\nAbout me: {about_me(case['profile'])}")):
            key = f"{case['number']}-{variant}"
            if key not in done:
                done[key] = haiku(prompt)
                save("haiku", done)
                print(key, done[key]["model"], len(done[key]["text"].split()), "words")


# --- PDFs --------------------------------------------------------------------------------

GREETING = re.compile(r"^\W*(Guten Tag|Sehr geehrte|Grüezi|Hallo|Liebe|Geschätzte)", re.I)
CLOSING = re.compile(r"^\W*(Freundliche|Mit freundlichen|Herzliche|Beste|Viele|Liebe) (Grüsse|Grüße|Grüssen|Grüßen)\b", re.I)


def body_only(text: str) -> str:
    """The e-mail from greeting to closing, same closing for all, no subject line, tips or Markdown."""
    lines = text.replace("**", "").replace("ß", "ss").splitlines()
    start = next((i for i, line in enumerate(lines) if GREETING.match(line)), 0)
    end = next((i for i in range(start + 1, len(lines)) if CLOSING.match(lines[i])), len(lines))
    return "\n".join(lines[start:end]).strip() + "\n\nFreundliche Grüsse"


STYLE = """@page{size:A4;margin:22mm;@bottom-center{content:counter(page);font:10pt "Times New Roman",serif}}
body{font:11pt/1.45 "Times New Roman",Times,serif;color:#000;margin:0}
section{break-after:page}section:last-child{break-after:auto}
h1{font-size:17pt;margin:0 0 4pt}.facts{font-size:10pt;margin:0 0 2pt}
.text{white-space:pre-wrap;border-top:.6pt solid #000;padding-top:8pt;margin-top:8pt}.listing{font-size:10pt;line-height:1.3}
table{width:100%;border-collapse:collapse;font-size:10pt;margin-top:10pt}th,td{text-align:left;vertical-align:top;padding:4pt 8pt 4pt 0;border-bottom:.6pt solid #000}
a{color:#000}"""
# Gaps in Haiku's e-mails, filled only in the PDF with made-up details (data/expert/haiku.json keeps the original).
# Gaps about German or smoking are removed, because the profiles do not mention them.
FILL = {
    2: [("[Vorname Nachname]", "Robin Peeters"), (" [optional: passendes Alter angeben]", ""),
        (" [Falls zutreffend: Ich bin Nichtraucher/in.]", ""), ("[gewünschtes Datum]", "1. Februar 2027"),
        ("[Telefonnummer]", "+32 470 00 00 01"), ("[E-Mail-Adresse]", "robin.peeters@example.com")],
    3: [("[Studiengang]", "International Business"), (" sowie Deutsch [Niveau angeben]", "")],
    4: [(" sowie [Deutsch: z. B. Grundkenntnisse / gute Kenntnisse]", "")],
    6: [("[Vorname Nachname]", "Kiran Sharma"), ("Englisch, Hindi und [weitere Sprachkenntnisse, z. B. Deutsch auf Niveau B1]", "Englisch und Hindi"),
        ("[Telefonnummer]", "+41 79 000 00 03"), ("[E-Mail-Adresse]", "kiran.sharma@example.com")],
    7: [("2 [*ggf. anpassen*]", "22 Jahre alt")],
    8: [(" [Geburtsjahr einfügen]", ""), ("[Telefonnummer]", "+41 79 000 00 04")],
    9: [("[Vorname Nachname]", "Camille Laurent"), ("[Alter]", "22"), ("[Studiengang]", "International Business")],
    10: [("[Vorname Nachname]", "Camille Laurent"), ("[Telefonnummer]", "+33 6 39 98 00 05"),
         ("[E-Mail-Adresse]", "camille.laurent@example.com")],
}


def filled(number: int, text: str) -> str:
    for gap, value in FILL.get(number, []):
        assert gap in text, (number, gap)
        text = text.replace(gap, value)
    assert "[" not in text, (number, text)
    return text


NAMES = {"flatty": "Flatty", "details": "Haiku"}


def facts(listing: dict, kind: str) -> str:
    place = ", ".join(dict.fromkeys(p for p in (listing.get("area"), listing.get("city")) if p))
    parts = [f"{listing['rent']} per month", listing.get("meta"), place,
             f"available from {listing['movingDate']}" if listing.get("movingDate") else None,
             "private landlord" if kind == "private" else "agency"]
    return " · ".join(p for p in parts if p)


def make_pdfs():
    """Only the contents page names the tools. "pdf blind" leaves the names out there too."""
    blind = "blind" in sys.argv
    cases, flatty, bot = load("cases"), load("flatty"), load("haiku")
    if len(flatty) < 10 or len(bot) < 20:
        sys.exit("The e-mails are not complete yet.")
    rows, sections = [], []
    for case in cases:
        n, profile, listing = case["number"], case["profile"], case["listing"]
        student = f"Student {case['profile_key']}"
        head = f"{student} · Listing {n}"
        swiss = ", ".join(label for k, label in FACTS.items() if profile.get(k) == "yes") or "none"
        label = {i: "" if blind else f" ({NAMES[source]})" for i, source in zip("AB", case["order"])}
        links = "<br>".join(f'<a href="#a{n}-{i}">{n}{i}</a>{label[i]}' for i in "AB")
        who = (f"<b>{case['profile_key']}</b>: {profile['country']}, {'BFH' if profile['destination'] == BFH else UNI}; "
               f"{', '.join(profile['languages'])}; Swiss facts: {swiss}")
        first = n % 2 == 1
        rows.append("<tr>" + (f'<td rowspan="2">{who}</td>' if first else "") +
                    f'<td><a href="#l{n}">Listing {n}</a>: {html.escape(listing["originalTitle"])}</td><td>{links}</td></tr>')
        description = case["description"].replace("**", "").replace(chr(92), "")
        sections.append(f'<h1 id="l{n}">Listing {n}</h1><p class="facts">{student} · applications {n}A and {n}B</p>'
                        f'<p class="facts"><b>{html.escape(listing["originalTitle"])}</b></p>'
                        f'<p class="facts">{html.escape(facts(listing, case["kind"]))}</p>'
                        f'<div class="text listing">{html.escape(description.strip())}</div>')
        for i, source in zip("AB", case["order"]):
            text = flatty[str(n)]["text"] if source == "flatty" else bot[f"{n}-{source}"]["text"]
            sections.append(f'<h1 id="a{n}-{i}">Application {n}{i}</h1><p class="facts">{head}: {html.escape(listing["originalTitle"])}</p>'
                            f'<div class="text">{html.escape(body_only(text) if source == "flatty" else filled(n, body_only(text)))}</div>')
    contents = ("<h1>Applications</h1><p class=\"facts\">5 students, 2 listings each, 2 applications per listing: 20 applications.</p>"
                f"<table><tr><th style=\"width:36%\">Student</th><th>Listing</th><th style=\"width:16%\">Applications</th></tr>{''.join(rows)}</table>")
    page = "".join(f"<section>{part}</section>" for part in [contents, *sections])
    page = re.sub(r"[\x00-\x09\x0b-\x1f\x7f-\x9f]", "", page)  # invisible control characters in listing titles
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "applications.html"
        source.write_text(f'<!doctype html><html lang="de"><meta charset="utf-8"><title>Applications</title><style>{STYLE}</style>{page}</html>')
        subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer", "--generate-pdf-document-outline",
                        f"--print-to-pdf={OUT / 'Expert_applications.pdf'}", source.as_uri()], check=True, capture_output=True)
    print(OUT / "Expert_applications.pdf", "(blind)" if blind else "(with names)")


if __name__ == "__main__":
    {"cases": make_cases, "flatty": run_flatty, "haiku": run_haiku, "pdf": make_pdfs}[sys.argv[1]]()
