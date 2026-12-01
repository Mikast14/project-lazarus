"""Miller, the ocean station (Fabio). Vulnerabilities 1 and 2, flag 1.

Endpoints for KAN-40, KAN-41 and KAN-42 go here. All data below is fictional test data.
"""
from flask import Blueprint, jsonify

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


MESSAGES = [
    # (sender, body, internal, sent_at)
    ("miller-beacon", "Station beacon online. Surface water knee-deep, landing pad stable.",
     0, "2067-03-02T06:10:00Z"),
    ("miller-ops", "The swell pattern does not match the survey model. Recommend caution before any landing.",
     1, "2067-03-02T07:45:00Z"),
    ("miller-ops", "Raw sensor archive moved to the backup store after the last power cycle.",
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
