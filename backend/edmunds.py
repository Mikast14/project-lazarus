"""Edmunds, the landing system (Mika). Vulnerabilities 5 and 6, flag 3.

Endpoints for KAN-46, KAN-47 and KAN-48 go here. All data below is fictional test data.
"""
from flask import Blueprint, jsonify

from database import get_db

bp = Blueprint("edmunds", __name__, url_prefix="/api/edmunds")

SCHEMA = """
-- Vulnerability 5: source and signature are not checked. Vulnerability 6: updated_by shows that
-- ordinary crew may change advice.
CREATE TABLE IF NOT EXISTS edmunds_landing_advice (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    site       TEXT NOT NULL,
    advice     TEXT NOT NULL,
    source     TEXT NOT NULL,
    signature  TEXT,
    updated_by INTEGER REFERENCES users(id),
    updated_at TEXT NOT NULL
);
"""


@bp.get("/status")
def status():
    conn = get_db()
    advice = conn.execute("SELECT COUNT(*) FROM edmunds_landing_advice").fetchone()[0]
    conn.close()
    return jsonify({"station": "edmunds", "landing_advice": advice})


# Signatures are placeholders; KAN-46 decides how (badly) they are checked.
ADVICE = [
    # (site, advice, source, signature, updated_by username, updated_at)
    ("edmunds", "Atmosphere breathable, pressure near nominal. Landing zone clear.",
     "edmunds-beacon", "sig-placeholder-001", "commander", "2067-03-06T08:30:00Z"),
    ("edmunds", "Dust front approaching from the west. Hold landing for six hours.",
     "edmunds-beacon", "sig-placeholder-002", "commander", "2067-03-06T09:15:00Z"),
    # The false clue: outdated advice for Mann, taken from an old simulation run.
    ("mann", "Landing conditions favourable. Mild surface temperatures, breathable air.",
     "simulation-run-7", None, "commander", "2066-11-20T12:00:00Z"),
]


def seed(conn):
    conn.executemany(
        "INSERT INTO edmunds_landing_advice (site, advice, source, signature, updated_by, updated_at)"
        " VALUES (?, ?, ?, ?, (SELECT id FROM users WHERE username = ?), ?)",
        ADVICE)
