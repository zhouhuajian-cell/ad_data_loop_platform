"""Retry only context-compatible RO P1 edits. All writing stays below the new P2 run."""
import argparse
from collections import Counter
from contextlib import closing
import json
import os
from pathlib import Path
import sys
import time

if __package__:
    from . import tsr_p2_context as ctx, tsr_p2_source as src
    from .tsr_p2_observe import delta_in_neighbors
else:
    import tsr_p2_context as ctx
    import tsr_p2_source as src
    from tsr_p2_observe import delta_in_neighbors

PIN = "82a50e04e78c300fb81827f3e5e5511383faed8695370bf22406baa04a24b16c"
NAME = "RO-890de4a3-P2"
ARCHIVE = src.P1 / "code"
P1_CODE = "08aa9102b5be535430f8ff58ffe2dbf491022b81a3f664cdf52021aa7938ce26"
PROTOTYPE = "04a85d8c829de98df29b27b91813e7596f4f2dcc1f5804377624faf22bf50622"
NPZ = "1cf401c0d90422de8b4ba47e13f641490c688a8851258546bd9c2bb1a31ca3a4"
SCREEN = "7d06e4b40f2505a6b182ed507e08cbac3d96b03130d48e882ac8c078821330c3"
LOCATION = "ea12749846fe51ca4f6fbd1bb5433ca43cbe6d5f55f3fa91dcaaa6f01f9881a7"
HISTORY = "c37cc1b7ebf6a731d06f09aeb886fd390bece7b35f4803bca7f80892f7b28c2a"
CAPPING = 50


def freeze_inputs(run):
    import numpy as np
    versions = "".join(p.name + ":" + src.file_sha(p) + "\n" for p in sorted(ARCHIVE.glob("*.py")))
    src.require(src.digest(versions.encode()) == P1_CODE, "P1 runtime drift")
    sys.path.insert(0, str(ARCHIVE))
    from tsr_p1_batch import ROOT, PLATFORM, file_versions, load_forms
    sys.path.append(str(PLATFORM))
    src.require(ROOT.parent == run and not ROOT.is_symlink() and ROOT != src.RUN,
                "wrong attempt folder")
    job = json.loads(src.checked(src.RUN / "job.json",
                                 "1bf33bd3b34846e44fc551e94df0ab41d173b3ccf48becab23f8c6a692a22905"))
    src.require(job["versions"] == file_versions(), "P1 rendering stack drift")
    src.require(not src.read(Path("/data/avsynth/state/frame_screen") / src.JOB / "excluded.json"),
                "source exclusion changed")
    manifest = json.loads(src.checked(src.RUN / "symbols/prototype.json", PROTOTYPE))
    model = src.RUN / "symbols/prototype.npz"
    src.require(src.file_sha(model) == NPZ, "symbol classifier changed")
    bank = {}
    with np.load(model, allow_pickle=False) as arrays:
        for shape, record in manifest["bank"].items():
            matrix = arrays[shape]
            src.require(src.digest(matrix.tobytes()) == record["sha"], "prototype data")
            bank[shape] = record["labels"], matrix
    pools, _ = load_forms()
    src.require(pools == json.loads(src.checked(src.RUN / "materials.json",
                  "cbdd8143c21e44ecfebe3ab9ec994f1dcade2fabda58c7bc958445c404e72773")), "P1 catalog")
    return (pools, bank, json.loads(src.checked(src.P1 / "screen.json", SCREEN)),
            json.loads(src.checked(src.P1 / "relocated.json", LOCATION)),
            json.loads(src.checked(src.P1 / "history.json", HISTORY)))


def plan(records, rows):
    initial, jobs = {}, []
    for fid, row in sorted(rows.items()):
        rec = records[fid]
        obj, = rec["objects"]
        if row["status"] == "supported":
            src.require(obj["class"] in row["options"] and not row["flags"], "unsupported baseline")
            initial[fid] = rec
        elif row["options"]:
            jobs.append(dict(frame_id=fid, frame=rec["frame"], tid=obj["target_id"],
                             stage=rec["stage"], exclude=obj["material"],
                             measured=rec["measured_source"], confirm=rec["source_confirmation"],
                             allowed=row["options"]))
    jobs.sort(key=lambda j: (rows[j["frame_id"]]["status"] != "hold", len(j["allowed"]), j["frame_id"]))
    return initial, jobs


def materials(job, pools):
    group = next(t["shape"] for t in job["frame"]["targets"] if t["target_id"] == job["tid"])
    allowed = set(job["allowed"])
    choices = [m for m in pools[group] if m["class"] in allowed and m["material"] != job["exclude"]]
    src.require(choices and all(not m["semantic_verified"] for m in choices), "bad P2 proposal")
    return {group: choices}


def process(run, context_pin=PIN):
    from tsr_p0_pipeline import exclusive
    root = src.environment(run)
    with exclusive(root):
        contexts = json.loads(src.checked(root / "context.json", context_pin))
        records = src.records(src.PACK)
        src.sources(records)
        rows = contexts["rows"]
        src.require(rows.keys() == records.keys() and contexts["summary"]["policy"] == ctx.VERSION,
                    "context cohort")
        initial, jobs = plan(records, rows)
        pools, bank, screen, locations, history = freeze_inputs(root)
        from tsr_p1_symbol_retry import process as render
        from tsr_p1_batch import session
        from tsr_p0_queue import Queue
        out = root / NAME
        out.mkdir(exist_ok=True)
        src.require(out.resolve() == out, "linked result directory")
        src.put(out / "plan.json", dict(source=src.PIN, context=context_pin,
                                        retry_code=src.file_sha(Path(__file__)), cap=CAPPING,
                                        initial=sorted(initial), jobs=[j["frame_id"] for j in jobs]))
        used = Counter(r["objects"][0]["material"] for r in initial.values())
        with closing(Queue(out / "retry.db")) as queue:
            queue.enqueue(NAME, jobs, 50)
            old = queue.results(NAME)
            src.require([r["frame_id"] for r in old] == [j["frame_id"] for j in jobs[:len(old)]],
                        "nonsequential retry")
            for item in old:
                if item["status"] == "passed":
                    used.update(o["material"] for o in item["record"]["objects"])
            count = len(old)
            print("initial", len(initial), "jobs", len(jobs), "resumed", count, flush=True)
            if count != len(jobs):
                start = time.monotonic()
                with session() as engine:
                    while count < len(jobs):
                        claim = queue.claim(NAME, str(os.getpid()), 240)
                        src.require(claim and claim["frame"] == jobs[count], "lease or job mismatch")
                        job, token = claim["frame"], claim["token"]
                        try:
                            result = render(job, used, screen, locations, engine, materials(job, pools),
                                            history, bank, token)
                        except Exception as err:
                            queue.fail(NAME, token, str(err)[:120])
                            raise
                        result.update(token=token, batch_id=claim["batch_id"])
                        src.require(queue.finish(NAME, token, result), "lost retry lease")
                        if result["status"] == "passed":
                            used.update(o["material"] for o in result["record"]["objects"])
                        count += 1
                        if count % 10 == 0 or count == len(jobs):
                            print(count, "tried", sum(used.values())-len(initial), "passed P1",
                                  round(time.monotonic()-start, 1), flush=True)
            results = queue.results(NAME)
            src.require(queue.stats(NAME) == dict(pending=0, running=0, failed=0, done=len(jobs)),
                        "unfinished retries")
        return verify(out, contexts, initial, jobs, results, records, pools, bank, locations)


def verify(out, contexts, initial, jobs, results, records, pools, bank, locations):
    """Reconcile the original attempt chain, recheck edited neighborhoods and seal L2 only."""
    import cv2
    import numpy as np
    from tsr_p1_reconcile import verify_round, verify_jpegs
    from tsr_p1_symbol_retry import confirmed, identity_test
    from tsr_p1_content import content
    from tsr_p2_scene import overlap
    usable, decisions = {}, {}
    for k, rec in initial.items():
        usable[k] = dict(rec, image=str(src.PACK / (k + ".jpg")))
        decisions[k] = dict(outcome="retained", attempts=0)
    src.require(len(jobs) == len(results), "retry result set")
    attempts = Counter()
    for job, row in zip(jobs, results):
        fid = job["frame_id"]
        actual = {m["sha256"]: m for group in materials(job, pools).values() for m in group}
        verify_round(row, job["frame"], actual, job["stage"] == "outer", locations, bank)
        attempts.update(a["reason"] for a in row["attempts"])
        outcome = row["reason"]
        if row["status"] == "passed":
            final = row["attempts"][-1]
            before = records[fid]
            trial = dict(before, **row["record"], input_screen=final["postcheck"],
                         symbol_check=final["symbol"], stage=final["mode"])
            obj, = trial["objects"]
            src.require(obj["target_id"] == job["tid"] and trial["frame"] == before["frame"]
                        and trial["image_sha256"] != before["image_sha256"]
                        and obj["class"] in job["allowed"] and obj["semantic_verified"] is False,
                        "retry mismatch")
            raw = src.checked(Path(trial["image"]), trial["image_sha256"])
            jpeg = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
            delta = delta_in_neighbors(src.original(trial["frame"]), jpeg, trial)
            extra = contexts["rows"][fid]["hints"]["extra"]
            if any(o["core_pixels"] for o in delta):
                outcome = "changed_neighbor"
            elif any(overlap(hint["box"], obj["bbox"]) for hint in extra):
                outcome = "inside_edit"
            else:
                outcome = "reworked"
                usable[fid] = trial
        decisions[fid] = dict(outcome=outcome, attempts=len(row["attempts"]))
    jpeg_count = verify_jpegs(results)
    src.require(usable, "empty result")
    tracks = set()
    materials_used = Counter()
    for fid, rec in sorted(usable.items()):
        obj, = rec["objects"]
        track = rec["track_evidence"][obj["target_id"]]["track_id"]
        proof, = identity_test(rec, bank)
        src.require(track not in tracks and rec["frame"] == records[fid]["frame"]
                    and obj["class"] in contexts["rows"][fid]["options"]
                    and proof == rec["symbol_check"] and confirmed(proof)
                    and content(rec) == rec["input_screen"] and not rec["input_screen"]["reasons"]
                    and obj["rc10m_check"]["matched"] and obj["visual_check"]["accepted"]
                    and obj["semantic_verified"] is False, "candidate validation")
        materials_used[obj["material"]] += 1
        tracks.add(track)
    src.require(max(materials_used.values()) <= CAPPING, "material cap")
    src.put(out / "decisions.json", decisions)
    receipt = out / "receipt.json"
    if receipt.exists():
        dest = out / "packages" / src.package._digest(src.read(receipt)["package"])
    else:
        ordered = [usable[k] for k in sorted(usable)]
        dest = src.package.build_package(ordered, out / "packages", mode="prelabel")
    result = src.package.readback(dest)
    src.require(result["frame_count"] == result["object_count"] == len(tracks)
                and not result["training_eligible"] and not result["labels_complete"]
                and result["mode"] == "prelabel", "qualification changed")
    for entry in result["frames"]:
        fid = entry["frame_id"]
        src.require(src.read(dest / (fid + ".json"))["record"] == usable[fid], "closed-loop mismatch")
    information = dict(source=src.PIN, context=src.read(out / "plan.json")["context"],
                       package=dest.name, inputs=len(records), tracks=len(tracks),
                       trials=len(results), attempts=sum(attempts.values()), trial_jpegs=jpeg_count,
                       attempts_by_reason=attempts, materials=materials_used,
                       outcomes=Counter(d["outcome"] for d in decisions.values()),
                       decisions=src.file_sha(out / "decisions.json"),
                       mode="prelabel", training_eligible=False)
    src.put(receipt, information)
    print(json.dumps(information, sort_keys=True))
    print("receipt", src.file_sha(receipt))
    return information


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--context", default=PIN)
    args = parser.parse_args()
    process(args.directory, args.context)
