"""Client cabinet prototype for a phone answering assistant ("Slukhavka").

Standard library only. Serves a small mobile PWA (Ukrainian UI) and a JSON API:
calls list, leads, call marking and assistant settings. Data is mock data from
data/seed.json; changes are written to a JSON file (SLUKHAVKA_DB or data/db.json).
"""
import json
import os
import secrets
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

PKG = os.path.dirname(os.path.abspath(__file__))
SEED = os.path.join(PKG, "data", "seed.json")
STATIC = os.path.join(PKG, "static")
SESSION_DAYS = 30
MAX_BODY = 16 * 1024
KINDS = ("lead", "spam", "other")
DEMO_CODE = "DEMO-4821"


def db_path():
    return os.environ.get("SLUKHAVKA_DB") or os.path.join(PKG, "data", "db.json")


class Store:
    """JSON file store with one lock; reads the seed until the first save."""

    def __init__(self, path=None):
        self.path = path or db_path()
        self.lock = threading.Lock()

    def load(self):
        p = self.path if os.path.exists(self.path) else SEED
        with open(p, encoding="utf-8") as f:
            return json.load(f)

    def save(self, data):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)


class Auth:
    """One-time login codes -> session tokens with expiry."""

    def __init__(self, codes):
        self.codes = dict(codes)
        self.used = set()
        self.sessions = {}

    def login(self, code, now=None):
        code = (code or "").strip().upper()
        if code not in self.codes or code in self.used:
            return None
        self.used.add(code)
        token = secrets.token_urlsafe(24)
        start = time.time() if now is None else now
        self.sessions[token] = (self.codes[code], start + SESSION_DAYS * 86400)
        return token

    def client(self, header, now=None):
        if not header or not header.startswith("Bearer "):
            return None
        v = self.sessions.get(header[7:])
        t = time.time() if now is None else now
        if v and v[1] > t:
            return v[0]
        return None


def _hhmm(v):
    if not isinstance(v, str) or len(v) != 5 or v[2] != ":":
        return False
    hh, mm = v[:2], v[3:]
    return hh.isdigit() and mm.isdigit() and int(hh) < 24 and int(mm) < 60


def clean_settings(body, current):
    """Return updated settings, or raise ValueError naming the bad field."""
    s = dict(current)
    if "enabled" in body:
        if not isinstance(body["enabled"], bool):
            raise ValueError("enabled")
        s["enabled"] = body["enabled"]
    if "greeting" in body:
        g = body["greeting"]
        if not isinstance(g, str) or not g.strip() or len(g) > 500:
            raise ValueError("greeting")
        s["greeting"] = g.strip()
    if "hours" in body:
        h = body["hours"]
        if not isinstance(h, dict) or not _hhmm(h.get("from")) or not _hhmm(h.get("to")):
            raise ValueError("hours")
        days = h.get("days", [])
        if not isinstance(days, list) or not all(
            isinstance(d, int) and not isinstance(d, bool) and 1 <= d <= 7 for d in days
        ):
            raise ValueError("hours")
        s["hours"] = {"from": h["from"], "to": h["to"], "days": sorted(set(days))}
    if "notify" in body:
        if body["notify"] not in ("telegram", "none"):
            raise ValueError("notify")
        s["notify"] = body["notify"]
    return s


def make_handler(store, auth):
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=STATIC, **k)

        def log_message(self, *a):
            pass  # request lines are not logged

        def out(self, obj, code=200):
            b = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b)

        def body(self):
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                return None
            if n < 0 or n > MAX_BODY:
                return None
            try:
                v = json.loads(self.rfile.read(n) or b"{}")
            except (ValueError, UnicodeDecodeError):
                return None
            return v if isinstance(v, dict) else None

        def do_GET(self):
            p = urlparse(self.path).path
            if not p.startswith("/api/"):
                return super().do_GET()
            cid = auth.client(self.headers.get("Authorization", ""))
            if not cid:
                return self.out({"error": "auth"}, 401)
            with store.lock:
                c = store.load()["clients"][cid]
            if p == "/api/me":
                return self.out({"name": c["name"], "settings": c["settings"]})
            if p == "/api/calls":
                return self.out(c["calls"])
            if p == "/api/leads":
                return self.out([x for x in c["calls"] if x["kind"] == "lead"])
            return self.out({"error": "not_found"}, 404)

        def do_POST(self):
            p = urlparse(self.path).path
            b = self.body()
            if b is None:
                return self.out({"error": "bad_request"}, 400)
            if p == "/api/login":
                code = b.get("code")
                t = auth.login(code if isinstance(code, str) else "")
                return self.out({"token": t}) if t else self.out({"error": "bad_code"}, 403)
            cid = auth.client(self.headers.get("Authorization", ""))
            if not cid:
                return self.out({"error": "auth"}, 401)
            with store.lock:
                d = store.load()
                c = d["clients"][cid]
                if p == "/api/settings":
                    try:
                        c["settings"] = clean_settings(b, c["settings"])
                    except ValueError as e:
                        return self.out({"error": "bad_field", "field": str(e)}, 400)
                    store.save(d)
                    return self.out(c["settings"])
                if p == "/api/call":
                    call = next((x for x in c["calls"] if x["id"] == b.get("id")), None)
                    if call is None:
                        return self.out({"error": "not_found"}, 404)
                    if "kind" in b and b["kind"] not in KINDS:
                        return self.out({"error": "bad_field", "field": "kind"}, 400)
                    if "done" in b and not isinstance(b["done"], bool):
                        return self.out({"error": "bad_field", "field": "done"}, 400)
                    for k in ("kind", "done"):
                        if k in b:
                            call[k] = b[k]
                    store.save(d)
                    return self.out({"ok": True})
            return self.out({"error": "not_found"}, 404)

    return Handler


def make_server(port=8787, store=None, codes=None):
    store = store or Store()
    auth = Auth(codes or {DEMO_CODE: "c1"})
    return ThreadingHTTPServer(("127.0.0.1", port), make_handler(store, auth))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    port = int(argv[0]) if argv else 8787
    srv = make_server(port)
    print("http://localhost:%d/?code=%s  (one-time code; valid again after restart)" % (port, DEMO_CODE))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
