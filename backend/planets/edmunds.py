"""Edmunds, the landing system (Mika). Vulnerabilities 5 and 6, flag 3.

Endpoints for KAN-46, KAN-47 and KAN-48 go here. All data below is fictional test data.
"""
from flask import Blueprint, jsonify

from database import get_db

STATION = "edmunds"
bp = Blueprint(STATION, __name__, url_prefix=f"/api/{STATION}")


@bp.get("/status")
def status():
    conn = get_db()
    advisories = conn.execute(
        "SELECT COUNT(*) FROM landing_advisories WHERE station = ?", (STATION,)).fetchone()[0]
    readings = conn.execute(
        "SELECT COUNT(*) FROM sensor_readings WHERE station = ?", (STATION,)).fetchone()[0]
    conn.close()
    return jsonify({"station": STATION, "advisories": advisories, "sensor_readings": readings})


READINGS = [
    # (sensor, value, unit, source, recorded_at)
    ("pressure", 98.7, "kPa", "measured", "2067-03-06T08:00:00Z"),
    ("oxygen", 19.8, "%", "measured", "2067-03-06T08:00:00Z"),
    ("surface_temp", 14.5, "C", "measured", "2067-03-06T08:00:00Z"),
    ("wind_speed", 7.2, "m/s", "measured", "2067-03-06T08:00:00Z"),
]

# Signatures are placeholders; KAN-46 decides how (badly) they are checked.
ADVISORIES = [
    # (verdict, body, source, signature, issued_by, issued_at)
    ("go", "Atmosphere breathable, pressure near nominal. Landing zone clear.",
     "edmunds-beacon", "sig-placeholder-001", "tars", "2067-03-06T08:30:00Z"),
    ("no-go", "Dust front approaching from the west. Hold landing for six hours.",
     "edmunds-beacon", "sig-placeholder-002", "tars", "2067-03-06T09:15:00Z"),
]


def seed(conn, users):
    conn.executemany(
        "INSERT INTO sensor_readings (station, sensor, value, unit, source, recorded_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        [(STATION, *r) for r in READINGS])
    conn.executemany(
        "INSERT INTO landing_advisories (station, verdict, body, source, signature, issued_by, issued_at, updated_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [(STATION, v, b, src, sig, users[by], at, at) for v, b, src, sig, by, at in ADVISORIES])
