import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from slukhavka_cabinet.server import Auth, Store, clean_settings, make_server  # noqa: E402

BASE_SETTINGS = {
    "enabled": True,
    "greeting": "Hi",
    "hours": {"from": "09:00", "to": "18:00", "days": [1]},
    "notify": "telegram",
}


class UnitTests(unittest.TestCase):
    def test_code_is_one_time(self):
        a = Auth({"DEMO-1": "c1"})
        self.assertTrue(a.login(" demo-1 "))
        self.assertIsNone(a.login("DEMO-1"))
        self.assertIsNone(a.login("WRONG"))
        self.assertIsNone(a.login(""))

    def test_session_expires(self):
        a = Auth({"X": "c1"})
        t = a.login("X", now=0)
        self.assertEqual(a.client("Bearer " + t, now=10), "c1")
        self.assertIsNone(a.client("Bearer " + t, now=31 * 86400))
        self.assertIsNone(a.client(t, now=10))
        self.assertIsNone(a.client("Bearer nope", now=10))

    def test_settings_valid_update(self):
        s = clean_settings({"hours": {"from": "08:30", "to": "20:00", "days": [5, 1, 1]}}, BASE_SETTINGS)
        self.assertEqual(s["hours"]["days"], [1, 5])
        self.assertEqual(BASE_SETTINGS["hours"]["days"], [1])  # input not mutated

    def test_settings_rejects_bad_fields(self):
        bad = [
            {"enabled": "yes"},
            {"greeting": "   "},
            {"greeting": "x" * 501},
            {"hours": {"from": "25:00", "to": "10:00", "days": []}},
            {"hours": {"from": "09:00", "to": "10:00", "days": [8]}},
            {"hours": {"from": "09:00", "to": "10:00", "days": [True]}},
            {"hours": "always"},
            {"notify": "sms"},
        ]
        for b in bad:
            with self.subTest(b=b), self.assertRaises(ValueError):
                clean_settings(b, BASE_SETTINGS)


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        store = Store(os.path.join(self.tmp.name, "db.json"))
        self.srv = make_server(0, store=store, codes={"T-1": "c1"})
        self.base = "http://127.0.0.1:%d" % self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.token = None

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.tmp.cleanup()

    def call(self, path, body=None, raw=None):
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        req = urllib.request.Request(self.base + path, data=data, method="POST" if data is not None else "GET")
        if self.token:
            req.add_header("Authorization", "Bearer " + self.token)
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            payload = json.loads(e.read())
            return e.code, payload

    def login(self):
        code, j = self.call("/api/login", {"code": "T-1"})
        self.assertEqual(code, 200)
        self.token = j["token"]

    def test_requires_auth(self):
        self.assertEqual(self.call("/api/calls")[0], 401)
        self.assertEqual(self.call("/api/settings", {"enabled": False})[0], 401)

    def test_bad_json_and_bad_code(self):
        self.assertEqual(self.call("/api/login", raw=b"{not json")[0], 400)
        self.assertEqual(self.call("/api/login", raw=b"[1,2]")[0], 400)
        self.assertEqual(self.call("/api/login", {"code": 123})[0], 403)

    def test_code_cannot_be_reused(self):
        self.login()
        self.assertEqual(self.call("/api/login", {"code": "T-1"})[0], 403)

    def test_calls_leads_and_marking(self):
        self.login()
        _, calls = self.call("/api/calls")
        _, leads = self.call("/api/leads")
        self.assertTrue(calls)
        self.assertTrue(leads)
        self.assertTrue(all(x["kind"] == "lead" for x in leads))
        cid = calls[0]["id"]
        self.assertEqual(self.call("/api/call", {"id": cid, "kind": "spam"})[0], 200)
        self.assertEqual(self.call("/api/call", {"id": cid, "kind": "vip"})[0], 400)
        self.assertEqual(self.call("/api/call", {"id": cid, "done": "yes"})[0], 400)
        self.assertEqual(self.call("/api/call", {"id": "missing", "kind": "spam"})[0], 404)
        _, calls2 = self.call("/api/calls")
        self.assertEqual(calls2[0]["kind"], "spam")

    def test_settings_saved_and_rejected(self):
        self.login()
        code, s = self.call("/api/settings", {"enabled": False, "greeting": "  Добрий день  "})
        self.assertEqual(code, 200)
        self.assertEqual(s["greeting"], "Добрий день")
        self.assertEqual(self.call("/api/settings", {"notify": "fax"})[0], 400)
        _, me = self.call("/api/me")
        self.assertFalse(me["settings"]["enabled"])

    def test_unknown_api_path(self):
        self.login()
        self.assertEqual(self.call("/api/nothing")[0], 404)

    def test_static_page(self):
        with urllib.request.urlopen(self.base + "/", timeout=5) as r:
            self.assertIn(b"<", r.read())


if __name__ == "__main__":
    unittest.main()
