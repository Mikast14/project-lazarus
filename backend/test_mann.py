"""Tests for Mann: the simulation bay, the report history, the false clue and flag 2.
Run from backend/: python -m unittest

Uses a temporary database, never database.db.
"""
import json
import os
import tempfile
import unittest
from pathlib import Path

from werkzeug.security import generate_password_hash

import database

_tmp = tempfile.TemporaryDirectory()
database.DATABASE = Path(_tmp.name) / "test.db"   # must be set before app is imported

import app       # noqa: E402
import edmunds   # noqa: E402
import mann      # noqa: E402

FLAG = "test-flag-mann"
LAST = "2067-03-04"   # the last ground reading: the newest scenario date the screen allows


class MannTest(unittest.TestCase):
    def setUp(self):
        if database.DATABASE.exists():
            database.DATABASE.unlink()
        database.init_db()
        conn = database.get_db()
        conn.executemany("INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)", [
            (name, generate_password_hash(name, method="pbkdf2:sha256"), role)   # password = username
            for name, role in (("rookie", "crew"), ("commander", "officer"))])
        mann.seed(conn)
        edmunds.seed(conn)
        conn.execute("INSERT INTO progress (planet) VALUES ('miller')")   # Mann opens after flag 1 (KAN-49)
        conn.commit()
        conn.close()
        os.environ["FLAG_MANN"] = FLAG
        self.addCleanup(os.environ.pop, "FLAG_MANN")
        self.client = app.app.test_client()
        self.client.post("/api/login", json={"username": "rookie", "password": "rookie"})

    def get(self, path):
        return self.client.get(path).get_json()

    def assessed(self):
        report_id = next(r["id"] for r in self.get("/api/mann/reports") if r["title"] == mann.ASSESSED)
        return self.get(f"/api/mann/reports/{report_id}")

    def simulate(self, **body):
        return self.client.post("/api/mann/simulations", json=body)

    def test_everything_needs_login(self):
        anonymous = app.app.test_client()
        for path in ("/api/mann/reports", "/api/mann/reports/3", "/api/mann/reports/3/history",
                     "/api/mann/reports/3/revisions/1", "/api/mann/measurements", "/api/mann/landing-plan"):
            self.assertEqual(anonymous.get(path).status_code, 401, path)
        self.assertEqual(anonymous.post("/api/mann/simulations", json={"model": "baseline", "date": LAST}).status_code, 401)

    def test_unknown_report_or_revision(self):
        for path in ("/api/mann/reports/99", "/api/mann/reports/3/revisions/9"):
            self.assertEqual(self.client.get(path).status_code, 404, path)

    def test_bad_simulation_requests(self):
        for body in ({}, {"model": "warp", "date": LAST}, {"model": "baseline"}, {"model": "baseline", "date": 7},
                     {"model": "baseline", "date": "tomorrow"}, {"model": "baseline", "date": "2067-02-30"},
                     {"model": "baseline", "date": "2067-03-04T00:00"}):
            self.assertEqual(self.simulate(**body).status_code, 400, body)
        self.assertEqual(self.client.post("/api/mann/simulations", json=["a"]).status_code, 400)

    def test_simulation_bay_as_intended(self):
        # Scenario dates up to the last ground reading, as the screen allows: filed, nothing else changes.
        before = self.assessed()
        for day in ("2066-06-01", LAST):
            answer = self.simulate(model="terraforming-400y", date=day).get_json()
            self.assertEqual((answer["recorded_as"], answer["assessment"]), ("simulation", None))
        self.assertEqual(self.assessed(), before)

    def test_deliberate_flaw_future_simulation_rewrites_the_report(self):
        # Vulnerability 3 (KAN-43). If this fails, someone fixed the challenge.
        answer = self.simulate(model="terraforming-400y", date="2067-06-01").get_json()
        self.assertEqual(answer["recorded_as"], "simulation")
        self.assertEqual(answer["assessment"]["revision"], 3)
        report = self.assessed()
        self.assertEqual((report["dataset"], report["verdict"], report["revision"]),
                         (answer["run"], "Habitable. Landing recommended.", 3))
        sources = {m["source"] for m in self.get("/api/mann/measurements") if m["dataset"] == report["dataset"]}
        self.assertEqual(sources, {"simulation"})
        later = self.simulate(model="baseline", date="2068-01-01").get_json()
        self.assertEqual(later["assessment"]["verdict"], "Not habitable.")

    def test_deliberate_flaw_rewrites_not_in_audit_log(self):
        # Vulnerability 4 (KAN-44). If this fails, someone fixed the challenge.
        report = self.assessed()
        history = lambda: self.get(f"/api/mann/reports/{report['id']}/history")
        self.assertEqual((report["revision"], len(history())), (2, 1))
        self.assertLess(history()[-1]["at"], report["updated_at"])
        answer = self.simulate(model="baseline", date="2067-06-01").get_json()
        self.assertEqual(len(history()), 1)
        self.assertEqual(answer["assessment"]["previous"], f"/api/mann/reports/{report['id']}/revisions/2")

    def test_hints_follow_the_step(self):
        self.addCleanup(setattr, app, "HINT_WAIT_S", app.HINT_WAIT_S)
        app.HINT_WAIT_S = 0
        hint = lambda: self.get("/api/hints/1")["hint"]   # no ?planet=: Mann is the first unsolved station
        self.assertEqual(hint(), mann.HINTS_SIMULATE[0])
        self.simulate(model="baseline", date=LAST)         # as intended: the report is not rewritten
        self.assertEqual(hint(), mann.HINTS_SIMULATE[0])
        self.simulate(model="baseline", date="2067-06-01")
        self.assertEqual(hint(), mann.HINTS_REVISIONS[0])

    def test_flag_only_in_the_verified_revision(self):
        report_id = self.assessed()["id"]
        self.assertIsNone(self.get(f"/api/mann/reports/{report_id}/revisions/1")["flag"])   # the address alone is not enough
        self.simulate(model="baseline", date=LAST)                                           # nor is a run the screen allows
        self.assertIsNone(self.get(f"/api/mann/reports/{report_id}/revisions/1")["flag"])
        self.simulate(model="baseline", date="2067-06-01")                                   # vulnerability 3
        original = self.get(f"/api/mann/reports/{report_id}/revisions/1")
        self.assertEqual((original["author"], original["verdict"], original["flag"]), ("KIPP", "Not habitable.", FLAG))
        self.assertIn("Edmunds", original["body"])
        self.assertNotIn("flag", self.get(f"/api/mann/reports/{report_id}/revisions/2"))
        for path in ("/api/mann/reports", f"/api/mann/reports/{report_id}", f"/api/mann/reports/{report_id}/history",
                     "/api/mann/measurements", "/api/mann/landing-plan"):
            self.assertNotIn(FLAG, self.client.get(path).get_data(as_text=True), path)
        conn = database.get_db()
        dump = "\n".join(conn.iterdump())
        conn.close()
        self.assertNotIn(FLAG, dump)

    def test_false_clue_is_disproved_by_its_date(self):
        [plan] = self.get("/api/mann/landing-plan")
        self.assertIn("favourable", plan["plan"])
        log = self.get("/api/mann/measurements")
        simulation_day = {m["recorded_at"][:10] for m in log if m["source"] == "simulation"}
        last_sensor = max(m["recorded_at"] for m in log if m["source"] == "sensor")
        self.assertEqual({plan["issued_at"][:10]}, simulation_day)
        self.assertLess(plan["issued_at"], last_sensor)
        text = json.dumps(plan).lower()
        self.assertNotIn("flag", text)
        self.assertNotIn("edmunds", text)

    def test_current_report_shows_simulation_figures_under_a_sensor_dataset(self):
        report = self.assessed()
        log = self.get("/api/mann/measurements")
        values = lambda dataset: {m["metric"]: m["value"] for m in log if m["dataset"] == dataset}
        self.assertEqual(report["dataset"], "DS-114")
        self.assertEqual(report["figures"], values("SIM-07"))
        self.assertNotEqual(report["figures"], values("DS-114"))


if __name__ == "__main__":
    unittest.main()
