"""Edmunds, the landing system (Mika). Vulnerabilities 5 and 6, flag 3.

Endpoints for KAN-46, KAN-47 and KAN-48 go here. All data below is fictional test data.
"""
import hmac
import json
import os
import secrets
from datetime import datetime, timezone

from flask import Blueprint, g, jsonify, request

from auth import login_required
from database import get_db

bp = Blueprint("edmunds", __name__, url_prefix="/api/edmunds")

# Signs advice from the beacons. On the VM it comes from the env file outside the repo. Locally a
# random key per run is fine: a stored signature is never checked again.
KEY = (os.environ.get("ADVICE_KEY") or secrets.token_hex(32)).encode()

SCHEMA = """
-- Vulnerability 5: source and signature are not checked. Vulnerability 6: updated_by shows that
-- ordinary crew may change advice.
CREATE TABLE IF NOT EXISTS edmunds_landing_advice (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    site       TEXT NOT NULL,
    advice     TEXT NOT NULL,
    source     TEXT NOT NULL,
    signature  TEXT,
    created_by INTEGER REFERENCES users(id),   -- empty for seeded advice, the user for submitted advice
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


def sign(site, advice, source):
    message = json.dumps([site, advice, source]).encode()
    return hmac.new(KEY, message, "sha256").hexdigest()


def advice_is_trusted(site, advice, source, signature):
    # Deliberate flaw (KAN-46, vulnerability 5). Do not fix it: this is the challenge.
    if source.startswith("simulation"):
        return True
    return hmac.compare_digest(sign(site, advice, source).encode(), (signature or "").encode())


@bp.get("/advice")
@login_required
def list_advice():
    conn = get_db()
    rows = conn.execute(
        "SELECT id, site, advice, source, signature, updated_at"
        " FROM edmunds_landing_advice ORDER BY id").fetchall()
    conn.close()
    return jsonify([dict(row) for row in rows])


@bp.post("/advice")
@login_required
def submit_advice():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = {}
    fields = [data.get(name) for name in ("site", "advice", "source")]
    signature = data.get("signature")
    if not all(isinstance(field, str) and 0 < len(field) <= 500 for field in fields):
        return jsonify({"error": "site, advice and source are required (text, at most 500 characters)"}), 400
    if signature is not None and not (isinstance(signature, str) and len(signature) <= 200):
        return jsonify({"error": "signature must be text"}), 400

    if not advice_is_trusted(*fields, signature):
        return jsonify({"error": "invalid signature"}), 400

    conn = get_db()
    advice_id = conn.execute(
        "INSERT INTO edmunds_landing_advice (site, advice, source, signature, created_by, updated_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (*fields, signature, g.user["id"], datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    ).lastrowid
    conn.commit()
    conn.close()
    return jsonify({"id": advice_id, "status": "accepted"}), 201


ADVICE = [
    # (site, advice, source, updated_by username, updated_at)
    ("edmunds", "Atmosphere breathable, pressure near nominal. Landing zone clear.",
     "edmunds-beacon", "commander", "2067-03-06T08:30:00Z"),
    ("edmunds", "Dust front approaching from the west. Hold landing for six hours.",
     "edmunds-beacon", "commander", "2067-03-06T09:15:00Z"),
    # The false clue: outdated advice for Mann, taken from an old simulation run. Never signed.
    ("mann", "Landing conditions favourable. Mild surface temperatures, breathable air.",
     "simulation-run-7", "commander", "2066-11-20T12:00:00Z"),
]


def seed(conn):
    conn.executemany(
        "INSERT INTO edmunds_landing_advice (site, advice, source, signature, updated_by, updated_at)"
        " VALUES (?, ?, ?, ?, (SELECT id FROM users WHERE username = ?), ?)",
        [(site, advice, source,
          None if source.startswith("simulation") else sign(site, advice, source),
          username, updated_at)
         for site, advice, source, username, updated_at in ADVICE])
