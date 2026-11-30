"""Makes the sheet for the hosted-chatbot baseline (H1): data/chatbot/.

The team pastes each prompt into ChatGPT, Gemini etc. by hand and saves the reply as
data/chatbot/replies/<chatbot>/<case>.txt; score.py then scores it like the other runs.

Uni Bern listings are left out: the Welcome Center's legal notice asks for consent before its
content is fed into online services (backend/LEGAL.md). Broken inputs are left out too.

Run from backend/:  .venv/bin/python -m experiments.chatbot_sheet
"""
import json
from pathlib import Path

from app.geo import school_name
from app.llm import _natural
from experiments.run import baseline_message

DATA = Path(__file__).parent / "data"
OUT = DATA / "chatbot"
CHATBOTS = ["chatgpt", "gemini"]
FACT_SENTENCES = {
    "hasGuarantor": "I have a guarantor who lives in Switzerland.",
    "hasViewingPerson": "Someone can go to viewings for me.",
    "hasResidencePermit": "I have a Swiss residence permit.",
    "hasSwissBank": "I have a Swiss bank account.",
    "hasSwissNumber": "I have a Swiss phone number.",
}


def about_me(profile: dict) -> str:
    """The profile as a student would type it into a chatbot."""
    parts = []
    if profile.get("name"):
        parts.append(f"My name is {profile['name']}.")
    school = school_name(profile.get("destination")) or "a university in Bern"
    parts.append(f"I'm from {profile['country']} and study at {school}." if profile.get("country") else f"I study at {school}.")
    parts.append(f"I speak {_natural(profile.get('languages') or ['English'])}.")
    parts += [sentence for key, sentence in FACT_SENTENCES.items() if profile.get(key) == "yes"]
    return " ".join(parts)


def main():
    cases = [c for c in json.loads((DATA / "cases.json").read_text())
             if not c["bad_input"] and c["listing"]["source"] != "unibe"]
    for folder in ("prompts", "prompts_with_profile", *[f"replies/{bot}" for bot in CHATBOTS],
                   *[f"replies/{bot}-with-profile" for bot in CHATBOTS]):
        (OUT / folder).mkdir(parents=True, exist_ok=True)
    for case in cases:
        simple = baseline_message(case)
        (OUT / "prompts" / f"{case['id']}.txt").write_text(simple + "\n")
        (OUT / "prompts_with_profile" / f"{case['id']}.txt").write_text(f"{simple}\n\nAbout me: {about_me(case['profile'])}\n")
        for bot in CHATBOTS:
            for folder in (bot, f"{bot}-with-profile"):
                reply = OUT / "replies" / folder / f"{case['id']}.txt"
                if not reply.exists():
                    reply.write_text("")
    ids = ", ".join(c["id"] for c in cases)
    (OUT / "README.md").write_text(f"""# Chatbot baseline for H1

{len(cases)} listings: {ids}. Uni Bern listings are left out because their legal notice asks for consent before
their content goes into online services.

## Before you start
- Use a **new, temporary chat** for every prompt (ChatGPT: "Temporary chat"; Gemini: turn off
  "Gemini Apps Activity" or use a new chat with personal context off). Otherwise the chatbot may use your real name
  or earlier chats, and the test is no longer what a new student would get.
- Use the free default model and write down its name and the date below.
- Don't edit, retry or follow up. Take the first answer as it is.

## Steps
1. **Required:** for each file in `prompts/`, paste its whole content into a new chat and copy the complete
   answer into the file with the same name in `replies/chatgpt/` (and `replies/gemini/`, or make a new folder
   for another chatbot, e.g. `replies/claude/`).
2. **Optional (stronger comparison):** do the same with `prompts_with_profile/` into `replies/<chatbot>-with-profile/`.
   These prompts add an "About me" paragraph with the same made-up student facts Flatty gets, so they show whether
   Flatty's advantage comes from knowing the facts or from its prompt.
3. Tell Claude when you're done; `score.py` picks the replies up automatically.

The profiles are made up (no real student data); the listings are public Flatfox and studentlodge listings.

## Record
| Chatbot | Model shown | Date | Who ran it |
|---|---|---|---|
| ChatGPT | | | |
| Gemini | | | |
""")
    print(f"{len(cases)} prompts -> {OUT}")


if __name__ == "__main__":
    main()
