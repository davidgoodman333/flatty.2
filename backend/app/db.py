"""SQLite storage for normalised listings and for accounts.

Listings: only listing facts are stored. Contact persons, phone numbers, e-mail addresses and
images are never saved (data minimisation under the Swiss revDSG).

Accounts: e-mail address, password hash, the search profile and the saved homes of people who
chose to create an account. Deleting the account erases all of it (delete_user).

User test: a participant number per entered entrance code, and the questionnaire answers stored
under that number only, never with a name or e-mail address (app/user_test.py).
"""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from .config import DB_PATH, RETENTION_DAYS

SCHEMA = """
CREATE TABLE IF NOT EXISTS listings (
    id            TEXT PRIMARY KEY,
    source        TEXT NOT NULL,
    source_id     TEXT NOT NULL,
    url           TEXT NOT NULL,
    title         TEXT,
    title_en      TEXT,
    description   TEXT,
    price         REAL,
    rooms         REAL,
    surface       REAL,
    category      TEXT,
    object_type   TEXT,
    zipcode       TEXT,
    city          TEXT,
    address       TEXT,
    lat           REAL,
    lng           REAL,
    is_private    INTEGER,
    is_furnished  INTEGER,
    is_temporary  INTEGER,
    moving_date   TEXT,
    agency        TEXT,
    published     TEXT,
    first_seen    TEXT NOT NULL,
    last_seen     TEXT NOT NULL,
    risk_score    REAL,
    risk_flags    TEXT,
    model_version TEXT
);
CREATE INDEX IF NOT EXISTS idx_listings_last_seen ON listings(last_seen);
CREATE INDEX IF NOT EXISTS idx_listings_source ON listings(source);

CREATE TABLE IF NOT EXISTS scrape_runs (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    source     TEXT NOT NULL,
    started    TEXT NOT NULL,
    finished   TEXT,
    requests   INTEGER DEFAULT 0,
    saved      INTEGER DEFAULT 0,
    status     TEXT,
    message    TEXT
);

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    profile       TEXT,              -- the search profile (JSON); NULL until the setup is finished
    filters       TEXT,              -- the last filters (JSON)
    sort          TEXT,
    created_at    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,     -- SHA-256 of the cookie value, never the value itself
    user_id    INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
CREATE TABLE IF NOT EXISTS saved_listings (
    user_id    INTEGER NOT NULL,
    listing_id TEXT NOT NULL,
    saved_at   TEXT NOT NULL,
    snapshot   TEXT,                 -- the card (JSON), only for pasted listings that aren't in `listings`
    PRIMARY KEY (user_id, listing_id)
);
CREATE TABLE IF NOT EXISTS testers (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,  -- participant T01, T02, ...: one per entered entrance code
    test_group TEXT NOT NULL,        -- A or B, from the entrance code
    entered_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS test_responses (
    participant  TEXT NOT NULL,      -- T01 ... (table testers); '' for the team outside the test
    test_group   TEXT NOT NULL,      -- A (facts behind the reply estimate shown) or B (level only); '' outside the test
    answers      TEXT NOT NULL,      -- JSON: {"likert": {item: 1-5}, "choices": {...}, "email_comment": "..."}
    comment      TEXT,
    submitted_at TEXT NOT NULL
);
"""

LISTING_FIELDS = [
    "id", "source", "source_id", "url", "title", "title_en", "description", "price", "rooms", "surface",
    "category", "object_type", "zipcode", "city", "address", "lat", "lng", "is_private",
    "is_furnished", "is_temporary", "moving_date", "agency", "published",
    "rent_net", "rent_charges", "floor", "year_built", "year_renovated", "available_text",
    "attributes", "images",
]
JSON_FIELDS = ("attributes", "images")

# Columns added after the first release; created on existing databases automatically.
MIGRATIONS = {
    "title_en": "TEXT",
    "rent_net": "REAL", "rent_charges": "REAL", "floor": "INTEGER", "year_built": "INTEGER",
    "year_renovated": "INTEGER", "available_text": "TEXT", "attributes": "TEXT", "images": "TEXT",
    "risk_details": "TEXT",
    "active": "INTEGER DEFAULT 1",   # 0 = taken offline at the source (hidden, kept until retention ends)
    "inactive_since": "TEXT",
    "last_checked": "TEXT",          # last single-listing check while a student viewed it
    "wishes": "TEXT",                # who the landlord is looking for (JSON, app/wishes.py); NULL = not read yet
    "wishes_version": "TEXT",
}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect():
    # The refresher writes while the API reads and checks listings: WAL lets readers proceed,
    # and the timeout makes a second writer wait for its turn instead of failing.
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        conn.executescript(SCHEMA)
        existing = {row["name"] for row in conn.execute("PRAGMA table_info(listings)")}
        for column, kind in MIGRATIONS.items():
            if column not in existing:
                conn.execute(f"ALTER TABLE listings ADD COLUMN {column} {kind}")
        yield conn
        conn.commit()
    finally:
        conn.close()


def upsert_listing(conn: sqlite3.Connection, listing: dict) -> None:
    seen = now_iso()
    values = {field: listing.get(field) for field in LISTING_FIELDS}
    for field in JSON_FIELDS:
        values[field] = json.dumps(values[field] or [])
    columns = ", ".join(LISTING_FIELDS)
    placeholders = ", ".join(f":{field}" for field in LISTING_FIELDS)
    updates = ", ".join(
        # Scrapers don't know the English title: keep the stored one unless the title changed.
        "title_en=CASE WHEN listings.title IS excluded.title THEN COALESCE(excluded.title_en, listings.title_en) ELSE excluded.title_en END"
        if field == "title_en" else f"{field}=excluded.{field}"
        for field in LISTING_FIELDS if field != "id"
    )
    # The wishes are read from the text: read them again when the title or description changed.
    wishes = (
        "wishes=CASE WHEN listings.title IS excluded.title AND listings.description IS excluded.description "
        "THEN listings.wishes ELSE NULL END, "
        "wishes_version=CASE WHEN listings.title IS excluded.title AND listings.description IS excluded.description "
        "THEN listings.wishes_version ELSE NULL END"
    )
    conn.execute(
        f"""INSERT INTO listings ({columns}, first_seen, last_seen)
            VALUES ({placeholders}, :seen, :seen)
            ON CONFLICT(id) DO UPDATE SET {wishes}, {updates}, last_seen=:seen, active=1, inactive_since=NULL""",
        {**values, "seen": seen},
    )


def save_risk(conn: sqlite3.Connection, listing_id: str, result: dict, version: str) -> None:
    raising = result["text_flags"] + [s["key"] for s in result["signals"] if s["weight"] > 0]
    conn.execute(
        "UPDATE listings SET risk_score=?, risk_flags=?, risk_details=?, model_version=? WHERE id=?",
        (result["score"], json.dumps(raising), json.dumps(result), version, listing_id),
    )


def row_to_listing(row: sqlite3.Row) -> dict:
    listing = dict(row)
    for field in ("risk_flags", *JSON_FIELDS):
        listing[field] = json.loads(listing[field] or "[]")
    listing["risk_details"] = json.loads(listing.get("risk_details") or "{}")
    listing["wishes"] = json.loads(listing["wishes"]) if listing.get("wishes") is not None else None
    for key in ("is_private", "is_furnished", "is_temporary"):
        listing[key] = bool(listing[key])
    return listing


def all_listings(conn: sqlite3.Connection, include_inactive: bool = False) -> list[dict]:
    query = "SELECT * FROM listings" + ("" if include_inactive else " WHERE active=1")
    return [row_to_listing(row) for row in conn.execute(query)]


def get_listing(conn: sqlite3.Connection, listing_id: str) -> dict | None:
    row = conn.execute("SELECT * FROM listings WHERE id=?", (listing_id,)).fetchone()
    return row_to_listing(row) if row else None


def count_active(conn: sqlite3.Connection, source: str) -> int:
    return conn.execute("SELECT COUNT(*) FROM listings WHERE source=? AND active=1", (source,)).fetchone()[0]


def deactivate_missing(conn: sqlite3.Connection, source: str, run_started: str) -> int:
    """After a complete run: listings of this source that the run did not see are offline."""
    return conn.execute(
        "UPDATE listings SET active=0, inactive_since=? WHERE source=? AND active=1 AND last_seen < ?",
        (now_iso(), source, run_started),
    ).rowcount


def mark_inactive(conn: sqlite3.Connection, listing_id: str) -> None:
    conn.execute(
        "UPDATE listings SET active=0, inactive_since=COALESCE(inactive_since, ?), last_checked=? WHERE id=?",
        (now_iso(), now_iso(), listing_id),
    )


def mark_checked(conn: sqlite3.Connection, listing_id: str) -> None:
    conn.execute("UPDATE listings SET last_checked=? WHERE id=?", (now_iso(), listing_id))


def update_title_en(conn: sqlite3.Connection, listing_id: str, title_en: str) -> None:
    conn.execute("UPDATE listings SET title_en=? WHERE id=?", (title_en, listing_id))


def update_wishes(conn: sqlite3.Connection, listing_id: str, wishes: list[dict], version: str) -> None:
    conn.execute("UPDATE listings SET wishes=?, wishes_version=? WHERE id=?", (json.dumps(wishes, ensure_ascii=False), version, listing_id))


def delete_stale(conn: sqlite3.Connection) -> int:
    cutoff = (datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)).isoformat(timespec="seconds")
    # A saved home is erased together with its listing: the retention rule has no exceptions.
    conn.execute("DELETE FROM saved_listings WHERE listing_id IN (SELECT id FROM listings WHERE last_seen < ?)", (cutoff,))
    return conn.execute("DELETE FROM listings WHERE last_seen < ?", (cutoff,)).rowcount


def start_run(conn: sqlite3.Connection, source: str) -> tuple[int, str]:
    started = now_iso()
    cursor = conn.execute("INSERT INTO scrape_runs (source, started, status) VALUES (?, ?, 'running')", (source, started))
    conn.commit()
    return cursor.lastrowid, started


def finish_run(conn: sqlite3.Connection, run_id: int, requests: int, saved: int, status: str, message: str = "") -> None:
    conn.execute(
        "UPDATE scrape_runs SET finished=?, requests=?, saved=?, status=?, message=? WHERE id=?",
        (now_iso(), requests, saved, status, message, run_id),
    )


def last_run(conn: sqlite3.Connection) -> dict | None:
    row = conn.execute("SELECT * FROM scrape_runs ORDER BY id DESC LIMIT 1").fetchone()
    return dict(row) if row else None


def mark_interrupted(conn: sqlite3.Connection) -> int:
    """Runs still marked 'running' when the API starts were cut off (restart, crash)."""
    return conn.execute(
        "UPDATE scrape_runs SET status='interrupted', finished=?, message='API restarted during the run' WHERE status='running'",
        (now_iso(),),
    ).rowcount


def last_attempts(conn: sqlite3.Connection) -> dict[str, dict]:
    """Source -> its most recent run (any status)."""
    rows = conn.execute("SELECT * FROM scrape_runs WHERE id IN (SELECT MAX(id) FROM scrape_runs GROUP BY source)")
    return {row["source"]: dict(row) for row in rows}


def last_successful_runs(conn: sqlite3.Connection) -> dict[str, str]:
    """Source -> finish time of its latest complete run."""
    rows = conn.execute("SELECT source, MAX(finished) FROM scrape_runs WHERE status='ok' GROUP BY source")
    return {source: finished for source, finished in rows}


# Accounts ---------------------------------------------------------------------------------

def _user(row: sqlite3.Row | None) -> dict | None:
    if row is None:
        return None
    user = dict(row)
    for field in ("profile", "filters"):
        user[field] = json.loads(user[field]) if user[field] else None
    return user


def create_user(conn: sqlite3.Connection, email: str, password_hash: str) -> int:
    cursor = conn.execute(
        "INSERT INTO users (email, password_hash, created_at) VALUES (?, ?, ?)", (email, password_hash, now_iso()),
    )
    return cursor.lastrowid


def user_by_email(conn: sqlite3.Connection, email: str) -> dict | None:
    return _user(conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone())


def user_by_id(conn: sqlite3.Connection, user_id: int) -> dict | None:
    return _user(conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone())


def save_preferences(conn: sqlite3.Connection, user_id: int, profile: dict, filters: dict, sort: str) -> None:
    conn.execute(
        "UPDATE users SET profile=?, filters=?, sort=? WHERE id=?",
        (json.dumps(profile), json.dumps(filters), sort, user_id),
    )


def delete_user(conn: sqlite3.Connection, user_id: int) -> None:
    conn.execute("DELETE FROM saved_listings WHERE user_id=?", (user_id,))
    conn.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
    conn.execute("DELETE FROM users WHERE id=?", (user_id,))


def create_session(conn: sqlite3.Connection, user_id: int, token_hash: str, expires_at: str) -> None:
    conn.execute(
        "INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (token_hash, user_id, now_iso(), expires_at),
    )


def user_for_session(conn: sqlite3.Connection, token_hash: str) -> dict | None:
    row = conn.execute(
        "SELECT users.* FROM sessions JOIN users ON users.id = sessions.user_id WHERE token_hash=? AND expires_at > ?",
        (token_hash, now_iso()),
    ).fetchone()
    return _user(row)


def delete_session(conn: sqlite3.Connection, token_hash: str) -> None:
    conn.execute("DELETE FROM sessions WHERE token_hash=?", (token_hash,))


def delete_expired_sessions(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now_iso(),))


def saved_rows(conn: sqlite3.Connection, user_id: int) -> list[dict]:
    """The user's saved homes, newest first."""
    rows = conn.execute("SELECT * FROM saved_listings WHERE user_id=? ORDER BY saved_at DESC, rowid DESC", (user_id,))
    return [{**dict(row), "snapshot": json.loads(row["snapshot"]) if row["snapshot"] else None} for row in rows]


def count_saved(conn: sqlite3.Connection, user_id: int) -> int:
    return conn.execute("SELECT COUNT(*) FROM saved_listings WHERE user_id=?", (user_id,)).fetchone()[0]


def save_listing(conn: sqlite3.Connection, user_id: int, listing_id: str, snapshot: dict | None) -> str:
    """Saves once: saving a home again keeps the first date."""
    conn.execute(
        "INSERT OR IGNORE INTO saved_listings (user_id, listing_id, saved_at, snapshot) VALUES (?, ?, ?, ?)",
        (user_id, listing_id, now_iso(), json.dumps(snapshot) if snapshot else None),
    )
    return conn.execute("SELECT saved_at FROM saved_listings WHERE user_id=? AND listing_id=?", (user_id, listing_id)).fetchone()[0]


def unsave_listing(conn: sqlite3.Connection, user_id: int, listing_id: str) -> None:
    conn.execute("DELETE FROM saved_listings WHERE user_id=? AND listing_id=?", (user_id, listing_id))


def new_tester(conn: sqlite3.Connection, group: str) -> str:
    """The next participant number ("T07") for someone who just entered an entrance code."""
    cursor = conn.execute("INSERT INTO testers (test_group, entered_at) VALUES (?, ?)", (group, now_iso()))
    return f"T{cursor.lastrowid:02d}"


def testers(conn: sqlite3.Connection) -> list[dict]:
    return [{**dict(row), "id": f"T{row['id']:02d}"} for row in conn.execute("SELECT * FROM testers ORDER BY id")]


def save_test_response(conn: sqlite3.Connection, participant: str, group: str, answers: dict, comment: str) -> None:
    """A tester who sends the questionnaire again replaces their earlier answers."""
    if participant:
        conn.execute("DELETE FROM test_responses WHERE participant=?", (participant,))
    conn.execute(
        "INSERT INTO test_responses (participant, test_group, answers, comment, submitted_at) VALUES (?, ?, ?, ?, ?)",
        (participant, group, json.dumps(answers), comment, now_iso()),
    )


def test_responses(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute("SELECT * FROM test_responses ORDER BY participant = '', participant, submitted_at")
    return [{**dict(row), "answers": json.loads(row["answers"])} for row in rows]
