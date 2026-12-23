"""Convert existing visual reviews to a diagnostic manifest. Never copy media."""
import argparse
import hashlib
import json
from pathlib import Path

NAMES = dict(cone="锥桶",post="路桩",bump="减速带",barrier="水马",fence="施工围挡")


def prepare(metadata):
    root = Path(__file__).resolve().parent
    data = json.loads(metadata.read_bytes())
    if len(data)!=105830:
        raise ValueError("wrong Mapillary snapshot")
    seen = set()
    for name, groups in (
        ("frame_recall_truth", {"list":"train","fresh":"train","hold":"dev"}),
        ("frame_retrieval_review", {"query":"regression","boundary":"regression"}),
    ):
        parts = json.loads((root/(name+".json")).read_bytes())["splits"]
        for group,split in groups.items():
            part=parts[group]
            for i,idx in enumerate(part["ids"]):
                record=data[idx]
                if record["id"]!=idx:
                    raise ValueError("changed index ordering")
                path=Path(record["path"])
                key=hashlib.sha256(path.read_bytes()).hexdigest()
                if key in seen:
                    continue
                seen.add(key)
                truth={label:int(i in part["truth"][k][0]) for k,label in NAMES.items()
                       if i not in part["truth"][k][1]}
                if truth:
                    yield dict(sha256=key,group=key,split=split,partition=group,
                               vector_id=idx,truth=truth,origin="mapillary-visual-review")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("metadata",type=Path)
    args=parser.parse_args()
    for row in prepare(args.metadata):
        print(json.dumps(row,ensure_ascii=False))
