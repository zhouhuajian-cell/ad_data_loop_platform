"""Offline release checks and disposable recovery exercise. Standard library only."""
import argparse
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sqlite3
import stat
from contextlib import closing
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
BASELINE = "docs/centers/phase1-baseline.json"
EXPECTED = {
    "dashboard/server.py",
    "dashboard/clip_task_api.py",
    "dashboard/release_versions.json",
    "tools/frame_screen.py",
    "tools/tsr_queued_runner.py",
    "tools/batch_walk.py",
    "dashboard/bump_watch.py",
    "dashboard/v2/index.html",
    "tools/rc10m_countries.py",
    "tools/rc10m_infer.py",
    "tools/rc10m_loop.py",
    "tools/render_selected.py",
    "tools/prescreen_yolo.py",
    "dashboard/static/tsr-loop/countries.json",
    "dashboard/static/tsr-loop/country.js",
    "dashboard/static/tsr-loop/entry.js",
    "dashboard/static/tsr-loop/index.html",
    "dashboard/static/eu-cz-gps/index.html",
    "dashboard/static/eu-cz-gps/entry.js",
}
BUMP = "dashboard/static/bump-quality.js"
BUMP_HASH = "05a6d9cfb5b20037ff25750d09105e5d30f467ba0199eb6713b4249f104bbb76"
ENTRIES = ("/static/tsr-loop/entry.js", "/static/eu-cz-gps/entry.js",
           "/static/bump-quality.js")
INDEX = "dashboard/v2/index.html"
ASSETS = "dashboard/v2/assets/"
CHUNK = re.compile(r"""["'](?:assets/|/v2/assets/|\./)([\w.-]+\.(?:js|css))["']""")


def digest(data):
    return hashlib.sha256(data).hexdigest()


class IndexParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scripts = []
        self.styles = []

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag == "script" and attr.get("src"):
            self.scripts.append(attr["src"].split("?")[0])
        if tag == "link" and attr.get("rel") == "stylesheet":
            self.styles.append(attr.get("href", "").split("?")[0])


def preflight(root):
    errors, eol = [], []
    cache = {}

    def read(name):
        if name not in cache:
            path = root / name
            try:
                current = root
                for part in Path(name).parts:
                    current /= part
                    info = current.lstat()
                    if stat.S_ISLNK(info.st_mode) or (
                            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                        raise ValueError("redirected")
                if not stat.S_ISREG(info.st_mode):
                    raise ValueError("missing or redirected")
                data = path.read_bytes()
                if not data.strip():
                    raise ValueError("empty")
                data.decode("utf-8")
                cache[name] = data
            except FileNotFoundError:
                errors.append(f"{name}: missing")
                cache[name] = b""
            except (OSError, ValueError) as exc:
                errors.append(f"{name}: {exc}")
                cache[name] = b""
        return cache[name]

    try:
        files = json.loads(read(BASELINE))["files"]
        if not isinstance(files, dict) or set(files) != EXPECTED:
            raise ValueError("unexpected baseline inventory")
        hashes = {name: files[name]["integrated"] for name in EXPECTED}
    except (ValueError, KeyError, TypeError) as exc:
        errors.append(f"{BASELINE}: {exc}")
        hashes = {}
    hashes[BUMP] = BUMP_HASH
    for name in sorted(EXPECTED | {BUMP}):
        data = read(name)
        if data and name in hashes and digest(data) != hashes[name]:
            if digest(data.replace(b"\r\n", b"\n")) == hashes[name]:
                eol.append(name)
            else:
                errors.append(f"{name}: drift expected {hashes[name]} got {digest(data)}")

    for entry in ENTRIES[:2]:
        target = entry.replace("entry.js", "index.html")
        if target.encode() not in read("dashboard" + entry):
            errors.append(f"{entry}: missing {target}")
    for name, ref in [(BUMP, "/static/bump-quality.json"),
                      ("dashboard/static/tsr-loop/index.html", "country.js"),
                      ("dashboard/static/tsr-loop/index.html", "countries.json")]:
        if ref.encode() not in read(name):
            errors.append(f"{name}: missing {ref}")

    pending, seen = set(), set()
    for name in ("frontend/index.html", INDEX):
        page = IndexParser()
        page.feed(read(name).decode())
        for entry in ENTRIES:
            if page.scripts.count(entry) != 1:
                errors.append(f"{name}: expected one {entry}")
        if name == INDEX:
            for refs, ext in [(page.scripts, ".js"), (page.styles, ".css")]:
                found = False
                for ref in refs:
                    if ref in ENTRIES:
                        continue
                    if not re.fullmatch(r"/v2/assets/[\w.-]+", ref) or not ref.endswith(ext):
                        errors.append(f"{name}: invalid asset {ref}")
                        continue
                    pending.add(ref.split("/")[-1])
                    found = True
                if not found:
                    errors.append(f"{name}: missing {ext} reference")
    while pending:
        asset = pending.pop()
        seen.add(asset)
        pending.update(set(CHUNK.findall(read(ASSETS + asset).decode())) - seen)
    return dict(errors=sorted(errors), normalized_crlf=eol, assets=len(seen),
                baseline_files=len(hashes) - 1)


PAYLOAD = ("tasks.sqlite", "state.json")


def validate(folder):
    state = json.loads((folder / "state.json").read_bytes())
    uri = (folder / "tasks.sqlite").as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("integrity check failed")
        rows = db.execute("SELECT revision FROM tasks").fetchall()
        if rows != [(1,)] or state != {"revision": 1}:
            raise ValueError("snapshot mismatch")


def restore(snapshot, target, trusted):
    # Fixed names only. Verify every byte before creating the destination.
    data = {name: (snapshot / name).read_bytes() for name in PAYLOAD}
    if {name: digest(raw) for name, raw in data.items()} != trusted:
        raise ValueError("checksum mismatch")
    target.mkdir()
    for name, raw in data.items():
        with (target / name).open("xb") as output:
            output.write(raw)
    validate(target)


def rehearsal():
    with TemporaryDirectory(prefix="centers-") as tmp:
        root = Path(tmp)
        snapshot, target = root / "backup", root / "restored"
        snapshot.mkdir()
        source = root / "tasks.sqlite"
        state = root / "state.json"
        with closing(sqlite3.connect(source)) as db:
            if db.execute("PRAGMA journal_mode=WAL").fetchone() != ("wal",):
                raise RuntimeError("WAL unavailable")
            db.execute("PRAGMA wal_autocheckpoint=0")
            db.execute("CREATE TABLE tasks(revision INTEGER)")
            db.execute("INSERT INTO tasks VALUES (1)")
            db.commit()
            state.write_bytes(b'{"revision":1}')
            wal_bytes = (root / "tasks.sqlite-wal").stat().st_size
            if not wal_bytes:
                raise RuntimeError("empty WAL")
            # The sole synthetic writer stays paused across both snapshots.
            with closing(sqlite3.connect(snapshot / PAYLOAD[0])) as copy:
                db.backup(copy)
                copy.execute("PRAGMA journal_mode=DELETE")
            (snapshot / PAYLOAD[1]).write_bytes(state.read_bytes())
            validate(snapshot)
            trusted = {name: digest((snapshot / name).read_bytes()) for name in PAYLOAD}
            db.execute("UPDATE tasks SET revision=2")
            db.commit()
            state.write_bytes(b'{"revision":2}')
            restore(snapshot, target, trusted)
            try:
                restore(snapshot, target, trusted)
            except FileExistsError:
                validate(target)
            else:
                raise RuntimeError("overwrite allowed")
            if db.execute("SELECT revision FROM tasks").fetchall() != [(2,)] or (
                    json.loads(state.read_bytes()) != {"revision": 2}):
                raise RuntimeError("source changed")
        for name in PAYLOAD:
            path = snapshot / name
            raw = path.read_bytes()
            path.write_bytes(raw + b"!")
            try:
                restore(snapshot, root / "rejected", trusted)
            except ValueError as exc:
                if str(exc) != "checksum mismatch" or (root / "rejected").exists():
                    raise
            else:
                raise RuntimeError("tampering accepted")
            path.write_bytes(raw)
        return dict(wal_bytes=wal_bytes, sha256=trusted, restored_revision=1,
                    source_revision=2, overwrite_rejected=True, tamper_rejected=PAYLOAD)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "rehearse"])
    args = parser.parse_args()
    report = preflight(ROOT) if args.action == "check" else rehearsal()
    print(json.dumps(report, indent=2))
    raise SystemExit(int(bool(report.get("errors"))))
