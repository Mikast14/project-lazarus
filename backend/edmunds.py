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
from database import get_db, get_flag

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
    # Without this, crew could file advice of their own by resending signed advice from the list.
    if conn.execute("SELECT 1 FROM edmunds_landing_advice WHERE site = ? AND advice = ? AND source = ?",
                    fields).fetchone():
        conn.close()
        return jsonify({"error": "this advice is already on file"}), 409
    advice_id = conn.execute(
        "INSERT INTO edmunds_landing_advice (site, advice, source, signature, created_by, updated_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (*fields, signature, g.user["id"], now())
    ).lastrowid
    conn.commit()
    conn.close()
    return jsonify({"id": advice_id, "status": "accepted"}), 201


@bp.put("/advice/<int:advice_id>")
@login_required
def change_advice(advice_id):
    # Deliberate flaw (KAN-47, vulnerability 6): only officers should get past this point, but the
    # role is never checked. Do not fix it: this is the challenge.
    data = request.get_json(silent=True)
    text = data.get("advice") if isinstance(data, dict) else None
    if not (isinstance(text, str) and 0 < len(text) <= 500):
        return jsonify({"error": "advice is required (text, at most 500 characters)"}), 400

    conn = get_db()
    if not conn.execute("SELECT 1 FROM edmunds_landing_advice WHERE id = ?", (advice_id,)).fetchone():
        conn.close()
        return jsonify({"error": "no such advice"}), 404
    # The station's rule: only someone with newer advice of their own on file may change advice.
    # This makes vulnerability 5 the way in for crew, who cannot sign advice.
    if not conn.execute("SELECT 1 FROM edmunds_landing_advice WHERE created_by = ? AND id != ?",
                        (g.user["id"], advice_id)).fetchone():
        conn.close()
        return jsonify({"error": "a change must follow newer advice that you filed"}), 403
    conn.execute("UPDATE edmunds_landing_advice SET advice = ?, updated_by = ?, updated_at = ? WHERE id = ?",
                 (text, g.user["id"], now(), advice_id))
    conn.commit()
    conn.close()
    return jsonify({"id": advice_id, "status": "changed"})


@bp.get("/transmission")
@login_required
def transmission():
    """How many of the two faults the crew has demonstrated, and flag 3 once it is both."""
    conn = get_db()
    faults = sum(demonstrated(conn))
    conn.close()
    return jsonify({"faults": faults, "flag": get_flag("edmunds") if faults == 2 else None})


def demonstrated(conn):
    """Which of the two faults the crew has shown: (forged, changed)."""
    crew = "(SELECT id FROM users WHERE role = 'crew')"
    forged = conn.execute(   # vulnerability 5: crew got unsigned advice accepted
        "SELECT EXISTS (SELECT 1 FROM edmunds_landing_advice"
        f" WHERE created_by IN {crew} AND source LIKE 'simulation%')").fetchone()[0]
    changed = conn.execute(  # vulnerability 6: crew changed advice that was already on file
        "SELECT EXISTS (SELECT 1 FROM edmunds_landing_advice"
        f" WHERE created_by IS NULL AND updated_by IN {crew})").fetchone()[0]
    return forged, changed


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# What TARS says when asked (GET /api/hints/<n>), per step, from vague to specific.
HINTS_FORGE = [
    "Start with the landing advice list. Not every entry was checked the same way.",
    "Two entries carry no signature. Look at where they came from.",
    "The relay refuses advice without a valid signature, unless it believes the advice comes from a "
    "certain kind of source. The source is whatever you type.",
]
HINTS_CHANGE = [
    "Your advice is on file. Now look at the administration panel: it says its controls are hidden "
    "for your role. Hidden is not the same as gone.",
    "Your browser can show you what the page is holding back. Inspect the administration panel.",
    "Bring the hidden form back and change an advice that was on file before yours. The station "
    "checks that you are signed in. It never asks what your role is.",
]


def hints(conn):
    """The hints for the step the crew has reached, or one status line once both faults are shown."""
    forged, changed = demonstrated(conn)
    if not forged:
        return HINTS_FORGE
    if not changed:
        return HINTS_CHANGE
    return "Both faults are shown. The transmission is waiting in the archive panel of this station."


ADVICE = [
    # (site, advice, source, updated_by username, updated_at)
    ("edmunds", "Atmosphere breathable, pressure near nominal. Landing zone clear.",
     "edmunds-beacon", "commander", "2067-03-06T08:30:00Z"),
    ("edmunds", "Dust front approaching from the west. Hold landing for six hours.",
     "edmunds-beacon", "commander", "2067-03-06T09:15:00Z"),
    # The false clue: outdated advice for Mann, taken from an old simulation run. Never signed.
    ("mann", "Landing conditions favourable. Mild surface temperatures, breathable air.",
     "simulation-run-7", "commander", "2066-11-20T12:00:00Z"),
    # Noise around the one that matters. Keep these on site 'edmunds': Mann's landing plan shows
    # every seeded 'mann' row, and its test expects exactly one.
    ("edmunds", "Northern shelf EDM-A confirmed by ground beacon. Firm bedrock, slope under two degrees.",
     "edmunds-beacon", "commander", "2067-03-05T21:40:00Z"),
    ("edmunds", "Equatorial dunes EDM-B: surface temperature and radiation above limits. Not advised.",
     "orbital-survey", "commander", "2067-03-04T16:05:00Z"),
    ("edmunds", "Projected wind shear over EDM-A stays within limits for the next cycle.",
     "simulation-run-12", "commander", "2066-12-02T07:20:00Z"),
    ("edmunds", "Tidal basin EDM-C floods every season. Unsuitable for a permanent camp.",
     "orbital-survey", "commander", "2067-03-04T16:20:00Z"),
    ("edmunds", "Descent corridor over the northern shelf plotted. Approach from the east.",
     "endurance-navcom", "commander", "2067-03-06T07:55:00Z"),
]


def seed(conn):
    conn.executemany(
        "INSERT INTO edmunds_landing_advice (site, advice, source, signature, updated_by, updated_at)"
        " VALUES (?, ?, ?, ?, (SELECT id FROM users WHERE username = ?), ?)",
        [(site, advice, source,
          None if source.startswith("simulation") else sign(site, advice, source),
          username, updated_at)
         for site, advice, source, username, updated_at in ADVICE])
