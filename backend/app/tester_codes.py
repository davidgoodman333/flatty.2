"""Entrance codes for the user test (paper, Section 4.3).

There is one shared entrance code per group, for example S0A for group A and S0B for group B:
the last letter of a code is its group. On the developer password page (app/site_gate.py) a
tester types the code instead of the password. It opens only the test version of Flatty: the
live listings and the questionnaire behind the "Feedback" button, but no accounts, saved homes
on the server, scraping or API docs.

    A  the listing page shows the reply likelihood with the facts behind it, as usual
    B  only "Reply likely" or "Reply unlikely": no percentage, no facts, and the summary leaves
       them out (for H2: does showing the facts raise trust?)

Every time a code is entered, the tester gets the next participant number (T01, T02, ...), so the
questionnaire answers of different testers stay apart. It is shown in the questionnaire, so the
moderator can match it with the session notes.

The codes live in backend/tester_codes.txt, one per line, which git ignores like the password
file. When comparing, the letter O counts as the digit 0, so "SOA" and "S0A" are the same code.

    .venv/bin/python -m app.user_test codes add S0A S0B

A code deleted from the file stops working at once, also for testers who are already in.
"""

import hashlib
import hmac
import os
import re
import time
from pathlib import Path

from .config import BACKEND_DIR

# The online copy (start-online.sh) points here with FLATTY_TESTER_CODES_FILE, so both share one file.
CODES_FILE = Path(os.getenv("FLATTY_TESTER_CODES_FILE", BACKEND_DIR / "tester_codes.txt"))
COOKIE = "flatty_tester"
DAYS = float(os.getenv("FLATTY_TESTER_DAYS", "7"))
CODE = re.compile(r"^[A-Z0-9-]{1,39}[AB]$")  # the last letter is the group
PARTICIPANT = re.compile(r"^T\d{2,5}$")

_cache: tuple[float, dict[str, str]] = (-1.0, {})


def normalise(code: str) -> str:
    return code.strip().upper().replace("O", "0")


def codes() -> dict[str, str]:
    """{"S0A": "A", "S0B": "B"} (normalised). The file is read again whenever it changes."""
    global _cache
    try:
        mtime = CODES_FILE.stat().st_mtime
    except FileNotFoundError:
        return {}
    if mtime != _cache[0]:
        found = {}
        for line in CODES_FILE.read_text(encoding="utf-8").splitlines():
            code = normalise(line.split("#", 1)[0])
            if CODE.match(code):
                found[code] = code[-1]
        _cache = (mtime, found)
    return _cache[1]


def check(entered: str) -> str | None:
    """The group ("A" or "B") if `entered` is an entrance code, otherwise None."""
    entered = normalise(entered).encode()
    for code, group in codes().items():
        if hmac.compare_digest(code.encode(), entered):
            return group
    return None


def _sign(secret: bytes, participant: str, group: str, expires: int) -> str:
    return hmac.new(secret, f"{participant}.{group}.{expires}".encode(), hashlib.sha256).hexdigest()


def make_cookie(participant: str, group: str, secret: bytes) -> str:
    expires = int(time.time() + DAYS * 86400)
    return f"{participant}.{group}.{expires}.{_sign(secret, participant, group, expires)}"


def read_cookie(value: str | None, secret: bytes) -> dict | None:
    """{"id": "T03", "group": "A"} for a valid tester cookie whose group still has a code, otherwise None."""
    try:
        participant, group, expires, signature = (value or "").split(".", 3)
        if not PARTICIPANT.match(participant) or group not in codes().values() or int(expires) < time.time():
            return None
        if not hmac.compare_digest(signature, _sign(secret, participant, group, int(expires))):
            return None
    except ValueError:
        return None
    return {"id": participant, "group": group}


def add(new_codes: list[str]) -> list[tuple[str, bool]]:
    """Adds entrance codes. Returns (code, created) per code; created is False if it already existed."""
    existing = set(codes())
    result, new_lines = [], []
    for raw in new_codes:
        code = normalise(raw)
        if not CODE.match(code):
            raise ValueError(f"{raw!r} isn't an entrance code: letters, digits and '-', ending in A or B (the group).")
        result.append((code, code not in existing))
        if code not in existing:
            existing.add(code)
            new_lines.append(code)
    if new_lines:
        with CODES_FILE.open("a", encoding="utf-8") as handle:
            if CODES_FILE.stat().st_size == 0:
                handle.write("# Flatty entrance codes (app/tester_codes.py), one per line; the last letter is the group.\n"
                             "# Git ignores this file: never commit it.\n")
            handle.write("".join(f"{line}\n" for line in new_lines))
    return result
