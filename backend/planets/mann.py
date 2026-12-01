"""Mann, the frozen station (Anselm). Vulnerabilities 3 and 4, flag 2.

Endpoints for KAN-43, KAN-44 and KAN-45 go here. All data below is fictional test data.
The old simulation-based landing advice is the deliberate false clue.
"""
from flask import Blueprint, jsonify

from database import get_db

STATION = "mann"
bp = Blueprint(STATION, __name__, url_prefix=f"/api/{STATION}")


@bp.get("/status")
def status():
    conn = get_db()
    reports = conn.execute(
        "SELECT COUNT(*) FROM reports WHERE station = ?", (STATION,)).fetchone()[0]
    readings = conn.execute(
        "SELECT COUNT(*) FROM sensor_readings WHERE station = ?", (STATION,)).fetchone()[0]
    conn.close()
    return jsonify({"station": STATION, "reports": reports, "sensor_readings": readings})


# Simulated and measured readings sit side by side; only 'source' tells them apart.
READINGS = [
    # (sensor, value, unit, source, recorded_at)
    ("surface_temp", -12.0, "C", "simulation", "2066-11-20T10:00:00Z"),
    ("oxygen", 20.5, "%", "simulation", "2066-11-20T10:00:00Z"),
    ("surface_temp", -64.0, "C", "measured", "2067-03-04T10:00:00Z"),
    ("oxygen", 0.3, "%", "measured", "2067-03-04T10:00:00Z"),
    ("ammonia", 4.2, "%", "measured", "2067-03-04T10:00:00Z"),
]

REPORTS = [
    # (title, author, created_at, [(body, edited_by, edited_at), ...])
    ("Habitability survey", "mann", "2066-11-21T09:00:00Z", [
        ("Preliminary results inconclusive. Further measurements needed.",
         "mann", "2066-11-21T09:00:00Z"),
        ("Surface habitable. Breathable atmosphere, stable temperatures. Recommend settlement.",
         "mann", "2067-03-05T02:13:00Z"),
    ]),
    ("Equipment log", "romilly", "2067-03-03T12:00:00Z", [
        ("Drill unit 2 frozen. Spare parts in hangar B.", "romilly", "2067-03-03T12:00:00Z"),
    ]),
]

ADVISORIES = [
    # (verdict, body, source, signature, issued_by, issued_at)
    ("go", "Landing conditions favourable. Mild surface temperatures, breathable air.",
     "simulation-run-7", None, "mann", "2066-11-20T12:00:00Z"),
]


def seed(conn, users):
    conn.executemany(
        "INSERT INTO sensor_readings (station, sensor, value, unit, source, recorded_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        [(STATION, *r) for r in READINGS])
    for title, author, created_at, versions in REPORTS:
        report_id = conn.execute(
            "INSERT INTO reports (station, title, author_id, created_at) VALUES (?, ?, ?, ?)",
            (STATION, title, users[author], created_at)).lastrowid
        conn.executemany(
            "INSERT INTO report_versions (report_id, version, body, edited_by, edited_at)"
            " VALUES (?, ?, ?, ?, ?)",
            [(report_id, n, body, users[by], at) for n, (body, by, at) in enumerate(versions, 1)])
    conn.executemany(
        "INSERT INTO landing_advisories (station, verdict, body, source, signature, issued_by, issued_at, updated_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [(STATION, v, b, src, sig, users[by], at, at) for v, b, src, sig, by, at in ADVISORIES])
