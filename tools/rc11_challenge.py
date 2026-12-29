"""Fixed 2M challenge set. No predictions or inherited labels. Mounted data is read-only."""
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import random

from PIL import Image

from rc11_split_audit import (BASE, DATA, PANELS, P1, STAMP, checked, check, digest, timestamp)

R = BASE/'rc11_ro_20261229/evaluation'
FLEET = BASE/'tsr-fleet-eval-20261227/photos/sample1'
RAW = Path('/mnt/logs_new/018_LYNK01-001/overseas/Europe')
RESERVE = 'cb7fe7e87e4991499834e5f9b1d57b0a34ec5058f2ce88112f0d517a4b9ee820'
FLEET_PIN = '81684c5d956c5653333e259f9d50cf4914980e399fc1b10df7a0f12e57edc5e9'
SEED = 2026122911
DAYS = dict(RO=['20260915','20260917','20260918','20260919','20260921','20260929'],
            AT=['20260904','20260905','20260907','20261002','20261003','20261031'],
            SK=['20260907','20260908','20260909','20260910'],
            CZ=['2026/20260727','2026/20260728','2026/20260729'])
LIMIT = {cc:48 if cc=='RO' else 18 for cc in 'RO AT SK CZ BR DE TH RU ID'.split()}


def check_mounts():
    for mount in ('/mnt/logs_new','/mnt/done_data_new','/mnt/to_label_new'):
        flags = subprocess.check_output(['findmnt','-n','-T',mount,'-o','VFS-OPTIONS']).decode().split(',')
        check('ro' in flags, 'read-only namespace required')
    check(Path.cwd()==R and R.resolve()==R and
          subprocess.check_output(['findmnt','-n','-T',str(R),'-o','SOURCE']).decode().startswith('/dev/nvme'),
          'local only')


def group(path):
    return digest(re.sub(r'_[0-9]+$','',path.stem.lower()).encode())


def lines(path):
    return map(json.loads,path.read_bytes().splitlines())


def blocked():
    times = defaultdict(list)
    seen = set(checked(P1/'suppress-samples.json',STAMP['blind_digest_list']))
    source_ids = set()
    def take(r):
        for k in ('image_sha','sha','source_sha','pixel_sha','pixel','packet'):
            if r.get(k):
                seen.add(r[k])
        src = Path(r.get('source',''))
        if src.suffix.lower()=='.jpg':
            source_ids.add(src.parent.name.lower())
        elif src.suffix.lower()=='.vin':
            source_ids.add(src.stem.lower())
        t = timestamp(r)
        if r.get('country') and t is not None:
            times[r['country']].append(t)
    meta = checked(DATA/'ready.json',STAMP['ready'])
    for r in checked(DATA/'rows.jsonl',meta['rows'],lines=True):
        take(r)
    for r in lines(PANELS.parent/'gt02/ledger.jsonl'):
        take(r)
    for name,pin in checked(PANELS/'panels.json',STAMP['panels'])['panels'].items():
        for r in checked(PANELS/(name+'.jsonl'),pin,lines=True):
            take(r)
    for c in LIMIT:
        path = BASE/'tsr-first-stage-20261227/pool-1'/c/'sources.jsonl'
        if path.is_file():
            for r in lines(path):
                take(r)
    for r in lines(PANELS.parent/'negcal1/negative.jsonl'):
        take(r)
    capture = checked(FLEET/'captured.json',FLEET_PIN)
    all_fleet = {}
    for c in LIMIT:
        rows = list(checked(FLEET/c/'raw.jsonl',capture['counts'][c]['checked'],lines=True))
        all_fleet[c] = {v['index']:v for v in rows}
        if c in DAYS:
            for row in rows:
                take(row)
    eu = sorted(t for c in ['AT','SK','RO','DE','CZ'] for t in times[c])
    for c in DAYS:
        times[c] = eu
    for c in times:
        times[c] = sorted(set(times[c]))
    return times,seen,source_ids,all_fleet


def nearest(seq,t):
    i = bisect_left(seq,t)
    return min((abs(t-v) for v in seq[max(0,i-1):i+1]),default=10**10)


def interleave(groups,rng):
    groups = list(groups.values())
    for part in groups:
        rng.shuffle(part)
    while groups:
        rng.shuffle(groups)
        for part in groups:
            yield part.pop()
        groups = [p for p in groups if p]


def eu_segments(cc,blocked_ids,rng):
    groups = defaultdict(list)
    for date in DAYS[cc]:
        root = RAW/cc/date
        if not root.is_dir():
            continue
        cameras = []
        for level in sorted(root.iterdir()):
            if level.name.lower()!='vin_device_2m' or level.is_symlink():
                continue
            for session in sorted(level.iterdir()):
                if not session.is_dir() or session.is_symlink():
                    continue
                if session.name=='cam_st_x2f_front':
                    cameras.append(session)
                if not re.fullmatch(r'[0-9]{4}-[0-9]+(?:_2[Mm])?',session.name):
                    continue
                for raw in sorted(session.iterdir()):
                    cam = raw/'cam_st_x2f_front'
                    if raw.name.lower()=='vin_device_2m' and cam.is_dir() and not cam.is_symlink():
                        cameras.append(cam)
        for cam in cameras:
            for clip in sorted(cam.iterdir()):
                if ('2M' in clip.name and clip.name.lower() not in blocked_ids and
                        re.fullmatch(r'M57_2M_.+_[0-9]{3,}',clip.name) and not clip.is_symlink() and
                        clip.is_dir() and clip.resolve()==clip):
                    groups[group(clip)].append(clip)
    return interleave(groups,rng)


def euros(cc,source_ids,times,local,rng):
    for clip in eu_segments(cc,source_ids,rng):
        images = []
        for path in sorted(clip.iterdir()):
            m = re.fullmatch(r'\d+_(\d{13})_13_\d+\.jpg',path.name)
            if not m or path.is_symlink():
                continue
            t = int(m[1])/1000
            gap = nearest(times,t)
            if gap>121 and nearest(local,t)>120:
                images.append((t,path,gap))
        if images:
            t,path,gap = rng.choice(images)
            yield path,t,gap,group(clip),None


def reserve(cc,bucket,local,rng):
    rows = checked(R/'inputs/reserve-378.json',RESERVE)
    groups = defaultdict(list)
    for row in rows:
        if row['country']==cc and row['min_gap_s']>121:
            groups[row['group']].append(row)
    for row in interleave(groups,rng):
        r = bucket[row['index']]
        t = r['time']
        path = FLEET/cc/(str(row['index'])+'.jpg')
        if nearest(local,t)<=120:
            continue
        check(Path(r['path'])==path and r['sha']==row['sha'] and r['country']==cc,'reserve snapshot')
        yield path,t,row['min_gap_s'],row['group'],row['sha']


def collect():
    check_mounts()
    dest = R/'inputs/challenge'
    dest.mkdir(exist_ok=True)
    check(dest.resolve()==dest,'no links')
    times,seen,source_ids,all_fleet = blocked()
    samples = []
    for cc,wanted in LIMIT.items():
        rng = random.Random(str(SEED)+cc)
        local = []
        choices = (euros(cc,source_ids,times[cc],local,rng) if cc in DAYS else
                   reserve(cc,all_fleet[cc],local,rng))
        for path,t,gap,grp,pin in choices:
            check(path.resolve()==path and path.suffix=='.jpg','unsafe input')
            data = path.read_bytes()
            sid = digest(data)
            if pin is not None:
                check(pin==sid,'stale reserved image')
            if sid in seen:
                continue
            with Image.open(io.BytesIO(data)) as im:
                if im.width>2200 or im.height>1350 or im.width<1250 or im.height<700 or im.getexif().get(274,1)!=1:
                    continue
                im.load()
                pixel = digest(im.convert('RGB').tobytes())
                if pixel in seen:
                    continue
                size = list(im.size)
            check(cc!='RO' or '/20260916/' not in str(path),'RO P1 date forbidden')
            target = dest/(sid+'.jpg')
            if not target.exists():
                with target.open('xb') as stream:
                    stream.write(data)
            check(digest(target.read_bytes())==sid,'incorrect local copy')
            samples.append(dict(sha=sid,source_id=digest(str(path).encode()),country=cc,time=t,
                                margin=round(gap,6),group=grp,size=size,pixel=pixel,kind='fresh' if pin is None else 'reserve'))
            seen.update((sid,pixel))
            local.append(t)
            local.sort()
            if len(local)==wanted:
                break
        print(cc,len(local),len({r['group'] for r in samples if r['country']==cc}),flush=True)
    random.Random(SEED).shuffle(samples)
    result = dict(samples=samples,counts=dict(Counter(x['country'] for x in samples)),
                  digest=digest(Path(__file__).read_bytes()),seed=SEED,role='evaluation_only',
                  prior_labels=False,human_verified=False,training=False,approved=False)
    path = R/'inputs'/'screen.json'
    if not path.exists():
        with path.open('x') as f:
            json.dump(result,f,sort_keys=True,allow_nan=False)
    check(json.loads(path.read_bytes())==result,'changed challenge sample')
    print('digest',digest(path.read_bytes()),len(samples),flush=True)


if __name__=='__main__':
    collect()
