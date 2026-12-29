"""Bind private, visually reviewed RC10M decisions to the exact train crops."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re


RUNS = Path('/data/models/tsr_sign_global/runs')
MINE = RUNS / 'rc11_ro_20261229/mine/all.json'
DATA = RUNS / 'rc10_1228/data1'
OUTPUT = RUNS / 'rc12_small_20261229/neg'
MINE_SHA = '2ed2e0208543a274405a6f5d4be76be9943343bc0479b5eb9ea71e2939edfb93'
CROPS_SHA = '0f9ad38dc4b9ad2c9472398e73879e372bb861e0f017a9c5362425d41d73a647'
KINDS = {'commercial', 'vehicle', 'calibration', 'fixture', 'graffiti_or_note', 'pavement'}


def read_local(path):
    if path.resolve(strict=True) != path or not path.is_file():
        raise ValueError('linked or invalid input')
    return path.read_bytes()


def review(raw, root, decisions, mine_sha, crops_sha):
    if sha256(raw).hexdigest() != mine_sha:
        raise ValueError('mining snapshot changed')
    negatives = [r for r in json.loads(raw) if r['negative'] is True]
    hits = [r for r in negatives if r['conf'] > 0]
    ordered = sorted((r for r in hits if r['conf'] >= .30),
                     key=lambda r: (-r['conf'], r['name']))
    approved = {}
    for kind, indices in decisions.items():
        if kind not in KINDS:
            raise ValueError('unknown category')
        for rank in indices:
            if type(rank) is not int or rank in approved or not 0 <= rank < len(ordered):
                raise ValueError('invalid review index')
            approved[rank] = kind
    if not approved:
        raise ValueError('empty review')

    crops = sha256()
    items = []
    seen = set()
    for rank, row in enumerate(ordered):
        name = row['name']
        if not re.fullmatch('negative_[0-9a-f]{64}', name):
            raise ValueError('invalid train name')
        image = read_local(root / 'images/train' / (name + '.jpg'))
        crops.update(image)
        if rank not in approved:
            continue
        if read_local(root / 'labels/train' / (name + '.txt')).strip():
            raise ValueError('nonempty train label')
        digest = sha256(image).hexdigest()
        if digest in seen:
            raise ValueError('duplicate image')
        seen.add(digest)
        items.append(dict(name=name, rank=rank, kind=approved[rank], country=row['country'],
                          conf=row['conf'], sha256=digest))
    if crops.hexdigest() != crops_sha:
        raise ValueError('review crops changed')
    return dict(names=[item['name'] for item in items], reviewer='assistant_visual',
                evidence='AI weak negatives for train reuse only, no human or box truth',
                model='RC10M single view', source=str(MINE), data=str(root),
                source_sha256=mine_sha, reviewed_crops_sha256=crops_sha,
                train_negatives=len(negatives), triggered=len(hits), review_min_conf=.30,
                reviewed=len(ordered), excluded=len(ordered)-len(items), approved=len(items),
                categories=Counter(i['kind'] for i in items),
                countries=Counter(i['country'] for i in items), items=items)


def main():
    if Path.cwd() != OUTPUT:
        raise ValueError('run only in the verified server-local neg directory')
    decisions = json.loads(read_local(OUTPUT / 'decisions.json'))
    report = review(read_local(MINE), DATA, decisions, MINE_SHA, CROPS_SHA)
    payload = json.dumps(report, indent=2) + '\n'
    with (OUTPUT / 'approved.json').open('x') as stream:
        stream.write(payload)
    assert json.loads(read_local(OUTPUT / 'approved.json')) == report
    print({k: v for k, v in report.items() if k not in ('items', 'names')})


if __name__ == '__main__':
    main()
