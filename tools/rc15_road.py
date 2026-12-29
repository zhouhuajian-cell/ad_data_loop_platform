"""No model, no class selection. Readonly 2M front-camera JPEGs from timestamped recording segments."""
import hashlib
import io
import json
import os
import random
import re
import sys
import subprocess
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path

M=Path('/data/models/tsr_sign_global/runs')
OUT=M/'rc15-20261229/road'
LIB=M/'rc11_ro_20261229/evaluation/code'
MOUNT=Path('/mnt/logs_new')
EU=MOUNT/'018_LYNK01-001/overseas/Europe'
SEED=2026122915
DAYS={'AT':['20260902-BEV不可用','20260903-BEV不可用','20260904','20260905','20260907','20261002','20261003','20261031'],
      'CZ':['2026/20260727','2026/20260728','2026/20260729']}


def require(flag,msg):
    if not flag:raise ValueError(msg)


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def environment():
    require(Path.cwd()==OUT and OUT.resolve()==OUT and
            subprocess.check_output(['findmnt','-n','-T',str(OUT),'-o','SOURCE']).startswith(b'/dev/nvme'),'local path')
    require(os.statvfs(MOUNT).f_flag & os.ST_RDONLY,'read-only mount')
    os.sched_setaffinity(0,sorted(os.sched_getaffinity(0))[:2])
    os.umask(0o077)


def history():
    for name,pin in [('rc11_challenge.py','65206f01eae689d7d1b02d4bd600583456215006e295c5ee3ad3790219c4a825'),
                     ('rc11_split_audit.py','bd3decc8a4bb87b75d9072d9bc36abd998aa4026987d7c655f801b6367c9c53c'),
                     ('../inputs/screen.json','dffdeceea60412a9cd6ace0e78946761faba85de2401bd8a02a65bcc3b7e7dd2')]:
        require(digest((LIB/name).read_bytes())==pin,'prior reference drift')
    sys.path.insert(0,str(LIB))
    import rc11_challenge as prior
    times,seen,blocked,_=prior.blocked()
    stamps=set(times['CZ'])|set(times['AT'])
    recorded=set()
    for r in json.loads((LIB/'../inputs/screen.json').read_bytes())['samples']:
        seen.update([r['sha'],r['pixel'],r['source_id']])
        recorded.add(r['group'])
        if r['country'] in ('AT','CZ','DE','SK','RO'):stamps.add(r['time'])
    for p in (M/'tsr-recovery-rc8-20261227').glob('roads0?/??*/??/sources.jsonl'):
        for row in map(json.loads,p.read_bytes().splitlines()):
            seen.update([row['sha'],row['pixel_sha'],row['source_sha']])
            if row['country'] in ('AT','CZ','SK','DE','RO'):stamps.add(row['time'])
            src=Path(row['source'])
            blocked.add((src.stem if src.suffix=='.vin' else src.parent.name).lower())
    for clip in blocked:recorded.add(clip_group(clip))
    return sorted(stamps),seen,blocked,recorded


def clip_group(stem):
    return digest(re.sub(r'_[0-9]+$','',stem.lower()).encode())


def distance(times,t):
    i=bisect_left(times,t)
    return min((abs(t-k) for k in times[max(0,i-1):i+1]),default=10**10)


def expected(name):
    m=re.fullmatch(r'M57_2M_.+_(2026\d{4})_(\d{6})_(\d{3,})',name)
    if not m:return None
    t=datetime.strptime(m[1]+m[2],'%Y%m%d%H%M%S').replace(tzinfo=timezone(timedelta(hours=8)))
    return t.timestamp()+int(m[3])*60


def index():
    stamps,seen,blocked,recorded=history()
    clips={}
    for cc,dates in DAYS.items():
        for day in dates:
            levels=sorted(p for p in (EU/cc/day).iterdir() if p.name.lower()=='vin_device_2m' and not p.is_symlink())
            for d in levels:
                cameras=[d/'cam_st_x2f_front']
                for s in sorted(d.iterdir()):
                    if re.fullmatch(r'\d{4}-\d+(?:_2[mM])?',s.name) and s.is_dir() and not s.is_symlink():
                        cameras.extend(p/'cam_st_x2f_front' for p in sorted(s.iterdir())
                                       if p.name.lower()=='vin_device_2m' and not p.is_symlink())
                for cam in cameras:
                    if not cam.is_dir() or cam.is_symlink():continue
                    for clip in sorted(cam.iterdir()):
                        t=expected(clip.name)
                        if not t or clip.name.lower() in blocked or clip.is_symlink() or not clip.is_dir():continue
                        require(clip.resolve()==clip and os.statvfs(clip).f_flag & os.ST_RDONLY,'nonlocal alias')
                        group=clip_group(clip.name)
                        slack=max(distance(stamps,t+i)for i in range(-12,86,3))
                        clips[clip.name.lower()]=dict(country=cc,start=t,group=group,path=str(clip),
                                                    gap=round(slack,2),used=group in recorded)
            a=[x for x in clips.values()if x['country']==cc]
            print(cc,day,len(a),Counter((v['gap']>120,v['used']) for v in a),flush=True)
    with (OUT/'inventory.json').open('x')as f:json.dump(list(clips.values()),f,sort_keys=True)


if __name__=='__main__':
    environment()
    index()
