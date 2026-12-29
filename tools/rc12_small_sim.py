"""RC12 train-only photometric variants. Run inside the local sim sandbox."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
import time

import cv2
import numpy as np

BASE = Path('/data/models/tsr_sign_global/runs')
TRAIN = BASE / 'rc10_1228/data1'
OUT = BASE / 'rc12_small_20261229/sim'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def checked(path, expected):
    require(path.resolve() == path, 'linked file')
    data = path.read_bytes()
    require(digest(data) == expected, 'digest mismatch')
    return data


def candidates(train):
    groups = defaultdict(list)
    with (train / 'rows.jsonl').open(encoding='utf8') as stream:
        for line in stream:
            if '"split": "train"' not in line:
                continue
            r = json.loads(line)
            if (r['split'] != 'train' or r['kind'] != 'full' or r.get('weak')
                    or not r.get('xml_sha') or '8M' in r['path'].upper()):
                continue
            require(re.fullmatch('full_[0-9a-f]{64}', r['name'])
                    and r['name'] == 'full_' + r['image_sha'], 'invalid parent')
            groups[r['country']].append(r)
    for group in groups.values():
        group.sort(key=lambda r: r['name'])
    seen = set()
    while groups:
        for country in sorted(groups):
            r = groups[country].pop()
            if not groups[country]:
                del groups[country]
            if r['image_sha'] not in seen:
                seen.add(r['image_sha'])
                yield r


def labels(train, r):
    data = checked(train / 'labels/train' / (r['name'] + '.txt'), r['label_sha'])
    boxes = []
    for line in data.splitlines():
        k, x, y, w, h = map(float, line.split())
        require(k in range(5) and 0 < w <= 1 and 0 < h <= 1 and
                w/2-1e-7 <= x <= 1-w/2+1e-7 and h/2-1e-7 <= y <= 1-h/2+1e-7,
                'invalid box')
        boxes.append([x, y, w, h])
    require(len(boxes) == r['boxes'], 'missing boxes')
    return boxes


def anchors(boxes, width, height):
    for i, (x, y, w, h) in enumerate(boxes):
        a, b = w*width, h*height
        edge = min(a, b)
        if not (12 <= edge < 24 and max(a, b) <= 1.5*edge):
            continue
        l, t = round(x*width-a/2), round(y*height-b/2)
        u, v = round(x*width+a/2), round(y*height+b/2)
        if l >= 2 and t >= 2 and u <= width-2 and v <= height-2:
            yield i, edge, (slice(t, v), slice(l, u))


def quality(before, after):
    a, b = [cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32) for im in (before, after)]
    if a.std() < 20 or b.std() < max(15, .62*a.std()):
        return
    corr = float(np.corrcoef(a.ravel(), b.ravel())[0, 1])
    if corr >= .91 and np.mean((b < 4) | (b > 251)) < .25:
        return dict(corr=corr, contrast=float(b.std()), original=float(a.std()))


def render(image, key):
    mode = int(key[-2:], 16) % 4
    gain, bias, jpeg = [(.76, 2, 82), (1.12, 8, 84), (.91, 0, 85), (.84, 13, 73)][mode]
    result = cv2.convertScaleAbs(image, alpha=gain, beta=bias)
    if mode == 2:
        result = cv2.filter2D(result, -1, np.array([[.22, .56, .22]], np.float32))
    if mode == 3:
        result = cv2.GaussianBlur(result, (3, 3), .53)
    ok, buf = cv2.imencode('.jpg', result, [cv2.IMWRITE_JPEG_QUALITY, jpeg])
    require(ok, 'JPEG failure')
    return ['dim', 'bright', 'motion', 'soft'][mode], buf


def make(train, r):
    targets = labels(train, r)
    options = list(anchors(targets, *r['size']))
    if not options:
        return
    data = checked(train / 'images/train' / (r['name'] + '.jpg'), r['image_sha'])
    im = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    require(list(im.shape[1::-1]) == r['size'], 'size mismatch')
    mode, buf = render(im, r['image_sha'])
    after = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    require(after.shape == im.shape, 'image shape changed')
    for i, edge, sl in sorted(options, key=lambda v: v[1]):
        stats = quality(im[sl], after[sl])
        if stats:
            key = digest(buf)
            require(key != r['image_sha'], 'unchanged image')
            return dict(name='sim12_' + key, image_sha=key, kind='sim12', parent=r['name'],
                        country=r['country'], targets=targets, edge=edge, anchor=i,
                        mode=mode, quality=stats), buf


def paired(train):
    source = candidates(train)
    with ThreadPoolExecutor(max_workers=1) as worker:
        for first in source:
            second = next(source, None)
            pending = worker.submit(make, train, first)
            other = make(train, second) if second else None
            yield pending.result()
            if second:
                yield other


def run(train, out, count, preview=False):
    started = time.monotonic()
    seen = set()
    countries, modes = Counter(), Counter()
    if not preview:
        (out / 'images').mkdir()
    for n, result in enumerate(paired(train), 1):
        if not result:
            continue
        row, buf = result
        if row['image_sha'] in seen:
            continue
        seen.add(row['image_sha'])
        countries[row['country']] += 1
        modes[row['mode']] += 1
        if not preview:
            path = out / 'images' / (row['name'] + '.jpg')
            with path.open('xb') as stream:
                stream.write(buf)
            checked(path, row['image_sha'])
            with (out / 'partial.jsonl').open('a', encoding='utf8') as stream:
                stream.write(json.dumps(row, allow_nan=False) + '\n')
        if len(seen) % 200 == 0 or len(seen) == count:
            print(len(seen), n, round(time.monotonic()-started, 2), countries, modes, flush=True)
        if len(seen) == count:
            if not preview:
                (out / 'partial.jsonl').rename(out / 'rows.jsonl')
            return
    raise ValueError('insufficient eligible training images')


def verify(train, out, count):
    """Rejoin the final manifest to trusted train labels and inspect stored JPEGs."""
    parents = {r['name']: r for r in candidates(train)}
    countries, modes, sizes, categories = Counter(), Counter(), Counter(), Counter()
    names = set()
    total = 0
    corr, retention = [], []
    manifest = out / 'rows.jsonl'
    with manifest.open(encoding='utf8') as stream, ThreadPoolExecutor(max_workers=1) as worker:
        for line in stream:
            row = json.loads(line)
            r = parents.pop(row['parent'])
            key = row['image_sha']
            require(row['kind'] == 'sim12' and row['country'] == r['country']
                    and re.fullmatch('[0-9a-f]{64}', key) and key != r['image_sha']
                    and row['name'] == 'sim12_' + key and key not in names, 'identity')
            names.add(key)
            boxes = labels(train, r)
            require(row['targets'] == boxes, 'labels changed')
            i = row['anchor']
            eligible = {j: (edge, sl) for j, edge, sl in anchors(boxes, *r['size'])}
            edge, sl = eligible[i]
            require(edge == row['edge'], 'anchor size')
            source = checked(train / 'images/train' / (r['name'] + '.jpg'), r['image_sha'])
            original = worker.submit(cv2.imdecode, np.frombuffer(source, np.uint8), cv2.IMREAD_COLOR)
            data = checked(out / 'images' / (row['name'] + '.jpg'), key)
            im = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
            require(list(im.shape[1::-1]) == r['size'], 'shape')
            before = original.result()
            require(before.shape == im.shape, 'different dimensions')
            q = quality(before[sl], im[sl])
            require(q and all(abs(row['quality'][k] - v) < 1e-6 for k, v in q.items()),
                    'stored quality differs from image pair')
            corr.append(q['corr'])
            retention.append(q['contrast']/q['original'])
            total += len(boxes)
            countries[r['country']] += 1
            modes[row['mode']] += 1
            sizes[4 * int(edge // 4)] += 1
            label = (train / 'labels/train' / (r['name'] + '.txt')).read_bytes()
            categories[int(label.splitlines()[i].split()[0])] += 1
            if len(names) % 500 == 0:
                print('verified', len(names), flush=True)
    require(len(names) == count == len(list((out / 'images').iterdir())), 'image count')
    print(dict(n=count, boxes=total, countries=dict(countries), modes=dict(modes),
               sizes=dict(sizes), classes=dict(categories), min_corr=min(corr),
               min_retention=min(retention), sha=digest((out / 'rows.jsonl').read_bytes())))


if __name__ == '__main__':
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    parser = argparse.ArgumentParser()
    parser.add_argument('--count', type=int, default=2600)
    parser.add_argument('--preview', action='store_true')
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    require(args.count > 0 and not (args.preview and args.verify), 'invalid arguments')
    require(Path.cwd() == OUT and OUT.resolve() == OUT, 'wrong output directory')
    if args.verify:
        verify(TRAIN, OUT, args.count)
        raise SystemExit(0)
    require(not any((OUT / p).exists() or (OUT / p).is_symlink()
                    for p in ['partial.jsonl', 'rows.jsonl', 'images']), 'existing run')
    run(TRAIN, OUT, args.count, args.preview)
