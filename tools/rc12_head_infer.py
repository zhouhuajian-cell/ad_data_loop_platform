"""Offline CPU-only replay of archived RC1 detector boxes, no production imports."""
import io
import re
import sys
import hashlib
import json
import os
from pathlib import Path
import time

from PIL import Image

if __package__:
    from .rc12_semantic_score import (ARCHIVE, RELEASE, TAXONOMY, MISS, check, digest, read,
                                      confusion, measures, xml_mapper, iou)
else:
    from rc12_semantic_score import (ARCHIVE, RELEASE, TAXONOMY, MISS, check, digest, read,
                                     confusion, measures, xml_mapper, iou)


OUT = Path('/data/models/tsr_sign_global/runs/rc12_small_20261229/neg/heads')
ROOT = Path(ARCHIVE)
SCOPE = ('AT', 'BR', 'CN', 'CZ', 'DE', 'ID', 'RU', 'TH')
LIMIT = 8
ENGINE_SHA = '537af7382a76ae35bc962b19a0ebbc5b020c5d44fedcde266224ccd6b544e90b'


def choose(cc, frames, detections):
    """One strongest detection per frame, ordered by frozen frame SHA. No class filtering."""
    check(cc in SCOPE, 'unsupported country or single batch')
    chosen = []
    for key in sorted(frames):
        check(len(key) == 64 and all(c in '0123456789abcdef' for c in key), 'invalid frame')
        if not detections[key]:
            continue
        hit = max(detections[key], key=lambda h: h['score'])
        check(hit['country'] == cc and hit['tsr_release'] == RELEASE, 'route mismatch')
        chosen.append(dict(frame_id=key, box=hit['box'], score=hit['score']))
        if len(chosen) == LIMIT:
            break
    return chosen


def crop(cc, item):
    data = read(ROOT / cc / (item['frame_id'] + '.jpg'), item['frame_id'])
    with Image.open(io.BytesIO(data)) as im:
        x, y, r, d = item['box']
        pad = max(r-x, d-y)*.14
        return im.convert('RGB').crop((max(0, int(x-pad)), max(0, int(y-pad)),
                                       min(im.width, int(r+pad)), min(im.height, int(d+pad))))


def load_models(manifest):
    import torch
    from transformers import AutoImageProcessor, AutoModel, SiglipVisionModel
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    for path, sha in manifest['backbone_hashes'].items():
        hasher = hashlib.sha256()
        with open(path, 'rb') as stream:
            for block in iter(lambda: stream.read(1048576), b''):
                hasher.update(block)
        check(hasher.hexdigest() == sha, 'feature model changed')
    print('backbone hashes verified', flush=True)
    sig, dino = manifest['backbones']
    proc = [AutoImageProcessor.from_pretrained(path, local_files_only=True) for path in (sig, dino)]
    models = [cls.from_pretrained(path, local_files_only=True, use_safetensors=True).cpu().eval()
              for cls, path in [(SiglipVisionModel, sig), (AutoModel, dino)]]
    return proc, models


def features(images, proc, models):
    import torch
    from torch.nn.functional import normalize
    sig, dino = [m(**p(images=images, return_tensors='pt')) for p, m in zip(proc, models)]
    z = dino.last_hidden_state
    first = normalize(sig.pooler_output.float(), dim=1)
    second = normalize(torch.cat([z[:, 0], z[:, 1:].mean(1)], dim=1), dim=1)
    return normalize(torch.cat([.75*first, .66*second], dim=1), dim=1)


def classify(z, head):
    import torch
    import torch.nn.functional as F
    a, b = head['m1'], head['m2']
    def layer(x, key):
        return F.linear(x, a[key+'.weight'], a[key+'.bias'])
    proj = F.layer_norm(layer(z, 'proj.0'), (512,), a['proj.1.weight'], a['proj.1.bias'])
    residual = layer(F.gelu(proj), 'cls') + layer(z, 'skip')
    cosine = 18*(z @ F.normalize(b['w'], dim=-1).T) + b['b']
    logits = .48*residual + .37*cosine + .15*(z @ head['protos'].float().T)*14
    probs = torch.softmax(logits/head['temp'], dim=1)[0]
    check(torch.isfinite(probs).all().item(), 'invalid head output')
    idx = int(probs.argmax())
    return head['labels'][idx], float(probs[idx]), dict(zip(head['labels'], probs.tolist()))


def plan(frames, archived, mapper):
    from xml.etree.ElementTree import fromstring
    jobs, missed = [], []
    for cc in SCOPE:
        for key, frame in frames[cc].items():
            check(re.fullmatch('[a-f0-9]{64}', key), 'frame identifier')
            xml = read(ROOT / cc / (key + '.xml'), frame['xml'])
            attrs = [o.attrib for o in fromstring(xml).findall('.//TrafficSign/Object')
                     if o.get('labelType', 'POS') == 'POS' and o.get('isVirtualScene', 'false') != 'true']
            check(attrs == frame['objects'], 'XML changed')
            gt = []
            for obj in attrs:
                box = [float(obj['edgePts'+k]) for k in ('00X', '00Y', '01X', '01Y')]
                if min(box[2]-box[0], box[3]-box[1]) >= 8:
                    gt.append((box, mapper(obj)))
            used = set()
            for idx, hit in sorted(enumerate(archived[cc][key]), key=lambda pair: -pair[1]['score']):
                check(hit['country'] == cc and hit['tsr_release'] == RELEASE, 'route mismatch')
                ov, j = max(((iou(box, hit['box']), i) for i, (box, _) in enumerate(gt) if i not in used),
                            default=(0, None))
                true, target = None, None
                if ov >= .5:
                    used.add(j)
                    target, true = gt[j]
                jobs.append(dict(country=cc, frame_id=key, path=frame['path'], index=idx, box=hit['box'],
                                 score=hit['score'], gt_code=true, gt_box=target,
                                 matched_iou=ov if true else None, archive_code=hit['fine_code']))
            for i, (box, label) in enumerate(gt):
                if i not in used:
                    missed.append(dict(country=cc, frame_id=key, path=frame['path'], gt_box=box, gt_code=label))
    jobs.sort(key=lambda r:(r['gt_code'] is None, r['frame_id'], r['index']))
    check(len(jobs) == 979 and sum(r['gt_code'] is not None for r in jobs) == 859 and len(missed) == 662,
          'unexpected full scope')
    return jobs, missed


def summarize(rows, missed, codes):
    from collections import Counter
    results = {}
    for scope in list(SCOPE) + ['pooled_8']:
        subset = [r for r in rows if scope in ('pooled_8', r['country'])]
        missing = [r for r in missed if scope in ('pooled_8', r['country'])]
        variants = {}
        for name in ('fine_code', 'archive_code'):
            matrix = Counter((r['gt_code'] or MISS, r[name]) for r in subset)
            matrix.update((r['gt_code'], MISS) for r in missing)
            variants[name] = dict(matched=measures(matrix, codes, True),
                                  end_to_end_targets=measures(matrix, codes-{'Other'}, False),
                                  cells=[[a, b, n] for (a, b), n in sorted(matrix.items())])
        results[scope] = dict(count=len(subset),
                              archive_agree=sum(r['fine_code'] == r['archive_code'] for r in subset), **variants)
    return results


def full(proc, models, heads, manifest, codes, frames, archived, start):
    ordered = [r['code'] for r in json.loads(read(OUT / 'rc12_36.json', ENGINE_SHA))['classes']]
    check(set(ordered) == codes | {'Hard_recog'} and len(ordered) == 36, 'taxonomy mismatch')
    jobs, missed = plan(frames, archived, xml_mapper(manifest, ROOT))
    path = Path('full.jsonl')
    with Path('missed.json').open('x') as stream:
        json.dump(missed, stream)
    output = []
    with path.open('x') as stream:
        for offset in range(0, len(jobs), 2):
            batch = jobs[offset:offset+2]
            z = features([crop(row['country'], row) for row in batch], proc, models)
            for i, row in enumerate(batch):
                code, prob, scores = classify(z[i:i+1], heads[row['country']])
                record = dict(row, fine_code=code, fine_score=prob, scores={c: scores.get(c) for c in ordered})
                output.append(record)
                stream.write(json.dumps(record, allow_nan=False)+'\n')
            stream.flush()
            if offset % 20 == 0 or len(output) == len(jobs):
                print('classified', len(output), round(time.monotonic()-start, 2), flush=True)
    check(output == [json.loads(line) for line in path.read_bytes().splitlines()], 'output changed')
    result = summarize(output, missed, codes)
    with Path('full-summary.json').open('x') as stream:
        json.dump(dict(results=result, seconds=time.monotonic()-start, release=RELEASE,
                       output_sha256=digest(path.read_bytes()), unsupported='Hard_recog'), stream, indent=2)
    print('complete', result['pooled_8']['fine_code']['matched'], flush=True)


def verify_scores(row, labels, codes):
    scores = row['scores']
    check(scores.keys() == codes | {'Hard_recog'}, 'wrong engineering enumeration')
    available = {k: value for k, value in scores.items() if value is not None}
    check(available.keys() == set(labels) and 'Hard_recog' not in available, 'unsupported class score')
    check(all(type(v) in (int, float) and 0 <= v <= 1 for v in available.values())
          and abs(sum(available.values()) - 1.) < 1e-5, 'probability sum')
    best = max(labels, key=available.get)
    check(row['fine_code'] == best and row['fine_score'] == available[best], 'Top-1 mismatch')


def evaluate_class(entry, matrix, countries, routes):
    code = entry['code']
    heads = [cc for cc in countries if code in routes[cc]['labels']]
    result = dict(entry, heads=heads)
    if code == 'Hard_recog':
        check(entry['model_id'] is None and not heads, 'unexpected Hard_recog head')
        return dict(result, status='unverified', matched=None, end_to_end=None)
    end = measures(matrix, {code})
    return dict(result, status='unsupported' if not heads else ('no_gt' if not end['gt'] else 'observed'),
                matched=measures(matrix, {code}, True), end_to_end=end)


def verify():
    from collections import Counter
    check(Path.cwd() == OUT, 'unexpected verification location')
    snap = ROOT / 'snapshot' / RELEASE
    manifest = json.loads(read(snap / 'manifest.json', RELEASE))
    taxonomy = json.loads(read(snap / 'taxonomy.json', TAXONOMY))
    codes = {c['code']: c['id'] for c in taxonomy['classes']}
    mapping = json.loads(read(OUT / 'rc12_36.json', ENGINE_SHA))
    entries = mapping['classes']
    check(len(entries) == len({c['source_id'] for c in entries}) == 36 and
          {c['code']: c['model_id'] for c in entries} == dict(codes, Hard_recog=None), 'code mapping')
    frames, archived = {}, {}
    for cc in SCOPE:
        data = json.loads(read(ROOT / cc / 'set.json'))
        frames[cc] = {f['sha']: f for f in data}
        archived[cc] = json.loads(read(ROOT / cc / (RELEASE + '.json')))
        check(len(frames[cc]) == 48 and frames[cc].keys() == archived[cc].keys(), cc + ' frame set')
    jobs, missed = plan(frames, archived, xml_mapper(manifest, ROOT))
    check(missed == json.loads(read(OUT / 'missed.json')), 'unmatched annotation mismatch')
    summary = json.loads(read(OUT / 'full-summary.json'))
    rows = [json.loads(line) for line in read(OUT / 'full.jsonl', summary['output_sha256']).splitlines()]
    check(len(rows) == len(jobs) and summary['release'] == RELEASE, 'missing rows or release mismatch')
    for row, job in zip(rows, jobs):
        check(all(row[k] == v for k, v in job.items()), 'candidate binding mismatch')
        verify_scores(row, manifest['routes'][row['country']]['labels'], set(codes))
    results = summarize(rows, missed, set(codes))
    check(summary['results'] == results, 'confusion mismatch')
    stats = {}
    for scope, entry in results.items():
        countries = list(SCOPE) if scope == 'pooled_8' else [scope]
        matrix = Counter({(a, b): n for a, b, n in entry['fine_code']['cells']})
        stats[scope] = [evaluate_class(c, matrix, countries, manifest['routes']) for c in entries]
    delta = [{k: r[k] for k in ('country', 'frame_id', 'index', 'gt_code', 'fine_code', 'archive_code')}
             for r in rows if r['fine_code'] != r['archive_code']]
    replay = dict(release=RELEASE, version=mapping['version'], enumeration_sha256=ENGINE_SHA,
                  input_sha256=summary['output_sha256'], frames=sum(map(len, frames.values())),
                  count=len(rows), missed=len(missed), differences=delta, classes=stats)
    with (OUT / 'engineering.json').open('x') as f:
        json.dump(replay, f, indent=2, ensure_ascii=False, allow_nan=False)
    check(json.loads(read(OUT / 'engineering.json')) == replay, 'engineering report mismatch')
    pooled = results['pooled_8']['fine_code']
    print('verified', len(rows), len(delta), pooled['matched'], pooled['end_to_end_targets'])


def main():
    import torch
    check(Path.cwd() == OUT and not Path('/dev/nvidia0').exists() and
          len(os.sched_getaffinity(0)) <= 4 and os.getenv('HF_HUB_OFFLINE') == '1', 'isolation required')
    start = time.monotonic()
    snap = ROOT / 'snapshot' / RELEASE
    manifest = json.loads(read(snap / 'manifest.json', RELEASE))
    codes = {c['code'] for c in json.loads(read(snap / 'taxonomy.json', TAXONOMY))['classes']}
    items, heads, frames, archived = {}, {}, {}, {}
    for cc in SCOPE:
        frames[cc] = {f['sha']: f for f in json.loads(read(ROOT / cc / 'set.json'))}
        archived[cc] = json.loads(read(ROOT / cc / (RELEASE + '.json')))
        items[cc] = choose(cc, frames[cc], archived[cc])
        route = manifest['routes'][cc]
        ck = route['head']
        head = torch.load(io.BytesIO(read(snap / ck['file'], ck['sha256'])),
                          map_location='cpu', weights_only=True)
        check(head['country'] == cc and list(head['labels']) == route['labels'] and
              head['d_in'] == 1920 and [head['siglip_path'], head['dino_path']] == manifest['backbones']
              and 0 < head['temp'] < 100, cc + ' head mismatch')
        heads[cc] = head
    print('verified heads', list(heads), flush=True)
    proc, models = load_models(manifest)
    if '--full' in sys.argv:
        with torch.inference_mode():
            return full(proc, models, heads, manifest, codes, frames, archived, start)
    output = []
    with torch.inference_mode(), Path('predictions.jsonl').open('x') as out:
        for rank in range(LIMIT):
            for cc in SCOPE:
                item = items[cc][rank]
                z = features([crop(cc, item)], proc, models)
                code, prob, _ = classify(z, heads[cc])
                row = dict(item, country=cc, fine_code=code, fine_score=prob)
                out.write(json.dumps(row)+'\n')
                out.flush()
                output.append(row)
                print(len(output), cc, code, round(prob, 3), round(time.monotonic()-start, 1), flush=True)
    result = evaluate(output, manifest, codes, frames, archived)
    result.update(seconds=round(time.monotonic()-start, 2), release=RELEASE, torch=torch.__version__)
    with Path('summary.json').open('x') as f:
        json.dump(result, f, indent=2)
    print('complete', result['matched'], flush=True)


def evaluate(output, manifest, codes, frames, archived):
    from collections import Counter
    from xml.etree.ElementTree import fromstring
    mapper = xml_mapper(manifest, ROOT)
    groups = {cc: Counter() for cc in SCOPE}
    same = 0
    for row in output:
        cc, key = row['country'], row['frame_id']
        frame = frames[cc][key]
        doc = fromstring(read(ROOT / cc / (key + '.xml'), frame['xml']))
        gt = []
        for obj in doc.findall('.//TrafficSign/Object'):
            if obj.get('labelType', 'POS') != 'POS' or obj.get('isVirtualScene', 'false') == 'true':
                continue
            box = [float(obj.attrib['edgePts'+k]) for k in ('00X', '00Y', '01X', '01Y')]
            if min(box[2]-box[0], box[3]-box[1]) >= 8:
                gt.append((box, mapper(obj.attrib)))
        matrix = confusion(gt, [row])
        groups[cc].update({k: v for k, v in matrix.items() if k[1] in codes})
        hit = max(archived[cc][key], key=lambda h: h['score'])
        same += hit['fine_code'] == row['fine_code']
    matrix = sum(groups.values(), Counter())
    return dict(count=len(output), archive_agree=same, matched=measures(matrix, codes, True),
                matched_targets=measures(matrix, codes-{'Other'}, True),
                cells={cc: [[a,b,n] for (a,b),n in m.items()] for cc,m in groups.items()})


if __name__ == '__main__':
    check(sys.argv[1:] in ([], ['--full'], ['--verify']), 'choose --full or --verify')
    if sys.argv[1:] == ['--verify']:
        verify()
    else:
        main()
