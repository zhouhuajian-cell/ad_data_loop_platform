"""Read-only regression runner. Use only inside the local experiment directory."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import cv2
import scene_language as language

QUERIES = ["前方车辆变道加塞", "行人从车后冲出", "前车急刹亮刹车灯"]
PLANS = [language.plan_scene(q) for q in QUERIES]


def run_clip(c):
    results = []
    for p in PLANS:
        # Keep raw projection state local to the query.
        ctx = dict(c, tracks=[[d.copy() for d in t] for t in c["tracks"]])
        events = language.language_events(ctx, p)
        results.append((events,ctx.get("_motion_unverified",[])))
    return c["uid"],c["project"],results


if __name__=="__main__":
    if Path.cwd()!=Path("/data/avsynth/experiments/dynamic-check-20261231"):
        raise RuntimeError("invalid local audit directory")
    cv2.setNumThreads(1)
    with ThreadPoolExecutor(4) as pool,open("direct.jsonl","x") as f:
        with open("motion.rows") as src:
            for result in pool.map(run_clip,map(json.loads,src)):
                print(json.dumps(result,ensure_ascii=False),file=f,flush=True)
