import os, sys, subprocess, json, signal, shutil, tempfile, time, urllib.request
from pathlib import Path

RELEASE = "/opt/ue5_releases/frame-classify-integrated-20261231"
here = Path.cwd()
assert here == Path(RELEASE), here
P = Path("/opt/ue5_synth/dashboard")
T = P.parent / "tools"


def ext4(p):
    assert p.resolve() == p and subprocess.check_output(["findmnt", "-T", str(p), "-no", "FSTYPE"]).strip() == b"ext4"


for p in (here, T, P, P / "v2/assets", P / "v2/classification", Path("/data/avsynth/state")):
    ext4(p)

proc = Path("/proc") / str(int(sys.argv[1]))
assert (proc / "cwd").resolve() == P and (proc / "fd/3").resolve() == P / "logs/.panel.lock"
assert (proc / "cmdline").read_bytes().split(b"\0")[:4] == [b"/usr/bin/python3", b"-B", b"server.py", b"8010"]
env = dict(i.split("=", 1) for i in (proc / "environ").read_text().split("\0") if "=" in i)
manifest = json.loads(Path("manifest.json").read_text(encoding="utf-8"))
assets = manifest["assets"]


def request(path):
    with urllib.request.urlopen("http://127.0.0.1:8010" + path, timeout=10) as r:
        return r.read()


def snapshot():
    tasks = json.loads(request("/api/tasks/summary"))["unified_tasks"]
    return sorted((str(t.get("job")), t["state"]) for t in tasks if not t.get("visualIndex"))


def idle():
    jobs = snapshot()
    assert all(s not in ("running", "queued", "packing") for _, s in jobs), jobs
    assert not any(
        json.loads(p.read_bytes())["state"] in ("running", "queued", "packing")
        for p in Path("/data/avsynth/state/frame_screen").glob("*/status.json")
    )
    for pid in (proc / "task" / proc.name / "children").read_text().split():
        assert (Path("/proc") / pid / "stat").read_text().split()[2] == "Z"
    assert not subprocess.check_output(["ss", "-Hant", "state", "established", "sport", "=", ":8010"]).strip()
    return jobs


def swap(src, dst):
    assert not dst.is_symlink()
    with tempfile.NamedTemporaryFile(dir=dst.parent, delete=False) as f:
        f.write(src.read_bytes())
        f.flush()
        os.fsync(f.fileno())
    shutil.copymode(src, f.name)
    os.replace(f.name, dst)


def start():
    with open("panel.log", "ab") as log:
        p = subprocess.Popen(
            ["/usr/bin/python3", "-B", "server.py", "8010"],
            cwd=P,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            start_new_session=True,
        )
    for _ in range(120):
        time.sleep(0.15)
        if p.poll() is not None:
            raise RuntimeError("panel exit")
        try:
            if request("/v2/"):
                return p
        except OSError:
            pass
    p.terminate()
    p.wait(timeout=10)
    raise RuntimeError("panel start timeout")


files = {
    P / "server.py": (Path("server.py"), Path("before/server.py")),
    P / "v2/index.html": (Path("index-panel.html"), Path("before/index.html")),
    P / "v2/classification/index.html": (Path("index.html"), Path("before/classify-iframe.html")),
}
rollback = "rollback" in sys.argv
for dst, (after_f, before_f) in files.items():
    expected = after_f if rollback else before_f
    assert expected.read_bytes() == dst.read_bytes(), dst

for s in ("server.py", "classification_api.py", "classify_common.py", "classify_worker.py"):
    compile(Path(s).read_bytes(), s, "exec")

before = idle()
if not rollback:
    for name in assets:
        target = P / "v2/assets" / name
        assert not target.exists() or target.read_bytes() == Path(name).read_bytes()
        swap(Path(name), target)
        assert request("/v2/assets/" + name) == Path(name).read_bytes()

assert idle() == before
for dst, (after_f, before_f) in files.items():
    expected = after_f if rollback else before_f
    assert expected.read_bytes() == dst.read_bytes(), dst

os.kill(int(proc.name), signal.SIGTERM)
for _ in range(150):
    if not (proc / "cmdline").exists() or not (proc / "cmdline").read_bytes():
        break
    time.sleep(0.05)
else:
    raise RuntimeError("old dashboard still active")

new = None
try:
    for dst, (after_f, before_f) in files.items():
        swap(before_f if rollback else after_f, dst)
    new = start()
    assert snapshot() == before
    v2_html = request("/v2/")
    for name in assets:
        if name.startswith(("DataCleaning-", "TaskCenter-", "FrameScreen-")) or name.endswith(".css"):
            assert (name.encode() in v2_html) != rollback, name
    assert json.loads(request("/api/frame-screen"))["ok"]
    assert json.loads(request("/api/classification"))["ok"]
    print("active", new.pid, "unchanged tasks", len(before), "rollback", rollback, flush=True)
except BaseException:
    if new:
        new.terminate()
        new.wait(timeout=10)
    for dst, (after_f, before_f) in files.items():
        swap(after_f if rollback else before_f, dst)
    print("restored", start().pid, flush=True)
    raise
