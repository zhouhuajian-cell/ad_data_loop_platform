"""Loopback-only dashboard for one local TSR job (Python 3.8+)."""
import argparse
import base64
import hashlib
import json
import re
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

if __package__:
    from .tsr_p0_queue import Queue
else:
    from tsr_p0_queue import Queue


def _object(raw):
    obj = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(obj, dict) or not isinstance(obj.get("job_id"), str) or not obj["job_id"]:
        raise ValueError("expected job_id")
    return obj


def _file(root, name):
    path = root / name
    if path.resolve() != path:
        raise ValueError("unexpected link")
    return path


def _control(root):
    config = _file(root, "job.json")
    database = _file(root, "queue.db")
    if not config.exists():
        return None, None
    job = _object(config.read_bytes())
    if job.get("controls") is not True or not database.is_file():
        return job["job_id"], None
    # Never create a missing database or initialize tables during polling.
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        row = db.execute("SELECT stopped FROM jobs WHERE job=?", (job["job_id"],)).fetchone()
    return job["job_id"], bool(row[0]) if row else None


def _summary(root):
    path = _file(root, "summary.json")
    if not path.exists():
        path = _file(root, "progress.json")
    report = _object(path.read_bytes())
    job_id, stopped = _control(root)
    if job_id is not None and report["job_id"] != job_id:
        raise ValueError("stale report")
    report["controls"] = stopped is not None and report.get("state") not in ("done","completed","processed","delivered")
    if stopped:
        report["state"] = "stopped"
    elif stopped is False and report.get("state") in ("paused", "stopped"):
        report["state"] = "queued"
    return report


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, *args):
        # Avoid echoing untrusted request lines to older Python terminals.
        pass

    def _send(self, status, payload, html=False):
        if not html:
            payload = json.dumps(payload, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ("text/html" if html else "application/json") + "; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; "
                         "form-action 'none'; connect-src 'self'; img-src 'self' data:; "
                         "style-src 'unsafe-inline'; script-src " + self.server.scripts if html
                         else "default-src 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(payload)

    def _allowed(self):
        host = "127.0.0.1:%d" % self.server.server_port
        if self.server.server_port == 80:
            host = "127.0.0.1"
        origins = self.headers.get_all("Origin", [])
        return (self.headers.get_all("Host") == [host] and
                (origins == ["http://" + host] or (self.command == "GET" and not origins)))

    def do_GET(self):
        if not self._allowed():
            return self._send(403, {"error": "origin"})
        if self.path == "/":
            return self._send(200, self.server.page, html=True)
        if self.path != "/api/summary":
            return self._send(404, {"error": "unknown route"})
        try:
            self._send(200, _summary(self.server.root))
        except (ValueError, OSError, sqlite3.Error, RecursionError):
            self._send(503, {"error": "summary unavailable"})

    def do_POST(self):
        if not self._allowed():
            return self._send(403, {"error": "origin"})
        if self.path not in ("/api/stop", "/api/resume"):
            return self._send(404, {"error": "unknown route"})
        try:
            lengths = self.headers.get_all("Content-Length", [])
            if (len(lengths) != 1 or "Transfer-Encoding" in self.headers
                    or self.headers.get_content_type() != "application/json"
                    or not 0 < int(lengths[0]) <= 4096):
                raise ValueError()
            body = _object(self.rfile.read(int(lengths[0])))
            if set(body) != {"job_id"}:
                raise ValueError()
        except (ValueError, RecursionError):
            return self._send(400, {"error": "expected JSON job_id"})
        try:
            root = self.server.root
            job_id, stopped = _control(root)
            if stopped is None or job_id != body["job_id"] or not _summary(root)["controls"]:
                return self._send(403, {"error": "control denied"})
            stop = self.path == "/api/stop"
            with closing(Queue(_file(root, "queue.db"))) as queue:
                if stop:
                    queue.stop(job_id)
                else:
                    queue.resume(job_id)
            self._send(200, {"job_id": job_id, "stopped": stop, "ok": True})
        except (ValueError, OSError, sqlite3.Error, RecursionError):
            self._send(503, {"error": "queue unavailable"})


def make_server(root, page, port):
    # Only the operator-selected HTML is executable. Reports remain separate JSON.
    html = Path(page).read_bytes()
    normalized = html.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    hashes = ["'sha256-" + base64.b64encode(hashlib.sha256(code).digest()).decode("ascii") + "'"
              for code in re.findall(b"<script>(.*?)</script>", normalized, re.S | re.I)]
    directory = Path(root).resolve(strict=True)
    if not directory.is_dir():
        raise NotADirectoryError(directory)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.scripts = " ".join(hashes) or "'none'"
    server.page = html
    server.root = directory
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    parser.add_argument("--page", required=True)
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    with make_server(args.root, args.page, args.port) as httpd:
        print("http://127.0.0.1:%d/" % httpd.server_port, flush=True)
        httpd.serve_forever()
