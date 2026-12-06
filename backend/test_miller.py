"""Tests for the Miller messages and archive (KAN-40, KAN-41). Run from backend/: python -m unittest

Uses a temporary database, never database.db.
"""
import base64
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from werkzeug.security import generate_password_hash

import database

_tmp = tempfile.TemporaryDirectory()
database.DATABASE = Path(_tmp.name) / "test.db"   # must be set before app is imported

import app      # noqa: E402
import miller   # noqa: E402

USERS = [("rookie", "crew"), ("commander", "officer")]


class MillerMessagesTest(unittest.TestCase):
    def setUp(self):
        if database.DATABASE.exists():
            database.DATABASE.unlink()
        database.init_db()
        conn = database.get_db()
        conn.executemany(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
            [(name, generate_password_hash(name, method="pbkdf2:sha256"), role) for name, role in USERS])
        miller.seed(conn)
        self.archive_code = conn.execute("SELECT code FROM miller_archive_access").fetchone()["code"]
        conn.commit()
        conn.close()
        self.client = app.app.test_client()

    def login(self, username):
        self.client.post("/api/login", json={"username": username, "password": username})

    def test_messages_need_login(self):
        self.assertEqual(self.client.get("/api/miller/messages").status_code, 401)
        self.assertEqual(self.client.get("/api/miller/messages/MLR-1A04").status_code, 401)

    def test_crew_list_redacts_internal_messages(self):
        self.login("rookie")
        response = self.client.get("/api/miller/messages")
        log = response.get_json()
        self.assertEqual(len(log), 8)
        internal = [m for m in log if m["internal"]]
        self.assertEqual(len(internal), 4)
        self.assertTrue(all(m["code"] is None and m["body"] is None for m in internal))
        self.assertNotIn(self.archive_code, response.get_data(as_text=True))

    def test_public_relay_leaks_an_internal_code(self):
        self.login("rookie")
        relay = next(m for m in self.client.get("/api/miller/messages").get_json() if m["code"] == "MLR-2C66")
        self.assertIn("MLR-9B07", relay["body"])

    def test_officer_list_shows_everything(self):
        self.login("commander")
        log = self.client.get("/api/miller/messages").get_json()
        self.assertTrue(all(m["code"] and m["body"] for m in log))

    def test_unknown_code_is_404(self):
        self.login("rookie")
        self.assertEqual(self.client.get("/api/miller/messages/MLR-0000").status_code, 404)

    def test_deliberate_flaw_crew_reads_internal_messages_by_code(self):
        # Vulnerability 1 (KAN-40). If this fails, someone fixed the challenge.
        self.login("rookie")
        leaked = self.client.get("/api/miller/messages/MLR-9B07").get_json()
        self.assertTrue(leaked["internal"])
        self.assertIn("MLR-0F2B", leaked["body"])
        archive = self.client.get("/api/miller/messages/mlr-0f2b").get_json()   # lower case works too
        self.assertIn(self.archive_code, archive["body"])

    def test_archive_needs_login_and_the_access_code(self):
        self.assertEqual(self.client.get(f"/api/miller/archive?code={self.archive_code}").status_code, 401)
        self.login("rookie")
        self.assertEqual(self.client.get("/api/miller/archive").status_code, 403)
        self.assertEqual(self.client.get("/api/miller/archive?code=TIDE-000000").status_code, 403)
        self.assertEqual(self.client.get(f"/api/miller/archive?code={self.archive_code}").status_code, 200)

    def test_archive_is_not_readable_as_is(self):
        self.login("rookie")
        response = self.client.get(f"/api/miller/archive?code={self.archive_code}")
        self.assertNotIn("FLAG", response.get_data(as_text=True))
        self.assertNotIn("FLAG", base64.b64decode(response.get_json()["data"]).decode("latin-1"))

    def test_telemetry_shows_the_export_format_unencrypted(self):
        self.assertEqual(self.client.get("/api/miller/telemetry").status_code, 401)
        self.login("rookie")
        telemetry = self.client.get("/api/miller/telemetry").get_data(as_text=True)
        self.assertTrue(telemetry.startswith('{"station": "miller", "exported_at": '))
        self.assertEqual(len(json.loads(telemetry)["readings"]), 24)
        self.assertNotIn("FLAG", telemetry)
        sample = self.client.get("/api/miller/messages/MLR-5D18").get_json()["body"]
        self.assertIn('{"station": "miller", "exported_at": ', sample)

    def test_deliberate_flaw_known_plaintext_recovers_the_flag(self):
        # Vulnerability 2 (KAN-41). If this fails, someone fixed the challenge.
        self.login("rookie")
        with mock.patch.dict(os.environ, {"FLAG_MILLER": "FLAG{test-miller}"}):
            sealed = base64.b64decode(
                self.client.get(f"/api/miller/archive?code={self.archive_code}").get_json()["data"])
        key = bytes(c ^ p for c, p in zip(sealed, b'{"st'))
        content = json.loads(bytes(b ^ key[i % 4] for i, b in enumerate(sealed)))
        self.assertEqual(content["flag"], "FLAG{test-miller}")
        self.assertEqual(content["transmissions"][0]["from"], "mann-station")

    def test_hints_follow_the_player(self):
        self.addCleanup(setattr, app, "HINT_WAIT_S", app.HINT_WAIT_S)
        app.HINT_WAIT_S = 0   # the waiting is tested in test_edmunds
        hint = lambda: self.client.get("/api/hints/1?planet=miller").get_json()["hint"]
        self.login("rookie")
        self.assertEqual(hint(), miller.HINTS_FIND[0])
        self.client.get("/api/miller/messages/MLR-5D18")                # a public message: no step
        self.assertEqual(hint(), miller.HINTS_FIND[0])
        self.client.get("/api/miller/messages/MLR-9B07")                # vulnerability 1 shown
        self.assertEqual(hint(), miller.HINTS_FOLLOW[0])
        self.client.get("/api/miller/archive?code=TIDE-000000")         # wrong code: no step
        self.assertEqual(hint(), miller.HINTS_FOLLOW[0])
        self.client.get(f"/api/miller/archive?code={self.archive_code}")
        self.assertEqual(hint(), miller.HINTS_DECRYPT[0])
        conn = database.get_db()   # what KAN-49 will do after it has verified flag 1
        conn.execute("INSERT INTO progress (planet) VALUES ('miller')")
        conn.commit()
        conn.close()
        self.assertEqual(self.client.get("/api/hints/1?planet=miller").get_json()["total"], 1)

    def test_officers_do_not_move_the_crew_along(self):
        self.login("commander")
        self.client.get("/api/miller/messages/MLR-9B07")
        self.client.get(f"/api/miller/archive?code={self.archive_code}")
        conn = database.get_db()
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM miller_events").fetchone()[0], 0)
        conn.close()

    def test_hints_give_nothing_away(self):
        for line in miller.HINTS_FIND + miller.HINTS_FOLLOW + miller.HINTS_DECRYPT:
            self.assertNotIn("FLAG", line)
            self.assertNotIn("MLR-", line)    # no message codes
            self.assertNotIn("TIDE-", line)   # no access code


if __name__ == "__main__":
    unittest.main()
