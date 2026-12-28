"""Loopback-only blind annotation server."""
import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import tempfile
import threading

INDEX = Path(__file__).resolve().parent / "ro_blind" / "index.html"
FRAME = re.compile(r"([0-9a-f]{64})\.jpg")
FINAL = ("positive", "empty")


class Invalid(ValueError):
    def __init__(self, message, code=400):
        super().__init__(message)
        self.code = code


def require(condition, message="请求字段不合法", code=400):
    if not condition:
        raise Invalid(message, code)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "JSON 字段重复")
    return obj


def fields(obj, *names):
    require(isinstance(obj, dict) and obj.keys() == set(names))


def validate(record):
    fields(record, "status", "boxes", "ignore")
    status = record["status"]
    require(status in (*FINAL, "pending", "uncertain"), "未知标注状态")
    for group in (record["boxes"], record["ignore"]):
        require(isinstance(group, list), "框集合必须是数组")
        for box in group:
            require(isinstance(box, list) and len(box) == 4 and
                    all(type(v) is int for v in box), "框需要四个整数")
            x, y, right, bottom = box
            require(0 <= x < right <= 1920 and 0 <= y < bottom <= 1080,
                    "框越界或面积无效")
    if status in FINAL:
        require(bool(record["boxes"]) == (status == "positive"), "正框数量与状态不符")


def complete(records):
    return all(r["status"] in FINAL for r in records.values())


def persist(path, state):
    tmp = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    try:
        with tmp as out:
            out.write(json.dumps(state, separators=(",", ":")).encode())
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


class Store:
    def __init__(self, frames, path):
        self.frames = frames.resolve(strict=True)
        self.path = path
        self.lock = threading.Lock()
        self.ids = sorted(p.stem for p in self.frames.iterdir()
                          if FRAME.fullmatch(p.name) and not p.is_symlink() and p.is_file())
        require(self.ids, "未找到匿名帧")
        require(not path.is_symlink() and path.resolve() != INDEX.resolve() and
                not (path.parent.resolve() == self.frames and FRAME.fullmatch(path.name.lower())),
                "状态文件路径不合法")
        path.parent.mkdir(parents=True, exist_ok=True)
        self.guard = path.with_name(path.name + ".lock").open("a+b")
        try:
            if os.name == "nt":
                import msvcrt
                self.guard.seek(0)
                msvcrt.locking(self.guard.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.state = self.load()
        except BaseException:
            self.guard.close()
            raise

    def load(self):
        if not self.path.exists():
            records = {i: dict(status="pending", boxes=[], ignore=[]) for i in self.ids}
            state = dict(ids=self.ids, annotations=records, frozen=False, revision=0)
            persist(self.path, state)
            return state
        state = json.loads(self.path.read_text(encoding="utf8"), object_pairs_hook=unique)
        fields(state, "ids", "annotations", "frozen", "revision")
        require(state["ids"] == self.ids, "帧清单已变化")
        require(type(state["revision"]) is int and state["revision"] >= 0
                and type(state["frozen"]) is bool, "状态文件无效")
        records = state["annotations"]
        fields(records, *self.ids)
        for record in records.values():
            validate(record)
        require(not state["frozen"] or complete(records), "冻结状态不完整")
        return state

    def update(self, freeze, data):
        if freeze:
            fields(data, "revision")
        else:
            fields(data, "revision", "id", "record")
        revision = data["revision"]
        require(type(revision) is int and revision >= 0, "版本号无效")
        with self.lock:
            require(revision == self.state["revision"], "版本已过期，请刷新", 409)
            require(not self.state["frozen"], "标注已冻结", 409)
            records = self.state["annotations"].copy()
            if freeze:
                require(complete(records), "仍有未完成或有争议的标注", 409)
            else:
                key = data["id"]
                require(isinstance(key, str) and key in records, "未知帧")
                validate(data["record"])
                records[key] = data["record"]
            state = dict(ids=self.ids, annotations=records, frozen=freeze, revision=revision + 1)
            persist(self.path, state)
            self.state = state
            return state


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, code, obj, mime="application/json; charset=utf-8"):
        body = obj if isinstance(obj, bytes) else json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def send_error(self, code, *args):
        self.respond(405 if code == 501 else code, {"error": "不支持的请求"})

    def dispatch(self):
        host = "127.0.0.1:%d" % self.server.server_port
        require(self.headers.get_all("Host") == [host], "主机不合法", 403)
        store = self.server.store
        path = self.requestline.split()[1]
        if self.command == "GET":
            if path == "/api/state":
                return self.respond(200, store.state)
            if path in ("/", "/index.html"):
                return self.respond(200, INDEX.read_bytes(), "text/html; charset=utf-8")
            match = FRAME.fullmatch(path.removeprefix("/frames/"))
            if path.startswith("/frames/") and match and match[1] in store.ids:
                frame = store.frames / match[0]
                require(not frame.is_symlink() and frame.is_file(), "帧不可用", 404)
                return self.respond(200, frame.read_bytes(), "image/jpeg")
            raise Invalid("路径不存在", 404)
        require(path in ("/api/save", "/api/freeze"), "路径不存在", 404)
        require(self.headers.get_all("Origin") == ["http://" + host], "来源不合法", 403)
        require(len(self.headers.get_all("Content-Type", [])) == 1 and
                self.headers.get_content_type() == "application/json", "需要 JSON", 415)
        sizes = self.headers.get_all("Content-Length", [])
        require("Transfer-Encoding" not in self.headers and len(sizes) == 1 and
                re.fullmatch("[0-9]{1,10}", sizes[0]), "请求长度无效")
        size = int(sizes[0])
        require(size <= 1024 * 1024, "请求过大", 413)
        raw = self.rfile.read(size)
        require(len(raw) == size, "请求不完整")
        data = json.loads(raw.decode(), object_pairs_hook=unique)
        self.respond(200, store.update(path == "/api/freeze", data))

    def do_GET(self):
        try:
            self.dispatch()
        except Invalid as exc:
            self.respond(exc.code, {"error": str(exc)})
        except (ValueError, RecursionError):
            self.respond(400, {"error": "JSON 无效"})
        except OSError:
            self.respond(500, {"error": "本地文件读写失败"})

    do_POST = do_GET


class Server(ThreadingHTTPServer):
    daemon_threads = False

    def __init__(self, frames, state, port):
        self.store = Store(frames, state)
        try:
            super().__init__(("127.0.0.1", port), Handler)
        except BaseException:
            self.store.guard.close()
            raise

    def server_close(self):
        super().server_close()
        self.store.guard.close()

    def get_request(self):
        conn, addr = super().get_request()
        conn.settimeout(10)
        return conn, addr


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frames", type=Path, required=True)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    with Server(args.frames, args.state, args.port) as server:
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
