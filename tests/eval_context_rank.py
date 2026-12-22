"""Replay reviewed-example ranking on an existing ref240.csv, never write index data."""
import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from frame_context import text_bank, contrast, SceneRank
from frame_feedback import fit_feedback


def replay(groups):
    for (project,query), rows in groups.items():
        reference = [r for (p,q), other in groups.items() if p != project and q == query for r in other]
        if not reference:
            raise ValueError("missing independent reference project")
        keys = np.stack([x[0] for x in reference])
        labels = [x[1] for x in reference]
        model = fit_feedback(keys, labels, guard=True)
        vectors = np.stack([x[0] for x in rows])
        base = np.array([x[2] for x in rows])
        yes = np.array([x[1] for x in rows])
        valid = np.array([x[3] for x in rows], dtype=bool)
        adjusted = base + .06*model.affinity(vectors) if model.threshold>0 else base
        def hits(scores):
            return int(yes[valid][np.argsort(-scores[valid],kind="stable")[:20]].sum())
        yield project,query,hits(base),hits(adjusted),int(yes.sum())


def main():
    import sqlite3
    from types import SimpleNamespace
    from transformers import SiglipTextModel, SiglipTokenizer
    parser = argparse.ArgumentParser()
    parser.add_argument("csv")
    parser.add_argument("--root", type=Path, default=Path("/opt/ad_mining"))
    args = parser.parse_args()
    root = args.root
    db = sqlite3.connect((root/"workspace/mining.db").resolve().as_uri()+"?mode=ro", uri=True)
    encoder = "google/siglip-so400m-patch14-384"
    text = SiglipTextModel.from_pretrained(encoder,local_files_only=True).eval()
    m = SimpleNamespace(names=["锥桶","减速带"],device="cpu",
        proc=SiglipTokenizer.from_pretrained(encoder,local_files_only=True),
        model=SimpleNamespace(get_text_features=lambda **kw:text(**kw).pooler_output))
    banks = {label:text_bank(m,label) for label in m.names}
    indexes, groups = {}, defaultdict(list)
    with open(args.csv,encoding="utf-8-sig") as stream:
        reader = csv.reader(stream)
        next(reader)
        for p,idx,path,q,truth,_,_,_,rank,passed in reader:
            bank = banks[next(label for label in banks if q.startswith(label))]
            if p not in indexes:
                folder = (root/"index_store"/p).resolve()
                if folder.parent != (root/"index_store").resolve():
                    raise ValueError("invalid project")
                index = SceneRank(folder/"index.faiss",bank)
                indexes[p] = np.memmap(index.file, mode="r", offset=45, dtype="<f4",
                                       shape=(index.count,index.dim))
            idx = int(idx)
            src = db.execute("""SELECT image_path FROM assets WHERE project_id=(
                SELECT id FROM projects WHERE name=?) AND vector_id=?""",(p,idx)).fetchone()
            if src != (path,) or not 0 <= idx < len(indexes[p]):
                raise ValueError("source changed")
            v = indexes[p][idx]
            groups[p,q].append((v,int(truth),float(rank)+float(contrast(v[None],bank)[0]),int(passed)))
    for result in replay(groups):
        print(*result)


if __name__ == "__main__":
    main()
