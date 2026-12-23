"""Replay a metadata-only manifest. Never materialize frames, embeddings or review jobs."""

import argparse, csv, io, json, sys, time, os
from pathlib import Path
from collections import Counter
from contextlib import closing

LABELS = ["锥桶", "减速带", "三角警示牌", "防撞桶"]


def score(rows, outputs, labels, exclude):
    counts = {k: Counter() for k in labels}
    seen = set(exclude)
    truth = {}
    if len(rows) != len(outputs):
        raise ValueError("incomplete replay")
    for row, (digest, found) in zip(rows, outputs):
        if row["sha256"] != digest:
            raise ValueError("source changed or order mismatch")
        if digest not in exclude:
            expected = tuple(row[k] for k in labels)
            if truth.setdefault(digest, expected) != expected:
                raise ValueError("conflicting truth for identical images")
        if digest in seen:
            continue
        seen.add(digest)
        for k in labels:
            yes = int(row[k])
            if yes not in (0, 1):
                raise ValueError("missing truth")
            counts[k].update(tp=yes * int(k in found), pred=int(k in found), truth=yes)
    counts["micro"] = sum(counts.values(), Counter())
    for c in counts.values():
        c["P"] = c["tp"] / c["pred"] if c["pred"] else None
        c["R"] = c["tp"] / c["truth"] if c["truth"] else None
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    parser.add_argument("--road-evidence", action="store_true")
    parser.add_argument("--query", nargs=7, metavar=("LABEL", "PROJECT", "ID", "X", "Y", "U", "V"))
    args = parser.parse_args()
    if args.road_evidence and args.query:
        parser.error("road evidence is object-only")
    if not os.getenv("PERCEPTION_SOCKET"):
        parser.error("require isolated GPU service")
    import frame_screen as f
    from frame_index_rank import project_order
    from mining_bridge import MINING_DB, _ro_conn
    import faiss

    faiss.omp_set_num_threads(3)
    with open(args.manifest, encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    mode = "image" if args.query else "object"
    labels = [args.query[0]] if args.query else LABELS
    if args.road_evidence:
        labels = ["减速带", "三角警示牌"]
    cfg = dict(
        mode=mode,
        labels=[] if args.query else labels,
        confidence=0.35,
        similarity=0.72,
        expand=not args.query,
        fusion_preview=True,
    )
    exclude = {r["sha256"] for r in rows if r.get("role") == "reference"}
    with closing(_ro_conn(MINING_DB)) as db:

        def resolve(project, idx):
            return db.execute(
                "select image_path from assets where project_id=(select id from projects where name=?) and vector_id=?",
                (project, int(idx)),
            ).fetchone()[0]

        paths = [resolve(r["project"], r["vector_id"]) for r in rows]
        if args.query:
            label, project, idx, *box = args.query
            source_bytes, im, _ = f.read_image(resolve(project, idx))
            buf = io.BytesIO()
            im.crop(tuple(map(int, box))).save(buf, "JPEG", quality=95)
            cfg["reference_sha256"] = f.sha(buf.getvalue())
            sys.stdin = io.TextIOWrapper(io.BytesIO(buf.getvalue()))
            exclude.add(f.sha(source_bytes))
            exclude.update(
                r["sha256"] for r in rows if r["project"] == project and r["vector_id"] == idx
            )
    matcher = f.Matcher(cfg, Path.cwd())
    fusion = matcher.fusion
    fusion.schedule([f.read_image(paths[0])[1]], [False])
    fusion.stats.clear()
    start = time.monotonic()
    ranked = set()
    for project in dict.fromkeys(r["project"] for r in rows):
        ranked.update(project_order(dict(cfg, project=project), fusion.queries.cpu().numpy()))
    outputs = []
    for batch in f.prefetched(iter(paths), Path("stop_eval")):
        hits = fusion.schedule([im for im, _ in batch], [info["path"] in ranked for _, info in batch])
        if args.road_evidence:
            from perception_engine import verify_road as verify

            verify(matcher, [im for im, _ in batch], [info for _, info in batch], hits)
        if len(batch) != len(hits):
            raise ValueError("incomplete predictions")
        for (_, info), hit in zip(batch, hits):
            outputs.append(
                (info["sha256"], (labels if hit else []) if args.query else [h["label"] for h in hit])
            )
    elapsed = time.monotonic() - start
    scores = score(rows, outputs, labels, exclude)
    print(
        json.dumps(
            dict(
                policy=f.ROAD_EVIDENCE_POLICY if args.road_evidence else f.FUSION_POLICY,
                mode=mode,
                frames=len(rows),
                fps=len(rows) / elapsed,
                metrics=scores,
            ),
            ensure_ascii=False,
        )
    )
    if len(rows) / elapsed < 10 or any((c[k] or 0) < 0.90 for c in scores.values() for k in ("P", "R")):
        sys.exit(1)


if __name__ == "__main__":
    main()
