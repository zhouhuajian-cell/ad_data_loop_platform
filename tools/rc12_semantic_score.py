"""Audit historical RC1 taxonomy only. No detector, head loading or inference."""
import ast
from collections import Counter
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import xml.etree.ElementTree as ET


RELEASE = '35e2c834fce4c0abb45049b5f1346158105358671726b1da7823db789e85bafa'
FREEZE = '7da506abf758f3d9cf43196eaf301de4c7c1ca10d599d5edc6caf329ff222a95'
TAXONOMY = '117c09e97a5f46eb0f19f2448f27e926c151b4b28b4decf34a84f9c162f0ff06'
REFERENCE = 'f6095bc777ad239ace441144ede8138b81ddeea8f348254f8d731870f665738e'
ARCHIVE = '/opt/ue5_releases/tsr9-g8do9j6_'
COUNTRIES = 'AT BR CN CZ DE ID RU SK TH'.split()
MISS = '__unmatched__'


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def iou(a, b):
    area = lambda r: (r[2] - r[0]) * (r[3] - r[1])
    overlap = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    return overlap / (area(a) + area(b) - overlap)


def confusion(gt, hits):
    """Class-agnostic, one-to-one matching with the RC1 score order and tie break."""
    cells = Counter()
    used = set()
    for hit in sorted(hits, key=lambda x: -x['score']):
        ov, idx = max(((iou(box, hit['box']), j) for j, (box, _) in enumerate(gt)
                       if j not in used), default=(0, None))
        if ov >= .5:
            used.add(idx)
            true = gt[idx][1]
        else:
            true = MISS
        cells[true, hit['fine_code']] += 1
    for j, (_, true) in enumerate(gt):
        if j not in used:
            cells[true, MISS] += 1
    return cells


def read(path, expected=None):
    path = Path(path).absolute()
    check(path.resolve(strict=True) == path and path.is_file(), 'redirected evidence')
    data = path.read_bytes()
    if expected:
        check(digest(data) == expected, 'digest mismatch ' + path.name)
    return data


def xml_mapper(manifest, root=Path(".")):
    # Extract only the reviewed pure XML function from the pinned archive.
    name = 'train_per_country_heads.py'
    code = read(root / name, manifest['code'][name]).decode()
    fn, = (f for f in ast.parse(code).body if getattr(f, 'name', None) == 'map_xml_object_to_class')
    source = ast.get_source_segment(code, fn)
    check(digest(source.encode()) == '8389947d7d1fb2790af50ce5a47899b7a5b4bc18c98298461c2899f4034ac852',
          'unreviewed mapper')
    ns = {'__builtins__': {'str': str}}
    exec(source, ns)
    return ns[fn.name]


def collect():
    check(str(Path.cwd()) == ARCHIVE, 'archive required')
    snap = Path('snapshot') / RELEASE
    manifest = json.loads(read(snap / 'manifest.json', RELEASE))
    taxonomy = json.loads(read(snap / 'taxonomy.json', TAXONOMY))
    codes = {c['code']: c['id'] for c in taxonomy['classes']}
    mapper = xml_mapper(manifest)
    freeze, seen, records = sha256(), set(), {}
    for cc in COUNTRIES:
        route = manifest['routes'][cc]
        labels = route['labels']
        check(set(labels) <= codes.keys(), cc + ' head labels')
        folder = Path(cc)
        data = read(folder / 'set.json')
        freeze.update(data)
        frames = json.loads(data)
        raw = read(folder / (RELEASE + '.json'))
        pred = json.loads(raw)
        check(len(frames) == len(pred) == 48 and {f['sha'] for f in frames} == pred.keys(), cc + ' frames')
        matrix = Counter()
        for frame in frames:
            key = frame['sha']
            check(re.fullmatch('[a-f0-9]{64}', key) and key not in seen, 'invalid or duplicate frame')
            seen.add(key)
            read(folder / (key + '.jpg'), key)
            doc = ET.fromstring(read(folder / (key + '.xml'), frame['xml']))
            attrs = [o.attrib for o in doc.findall('.//TrafficSign/Object')
                     if o.get('labelType', 'POS') == 'POS' and o.get('isVirtualScene', 'false') != 'true']
            check(attrs == frame['objects'], 'XML mismatch')
            gt = []
            for attr in attrs:
                box = [float(attr['edgePts' + k]) for k in ('00X', '00Y', '01X', '01Y')]
                if min(box[2]-box[0], box[3]-box[1]) >= 8:
                    code = mapper(attr)
                    check(code in codes, 'unknown XML class')
                    gt.append((box, code))
            hits = pred[key]
            check(all(h['country'] == cc and h['tsr_release'] == RELEASE and
                      h['source'] == 'detectors/' + route['detector'] + '.pt' and
                      h['fine_code'] in labels and h['fine_id'] == codes[h['fine_code']]
                      and .35 <= h['score'] <= 1 for h in hits), cc + ' prediction mismatch')
            matrix.update(confusion(gt, hits))
        records[cc] = dict(head=route['head']['sha256'], labels=labels, pred_sha256=digest(raw),
                           cells=[[a, b, n] for (a, b), n in sorted(matrix.items())])
    check(freeze.hexdigest() == FREEZE, 'wrong frozen input')
    return records


def measures(matrix, codes, matched=False):
    codes = set(codes)
    gt = predicted = tp = 0
    for (a, b), n in matrix.items():
        if matched and MISS in (a, b):
            continue
        gt += n * (a in codes)
        predicted += n * (b in codes)
        tp += n * (a == b and a in codes)
    return dict(gt=gt, predicted=predicted, tp=tp, fp=predicted-tp, fn=gt-tp,
                p=tp/predicted if predicted else None, r=tp/gt if gt else None)

def report(records, taxonomy, reference):
    classes = taxonomy['classes']
    codes = {c['code'] for c in classes}
    targets = codes - {'Other'}
    check(len(targets) == 34 and set(records) == set(COUNTRIES), 'RC1 coverage mismatch')
    check(reference['release'] == RELEASE and reference['frozen_sha256'] == FREEZE, 'reference mismatch')
    summary, detailed, groups, matrices = {}, [], {}, {}
    for cc in COUNTRIES:
        ref = reference['countries'][cc]
        group = ref['split']
        groups.setdefault(group, []).append(cc)
        matrix = Counter({(a, b): n for a, b, n in records[cc]['cells']})
        matrices[cc] = matrix
        matched = measures(matrix, codes, True)
        fine = ref['fine']
        check(matched['gt'] == fine['matched'] and matched['p'] == fine['top1'] and
              all(measures(matrix, targets)[k] == v for k, v in fine['end_to_end'].items()),
              cc + ' historical totals differ')
    check(groups == {'external': ['AT', 'CN', 'CZ', 'DE'],
                     'development_holdout': ['BR', 'ID', 'RU', 'TH'],
                     'single_batch': ['SK']}, 'unexpected source split')
    groups['pooled_8'] = groups['external'] + groups['development_holdout']
    scopes = {cc: [cc] for cc in COUNTRIES}
    scopes.update({k: v for k, v in groups.items() if len(v) > 1})
    for scope, countries in scopes.items():
        matrix = sum((matrices[cc] for cc in countries), Counter())
        split = reference['countries'][scope]['split'] if scope in COUNTRIES else scope
        stat = dict(countries=countries, split=split, frames=48*len(countries),
                    matched_including_other=measures(matrix, codes, True),
                    matched_targets=measures(matrix, targets, True),
                    end_to_end_targets=measures(matrix, targets))
        for c in classes:
            code = c['code']
            heads = [cc for cc in countries if code in records[cc]['labels']]
            e2e = measures(matrix, [code])
            paired = measures(matrix, [code], True)
            detailed.append(dict(scope=scope, split=split, id=c['id'], code=code, name=c['cn_name'],
                                 head_count=len(heads), head_countries=' '.join(heads),
                                 no_head=not heads, no_gt=not e2e['gt'], no_prediction=not e2e['predicted'],
                                 **e2e, **{'matched_' + k: v for k, v in paired.items()}))
        subset = [row for row in detailed if row['scope'] == scope and row['code'] != 'Other']
        stat.update(targets_with_head=sum(not r['no_head'] for r in subset),
                    targets_with_gt=sum(not r['no_gt'] for r in subset),
                    targets_with_tp=sum(r['tp'] > 0 for r in subset),
                    missing_gt=[r['code'] for r in subset if r['no_gt']],
                    missing_head=[r['code'] for r in subset if r['no_head']])
        summary[scope] = stat
    return summary, detailed


def local(path):
    import ctypes
    path = path.absolute()
    check(os.name == 'nt' and path.drive.lower() == 'c:' and
          ctypes.windll.kernel32.GetDriveTypeW(path.anchor) == 3, 'local fixed C: required')
    for p in reversed((path, *path.parents)):
        if os.path.lexists(p):
            check(not p.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT, 'redirected path')
    check(path.resolve() == path, 'redirected path')
    return path


def main():
    desktop = Path.home() / 'Desktop/ue5_synth'
    taxonomy = json.loads(read(local(desktop / 'configs/tsr/taxonomy_35.json'), TAXONOMY))
    reference = json.loads(read(local(desktop / 'docs/tsr_country_rc1_results.json'), REFERENCE))
    folder = local(Path.home() / 'ADLoop/rc11-private/rc12/semantic-audit')
    # The server returns aggregate cells only. No archive paths from XML or set.json are opened.
    command = ('cd ' + ARCHIVE +
               ' && taskset -c 0 bwrap --ro-bind / / --dev /dev --proc /proc --unshare-net'
               ' --setenv CUDA_VISIBLE_DEVICES none --setenv PYTHONUTF8 1 python3 -B - --collect')
    records = json.loads(subprocess.check_output(
        ['ssh', '-o', 'BatchMode=yes', 'root@10.2.248.34', command],
        input=read(local(Path(__file__))), timeout=120))
    summary, details = report(records, taxonomy, reference)
    folder.mkdir(exist_ok=True)
    for name, data in [('summary', dict(release=RELEASE, frozen_sha256=FREEZE, archive=ARCHIVE,
                                        taxonomy_sha256=TAXONOMY, reference_sha256=REFERENCE,
                                        scope='RC1 historical 34+Other, no 36-class acceptance',
                                        results=summary)), ('confusion', records)]:
        with (folder / (name + '.json')).open('x', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False, allow_nan=False)
    with (folder / 'classes.csv').open('x', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(details[0]))
        writer.writeheader()
        writer.writerows(details)
    print(folder, len(details), summary['pooled_8'])


if __name__ == '__main__':
    if sys.argv[1:] == ['--collect']:
        print(json.dumps(collect()))
    else:
        main()
