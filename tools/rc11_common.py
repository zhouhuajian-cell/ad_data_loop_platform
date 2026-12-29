"""Read-only inputs and private output area for the RC11 RO ablation (Python 3.8)."""
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import sys

M = Path('/data/models/tsr_sign_global/runs')
R = M / 'rc11_ro_20261229' / 'pair'
D = M / 'rc10_1228'
P = Path('/data/tsr_p0_runs/ro-p1-890de4a3-20261229/RO-890de4a3-P1/delivery')
DATA = D / 'data1'
ARM = D / 'serial1/rc10m'
BASE = ARM / 'fit/fit/weights/best.pt'
POLICY = ARM / 'policy/policy.json'
PANELS = M / 'tsr-recovery-rc8-20261227/panels1'
PACKAGE = P / 'packages/82d679c2646c4ee7c5e2868f740b20e24f6bc26b88aa1c541768b2e5665f1c70'
WEIGHTS_SHA = '4178ea42ca6b7bb0a6ccbf054671657936e05f974269181a368fe3f059c81bb7'
POLICY_SHA = 'acb72cb2299682801dd7c2bb4cdca99b7327ed579dd32b878277e33c0cd7ff2e'
PANEL_SHA = 'e196099a0bddf4dc3ea5b1a84c87f5b9fa6c1307de25086040b4317c70261e40'
DATA_SHA = '22e8afda2f280d8d5848b9912ea0759bc73d186c771735c875f37a6d0ebc96a3'
SPLITS = ('native', 'external', 'site', 'calibration')
SOURCE = '890de4a3a0d44535826c9caf53492da4'


def check(ok, what):
    if not ok:
        raise ValueError(what)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verified(path, key):
    data = path.read_bytes()
    check(sha(data) == key, 'digest mismatch ' + str(path))
    return data


def digest(path):
    return sha(path.read_bytes())


def key(value):
    return sha(json.dumps(value, allow_nan=False, sort_keys=True, separators=(',', ':')).encode())


def save(path, value, progress=False):
    payload = json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True)
    if not progress and path.exists():
        check(path.is_file() and path.read_bytes()==(payload+'\n').encode('utf8'),
              'existing evidence differs '+str(path))
        return
    tmp = path.with_name('.' + path.name + '.' + str(os.getpid()) + '.tmp')
    with tmp.open('x', encoding='utf8', newline='\n') as stream:
        stream.write(payload + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    if progress:
        os.replace(str(tmp), str(path))
    else:
        os.link(str(tmp), str(path))
        tmp.unlink()


def isolate():
    check(R.is_dir() and R.resolve() == R and (R/'code') == Path(__file__).resolve().parent,
          'use isolated RC11 directory')
    os.umask(0o077)
    runtime = R/'runtime'
    for var in ('HOME', 'YOLO_CONFIG_DIR', 'HF_HOME', 'TORCH_HOME', 'TMPDIR',
                'XDG_CACHE_HOME', 'MPLCONFIGDIR', 'CUDA_CACHE_PATH', 'XDG_CONFIG_HOME'):
        directory = runtime / var.lower()
        directory.mkdir(exist_ok=True)
        os.environ[var] = str(directory)
    os.chdir(runtime)
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', YOLO_OFFLINE='true',
                      YOLO_AUTOINSTALL='false', OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='1',
                      CUBLAS_WORKSPACE_CONFIG=':4096:8', PYTHONDONTWRITEBYTECODE='1')
    sys.path[:0] = [str(M/p) for p in ('rc10_1228/src','tsr-recovery-rc8-20261227/pkg01',
        'tsr-single-rc9-20261227/src','v4-rc5-20261227','v4-rc3-20261226/rc4',
        'v4-rc3-20261226','tsr-first-stage-20261227','v3-ro-20261226')]


@contextlib.contextmanager
def lease():
    from tsr_training_guard import training_lease
    import torch
    import cv2
    cv2.setNumThreads(1)
    torch.set_num_threads(3)
    torch.set_num_interop_threads(1)
    check(torch.cuda.is_available() and torch.cuda.device_count() == 1, 'GPU unavailable')
    with training_lease():
        check(torch.cuda.mem_get_info()[0] >> 20 >= 9300, 'insufficient GPU headroom')
        torch.cuda.set_per_process_memory_fraction(.54)
        yield


def guard():
    import shutil
    import torch
    free = torch.cuda.mem_get_info()[0] >> 20
    peak = torch.cuda.max_memory_reserved() >> 20
    check(free > 3200 and peak < 6200 and shutil.disk_usage(R).free > 50 * 2**30, 'resource reserve')
    return {'free_mib': free, 'peak_mib': peak}


def read_train():
    stamp = json.loads(verified(DATA/'ready.json', DATA_SHA))
    rows = map(json.loads, verified(DATA/'rows.jsonl', stamp['rows']).splitlines())
    items = {r['name']: r for r in rows if r['split'] == 'train'}
    schedules = json.loads(verified(DATA/'plan.json', stamp['plan']))
    check(len(items) == 55413 and [len(s) for s in schedules] == [32768]*3, 'train snapshot')
    check(all(set(order) <= items.keys() for order in schedules), 'illegal source')
    return items, schedules


def read_panel(split):
    check(split in SPLITS, 'unknown split')
    stamp = json.loads(verified(PANELS/'panels.json', PANEL_SHA))
    return [json.loads(x) for x in verified(PANELS/(split+'.jsonl'), stamp['panels'][split]).splitlines()]


def read_real(row):
    name = row['name']
    check(row['split'] == 'train' and re.fullmatch('[a-z]+_[0-9a-f]{64}', name), 'unsafe train row')
    image = verified(DATA/'images/train'/(name+'.jpg'), row['image_sha'])
    data = verified(DATA/'labels/train'/(name+'.txt'), row['label_sha'])
    labels = [[float(v) for v in line.split()] for line in data.splitlines() if line.strip()]
    check(len(labels) == row['boxes'] and (not labels) == (row['kind']=='negative'), 'object count')
    for label in labels:
        check(len(label)==5 and label[0] in range(7) and all(0 < c <= 1.00001 for c in label[1:]),
              'bad real target '+name)
    return image, [v[1:] for v in labels]


def read_ro():
    from rc11_split_audit import STAMP
    tasks = json.loads(verified(P/'truth/tasks/frames.json', STAMP['tasks']))
    doc = json.loads(verified(PACKAGE/'manifest.json', STAMP['package']))
    selection = json.loads(verified(P/'selection.json', STAMP['selection']))
    links = {f['frame_id']:f for f in doc['frames']}
    check(len(doc['frames'])==1060 and list(links)==selection and
          set(links)=={t['frame_id'] for t in tasks}, 'P1 manifest')
    check(len(tasks) == 1060 and len({t['frame_id'] for t in tasks}) == 1060, 'P1 frame count')
    result = {}
    for task in sorted(tasks, key=lambda x:x['frame_id']):
        sid = task['frame_id']
        check(re.fullmatch('[0-9a-f]{64}', sid) and task['source_job'] == SOURCE, 'P1 provenance')
        record = json.loads(verified(PACKAGE/(sid+'.json'), links[sid]['json_sha256']))
        r = record['record']
        f = r['frame']
        check(record['training_eligible'] is False and record['labels_complete'] is False and
              record['label_status']=='synthetic_only' and f['country']=='RO' and
              r['image_sha256']==links[sid]['image_sha256'] and f['sha256']==f['frame_id']==sid and f['timestamp_ms']==task['timestamp_ms'] and
              f['camera']==task['camera'] and sha(f['path'].encode())==task['path_sha256'] and
              len(r['objects'])==len(record['objects'])==1 and r['quality']['passed'] is True,
              'P1 identity/eligibility changed '+sid)
        obj, exported = r['objects'][0], record['objects'][0]
        check(obj['bbox']==exported['bbox'] and obj['target_id']==exported['target_id'] and
              obj['material_sha256']==exported['material_sha256'] and exported['synthetic'] is True
              and obj['visual_check']['accepted'] is True, 'replacement mismatch')
        x1,y1,x2,y2 = obj['bbox']
        w,h = f['width'],f['height']
        check((w,h)==(task['width'],task['height']) and 0<=x1<x2<=w and 0<=y1<y2<=h, 'bbox')
        name = 'sim_'+sid
        result[name] = dict(name=name, sha=sid, image_sha=r['image_sha256'], size=[w,h], kind='sim',
            country='RO', boxes=1, semantics=False, shape=obj['shape'], target=obj['target_id'],
            bbox=[(x1+x2)/(2*w),(y1+y2)/(2*h),(x2-x1)/w,(y2-y1)/h], material=obj['material_sha256'])
    check(len({x['image_sha'] for x in result.values()})==1060, 'duplicate simulation')
    return result


def check_exclusion(real, simulated):
    from rc11_split_audit import STAMP
    protected = set(json.loads(verified(P.parents[1]/'suppress-samples.json', STAMP['blind_digest_list'])))
    check(len(protected)==600, 'blind exclusions')
    for split in SPLITS:
        for r in read_panel(split):
            protected.update(r.get(k) for k in ('sha','source_sha','pixel_sha') if r.get(k))
    def ids(data):
        return {r[k] for r in data.values() for k in ('sha','image_sha')}
    check(not (ids(real) & protected or ids(simulated) & protected or ids(real) & ids(simulated)),
          'protected or duplicated source')
    return len(protected)
