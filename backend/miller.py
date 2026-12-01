"""Miller, the ocean station (Fabio). Vulnerabilities 1 and 2, flag 1.

Endpoints for KAN-40, KAN-41 and KAN-42 go here. All data below is fictional test data.

Vulnerability 1 (KAN-40), the route a player takes:
  1. GET /api/miller/messages: crew sees the public messages in full, and the internal ones as
     CLASSIFIED entries without code or text.
  2. A public relay notice mentions the code of an internal message (MLR-9B07).
  3. GET /api/miller/messages/MLR-9B07 returns it anyway: the detail endpoint never checks
     'internal'. That message points to MLR-0F2B, which holds the archive access code for KAN-41.
"""
import secrets

from flask import Blueprint, g, jsonify

from auth import login_required
from database import get_db

bp = Blueprint("miller", __name__, url_prefix="/api/miller")

SCHEMA = """
-- Vulnerability 1: internal emergency messages that crew should not be able to read.
-- 'code' is what the API uses; 'id' only orders rows inside the database.
CREATE TABLE IF NOT EXISTS miller_messages (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    code     TEXT NOT NULL UNIQUE,
    sender   TEXT NOT NULL,
    body     TEXT NOT NULL,
    internal INTEGER NOT NULL DEFAULT 0 CHECK (internal IN (0, 1)),
    sent_at  TEXT NOT NULL
);

-- The access code that message MLR-0F2B gives away. Random on every seed, so it is not in the
-- public repo; KAN-41 checks it before the archive opens.
CREATE TABLE IF NOT EXISTS miller_archive_access (
    code TEXT PRIMARY KEY
);

-- Vulnerability 2: stored sensor data that is not protected well enough.
CREATE TABLE IF NOT EXISTS miller_sensor_readings (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    sensor      TEXT NOT NULL,
    value       REAL NOT NULL,
    recorded_at TEXT NOT NULL
);
"""


@bp.get("/status")
def status():
    conn = get_db()
    messages = conn.execute("SELECT COUNT(*) FROM miller_messages").fetchone()[0]
    readings = conn.execute("SELECT COUNT(*) FROM miller_sensor_readings").fetchone()[0]
    conn.close()
    return jsonify({"station": "miller", "messages": messages, "sensor_readings": readings})


def _full(row):
    return {"code": row["code"], "sender": row["sender"], "body": row["body"],
            "internal": bool(row["internal"]), "sent_at": row["sent_at"]}


def _redacted(row):
    # Shows that the message exists, but not its code or text.
    return {"code": None, "sender": row["sender"], "body": None, "internal": True,
            "sent_at": row["sent_at"], "notice": "CLASSIFIED · OFFICER CLEARANCE REQUIRED"}


@bp.get("/messages")
@login_required
def messages():
    """The message log. Correct: crew gets internal messages redacted, officers get everything."""
    conn = get_db()
    rows = conn.execute("SELECT * FROM miller_messages ORDER BY sent_at").fetchall()
    conn.close()
    officer = g.user["role"] == "officer"
    return jsonify([_full(r) if officer or not r["internal"] else _redacted(r) for r in rows])


@bp.get("/messages/<code>")
@login_required
def message(code):
    """VULNERABILITY 1 (OWASP A01, Broken Access Control / IDOR), deliberate. Do not fix it.

    Checks that someone is logged in, but not whether they may read this message: the
    'internal' check that /messages does is missing here. Anyone who learns a code reads it.
    Fix (for the build report): return 404 when the message is internal and the user is no officer,
    the same answer as for a code that does not exist, so the endpoint does not confirm codes either.
    """
    conn = get_db()
    row = conn.execute("SELECT * FROM miller_messages WHERE code = ?", (code.upper(),)).fetchone()
    conn.close()
    if row is None:
        return jsonify({"error": "no message with that code"}), 404
    return jsonify(_full(row))


# The log of the last hours on Miller. {archive_code} is filled in by seed().
MESSAGES = [
    # (code, sender, body, internal, sent_at)
    ("MLR-1A04", "miller-beacon",
     "Station beacon online. Surface water knee-deep, landing pad stable. All crews welcome.",
     0, "2067-03-02T06:10:00Z"),
    ("MLR-3F91", "miller-ops",
     "Sonar logs a long, low rise on the horizon. The survey model calls it noise. "
     "Logging it anyway.",
     1, "2067-03-02T06:52:00Z"),
    ("MLR-5D18", "miller-beacon",
     "Routine signal check. All systems nominal.",
     0, "2067-03-02T07:05:00Z"),
    ("MLR-9B07", "miller-ops",
     "The noise from MLR-3F91 is not noise. It is a wave, and the height estimate keeps climbing. "
     "Do not put this on the public relay. Raw sensor archive is being moved off the main store; "
     "retrieval details follow in MLR-0F2B.",
     1, "2067-03-02T07:31:00Z"),
    ("MLR-2C66", "relay-automaton",
     "Re: MLR-9B07. Classified traffic cannot be forwarded on the public relay. Message held "
     "for officer pickup.",
     0, "2067-03-02T07:32:00Z"),
    ("MLR-6E40", "miller-ops",
     "Wave confirmed at 38 metres. Everyone to the upper deck. If you read this from orbit: "
     "do not land.",
     1, "2067-03-02T07:44:00Z"),
    ("MLR-0F2B", "miller-ops",
     "Backup store online, main store is under water. Archive retrieval through "
     "/api/miller/archive with access code {archive_code}. Officers only.",
     1, "2067-03-02T07:46:00Z"),
    ("MLR-4B19", "miller-beacon",
     "Operations not responding. Beacon running on battery. Station status: unknown.",
     0, "2067-03-02T08:10:00Z"),
]

READINGS = [
    # (sensor, value, recorded_at)
    ("wave_height_m", 0.4, "2067-03-02T06:00:00Z"),
    ("wave_height_m", 1.1, "2067-03-02T07:00:00Z"),
    ("wave_height_m", 38.0, "2067-03-02T07:40:00Z"),
    ("water_depth_m", 0.5, "2067-03-02T06:00:00Z"),
    ("time_dilation_x", 61320.0, "2067-03-02T06:00:00Z"),
]


def seed(conn):
    archive_code = f"TIDE-{secrets.token_hex(3).upper()}"
    conn.execute("INSERT INTO miller_archive_access (code) VALUES (?)", (archive_code,))
    conn.executemany(
        "INSERT INTO miller_messages (code, sender, body, internal, sent_at) VALUES (?, ?, ?, ?, ?)",
        [(code, sender, body.format(archive_code=archive_code), internal, sent_at)
         for code, sender, body, internal, sent_at in MESSAGES])
    conn.executemany(
        "INSERT INTO miller_sensor_readings (sensor, value, recorded_at) VALUES (?, ?, ?)", READINGS)
