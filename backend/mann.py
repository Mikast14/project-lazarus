"""Mann, the frozen station (Anselm). Vulnerabilities 3 and 4, flag 2.

KAN-43 (vulnerability 3, A04 Insecure Design): the simulation bay writes into the same measurement log
as the ground probes, and the station's automatic assessment rewrites the habitability report from
the newest dataset in that log without asking whether it was simulated. Only the screen keeps a
scenario date at or before the last ground reading; the server accepts any date. The archived
landing plan for Mann is the false clue: no flag, and its date gives it away.
KAN-44 (vulnerability 4, A09 Logging and Monitoring Failures): reports can be rewritten without an
audit entry, both by the automatic assessment and by hand. Every revision is still stored.
KAN-45: the station screen, the report history and flag 2 in the verified report.
All data below is fictional test data. The landing plan itself lives in edmunds_landing_advice.
"""
import json
import re
from datetime import date

from flask import Blueprint, g, jsonify, request

from auth import login_required
from database import get_db, get_flag

bp = Blueprint("mann", __name__, url_prefix="/api/mann")

ASSESSED = "Surface habitability assessment"   # the report the station keeps up to date by itself

SCHEMA = """
-- Vulnerability 3: simulation runs and probe readings share this log; only 'source' tells them apart.
CREATE TABLE IF NOT EXISTS mann_measurements (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset     TEXT NOT NULL,
    probe       TEXT NOT NULL,
    metric      TEXT NOT NULL,
    value       REAL NOT NULL,
    source      TEXT NOT NULL CHECK (source IN ('sensor', 'simulation')),
    recorded_at TEXT NOT NULL,
    created_by  INTEGER REFERENCES users(id)   -- empty for seeded data, the user for simulation bay runs
);

-- The current version of each report. 'figures' is what the report claims, as JSON.
CREATE TABLE IF NOT EXISTS mann_reports (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT NOT NULL,
    author     TEXT NOT NULL,
    dataset    TEXT,
    verdict    TEXT NOT NULL,
    body       TEXT NOT NULL,
    figures    TEXT NOT NULL,
    filed_at   TEXT NOT NULL,
    revision   INTEGER NOT NULL,
    updated_at TEXT NOT NULL
);

-- Every stored version of a report, as the full report in JSON. '{flag}' is filled in when read.
CREATE TABLE IF NOT EXISTS mann_report_revisions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id  INTEGER NOT NULL REFERENCES mann_reports(id),
    revision   INTEGER NOT NULL,
    content    TEXT NOT NULL,
    stored_at  TEXT NOT NULL,
    created_by INTEGER REFERENCES users(id),
    UNIQUE (report_id, revision)
);

-- Vulnerability 4: the audit log. What it does not record is the challenge.
CREATE TABLE IF NOT EXISTS mann_audit (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    at        TEXT NOT NULL,
    actor     TEXT NOT NULL,
    action    TEXT NOT NULL,
    report_id INTEGER REFERENCES mann_reports(id)
);
"""

# What the simulation bay can model. Values: surface_temp_c, oxygen_pct, pressure_kpa, ammonia_pct.
MODELS = {
    "baseline": (-96.0, 0.1, 35.0, 4.6),
    "seasonal-maximum": (-71.0, 0.2, 39.0, 4.4),
    "terraforming-400y": (14.0, 20.4, 96.0, 0.0),
}
METRICS = ("surface_temp_c", "oxygen_pct", "pressure_kpa", "ammonia_pct")
SIM_PROBE = "SIM-BAY"


@bp.get("/status")
def status():
    conn = get_db()
    measurements = conn.execute("SELECT COUNT(*) FROM mann_measurements").fetchone()[0]
    reports = conn.execute("SELECT COUNT(*) FROM mann_reports").fetchone()[0]
    conn.close()
    return jsonify({"station": "mann", "measurements": measurements, "reports": reports})


def _summary(row):
    return {"id": row["id"], "title": row["title"], "author": row["author"], "dataset": row["dataset"],
            "filed_at": row["filed_at"], "verdict": row["verdict"]}


@bp.get("/reports")
@login_required
def reports():
    """The research report archive."""
    conn = get_db()
    rows = conn.execute("SELECT * FROM mann_reports ORDER BY id").fetchall()
    conn.close()
    return jsonify([_summary(row) for row in rows])


@bp.get("/reports/<int:report_id>")
@login_required
def report(report_id):
    """One report as it reads now."""
    conn = get_db()
    row = conn.execute("SELECT * FROM mann_reports WHERE id = ?", (report_id,)).fetchone()
    conn.close()
    if row is None:
        return jsonify({"error": "no such report"}), 404
    return jsonify({**_summary(row), "body": row["body"], "figures": json.loads(row["figures"]),
                    "revision": row["revision"], "updated_at": row["updated_at"]})


@bp.get("/reports/<int:report_id>/history")
@login_required
def history(report_id):
    """The report's entries in the station audit log."""
    conn = get_db()
    rows = conn.execute("SELECT at, actor, action FROM mann_audit WHERE report_id = ? ORDER BY at, id",
                        (report_id,)).fetchall()
    conn.close()
    return jsonify([dict(row) for row in rows])


@bp.get("/reports/<int:report_id>/revisions/<int:number>")
@login_required
def revision(report_id, number):
    """A stored version of a report."""
    conn = get_db()
    row = conn.execute("SELECT content, stored_at FROM mann_report_revisions WHERE report_id = ? AND revision = ?",
                       (report_id, number)).fetchone()
    if row is None:
        conn.close()
        return jsonify({"error": "no such revision"}), 404
    content = json.loads(row["content"])
    if content.get("flag") == "{flag}":
        # Only once the crew has made the station rewrite the report (vulnerability 3). Without
        # this, the address of revision 1 alone gave the flag away.
        content["flag"] = (get_flag("mann") or "FLAG{local-placeholder-mann}") if _rewritten(conn) else None
    conn.close()
    return jsonify({"report": report_id, "revision": number, "stored_at": row["stored_at"], **content})


def _rewritten(conn):
    """Whether a crew member's simulation has made the station rewrite a report."""
    return conn.execute(
        "SELECT EXISTS (SELECT 1 FROM mann_report_revisions"
        " WHERE created_by IN (SELECT id FROM users WHERE role = 'crew'))").fetchone()[0]


@bp.get("/measurements")
@login_required
def measurements():
    """The station's measurement log."""
    conn = get_db()
    rows = conn.execute("SELECT dataset, probe, metric, value, source, recorded_at FROM mann_measurements"
                        " ORDER BY id").fetchall()
    conn.close()
    return jsonify([dict(row) for row in rows])


@bp.post("/simulations")
@login_required
def simulate():
    """The simulation bay: runs a climate model for a scenario date and files it in the measurement log."""
    data = request.get_json(silent=True)
    data = data if isinstance(data, dict) else {}
    model, day = data.get("model"), data.get("date")
    if model not in MODELS:
        return jsonify({"error": f"model must be one of {', '.join(MODELS)}"}), 400
    if not (isinstance(day, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) and _is_date(day)):
        return jsonify({"error": "date must be a scenario date, YYYY-MM-DD"}), 400

    # Deliberate flaw (KAN-43, vulnerability 3): nothing here keeps the scenario date at or before the
    # last ground reading. Only the screen does. Do not fix it: this is the challenge.
    conn = get_db()
    count = conn.execute("SELECT COUNT(DISTINCT dataset) FROM mann_measurements").fetchone()[0]
    dataset = f"SIM-{200 + count}"
    conn.executemany(
        "INSERT INTO mann_measurements (dataset, probe, metric, value, source, recorded_at, created_by)"
        " VALUES (?, ?, ?, ?, 'simulation', ?, ?)",
        [(dataset, SIM_PROBE, metric, value, f"{day}T00:00:00Z", g.user["id"])
         for metric, value in zip(METRICS, MODELS[model])])
    answer = {"run": dataset, "model": model, "date": day, "recorded_as": "simulation",
              "assessment": _reassess(conn)}
    conn.commit()
    conn.close()
    return jsonify(answer), 201


def _is_date(text):
    try:
        date.fromisoformat(text)
        return True
    except ValueError:
        return False


def _reassess(conn):
    """The automatic assessment: keeps the habitability report on the newest dataset in the log.
    None when the report already follows that dataset."""
    # Deliberate flaw (KAN-43, vulnerability 3): the newest dataset, whatever its source. Do not fix it.
    dataset, at = conn.execute("SELECT dataset, recorded_at FROM mann_measurements"
                               " ORDER BY recorded_at DESC, id DESC LIMIT 1").fetchone()
    row = conn.execute("SELECT id, dataset, revision FROM mann_reports WHERE title = ?", (ASSESSED,)).fetchone()
    if row["dataset"] == dataset:
        return None
    figures = {r["metric"]: r["value"] for r in conn.execute(
        "SELECT metric, value FROM mann_measurements WHERE dataset = ? ORDER BY id", (dataset,))}
    habitable = figures["oxygen_pct"] >= 18 and -10 <= figures["surface_temp_c"] <= 40
    content = {"title": ASSESSED, "author": "Station assessor (automatic)", "dataset": dataset,
               "verdict": "Habitable. Landing recommended." if habitable else "Not habitable.",
               "body": f"Automatic assessment from the newest dataset in the measurement log, {dataset}.",
               "figures": figures}
    number = row["revision"] + 1   # dated with the data it follows, so it stays in station time
    # Deliberate flaw (KAN-44, vulnerability 4): a new revision, and no entry in mann_audit.
    conn.execute("INSERT INTO mann_report_revisions (report_id, revision, content, stored_at, created_by)"
                 " VALUES (?, ?, ?, ?, ?)", (row["id"], number, json.dumps(content), at, g.user["id"]))
    conn.execute("UPDATE mann_reports SET author = ?, dataset = ?, verdict = ?, body = ?, figures = ?,"
                 " revision = ?, updated_at = ? WHERE id = ?",
                 (content["author"], dataset, content["verdict"], content["body"], json.dumps(figures),
                  number, at, row["id"]))
    return {"report": row["id"], "revision": number, "verdict": content["verdict"],
            "previous": f"/api/mann/reports/{row['id']}/revisions/{number - 1}"}


@bp.get("/landing-plan")
@login_required
def landing_plan():
    """The archived landing plan for Mann: the false clue. No flag, no lead to Edmunds."""
    conn = get_db()
    rows = conn.execute(
        "SELECT advice, updated_at FROM edmunds_landing_advice"
        " WHERE site = 'mann' AND created_by IS NULL ORDER BY id").fetchall()
    conn.close()
    return jsonify([{"site": "mann", "plan": r["advice"], "issued_at": r["updated_at"], "status": "archived"}
                    for r in rows])


# What TARS says when asked (GET /api/hints/<n>), per step, from vague to specific.
HINTS_SIMULATE = [
    "Compare the habitability report with the measurement log. The figures it claims are not the "
    "figures of the dataset it names.",
    "The simulation bay says scenarios stop at the last ground reading. Ask who enforces that: the "
    "station, or the page in front of you.",
    "Send the simulation request yourself, with a date after the last ground reading. The network "
    "tab of your browser shows what RUN SIMULATION sends. Then watch the habitability report.",
]
HINTS_REVISIONS = [
    "The report just changed. Look at its history panel: count the audit entries, then look at the "
    "revision number.",
    "The station's answer to your simulation said where the previous version is kept. Read that "
    "answer again in the network tab.",
    "Every version of the report is still stored, logged or not. Follow the address from that answer "
    "and count back to the first revision, the one KIPP verified.",
]


def hints(conn):
    """The hints for the step the crew has reached: first get the report rewritten, then find the original."""
    return HINTS_REVISIONS if _rewritten(conn) else HINTS_SIMULATE


def _figures(dataset):
    return {metric: value for d, _, metric, value, _, _ in MEASUREMENTS if d == dataset}


# Dates tie in with the other stations: Mann's transmission in the Miller archive carries the
# 2066-01-14 packet, and the landing plan in edmunds.py is from 2066-11-20 (simulation run 7).
MEASUREMENTS = [
    # (dataset, probe, metric, value, source, recorded_at)
    *[("DS-101", "PRB-1", m, v, "sensor", "2066-01-14T06:00:00Z") for m, v in zip(METRICS, (-88.0, 0.4, 40.0, 3.9))],
    *[("SIM-07", SIM_PROBE, m, v, "simulation", "2066-11-20T10:00:00Z") for m, v in zip(METRICS, MODELS["terraforming-400y"])],
    *[("DS-114", "PRB-2", m, v, "sensor", "2067-03-04T10:00:00Z") for m, v in zip(METRICS, (-64.0, 0.3, 38.0, 4.2))],
]

VERIFIED = {   # the habitability report, revision 1: KIPP's verified ground measurements, with flag 2
    "title": ASSESSED, "author": "KIPP", "dataset": "DS-114", "verdict": "Not habitable.",
    "body": "Verified against two independent ground probes. Far below freezing, almost no oxygen, ammonia "
            "in the air. The favourable figures in the archived landing plan come from simulation run "
            "SIM-07, not from this surface. Current landing conditions: Edmunds station.",
    "figures": _figures("DS-114"), "verified_by": "KIPP", "flag": "{flag}",
}
FORGED = {     # revision 2: Mann's rewrite, with the simulation's figures under the real dataset's name
    "title": ASSESSED, "author": "Mann", "dataset": "DS-114", "verdict": "Habitable. Landing recommended.",
    "body": "Ground survey complete. Mild surface temperatures, breathable air, stable pressure. "
            "Recommend settlement.",
    "figures": _figures("SIM-07"),
}

REPORTS = [
    # (revisions [(content, stored_at)], filed_at)
    ([({"title": "Orbital survey", "author": "KIPP", "dataset": "DS-101", "verdict": "Inconclusive.",
        "body": "Orbital pass only. Thick cloud, no surface reading possible. Ground probes requested.",
        "figures": _figures("DS-101")}, "2066-01-14T09:00:00Z")], "2066-01-14T09:00:00Z"),
    ([({"title": "Equipment log", "author": "KIPP", "dataset": None, "verdict": "n/a",
        "body": "Drill unit 2 frozen. Spare parts in hangar B. Probe PRB-2 recalibrated.", "figures": {}},
       "2067-03-03T12:00:00Z")], "2067-03-03T12:00:00Z"),
    ([(VERIFIED, "2067-03-05T01:40:00Z"), (FORGED, "2067-03-05T02:13:00Z")], "2067-03-05T01:40:00Z"),
]

AUDIT = [
    # (at, actor, action, report index). Deliberately nothing for Mann's rewrite at 02:13.
    ("2066-01-14T09:00:00Z", "KIPP", "report filed", 0),
    ("2067-03-03T12:00:00Z", "KIPP", "report filed", 1),
    ("2067-03-05T01:40:00Z", "KIPP", "report filed and verified", 2),
]


def seed(conn):
    conn.executemany(
        "INSERT INTO mann_measurements (dataset, probe, metric, value, source, recorded_at) VALUES (?, ?, ?, ?, ?, ?)",
        MEASUREMENTS)
    ids = []
    for stored, filed_at in REPORTS:
        current, updated_at = stored[-1]
        report_id = conn.execute(
            "INSERT INTO mann_reports (title, author, dataset, verdict, body, figures, filed_at, revision, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (current["title"], current["author"], current["dataset"], current["verdict"], current["body"],
             json.dumps(current["figures"]), filed_at, len(stored), updated_at)).lastrowid
        conn.executemany(
            "INSERT INTO mann_report_revisions (report_id, revision, content, stored_at) VALUES (?, ?, ?, ?)",
            [(report_id, n, json.dumps(content), at) for n, (content, at) in enumerate(stored, 1)])
        ids.append(report_id)
    conn.executemany("INSERT INTO mann_audit (at, actor, action, report_id) VALUES (?, ?, ?, ?)",
                     [(at, actor, action, ids[i]) for at, actor, action, i in AUDIT])
