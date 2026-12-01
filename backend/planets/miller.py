"""Miller, the ocean station (Fabio). Vulnerabilities 1 and 2, flag 1.

Endpoints for KAN-40, KAN-41 and KAN-42 go here. All data below is fictional test data.
"""
from flask import Blueprint, jsonify

from database import get_db

STATION = "miller"
bp = Blueprint(STATION, __name__, url_prefix=f"/api/{STATION}")


@bp.get("/status")
def status():
    conn = get_db()
    messages = conn.execute(
        "SELECT COUNT(*) FROM emergency_messages WHERE station = ?", (STATION,)).fetchone()[0]
    readings = conn.execute(
        "SELECT COUNT(*) FROM sensor_readings WHERE station = ?", (STATION,)).fetchone()[0]
    conn.close()
    return jsonify({"station": STATION, "messages": messages, "sensor_readings": readings})


MESSAGES = [
    # (sender, recipient, subject, body, classification, sent_at)
    ("miller-beacon", "all-ships", "Beacon active",
     "Station beacon online. Surface water knee-deep, landing pad stable.",
     "public", "2067-03-02T06:10:00Z"),
    ("miller-ops", "endurance-command", "Tidal readings anomalous",
     "The swell pattern does not match the survey model. Recommend caution before any landing.",
     "internal", "2067-03-02T07:45:00Z"),
    ("miller-ops", "endurance-command", "Archive relocated",
     "Raw sensor archive moved to the backup store after the last power cycle.",
     "internal", "2067-03-02T08:20:00Z"),
    ("miller-beacon", "all-ships", "Signal check",
     "Routine signal check. All systems nominal.",
     "public", "2067-03-02T09:00:00Z"),
]

READINGS = [
    # (sensor, value, unit, source, recorded_at)
    ("wave_height", 0.4, "m", "measured", "2067-03-02T06:00:00Z"),
    ("wave_height", 1.1, "m", "measured", "2067-03-02T07:00:00Z"),
    ("wave_height", 38.0, "m", "measured", "2067-03-02T07:40:00Z"),
    ("water_depth", 0.5, "m", "measured", "2067-03-02T06:00:00Z"),
    ("time_dilation", 61320.0, "x", "measured", "2067-03-02T06:00:00Z"),
]


def seed(conn, users):
    conn.executemany(
        "INSERT INTO emergency_messages (station, sender, recipient, subject, body, classification, sent_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        [(STATION, *m) for m in MESSAGES])
    conn.executemany(
        "INSERT INTO sensor_readings (station, sensor, value, unit, source, recorded_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        [(STATION, *r) for r in READINGS])
