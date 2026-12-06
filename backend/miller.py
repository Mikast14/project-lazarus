"""Miller, the ocean station (Fabio). Vulnerabilities 1 and 2, flag 1.

Endpoints for KAN-40, KAN-41 and KAN-42 go here. All data below is fictional test data.
The design of the vulnerabilities is in the private documents "KAN-40: ontwerp kwetsbaarheid 1"
and "KAN-41: ontwerp kwetsbaarheid 2".
"""
import base64
import json
import secrets

from flask import Blueprint, Response, g, jsonify, request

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

-- The wave array's samples, one row per sample. Public as telemetry, and part of the archive.
CREATE TABLE IF NOT EXISTS miller_sensor_readings (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    time            TEXT NOT NULL,   -- since touchdown, T+HH:MM
    wave_height_m   REAL NOT NULL,
    hull_stress_pct REAL NOT NULL
);

-- How far the crew has come, so TARS knows which hints to give (hints() below). One row per step
-- reached: 'internal_read' (vulnerability 1 shown) and 'archive_opened' (right access code given).
CREATE TABLE IF NOT EXISTS miller_events (
    event TEXT PRIMARY KEY,
    at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def _reached(conn, event):
    """Notes a step the crew reached. Officers are skipped: they may read everything anyway."""
    if g.user["role"] == "crew":
        conn.execute("INSERT OR IGNORE INTO miller_events (event) VALUES (?)", (event,))
        conn.commit()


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
    if row is not None and row["internal"]:
        _reached(conn, "internal_read")
    conn.close()
    if row is None:
        return jsonify({"error": "no message with that code"}), 404
    return jsonify(_full(row))


def _xor(data, key):
    return bytes(b ^ key[i % len(key)] for i, b in enumerate(data))


def _readings(conn):
    rows = conn.execute(
        "SELECT time, wave_height_m, hull_stress_pct FROM miller_sensor_readings ORDER BY id").fetchall()
    return [dict(r) for r in rows]


def _export(readings, exported_at, **extra):
    """A station export. Telemetry and archive share this format, fields in this order."""
    return {"station": "miller", "exported_at": exported_at, "readings": readings, **extra}


@bp.get("/telemetry")
@login_required
def telemetry():
    """The wave array's public telemetry feed, unencrypted."""
    conn = get_db()
    content = _export(_readings(conn), "2067-03-02T07:44:00Z")
    conn.close()
    # json.dumps, not jsonify: jsonify sorts the keys, and the field order is part of the format.
    return Response(json.dumps(content), mimetype="application/json")


@bp.get("/archive")
@login_required
def archive():
    """The raw sensor archive, behind the access code from the message log."""
    conn = get_db()
    access = conn.execute("SELECT code, cipher_key FROM miller_archive_access").fetchone()
    readings = _readings(conn)

    given = request.args.get("code", "").strip().upper()
    if access is None or not secrets.compare_digest(given, access["code"]):
        conn.close()
        return jsonify({"error": "access code rejected"}), 403
    _reached(conn, "archive_opened")
    conn.close()

    content = _export(readings, "2067-03-02T07:46:00Z",
                      transmissions=TRANSMISSIONS,
                      flag=get_flag("miller") or "FLAG{local-placeholder-miller}")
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


# What TARS says when asked (GET /api/hints/<n>), per step, from vague to specific.
HINTS_FIND = [
    "The log is not the whole story. Some entries are classified, but every message has a code.",
    "Public messages sometimes quote other messages. Read the relay traffic closely.",
    "The station hides classified messages from the list. Ask for one directly by its code: "
    "it only checks that you are signed in.",
]
HINTS_FOLLOW = [
    "Classified messages refer to each other. Follow the trail.",
    "Somewhere the station tells an officer where the backup of the sensor data is kept, and how "
    "to get in.",
    "That message gives an access code. Enter it in the SENSOR ARCHIVE panel.",
]
HINTS_DECRYPT = [
    "The archive is locked, but its header tells you exactly how it was locked.",
    "XOR with a short key that repeats. If you know how the plaintext starts, you can work out the key.",
    "The station publishes its telemetry in the same format as the archive. Compare the first four "
    "characters. CyberChef can do the rest.",
]


def hints(conn):
    """The hints for the step the crew has reached, or one status line once flag 1 is in."""
    if conn.execute("SELECT 1 FROM progress WHERE planet = 'miller'").fetchone():
        return "Transmission recovered. Mann is next."
    reached = {row["event"] for row in conn.execute("SELECT event FROM miller_events")}
    if "internal_read" not in reached:
        return HINTS_FIND
    if "archive_opened" not in reached:
        return HINTS_FOLLOW
    return HINTS_DECRYPT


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
     "Routine signal check. All systems nominal. Public telemetry export follows: "
     '{"station": "miller", "exported_at": "2067-03-02T07:05:00Z", "readings": [...]}',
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
     "Wave height past the 1000 metre sensor range. Hull breached. If you read this from orbit: "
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

# 24 wave-array samples, 3 minutes apart from touchdown (06:35): flat water, then the wave.
READINGS = [
    (f"T+{3 * i // 60:02d}:{3 * i % 60:02d}",
     round(0.4 + (i / 23) ** 6 * 1200, 1),
     round(min(100, 2 + (i / 23) ** 5 * 140), 1))
    for i in range(24)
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
        "INSERT INTO miller_sensor_readings (time, wave_height_m, hull_stress_pct) VALUES (?, ?, ?)",
        READINGS)
