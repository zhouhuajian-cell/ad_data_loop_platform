"""RC10M primary detector with independent QC3 localization evidence."""
import hashlib
import json
import os
import select
import subprocess
import sys
import tempfile
from contextlib import contextmanager, ExitStack
from pathlib import Path

import rc10m_countries as countries
import rc10m_infer as rc
import tsr_qc3_cpu as qc

BASE = Path(__file__).resolve().parent
RULES = BASE / "rc10_countries.json"
VERSION = rc.VERSION + "+qc3-075-b2"
WEIGHTS = (rc.ARM / "fit/fit/weights/best.pt", qc.WEIGHT)


def contract():
    files = ["frame_screen.py", "rc10_frame.py", "rc10_frame_gpu.py", "tsr_mining.py",
             "tsr_track_rank.py", "rc10m_countries.py", "rc10m_infer.py", "tsr_qc3_cpu.py", RULES.name]
    return dict(policy=VERSION, sha256=rc.WEIGHT, fusion_sha256=rc.POLICY,
                qc3_sha256=qc.SHA, qc3_cut=.75, qc3_iou=.5,
                code=hashlib.sha256(b"".join((BASE / f).read_bytes() for f in files)).hexdigest())


def isolate():
    import ctypes
    if ctypes.CDLL(None).unshare(0x00020000) != 0:
        raise RuntimeError("cannot isolate network mounts")
    subprocess.run(["mount", "--make-rprivate", "/"], check=True)
    mounts = subprocess.check_output(["findmnt", "-rn", "-t", "cifs,nfs,nfs4", "-o", "TARGET"], text=True)
    for target in mounts.splitlines():
        subprocess.run(["mount", "-o", "remount,bind,ro", target], check=True)
    if any("ro" not in line.split(",") for line in subprocess.check_output(
            ["findmnt", "-rn", "-t", "cifs,nfs,nfs4", "-o", "VFS-OPTIONS"], text=True).splitlines()):
        raise RuntimeError("network input writable")
    print("read-only mounts", len(mounts.splitlines()), flush=True)


def leases():
    opened = {}
    for fd in Path("/proc/self/fd").iterdir():
        try:
            opened[os.readlink(fd)] = int(fd.name)
        except FileNotFoundError:
            pass
    return tuple(opened[p] for p in ("/data/avsynth/state/clip_flow/.mining.lock",
                                     "/data/render_hybrid/.objtask.lock"))


def read(process):
    if not select.select([process.stdout], [], [], 120)[0]:
        raise TimeoutError("RC10M inference timeout")
    line = process.stdout.readline()
    if not line:
        raise RuntimeError("RC10M stopped, see worker.log")
    return line.decode().strip()


class Detector:
    def __init__(self, cfg, process, adapter):
        self.cfg, self.process = cfg, process
        self.adapter = adapter
        self.rules = json.loads(RULES.read_bytes())
        self.stats = dict(frames=0, primary=0, checked=0, matched=0)
        self.prompt = ("Is there a road traffic sign in this scene? Required condition: "
                       + (cfg.get("condition") or "none") + ". Reject if present: "
                       + (cfg.get("exclude") or "none") + ". Answer A for yes, B for no, C for unclear.")

    def match_frames(self, pending):
        if not pending:
            return []
        if len(pending)>6:
            raise ValueError("unexpected frame batch")
        requests, payloads, countries_found = [], [], []
        for image,meta in pending:
            codes = countries.path_codes(meta["path"], self.rules)
            country = next(iter(codes)) if len(codes)==1 else ""
            cut = max(countries.threshold(country,self.rules),self.cfg["confidence"])
            data = image.convert("RGB").tobytes("raw","BGR")
            requests.append((image.width,image.height,cut,hashlib.sha256(data).hexdigest()))
            payloads.append(data)
            countries_found.append(country)
        pipe = self.process.stdin
        pipe.write((json.dumps(requests)+"\n").encode())
        for payload in payloads:
            pipe.write(payload)
        pipe.flush()
        response = json.loads(read(self.process))
        rows = response["rows"]
        if len(rows)!=len(pending):
            raise RuntimeError("missing GPU results")
        self.stats["peak_mib"] = response["peak_mib"]
        self.stats["frames"] += len(rows)
        for hits,req,country,(image,_) in zip(rows,requests,countries_found,pending):
            for hit in hits:
                check = hit["qc3_check"]
                if check["unavailable"]:
                    raise RuntimeError("QC3 unavailable")
                self.stats["primary"] += 1
                self.stats["checked"] += 1
                self.stats["matched"] += int(check["matched"])
                hit.update(label=self.cfg["labels"][0],detection=hit["score"],country=country,
                           source=rc.VERSION,cut=req[2],priority=True,expanded=False,
                           needs_review=True,training_eligible=False)
            if hits and self.adapter and not self.adapter.call(
                    "rc10_condition",[image],prompt=self.prompt)["accepted"]:
                hits.clear()
        print(VERSION,self.stats,flush=True)
        return rows


@contextmanager
def frame_signs(cfg):
    from scene_adapter import _client_process
    raw = Path(os.environ["SCENE_HUB_REGISTRY"]).read_bytes()
    pin = hashlib.sha256(raw).hexdigest()
    if pin != cfg["tsr_hub"] or pin != os.environ["SCENE_HUB_SHA256"] or cfg["tsr_route"] != contract():
        raise ValueError("TSR registry mismatch")
    with ExitStack() as stack:
        adapter = None
        if cfg.get("condition") or cfg.get("exclude"):
            adapter = stack.enter_context(_client_process(json.loads(raw)["profiles"]["production"], "production", pin))
        tmp = stack.enter_context(tempfile.TemporaryDirectory(dir="/tmp", prefix="rc10-frame-"))
        env = dict(os.environ, YOLO_CONFIG_DIR=tmp, TMPDIR=tmp, XDG_CACHE_HOME=tmp,
                   MPLCONFIGDIR=tmp, YOLO_OFFLINE="true", YOLO_AUTOINSTALL="false", HF_HUB_OFFLINE="1")
        child = subprocess.Popen([sys.executable, "-Bu", str(BASE / "rc10_frame_gpu.py"), *map(str, leases())],
                                 pass_fds=leases(), cwd=tmp, env=env, text=False,
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        try:
            if read(child) != "READY":
                raise RuntimeError("RC10M initialization error")
            print("verified RC10M", rc.WEIGHT, rc.POLICY, "QC3", qc.SHA, flush=True)
            yield Detector(cfg, child, adapter)
        finally:
            child.stdin.close()
            try:
                child.wait(8)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
            child.stdout.close()
