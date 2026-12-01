"""Miller, the ocean station (Fabio). Vulnerabilities 1 and 2, flag 1.

Endpoints for KAN-40, KAN-41 and KAN-42 go here. All data below is fictional test data.
The design of the vulnerabilities is in the private documents "KAN-40: ontwerp kwetsbaarheid 1"
and "KAN-41: ontwerp kwetsbaarheid 2".
"""
import base64
import json
import secrets

from flask import Blueprint, g, jsonify, request

from auth import login_required
from database import get_db, get_flag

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

-- The archive's access code and cipher key. Both random on every seed, so neither is in the
-- public repo.
CREATE TABLE IF NOT EXISTS miller_archive_access (
    code       TEXT PRIMARY KEY,
    cipher_key TEXT NOT NULL   -- hex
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
    # Deliberate flaw (KAN-40, vulnerability 1). Do not fix it: this is the challenge.
    conn = get_db()
    row = conn.execute("SELECT * FROM miller_messages WHERE code = ?", (code.upper(),)).fetchone()
    conn.close()
    if row is None:
        return jsonify({"error": "no message with that code"}), 404
    return jsonify(_full(row))


def _xor(data, key):
    return bytes(b ^ key[i % len(key)] for i, b in enumerate(data))


@bp.get("/archive")
@login_required
def archive():
    """The raw sensor archive, behind the access code from the message log."""
    conn = get_db()
    access = conn.execute("SELECT code, cipher_key FROM miller_archive_access").fetchone()
    readings = conn.execute(
        "SELECT sensor, value, recorded_at FROM miller_sensor_readings ORDER BY recorded_at").fetchall()
    conn.close()

    given = request.args.get("code", "").strip().upper()
    if access is None or not secrets.compare_digest(given, access["code"]):
        return jsonify({"error": "access code rejected"}), 403

    content = {
        "station": "miller",
        "exported_at": "2067-03-02T07:46:00Z",
        "readings": [dict(r) for r in readings],
        "transmissions": TRANSMISSIONS,
        "flag": get_flag("miller") or "FLAG{local-placeholder-miller}",
    }
    # Deliberate flaw (KAN-41, vulnerability 2). Do not fix it: this is the challenge.
    sealed = _xor(json.dumps(content).encode(), bytes.fromhex(access["cipher_key"]))
    return jsonify({
        "archive": "miller-raw-sensor-archive",
        "store": "backup",
        "content_type": "application/json",
        "fields": list(content),
        "cipher": "XOR",
        "key_length_bits": 32,
        "encoding": "base64",
        "data": base64.b64encode(sealed).decode(),
    })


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

# Kept in the archive: the transmission that sends the crew on to Mann.
TRANSMISSIONS = [
    {"from": "mann-station",
     "received_at": "2067-03-02T05:58:00Z",
     "body": "Mann station to all ships: surface conditions excellent. Breathable air, liquid "
             "water, stable ground. Proceed to my coordinates.",
     "relay_note": "Newest raw sensor packet attached to this transmission: 2066-01-14."},
]


def seed(conn):
    archive_code = f"TIDE-{secrets.token_hex(3).upper()}"
    conn.execute("INSERT INTO miller_archive_access (code, cipher_key) VALUES (?, ?)",
                 (archive_code, secrets.token_hex(4)))
    conn.executemany(
        "INSERT INTO miller_messages (code, sender, body, internal, sent_at) VALUES (?, ?, ?, ?, ?)",
        [(code, sender, body.replace("{archive_code}", archive_code), internal, sent_at)
         for code, sender, body, internal, sent_at in MESSAGES])
    conn.executemany(
        "INSERT INTO miller_sensor_readings (sensor, value, recorded_at) VALUES (?, ?, ?)", READINGS)
