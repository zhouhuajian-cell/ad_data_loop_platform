"""Read-only inventory of the 2026-12-29 RC10M/QC3 installation. Python 3.8+.

Pipe this file to python3 -I -B -S - on the authorized host. No service imports,
inference, database access, network requests, subprocesses, locks, or writes.
Only aggregate state is emitted. This snapshot cannot reserve a release window.
"""
import collections
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

APP = Path("/opt/ue5_synth")
RELEASES = Path("/opt/ue5_releases")
QC3 = RELEASES / "qc3-dual-20261229-01"
RC = Path("/data/models/tsr_sign_global/runs/rc10_1228")
STATE = Path("/data/avsynth/state")
LOOP = STATE / "rc10m-loop"
UI = "dashboard/static/tsr-loop/"
WEIGHT = "4178ea42ca6b7bb0a6ccbf054671657936e05f974269181a368fe3f059c81bb7"
POLICY = "acb72cb2299682801dd7c2bb4cdca99b7327ed579dd32b878277e33c0cd7ff2e"
VERSION = "rc10m-front-v1-" + WEIGHT[:12] + "-" + POLICY[:12]
SIGN = "4fe725a134cbfd4812912fc4a788a4b803527b4b8c245c0d1ef728e5b25258cd"
# Exact Linux bytes, including line endings. Never infer the baseline from live manifests.
LIVE = {
    "dashboard/server.py": "3a6bcd77e79a413650e3297a60610f3c85842ad65d7df6e189de8cf28fda6445",
    UI + "index.html": "695a9ffe95833cf4409f31391c2975c37ba05766827a32c779181eec88bd5593",
    UI + "entry.js": "dead87b6ac0ff793b0c267c6848c1e140463d86a9e1d459f7d151e925da5dc1b",
    UI + "country.js": "db581eec246a51b83a80b16a1a99c4bf155995179017002738b75cdacbb6ffb4",
    UI + "countries.json": "698700efa884dd20d028e126c88d9540934d31c8c2b129b4d384981e57326b30",
    "tools/prescreen_yolo.py": "ff8d26b7d490153ed4cb98bf308a826c6bdcb5bdbf8b72b34a57d8abfba193c0",
    "tools/rc10m_infer.py": "6733faa443afd1843179e0b626686126950be3f3b6c87a5d0799f47f453fc0a1",
    "tools/rc10m_loop.py": "3c71a2bb17b9d1b68f06bc8233ea8fa18cc5746481ad7d80d76a2e28b761c213",
    "tools/rc10m_countries.py": "4e2a4e3c78d60ddab5bd7c0ca14387c576f54d6815837bdbda5f1d9c87214c3e",
    "tools/render_selected.py": "02cbb206bb2959935b46337ecae7c9305a9ffe2eedbb564905ed01d62de0f34b",
    "tools/tsr_qc3_cpu.py": "e17ad6727e712be9c0d9e6f7ececa9ce0a11687fc8cbf538e2bcd4b9a384e006",
    "tools/tsr_square_qc.py": "bec67e83b80e321460f1adf12d84005fa242170565cdee892a35fa3146eed977",
    "tools/tsr_square_defects.py": "481998c9bbdc18fd6c9d05157ebe378bb34c638f405047b8099e178c9aa59f4e",
    "tools/tsr_sim_v2.py": "eb1ff4fd47d478e5b5ee1d4f9937c2b9c9ffc0b7e62dd5162736d6066f645261",
    "tools/pipeline6.py": "99fea9137e5bdc776d1a74835e6e4135383fbd1440ba0d8a3651fca948c8474c",
    "tools/tsr_engine.py": "4b78c1d4555ffc4df6995f66d18a3aa9e95a406e98a8c7918d43392a6a2de81e",
    "tools/tsr_shape_guard.py": "f3248f2a00f0daf680927270d7e029b722a17c5265990688b26ea79714875fd1",
    "tools/tsr_sign_render.py": "bd8d34e96d1d03b119697308b148d8e30f0441aa9eca644ae7438d520d20f1bf",
    "tools/auto_qc.py": "635712596d7dd0862f3f31cdb02c7dbed49df98cec440cf8554cc75aaf348909",
    "tools/quality_contract.py": "8a3d062827a737473d6cf0051034e5e23c005109cb46493e05aa7a47cb1f6e0f",
    "tools/batch_replace.py": "47ae8875093fab8a9831491a2afcb4272b127c4c0d383e70ab8cc9ddff03dca6",
    "tools/replace_sign.py": "156b2bcd5c9c31e44084183619d6dffaed8bca0133d89bdba669001b5fd5040c",
    "tools/perception_pipeline.py": "c765ca42bc38a461b474b488a76c9e81bde012a5448d88aae0bc69351a25375b",
    "tools/perception_rpc.py": "decbb9e9a11c32d7ad7c10730d10b9e466002010fd3b106b8c0fdede7be8b9da",
    "tools/perception_visual.py": "d3a4958de68f47bd8a1d0c9ffbb068b9a47fc9376c696650f9caedd2fa4a7d48",
    "tools/perception_engine.py": "84cfd4c371de2380d78cfcf7c3b5cfd2cf4b7d515cbee49c87b3ccba6104dd5c",
    "tools/tsr_mining.py": "b15f0a93c4fdfeddc5342e880fa187e509d41ef2c046cbe6d3ea00f94a12d2a0",
    "tools/frame_tags.py": "99c1adee52998aff5f36db942bd93a4b5aabeaf6c2840e019f07419495768711",
    "tools/frame_screen.py": "9da78ede6554f28063bac0b8fe591adca1d43f3286abe93934bbdb2c44d87087",
    "tools/tsr_queued_runner.py": "71c6f1c8ff0d3f3fcc95bf1575f68a6de0bf0524efd5bb324bf29128f7910197",
    "tools/batch_walk.py": "19d9dce4d5d76eb08dde761d4e2751e53a87f4557b696eb0f1a696c6abb0bce9",
}
ROUTE = dict(policy="tsr-mining-1.0-rc3", sha256=SIGN, code=LIVE["tools/tsr_mining.py"])
PINS = {
    **{APP / name: value for name, value in LIVE.items()},
    RC / "serial1/rc10m/fit/fit/weights/best.pt": WEIGHT,
    RC / "serial1/rc10m/policy/policy.json": POLICY,
    RC / "heads1/frozen.json": "bce91f1a8e6a8fe34bf6c59b52e3dc0fbebca4714c6084ee6adde76937362b81",
    RC / "heads1/face64.npz": "5838c812558d1217297eb9a9633afd110cffd7961cebe73ddb3af7ea64f12f0a",
    RC / "heads1/surround64.npz": "17a953ab9ec2a4e43b9ea63e5b1310e17c880d1df461abbbb5c68003e1017978",
    RC / "heads1/surround.npz": "17a953ab9ec2a4e43b9ea63e5b1310e17c880d1df461abbbb5c68003e1017978",
    RC / "src/tsr_rc10_detector.py": "2a3469ffc5ef93cc3b9fc2add917bf47ab3e2299692bb74664f72783c1c653f1",
    Path("/opt/ad_mining/tsr_sign.pt"): SIGN,
    QC3 / "qc3.pt": "5361405b54d2d0026fc24a72c344a93d120d1f0aeab819ac5c65f25103099bc9",
    QC3 / "release.py": "1d0f89ef56a3dfbcf4d26303b944c9eb2ca894ba2245341bb03eddd7341cf5d5",
    QC3 / "stage.sha256": "c6758d611de9cf2817d243793ded259f7d8fe3f4ef5ba1bf89599b971140fe37",
    QC3 / "before.sha256": "03a06f21788c1271960f63b554007442101c522972e4e9f3b1340a3cb6f480f3",
    QC3 / "before/tools/render_selected.py": "67e1ed12acbf4ebff33313dfbe4b9459dcefa7cd26efe475fece6886b7b6c5df",
    QC3 / "before" / UI / "index.html": "9015dca1ca2145812fba7e707afdfd079d0abf1a22c5d29adfdd261b2b04a86d",
    RELEASES / "tsr-countries-20261228/stage/rc10m_replay_task.py":
        "027d6f4d3a34a4d33c52c73f94c731aa12720af73f94e4f15eaa6c39e956be28",
}
for _name in ("tools/render_selected.py", "tools/tsr_qc3_cpu.py", "tools/tsr_square_qc.py",
              "tools/tsr_square_defects.py", UI + "index.html"):
    PINS[QC3 / "stage" / _name] = LIVE[_name]

WORKERS = {"prescreen_yolo.py", "rc10m_infer.py", "rc10m_replay_task.py", "render_selected.py",
           "tsr_qc3_cpu.py", "batch_walk.py", "batch_replace.py", "tsr_queued_runner.py",
           "tsr_detect_api.py", "run_tsr_10.py", "run_tsr_detect_pool.py"}
EXPERIMENTS = {"rc11_batch.py", "rc11_train.py", "rc11_forward.py", "rc11_mine.py"}
ACTIVE = {"queued", "running", "packing"}
INACTIVE = {"paused", "review", "stopped", "empty", "ready", "failed"}
HEX = re.compile("[a-f0-9]{64}")
JOB = re.compile(r"rc10m_([a-f0-9]{10})_[0-9]{6}\.json")


def storage_guard(lines):
    """Require the audited local volume and refuse nested mounts on inventory paths."""
    roots = (STATE / "frame_screen", LOOP, Path("/tmp"), *PINS)
    found = False
    for line in lines:
        left, right = line.split(" - ", 1)
        mount = Path(left.split()[4])
        if mount == Path("/"):
            if right.split()[:2] != ["ext4", "/dev/nvme0n1p2"]:
                raise ValueError("unexpected root volume")
            found = True
        elif (any(mount == root or mount in root.parents for root in roots)
              or LOOP in mount.parents or STATE / "frame_screen" in mount.parents
              or re.fullmatch(r"/tmp/prescreen_(?:prog_)?[a-f0-9]{10}\.json", mount.as_posix())):
            raise ValueError("unexpected mount")
    if not found:
        raise ValueError("missing root mount")


def checked(path, directory=False):
    """Only regular files or real directories. Never resolve a stored source path."""
    for entry in (*reversed(path.parents), path):
        info = entry.lstat()
        kind = stat.S_ISDIR if entry != path or directory else stat.S_ISREG
        if not kind(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError("redirected or special file")
    return info


def fingerprint(path, metadata=False):
    """Bound JSON reads, hash binaries in chunks, detect replacement during the read."""
    info = checked(path)
    if metadata and info.st_size > 2 ** 21:
        raise ValueError("oversized metadata")
    h = hashlib.sha256()
    flags = (os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NOATIME", 0)
             | getattr(os, "O_BINARY", 0))
    with os.fdopen(os.open(path, flags), "rb") as stream:
        if not os.path.samestat(info, os.fstat(stream.fileno())):
            raise ValueError("inode changed")
        if metadata:
            data = stream.read(2 ** 21 + 1)
            if len(data) != info.st_size:
                raise ValueError("metadata length changed")
            h.update(data)
        else:
            for chunk in iter(lambda: stream.read(1 << 20), b""):
                h.update(chunk)
    end = path.lstat()
    if not os.path.samestat(info, end) or info.st_mtime_ns != end.st_mtime_ns or info.st_size != end.st_size:
        raise ValueError("file changed")
    if metadata:
        obj = json.loads(data)
        if not isinstance(obj, dict):
            raise ValueError("expected object")
        return h.hexdigest(), obj
    return h.hexdigest()


def audit_files(pins):
    actual, drift, unreadable = {}, [], {}
    for path, expected in pins.items():
        try:
            actual[str(path)] = fingerprint(path)
            if actual[str(path)] != expected:
                drift.append(str(path))
        except (OSError, ValueError) as exc:
            unreadable[str(path)] = type(exc).__name__
    return dict(sha256=actual, drift=sorted(drift), unreadable=unreadable)


def nonempty(path):
    try:
        return checked(path).st_size > 0
    except FileNotFoundError:
        return False


def history(loop, tmp):
    """Aggregate jobs and cache index. Do not read any image, result, or cached predictions."""
    cache, jobs = loop / VERSION, loop / "jobs"
    checked(cache, True)
    checked(jobs, True)
    checked(tmp, True)
    keys, tasks = set(), set()
    invalid_cache = invalid_jobs = missing_cache = accepted = 0
    for p in cache.iterdir():
        if p.suffix != ".json" or not HEX.fullmatch(p.stem) or not nonempty(p):
            invalid_cache += 1
        else:
            keys.add(p.stem)
    tree = hashlib.sha256()
    for p in sorted(jobs.iterdir()):
        m = JOB.fullmatch(p.name)
        if not m:
            invalid_jobs += 1
            continue
        digest, row = fingerprint(p, metadata=True)
        tree.update((p.name + " " + digest + "\n").encode("ascii"))
        key = row.get("sha")
        if (row.get("stem") != p.stem or row.get("task") != m[1] or row.get("model") != VERSION
                or not isinstance(key, str) or not HEX.fullmatch(key)
                or not re.fullmatch("[A-Z]{2}", str(row.get("country", "")))):
            invalid_jobs += 1
            continue
        tasks.add(m[1])
        accepted += 1
        missing_cache += int(key not in keys)
    pair = collections.Counter()
    for task in tasks:
        result = nonempty(tmp / ("prescreen_" + task + ".json"))
        progress = nonempty(tmp / ("prescreen_prog_" + task + ".json"))
        pair["both" if result and progress else "result_only" if result else
             "progress_only" if progress else "neither"] += 1
    return dict(cache_files=len(keys), invalid_cache=invalid_cache, valid_jobs=accepted,
                invalid_jobs=invalid_jobs, missing_cache=missing_cache, tasks=len(tasks),
                tmp_pairs=dict(pair), jobs_sha256=tree.hexdigest(),
                cache_names_sha256=hashlib.sha256("".join(sorted(keys)).encode("ascii")).hexdigest())


def historical_changes(summary):
    """Detect loss or same-size replacement. Growth requires a separate before/after check."""
    changes = []
    for field, floor, digest, expected in (
        ("valid_jobs", 2093, "jobs_sha256", "cea329995411e44809c9d85261b871fec31badfb688b1b6bfe4dc6f776d509df"),
        ("cache_files", 24836, "cache_names_sha256", "872c468dd95f99af98acd7a85fb409aa16cf4ecd0e8ce9e22b5b5ae89b7e196f"),
    ):
        if summary[field] < floor or (summary[field] == floor and summary[digest] != expected):
            changes.append(field)
    if summary["tasks"] < 7 or summary["tmp_pairs"].get("both", 0) < 3:
        changes.append("task_indexes")
    return changes


def frame_status(base):
    checked(base, True)
    counts, ids = collections.Counter(), set()
    active = resumable = checkpoints = 0
    for folder in base.iterdir():
        if not re.fullmatch("[a-f0-9]{32}", folder.name):
            continue
        _, status = fingerprint(folder / "status.json", metadata=True)
        config = status["config"]
        if not isinstance(config, dict):
            raise ValueError("unknown config")
        route = config.get("tsr_route")
        detector = str(config.get("detector", ""))
        labels = config.get("labels") or []
        if detector == VERSION:
            kind = "rc10m_replay"
        elif route == ROUTE:
            kind = "current_route"
        elif (route or config.get("tsr_hub") or detector.startswith(("rc10m", "rc11", "tsr"))
              or any(x in labels for x in ("traffic sign", "TSR", "\u4ea4\u901a\u6807\u724c"))):
            kind = "other_tsr"
        else:
            continue
        state = status["state"]
        if state not in ACTIVE | INACTIVE:
            raise ValueError("unknown TSR state")
        ids.add(folder.name.encode("ascii"))
        counts[kind + "/" + state] += 1
        active += int(state in ACTIVE)
        resumable += int(status.get("resumable") is True)
        checkpoints += int(nonempty(folder / "resume.sqlite3"))
    return dict(states=dict(counts), active=active, resumable=resumable,
                checkpoint_files=checkpoints), ids


def processes(proc, frame_ids):
    """Report counts only. A missing PID is normal. Access failures are not an idle signal."""
    checked(proc, True)
    workers, experiments = collections.Counter(), collections.Counter()
    for folder in proc.iterdir():
        if not folder.name.isdigit():
            continue
        try:
            path = folder / "cmdline"
            checked(path)
            args = path.read_bytes().split(b"\0")
        except (FileNotFoundError, ProcessLookupError):
            continue
        names = {os.fsdecode(arg.rsplit(b"/", 1)[-1]) for arg in args}
        workers.update(names & WORKERS)
        experiments.update(names & EXPERIMENTS)
        if "frame_screen.py" in names and frame_ids.intersection(args):
            workers["frame_screen.py"] += 1
    return dict(tsr_workers=dict(workers), rc11_processes=dict(experiments))


def snapshot():
    report = dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  baseline=VERSION, scope="disk_and_visible_processes_only")
    stage = "storage"
    try:
        if sys.platform != "linux":
            raise ValueError("Linux inventory only")
        storage_guard(Path("/proc/self/mountinfo").read_text().splitlines())
        stage = "files"
        files = report["files"] = audit_files(PINS)
        stage = "history"
        jobs = report["history"] = history(LOOP, Path("/tmp"))
        report["history_changes"] = historical_changes(jobs)
        stage = "frame_screen"
        frames, ids = frame_status(STATE / "frame_screen")
        report["frame_screen"] = frames
        stage = "processes"
        running = report["processes"] = processes(Path("/proc"), ids)
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        # Never include exception text, paths, metadata, identifiers or command lines.
        report["incomplete"] = dict(stage=stage, error=type(exc).__name__)
        return report, 2
    if (files["drift"] or files["unreadable"] or report["history_changes"] or jobs["invalid_jobs"]
            or jobs["invalid_cache"] or jobs["missing_cache"]):
        return report, 2
    if frames["active"] or running["tsr_workers"] or running["rc11_processes"]:
        return report, 3
    return report, 0


if __name__ == "__main__":
    result, code = snapshot()
    print(json.dumps(dict(result, exit_code=code), sort_keys=True, indent=2))
    sys.exit(code)
