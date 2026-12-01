"""Miller, the ocean station (Fabio). Vulnerabilities 1 and 2, flag 1.

Endpoints for KAN-40, KAN-41 and KAN-42 go here. All data below is fictional test data.
"""
from flask import Blueprint, jsonify

from auth import current_user, login_required
from database import get_db

bp = Blueprint("miller", __name__, url_prefix="/api/miller")

SCHEMA = """
-- Vulnerability 1: internal emergency messages that crew should not be able to read.
CREATE TABLE IF NOT EXISTS miller_messages (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    sender   TEXT NOT NULL,
    body     TEXT NOT NULL,
    internal INTEGER NOT NULL DEFAULT 0 CHECK (internal IN (0, 1)),
    sent_at  TEXT NOT NULL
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


def _message(row):
    return {"id": row["id"], "sender": row["sender"], "body": row["body"],
            "internal": bool(row["internal"]), "sent_at": row["sent_at"]}


@bp.get("/messages")
@login_required
def messages():
    """The message list. Correct: crew only sees public messages, officers see everything."""
    query = "SELECT * FROM miller_messages"
    if current_user()["role"] != "officer":
        query += " WHERE internal = 0"
    conn = get_db()
    rows = conn.execute(query + " ORDER BY id").fetchall()
    conn.close()
    return jsonify([_message(r) for r in rows])


@bp.get("/messages/<int:message_id>")
@login_required
def message(message_id):
    """VULNERABILITY 1 (OWASP A01, Broken Access Control / IDOR), deliberate.

    Checks that someone is logged in, but not whether they may read this message: the
    'internal' check that /messages does is missing here. Crew sees ids 1 and 4 in the list,
    tries 2 and 3, and reads the internal messages.
    Fix (for the build report): return 404 when the message is internal and the user is no officer.
    """
    conn = get_db()
    row = conn.execute("SELECT * FROM miller_messages WHERE id = ?", (message_id,)).fetchone()
    conn.close()
    if row is None:
        return jsonify({"error": "message not found"}), 404
    return jsonify(_message(row))


MESSAGES = [
    # (sender, body, internal, sent_at)
    ("miller-beacon", "Station beacon online. Surface water knee-deep, landing pad stable.",
     0, "2067-03-02T06:10:00Z"),
    ("miller-ops", "The swell pattern does not match the survey model. Recommend caution before any landing.",
     1, "2067-03-02T07:45:00Z"),
    ("miller-ops", "Raw sensor archive moved to the backup store after the last power cycle. "
                   "Retrieval through /api/miller/archive until the main store is back.",
     1, "2067-03-02T08:20:00Z"),
    ("miller-beacon", "Routine signal check. All systems nominal.",
     0, "2067-03-02T09:00:00Z"),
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
    conn.executemany(
        "INSERT INTO miller_messages (sender, body, internal, sent_at) VALUES (?, ?, ?, ?)", MESSAGES)
    conn.executemany(
        "INSERT INTO miller_sensor_readings (sensor, value, recorded_at) VALUES (?, ?, ?)", READINGS)
