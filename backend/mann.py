"""Mann, the frozen station (Anselm). Vulnerabilities 3 and 4, flag 2.

Endpoints for KAN-43, KAN-44 and KAN-45 go here. All data below is fictional test data.
Suggested tables; Anselm decides. There is deliberately no change log for reports: its absence is
vulnerability 4. The false clue (old landing advice for Mann) lives in edmunds_landing_advice.
"""
from flask import Blueprint, jsonify

from database import get_db

bp = Blueprint("mann", __name__, url_prefix="/api/mann")

SCHEMA = """
-- Vulnerability 3: simulated and real measurements side by side; only 'source' tells them apart.
CREATE TABLE IF NOT EXISTS mann_measurements (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    metric      TEXT NOT NULL,
    value       REAL NOT NULL,
    source      TEXT NOT NULL CHECK (source IN ('sensor', 'simulation')),
    recorded_at TEXT NOT NULL
);

-- Vulnerability 4: reports are overwritten in place, nothing records who changed what.
CREATE TABLE IF NOT EXISTS mann_reports (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT NOT NULL,
    body       TEXT NOT NULL,
    updated_by INTEGER REFERENCES users(id),
    updated_at TEXT NOT NULL
);
"""


@bp.get("/status")
def status():
    conn = get_db()
    measurements = conn.execute("SELECT COUNT(*) FROM mann_measurements").fetchone()[0]
    reports = conn.execute("SELECT COUNT(*) FROM mann_reports").fetchone()[0]
    conn.close()
    return jsonify({"station": "mann", "measurements": measurements, "reports": reports})


MEASUREMENTS = [
    # (metric, value, source, recorded_at)
    ("surface_temp_c", -12.0, "simulation", "2066-11-20T10:00:00Z"),
    ("oxygen_pct", 20.5, "simulation", "2066-11-20T10:00:00Z"),
    ("surface_temp_c", -64.0, "sensor", "2067-03-04T10:00:00Z"),
    ("oxygen_pct", 0.3, "sensor", "2067-03-04T10:00:00Z"),
    ("ammonia_pct", 4.2, "sensor", "2067-03-04T10:00:00Z"),
]

REPORTS = [
    # (title, body, updated_by username, updated_at)
    ("Habitability survey",
     "Surface habitable. Breathable atmosphere, stable temperatures. Recommend settlement.",
     "commander", "2067-03-05T02:13:00Z"),
    ("Equipment log", "Drill unit 2 frozen. Spare parts in hangar B.",
     "rookie", "2067-03-03T12:00:00Z"),
]


def seed(conn):
    conn.executemany(
        "INSERT INTO mann_measurements (metric, value, source, recorded_at) VALUES (?, ?, ?, ?)",
        MEASUREMENTS)
    conn.executemany(
        "INSERT INTO mann_reports (title, body, updated_by, updated_at)"
        " VALUES (?, ?, (SELECT id FROM users WHERE username = ?), ?)",
        REPORTS)
