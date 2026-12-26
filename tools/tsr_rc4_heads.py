"""Train one shared TSR classifier and shrink country adaptations toward it, offline.

python -B tools/tsr_rc4_heads.py CACHE_DIR TAXONOMY_JSON NEW_DIR
All model choices are fixed before looking at the validation scores.
"""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import sys

if __name__ == "__main__":
    os.environ.update(CUDA_VISIBLE_DEVICES="", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      HF_HUB_DISABLE_TELEMETRY="1")
    sys.dont_write_bytecode = True

import numpy as np
import torch
from torch.nn import functional as F

if __package__:
    from .tsr_rc3_local import local_root
    from .tsr_country import canonical, digest, taxonomy
    from .train_per_country_heads import ResidualMLP, CosineHead
else:
    from tsr_rc3_local import local_root
    from tsr_country import canonical, digest, taxonomy
    from train_per_country_heads import ResidualMLP, CosineHead

VERSION = "tsr-35-heads-4.0-rc1"
COUNTRIES = ("AT", "BR", "CZ", "DE", "ID", "RU", "SK", "TH")
DIM = 1920
SEED = 20261226
BATCH = 512
EPOCHS = 10
ADAPT_EPOCHS = 2
TEMP = 1.0
HIGH = .70


def _read(root, name, expected=None):
    f = root/name
    if f.is_symlink() or not f.is_file() or f.stat().st_dev != root.stat().st_dev:
        raise ValueError("Unverified cache file: "+name)
    raw = f.read_bytes()
    if expected is not None and hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Feature batch drift: "+name)
    return raw


def _text(values, n, name):
    if values.shape != (n,) or values.dtype.kind not in "US":
        raise ValueError("Invalid feature column: "+name)
    return values.astype(str, copy=False).tolist()


def load_cache(root, labels):
    from io import BytesIO
    raw = _read(root, "cache.json")
    contract = json.loads(raw)
    files = contract.get("files")
    backbones = contract.get("backbones")
    if (contract.get("version") != "tsr-gt-rc4-1" or contract.get("complete") is not True
            or contract.get("limited") or contract.get("frames") != contract.get("done")
            or not isinstance(backbones, list) or len(backbones) != 2
            or not all(isinstance(x, str) and x for x in backbones)
            or not files or not isinstance(files, dict)
            or set(files) != {f"batch-{i:05d}.npz" for i in range(len(files))}
            or set(files) != {p.name for p in root.glob("batch-*.npz")}):
        raise ValueError("Incomplete or unsupported feature cache")
    ids = {name: i for i, name in enumerate(labels)}
    frames, groups = {}, {}
    chunks, targets, countries, splits = [], [], [], []
    for name, pin in sorted(files.items()):
        if not isinstance(pin, str) or not re.fullmatch("[0-9a-f]{64}", pin):
            raise ValueError("Invalid feature batch pin")
        with np.load(BytesIO(_read(root, name, pin)), allow_pickle=False) as data:
            x = data["X"]
            if (x.ndim != 2 or x.shape[1] != DIM or x.dtype != np.float16
                    or not np.isfinite(x).all() or not np.all(x.any(axis=1))):
                raise ValueError("Invalid feature vectors")
            fields = [_text(data[k], len(x), k) for k in ("cc", "code", "split", "sha", "group")]
            for cc, code, split, key, group in zip(*fields):
                code = canonical(code)
                if (cc not in COUNTRIES or code not in ids or split not in ("train", "val")
                        or not re.fullmatch("[0-9a-f]{64}", key) or not group.strip()):
                    raise ValueError("Invalid label or provenance in "+name)
                # A source frame may contribute multiple GT signs, never multiple splits.
                if (frames.setdefault(key, (cc, split, group)) != (cc, split, group)
                        or groups.setdefault(group, split) != split):
                    raise ValueError("Source or group crosses training and validation")
                targets.append(ids[code])
                countries.append(COUNTRIES.index(cc))
                splits.append(split == "train")
            chunks.append(x)
    if len(targets) != contract.get("rows", len(targets)) or not any(splits):
        raise ValueError("Cache row count mismatch or no training data")
    # Keep the archive in fp16. Only a minibatch is ever promoted to fp32.
    features = torch.from_numpy(np.concatenate(chunks))
    meta = dict(cache_sha256=hashlib.sha256(raw).hexdigest(), backbones=backbones,
                frames_with_boxes=len(frames), groups=len(groups), rows=len(targets),
                excluded=contract.get("skipped", {}), release=contract.get("release"))
    return features, torch.tensor(targets), torch.tensor(countries), torch.tensor(splits), meta


def _counts(y, rows):
    return torch.bincount(y[rows], minlength=35)


def _prototypes(x, y, rows):
    sums = torch.zeros((35, DIM))
    for idx in rows.split(BATCH):
        sums.index_add_(0, y[idx], x[idx].float())
    return F.normalize(sums, dim=1)


def _fit(a, b, x, y, rows, weights, epochs, lr, seed):
    rng = torch.Generator().manual_seed(seed)
    params = [p for p in (*a.parameters(), *b.parameters()) if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=lr, weight_decay=.02)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs, eta_min=lr*.05)
    for epoch in range(epochs):
        for idx in rows[torch.randperm(len(rows), generator=rng)].split(BATCH):
            features = x[idx].float()
            truth = y[idx]
            loss = sum(F.cross_entropy(m(features), truth, reduction="none",
                                       label_smoothing=.015) for m in (a, b))
            w = weights[idx]
            loss = (w * loss).sum() / w.sum()
            if not torch.isfinite(loss):
                raise ValueError("Non-finite loss")
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
        scheduler.step()
        if epochs == EPOCHS:
            print("global epoch", epoch+1, epochs, flush=True)
    return a.eval(), b.eval()


def shared(x, y, countries, rows):
    counts = _counts(y, rows).float()
    sizes = torch.bincount(countries[rows], minlength=len(COUNTRIES)).float()
    # No caps on examples. Moderate loss weights protect rare classes and countries.
    cw = (counts.max()/counts.clamp_min(1)).sqrt().clamp_max(4)
    geo = (sizes.max()/sizes.clamp_min(1)).pow(.25).clamp_max(2)
    a, b = _fit(ResidualMLP(DIM, 35), CosineHead(DIM, 35), x, y, rows, cw[y]*geo[countries],
                EPOCHS, .0012, SEED)
    return a, b, _prototypes(x, y, rows)


def adapted(parent, x, y, rows, seed):
    if not len(rows):
        return parent
    first, second, global_proto = parent
    a, b = copy.deepcopy(first), copy.deepcopy(second)
    # Freeze the learned common embedding including dropout. Local training affects
    # only the class-indexed outputs. Rows missing in-country remain exactly global.
    a.proj.requires_grad_(False)
    counts = _counts(y, rows).float()
    weights = (counts.max()/counts.clamp_min(1)).sqrt().clamp_max(4)
    _fit(a, b, x, y, rows, weights[y], ADAPT_EPOCHS, .00045, seed)
    blend = (.6*counts/(counts+64)).view(-1, 1)
    with torch.no_grad():
        for local, base in ((a.cls, first.cls), (a.skip, first.skip), (b, second)):
            for p, before in zip(local.parameters(), base.parameters()):
                p.copy_(torch.lerp(before, p, blend if p.ndim == 2 else blend.flatten()))
        proto = F.normalize(torch.lerp(global_proto, _prototypes(x, y, rows), blend), dim=1)
        proto[counts == 0] = global_proto[counts == 0]
    return a, b, proto


def _rate(x, n):
    return x/n if n else None


def report(labels, train_counts, matrix, high):
    """Rows are truth and columns are predictions, including Other and unsupported classes."""
    total, correct = int(matrix.sum()), int(matrix.trace())
    confident = int(high.sum())
    per = {}
    for i, name in enumerate(labels):
        n, pred, tp = int(matrix[i].sum()), int(matrix[:, i].sum()), int(matrix[i, i])
        hi, hit = int(high[:, i].sum()), int(high[i, i])
        per[name] = dict(train=int(train_counts[i]), support=n, predicted=pred, tp=tp,
                         fp=pred-tp, fn=n-tp, precision=_rate(tp, pred), recall=_rate(tp, n),
                         high_count=hi, high_precision=_rate(hit, hi), high_recall=_rate(hit, n))
    return dict(val_samples=total, correct=correct, top1=_rate(correct, total),
                status="evaluated" if total else "missing_validation",
                hi_conf_count=confident, hi_conf_precision=_rate(int(high.trace()), confident),
                hi_conf_coverage=_rate(confident, total), threshold=HIGH,
                val_missing_labels=[k for k in labels if not per[k]["support"]],
                train_missing_labels=[k for k in labels if not per[k]["train"]],
                unsupported_val_samples=sum(r["support"] for r in per.values() if not r["train"]),
                per_class=per, confusion=matrix.tolist())


def evaluate(models, x, y, rows, labels, train_counts):
    a, b, proto = models
    # Match FineHeads.load: stored prototypes round-trip through float16.
    proto = proto.half().float()
    counts = torch.zeros(35*35, dtype=torch.long)
    high = torch.zeros_like(counts)
    with torch.inference_mode():
        for idx in rows.split(BATCH):
            if not len(idx):
                continue
            z = x[idx].float()
            scores = (.48*a(z)+.37*b(z)+.15*(z @ proto.T)*14)/TEMP
            if not torch.isfinite(scores).all():
                raise ValueError("Non-finite scores")
            confidence, predicted = scores.softmax(1).max(1)
            indices = y[idx]*35+predicted
            counts += torch.bincount(indices, minlength=35*35)
            high += torch.bincount(indices[confidence >= HIGH], minlength=35*35)
    return report(labels, train_counts, counts.reshape(35,35), high.reshape(35,35))


def train(cache, taxonomy_path, out):
    cache = local_root(cache)
    taxonomy_path = Path(taxonomy_path)
    out = Path(out)
    if out.name in ("", ".", "..") or taxonomy_path.is_symlink():
        raise ValueError("Expected local taxonomy and fresh output directory")
    root = local_root(out.parent)/out.name
    if root == cache or cache in root.parents:
        raise ValueError("Keep outputs outside the feature cache")
    table = local_root(taxonomy_path.parent)/taxonomy_path.name
    classes = taxonomy(table)
    labels = sorted(classes, key=lambda code: classes[code]["id"])
    if root.exists() or root.is_symlink():
        raise FileExistsError(root)
    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(SEED)
    x, y, countries, mask, meta = load_cache(cache, labels)
    meta.update(taxonomy_sha256=digest(table), version=VERSION, script_sha256=digest(Path(__file__)),
                seed=SEED, epochs=EPOCHS, adapt_epochs=ADAPT_EPOCHS, batch=BATCH, temperature=TEMP,
                review_only=True, released=False, labels=labels, countries={})
    root.mkdir()
    local_root(root)
    tr, va = torch.where(mask)[0], torch.where(~mask)[0]
    print("cached GT boxes", len(tr), "train", len(va), "validation", flush=True)
    common = shared(x, y, countries, tr)
    global_counts = _counts(y, tr)
    plans = {"global": (common, tr, va)}
    for i, cc in enumerate(COUNTRIES):
        rows = tr[countries[tr] == i]
        models = adapted(common, x, y, rows, SEED+i+1)
        plans[cc] = (models, rows, va[countries[va] == i])
        print("adapted", cc, len(rows), flush=True)
    # Every model is fixed before generating any validation metric.
    for name, (models, rows, valid) in plans.items():
        a, b, proto = models
        counts = _counts(y, rows)
        stats = evaluate(models, x, y, valid, labels, counts)
        head = dict(version=VERSION+"-"+name, country="GLOBAL" if name=="global" else name,
                    labels=labels, d_in=DIM, temp=TEMP, siglip_path=meta["backbones"][0],
                    dino_path=meta["backbones"][1], m1=a.state_dict(), m2=b.state_dict(),
                    protos=proto.half(), metrics=stats, review_only=True,
                    cache_sha256=meta["cache_sha256"], taxonomy_sha256=meta["taxonomy_sha256"])
        path = root/name/"head_v1.pt"
        path.parent.mkdir()
        torch.save(head, path)
        row = dict(path=str(path), sha256=digest(path), train_samples=len(rows), metrics=stats)
        if name == "global":
            meta["global"] = row
        else:
            row["shared_metrics"] = evaluate(common, x, y, valid, labels, global_counts)
            row["adapted"] = bool(len(rows))
            meta["countries"][name] = row
        print(name, stats["status"], len(valid), stats["top1"], flush=True)
    if sum(item["metrics"]["val_samples"] for item in meta["countries"].values()) != len(va):
        raise ValueError("Not all held-out boxes scored")
    meta["missing_validation"] = [cc for cc, r in meta["countries"].items() if not r["metrics"]["val_samples"]]
    with (root/"report.json").open("x", encoding="utf8") as f:
        json.dump(meta, f, ensure_ascii=False, allow_nan=False, indent=2)
    return meta


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("cache", type=Path)
    cli.add_argument("taxonomy", type=Path)
    cli.add_argument("out", type=Path)
    args = cli.parse_args()
    train(args.cache, args.taxonomy, args.out)
