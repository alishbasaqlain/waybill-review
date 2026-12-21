"""Single-operator demo. Serve loopback only. No external writes."""
import hashlib
import json
import secrets
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from brief import packet
from review import ROOT, load

DB = ROOT / "desk.sqlite"
TOKEN = secrets.token_urlsafe(24)
ASSETS = {"/": ("index.html", "text/html"), "/desk.css": ("desk.css", "text/css"),
          "/desk.js": ("desk.js", "text/javascript")}


def revision(row):
    return hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()


class Desk:
    def __init__(self, path, rows):
        self.path, self.rows = path, rows
        with closing(sqlite3.connect(path)) as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS events(
                         ref TEXT, version TEXT, action TEXT NOT NULL,
                         recorded TEXT DEFAULT CURRENT_TIMESTAMP,
                         PRIMARY KEY(ref, version))""")

    def snapshot(self):
        with closing(sqlite3.connect(self.path)) as conn:
            events = {(r, v): dict(action=a, recorded=t) for r, v, a, t in
                      conn.execute("SELECT ref, version, action, recorded FROM events")}
        return [dict(row, version=revision(row), draft=packet(row)["draft"],
                     event=events.get((r, revision(row))))
                for r, row in self.rows.items()]

    def record(self, ref, version, action):
        row = self.rows[ref]
        if version != revision(row) or action not in {row["action"], "Escalate"}:
            raise ValueError("Incompatible decision")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("INSERT OR IGNORE INTO events(ref,version,action) VALUES(?,?,?)",
                         (ref, version, action))
            saved = conn.execute("SELECT action FROM events WHERE ref=? AND version=?",
                                 (ref, version)).fetchone()[0]
            if saved != action:
                raise ValueError("Decision already recorded")


class Handler(BaseHTTPRequestHandler):
    def respond(self, data, mime="application/json", status=200):
        if isinstance(data, dict):
            data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; object-src 'none'")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def trusted(self):
        port = self.server.server_port
        return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def do_GET(self):
        if not self.trusted():
            return self.send_error(403)
        if self.path == "/desk":
            return self.respond(dict(rows=self.server.desk.snapshot(), token=TOKEN))
        if self.path not in ASSETS:
            return self.send_error(404)
        name, mime = ASSETS[self.path]
        self.respond((ROOT / name).read_bytes(), mime)

    def do_POST(self):
        if self.path != "/decision":
            return self.send_error(404)
        if not self.trusted() or self.headers.get("X-Desk") != TOKEN:
            return self.send_error(403)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 2048 or self.headers.get_content_type() != "application/json":
                return self.send_error(400)
            payload = json.loads(self.rfile.read(size))
            self.server.desk.record(**payload)
        except (TypeError, KeyError, ValueError):
            return self.respond(dict(error="Refresh the queue and check the decision."), status=409)
        except sqlite3.Error:
            return self.respond(dict(error="Ledger busy. Retry the same decision."), status=503)
        self.respond(dict(ok=True))


def serve(path=DB, port=8060):
    desk = Desk(path, load())
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.desk = desk
    return server


if __name__ == "__main__":
    with serve() as httpd:
        print("Waybill Review at http://127.0.0.1:8060")
        httpd.serve_forever()
