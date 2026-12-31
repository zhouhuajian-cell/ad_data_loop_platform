"""Exercise the real SignMiner, V4 rejection and country heads without activating a route."""
from pathlib import Path
import sys
import json
import torch
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from tsr_country import Release,digest
from tsr_v4 import VERSION
import perception_engine


def run(v,w):
    if torch.cuda.is_available():
        raise RuntimeError("this smoke test requires a CPU-only worker")
    torch.set_num_threads(3)
    read=lambda p:json.loads(p.read_bytes())
    pin=Path((w/"candidate.txt").read_text())
    release=Release(pin,pin.parent.name,evaluation=True)
    policy=read(w/"policy.json")
    miner=perception_engine.traffic_sign_miner(dict(expand=True,confidence=.35))
    miner.release=release
    source=read(v/"sources.json")["selected"]
    dev=read(w/"local-dev.json")
    report={}
    for cc in release.data["routes"]:
        examples=[]
        for sha,_,proposals in dev:
            if source[sha]["country"]!=cc:
                continue
            # These are RC1 development fixtures for choosing images, not RC2 decisions.
            approved=[h for h in proposals if h["face_kind"]=="front" and h["face_margin"]>=.45]
            if approved:
                examples.append((sum(h.get("detail",False) for h in approved),sha))
        if not examples:
            raise ValueError("no route example "+cc)
        _,sha=max(examples)
        path=v/"raw"/source[sha]["path"]
        assert digest(path)==sha
        with Image.open(path) as image:
            hits,=miner.match_sources([image],[str(path)])
        if not hits:
            raise AssertionError("empty route "+cc)
        for h in hits:
            assert h["tsr_release"]==release.pin and h["country"]==cc
            assert h["sign_policy"]==VERSION and h["fine_code"] in release.classes
            assert not h["expanded"] and not h["simulation_only"]
            if h["decision"]=="review":
                assert h["needs_review"] and not h["priority"]
            else:
                assert h["decision"]=="front" and h["face_kind"]=="front"
        assert any(h["decision"]=="front" for h in hits),cc
        report[cc]=dict(sha=sha,hits=len(hits),review=sum(h["decision"]=="review" for h in hits),detail=sum(h.get("detail",False) for h in hits))
        print(cc,report[cc],flush=True)
    assert miner.world is None
    (w/"route-smoke.json").write_text(json.dumps(report))


if __name__=="__main__":
    run(Path(sys.argv[1]),Path.cwd())
