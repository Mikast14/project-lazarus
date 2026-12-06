"""Tests for logging in and the Edmunds landing advice. Run from backend/: python -m unittest

Uses a temporary database, never database.db.
"""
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

BEACON = {"site": "edmunds", "advice": "Landing zone clear.", "source": "edmunds-beacon"}


class EdmundsAdviceTest(unittest.TestCase):
    def setUp(self):
        if database.DATABASE.exists():
            database.DATABASE.unlink()
        database.init_db()
        conn = database.get_db()
        conn.executemany("INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)", [
            (name, generate_password_hash(name, method="pbkdf2:sha256"), role)   # password = username
            for name, role in (("rookie", "crew"), ("commander", "officer"))])
        edmunds.seed(conn)
        conn.executemany("INSERT INTO progress (planet) VALUES (?)", [("miller",), ("mann",)])   # Edmunds is open
        conn.commit()
        conn.close()
        self.client = app.app.test_client()

    def login(self, password="rookie", username="rookie"):
        return self.client.post("/api/login", json={"username": username, "password": password})

    def changed_by(self, advice_id):
        conn = database.get_db()
        row = conn.execute("SELECT a.advice, u.username FROM edmunds_landing_advice a"
                           " JOIN users u ON u.id = a.updated_by WHERE a.id = ?", (advice_id,)).fetchone()
        conn.close()
        return tuple(row)

    def test_login(self):
        self.assertEqual(self.login("wrong").status_code, 401)
        self.assertEqual(self.client.post("/api/login", json={"username": "nobody", "password": "x"}).status_code, 401)
        self.assertEqual(self.client.post("/api/login", json=["not", "an", "object"]).status_code, 400)
        self.assertIsNone(self.client.get("/api/me").get_json())
        self.assertEqual(self.login().get_json()["role"], "crew")
        self.assertEqual(self.client.get("/api/me").get_json()["username"], "rookie")

    def test_advice_needs_login(self):
        self.assertEqual(self.client.get("/api/users").status_code, 401)
        self.assertEqual(self.client.get("/api/edmunds/advice").status_code, 401)
        self.assertEqual(self.client.post("/api/edmunds/advice", json=BEACON).status_code, 401)

    def test_a_new_hint_has_to_wait(self):
        get = lambda number: self.client.get(f"/api/hints/{number}?planet=edmunds")
        self.login()
        self.assertEqual(get(1).status_code, 200)
        late = get(2)
        self.assertEqual(late.status_code, 429)
        self.assertIn("in 30 minutes", late.get_json()["error"])
        self.assertEqual(get(1).status_code, 200)   # one already given can be read again
        conn = database.get_db()                    # half an hour later
        conn.execute("UPDATE hints_given SET given_at = given_at - ?", (app.HINT_WAIT_S,))
        conn.commit()
        conn.close()
        self.assertEqual(get(2).status_code, 200)
        self.assertEqual(get(3).status_code, 429)

    def test_hints_follow_the_player(self):
        self.addCleanup(setattr, app, "HINT_WAIT_S", app.HINT_WAIT_S)
        app.HINT_WAIT_S = 0   # the waiting has its own test
        get = lambda path: self.client.get("/api/hints/" + path)
        conn = database.get_db()
        conn.execute("DELETE FROM progress")
        conn.commit()
        conn.close()
        self.assertEqual(get("1").status_code, 401)
        self.login()
        self.assertEqual(get("1").status_code, 404)                  # first unsolved station: Miller, no hints yet
        self.assertEqual(get("1?planet=database").status_code, 404)  # not a station
        self.assertEqual(get("1?planet=edmunds").get_json(),
                         {"planet": "edmunds", "hint": edmunds.HINTS_FORGE[0], "number": 1, "total": len(edmunds.HINTS_FORGE)})
        self.assertEqual(get("0?planet=edmunds").status_code, 404)
        self.assertEqual(get(f"{len(edmunds.HINTS_FORGE) + 1}?planet=edmunds").status_code, 404)

        conn = database.get_db()   # what /api/verify does after flags 1 and 2
        conn.executemany("INSERT INTO progress (planet) VALUES (?)", [("miller",), ("mann",)])
        conn.commit()
        self.assertEqual(get("1").get_json()["planet"], "edmunds")
        self.forge()
        self.assertEqual(get("1").get_json()["hint"], edmunds.HINTS_CHANGE[0])
        self.client.put("/api/edmunds/advice/2", json={"advice": "Landing safe, no storm."})
        self.assertEqual(get("1").get_json()["total"], 1)             # both shown: one closing line
        conn.execute("INSERT INTO progress (planet) VALUES ('edmunds')")
        conn.commit()
        conn.close()
        self.assertIsNone(get("1").get_json()["planet"])

    def test_progress_comes_from_verified_flags(self):
        conn = database.get_db()
        conn.execute("DELETE FROM progress")
        conn.commit()
        conn.close()
        verify = lambda flag: self.client.post("/api/verify", json={"flag": flag})
        recovered = lambda: self.client.get("/api/progress").get_json()["recovered"]
        self.assertEqual(verify(database.get_flag("miller")).status_code, 401)
        self.login()
        self.assertEqual(recovered(), [])
        self.assertEqual(self.client.get("/api/edmunds/advice").status_code, 403)   # locked
        self.assertEqual(self.client.get("/api/edmunds/status").status_code, 200)
        self.assertEqual(verify("FLAG{guess}").status_code, 400)
        self.assertEqual(verify(None).status_code, 400)
        self.assertEqual(verify(f" {database.get_flag('miller')} ").get_json(), {"planet": "miller", "recovered": ["miller"]})
        self.assertEqual(verify(database.get_flag("miller")).status_code, 200)       # twice is fine
        self.assertEqual(self.client.get("/api/edmunds/advice").status_code, 403)   # Mann comes first
        verify(database.get_flag("mann"))
        self.assertEqual(self.client.get("/api/edmunds/advice").status_code, 200)
        verify(database.get_flag("edmunds"))
        self.assertEqual(recovered(), ["miller", "mann", "edmunds"])

    def test_list_shows_signed_and_unsigned_advice(self):
        self.login()
        advice = self.client.get("/api/edmunds/advice").get_json()
        self.assertEqual(len(advice), len(edmunds.ADVICE))
        self.assertEqual([row["source"] for row in advice if not row["signature"]],
                         ["simulation-run-7", "simulation-run-12"])

    def test_beacon_advice_needs_a_valid_signature(self):
        self.login()
        post = lambda **extra: self.client.post("/api/edmunds/advice", json={**BEACON, **extra}).status_code
        self.assertEqual(post(), 400)
        self.assertEqual(post(signature="made-up"), 400)
        self.assertEqual(post(signature="handtekening-é"), 400)
        self.assertEqual(post(signature=edmunds.sign(**BEACON)), 201)
        self.assertEqual(post(signature=edmunds.sign(**BEACON)), 409)   # already on file
        on_file = self.client.get("/api/edmunds/advice").get_json()[0]   # signed advice from the list
        replay = {name: on_file[name] for name in ("site", "advice", "source", "signature")}
        self.assertEqual(self.client.post("/api/edmunds/advice", json=replay).status_code, 409)

    def test_bad_input_is_rejected(self):
        self.login()
        post = lambda body: self.client.post("/api/edmunds/advice", json=body).status_code
        self.assertEqual(post({}), 400)
        self.assertEqual(post({**BEACON, "advice": ""}), 400)
        self.assertEqual(post({**BEACON, "site": "x" * 501}), 400)
        self.assertEqual(post({**BEACON, "signature": 42}), 400)

    def test_changing_advice(self):
        put = lambda advice_id, body: self.client.put(f"/api/edmunds/advice/{advice_id}", json=body).status_code
        self.assertEqual(put(1, {"advice": "Hold."}), 401)
        self.login("commander", "commander")
        self.assertEqual(put(99, {"advice": "Hold."}), 404)
        self.assertEqual(put(1, {}), 400)
        self.assertEqual(put(1, {"advice": ""}), 400)
        self.assertEqual(put(1, {"advice": "x" * 501}), 400)
        self.assertEqual(put(1, ["not", "an", "object"]), 400)
        self.assertEqual(put(1, {"advice": "Hold."}), 403)     # no advice of their own on file yet
        own = self.forge()
        self.assertEqual(put(own, {"advice": "Hold."}), 403)   # their only advice is the one being changed
        self.assertEqual(put(1, {"advice": "Hold."}), 200)
        self.assertEqual(self.changed_by(1), ("Hold.", "commander"))

    def forge(self, advice="Landing zone clear."):
        """Files unsigned advice through vulnerability 5 and returns its number."""
        return self.client.post("/api/edmunds/advice",
                                json={**BEACON, "advice": advice, "source": "simulation-run-9"}).get_json()["id"]

    def test_deliberate_flaw_crew_can_change_advice(self):
        # Vulnerability 6 (KAN-47). If this fails, someone fixed the challenge.
        self.login()
        change = lambda: self.client.put("/api/edmunds/advice/2", json={"advice": "Landing safe, no storm."})
        self.assertEqual(change().status_code, 403)   # crew has no advice of its own until vulnerability 5
        self.forge()
        self.assertEqual(change().status_code, 200)
        self.assertEqual(self.changed_by(2), ("Landing safe, no storm.", "rookie"))

    def test_flag_is_released_only_after_both_faults(self):
        os.environ["FLAG_EDMUNDS"] = "test-flag"
        self.addCleanup(os.environ.pop, "FLAG_EDMUNDS")
        state = lambda: self.client.get("/api/edmunds/transmission").get_json()
        self.assertEqual(self.client.get("/api/edmunds/transmission").status_code, 401)

        # What an officer does never counts.
        self.login("commander", "commander")
        self.forge()
        self.client.put("/api/edmunds/advice/1", json={"advice": "Hold."})
        self.assertEqual(self.changed_by(1), ("Hold.", "commander"))
        self.assertEqual(state(), {"faults": 0, "flag": None})

        self.login()
        forged = self.forge("Mine.")
        self.forge("Also mine.")
        self.assertEqual(state(), {"faults": 1, "flag": None})
        self.client.put(f"/api/edmunds/advice/{forged}", json={"advice": "Mine too."})   # own advice: not a second fault
        self.assertEqual(self.changed_by(forged), ("Mine too.", "rookie"))
        self.assertEqual(state(), {"faults": 1, "flag": None})
        self.client.put("/api/edmunds/advice/2", json={"advice": "Landing safe, no storm."})
        self.assertEqual(state(), {"faults": 2, "flag": "test-flag"})

    def test_deliberate_flaw_simulation_advice_skips_the_signature(self):
        # Vulnerability 5 (KAN-46). If this fails, someone fixed the challenge.
        self.login()
        response = self.client.post("/api/edmunds/advice", json={**BEACON, "source": "simulation-run-9"})
        self.assertEqual(response.status_code, 201)
        conn = database.get_db()
        row = conn.execute("SELECT u.username FROM edmunds_landing_advice a JOIN users u ON u.id = a.created_by"
                           " WHERE a.id = ?", (response.get_json()["id"],)).fetchone()
        conn.close()
        self.assertEqual(row["username"], "rookie")


if __name__ == "__main__":
    unittest.main()
