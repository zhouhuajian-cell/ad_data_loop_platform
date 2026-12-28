"""Stream only this RC10M task and verified JPEG previews to the local operator via SSH."""
import base64
import concurrent.futures
import hashlib
import json
import re
import sys
from pathlib import Path

TASK = '890de4a3a0d44535826c9caf53492da4'
ROOT = Path('/data/avsynth/state/frame_screen') / TASK
SOURCE = Path('/mnt/logs_new/018_LYNK01-001/overseas/Europe/RO/20260916/Vin_device_2M')


def read(path):
    return json.loads(path.read_bytes())


def emit(kind, data):
    print(json.dumps([kind, data], ensure_ascii=True, separators=(',', ':')), flush=True)


def verify(row):
    path = Path(row['path'])
    sha = row['sha256']
    result = dict(sha=sha)
    try:
        folder = path.relative_to(SOURCE).parts[0]
        if not re.fullmatch('0916-[0-9]+', folder) or path.parents[1].name != 'cam_st_x2f_front':
            return dict(result, error='excluded_directory')
        if SOURCE not in path.resolve(strict=True).parents or path.suffix.lower() not in ('.jpg','.jpeg'):
            return dict(result, error='invalid_source')
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != sha:
            return dict(result, error='content_changed')
        frame = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
        if frame is None or list(frame.shape[:2]) != [row['height'],row['width']]:
            return dict(result, error='decode_or_size')
        thumb = cv2.resize(frame,(640,360),interpolation=cv2.INTER_AREA)
        ok, encoded = cv2.imencode('.jpg',thumb,[cv2.IMWRITE_JPEG_QUALITY,76])
        if not ok:
            return dict(result,error='encode')
        return dict(result,jpeg=base64.b64encode(encoded).decode('ascii'))
    except Exception as exc:
        return dict(result,error=type(exc).__name__)


def main():
    cfg=read(ROOT/'config.json')
    state=read(ROOT/'status.json')
    if cfg['country']!='RO' or Path(cfg['source_root'])!=SOURCE or state['id']!=TASK:
        raise ValueError('unexpected task')
    rows=read(ROOT/'rows.json')
    excluded=read(ROOT/'excluded.json')
    sim=read(Path('/tmp/prescreen_'+TASK[:10]+'.json'))
    if sim['model']!=cfg['detector'] or sim['country']!='RO' or sim['task']!=TASK[:10]:
        raise ValueError('unexpected simulation source')
    if state['state']=='review' and (len(rows)!=state['matched'] or not sim['finished']):
        raise ValueError('incomplete results')
    done=set(json.loads(sys.stdin.readline()))
    emit('config',cfg)
    emit('status',state)
    emit('excluded',excluded)
    emit('rows',rows)
    emit('sim',sim)
    work=[row for row in rows if row['sha256'] not in done and row['sha256'] not in excluded]
    emit('count',len(work))
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        for result in pool.map(verify,work):
            emit('image',result)
    emit('end',len(rows))


if __name__=='__main__':
    import cv2
    import numpy as np
    cv2.setNumThreads(1)
    main()
