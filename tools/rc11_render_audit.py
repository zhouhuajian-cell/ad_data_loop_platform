"""Diagnostics for the P1 render evidence, offline and read-only apart from a new report."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import math
import os
from pathlib import Path

import cv2
import numpy as np

from rc11_common import check, verified, save

EVIDENCE = '942363054b61267d7d34bec5debc7ac3412d4e87669ba572421bc1629125bbe4'
PACKAGE = '82d679c2646c4ee7c5e2868f740b20e24f6bc26b88aa1c541768b2e5665f1c70'
ALTERNATE = '0866cb0d860d716a1f91b35f4b423ec2a2cf431ee7bfdda1d5a96745f6489604'
NAMES = {'white':'白色','blue':'蓝色','red':'红色','black':'暗色'}
SAMPLE = '16be65eb27927ee7fcd175b09250dd4713a22b5d4ced38a0c71105d788d48fb9'


def read_image(path,pin):
    data = verified(path,pin)
    im = cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_COLOR)
    check(im.shape==(1080,1920,3),'unexpected dimensions')
    return im


def interior(height,width,shape):
    y,x = np.mgrid[:height,:width]
    x = (x+.5)/width-.5
    y = (y+.5)/height-.5
    if shape=='square':
        return (np.abs(x)<=.45)&(np.abs(y)<=.45)
    check(shape in ('circle','triangle'),'shape')
    return x*x+y*y <= (.45 if shape=='circle' else .25)**2


def properties(image,mask):
    y = cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
    h,s,v = cv2.split(cv2.cvtColor(image,cv2.COLOR_BGR2HSV))
    groups = {'white': (s<50)&(v>155),
              'blue': (h>=90)&(h<=140)&(s>=60)&(v>=30),
              'red': ((h<=12)|(h>=168))&(s>=75)&(v>=35),
              'black': (s<50)&(y<=80)}
    out = {}
    n = max(30,math.ceil(int(mask.sum())*.06))
    for name,pixels in groups.items():
        take = pixels&mask
        count = int(take.sum())
        if count<n:
            continue
        out[name] = dict(n=count,y=float(np.median(y[take])),s=float(np.median(s[take])),
                         high=float(np.mean(y[take]>=245)))
    return out


def compare(orig,rendered,region,shape):
    x1,y1,x2,y2 = region
    h,w = orig.shape[:2]
    check(rendered.shape==orig.shape and 0<=x1<x2<=w and 0<=y1<y2<=h,'ROI')
    mask = interior(y2-y1,x2-x1,shape)
    stats = [properties(im[y1:y2,x1:x2],mask) for im in (orig,rendered)]
    shared = {k:[a[k] for a in stats] for k in NAMES if all(k in a for a in stats)}
    shifts = {k:p[1]['y']-p[0]['y'] for k,p in shared.items()}
    flags = []
    if shifts.get('white',0)>=24:
        flags.append('white_up')
    if shifts.get('white',0)<=-24:
        flags.append('white_down')
    if 'white' in shared and shared['white'][1]['high']-shared['white'][0]['high']>=.30:
        flags.append('bright_area')
    if any(abs(shifts.get(k,0))>=24 for k in ('blue','red')):
        flags.append('color_shift')
    contrast = None
    if 'blue' in shared and 'white' in shared:
        contrast = [shared['white'][i]['y']-shared['blue'][i]['y'] for i in (0,1)]
        if abs(contrast[1]-contrast[0])>=30:
            flags.append('blue_contrast')
    return dict(common=shared,shifts=shifts,blue_white=contrast,flags=flags)


def measure(r,base):
    sid = r['frame_id']
    check(sid==r['source_sha256'] and len(sid)==64 and sid.isalnum(),'source identity')
    file = sid+'.jpg'
    original = base/'RO-890de4a3-P2-原标回流/images'/file
    rendered = base/'RO-890de4a3-P1'/PACKAGE/file
    origin = read_image(original,sid)
    sim = read_image(rendered,r['render_sha256'])
    obj = r['synthetic']
    rect = obj['bbox']
    shape = obj['shape']
    res = compare(origin,sim,rect,shape)
    ok,j = cv2.imencode('.jpg',origin,[cv2.IMWRITE_JPEG_QUALITY,95])
    check(ok,'jpeg control')
    neutral = cv2.imdecode(j,cv2.IMREAD_COLOR)
    placebo = compare(origin,neutral,rect,shape)
    control = compare(neutral,sim,rect,shape)
    alt = r.get('alternate')
    alt_info = None
    if alt:
        alt_im = read_image(base/'RO-890de4a3-语义复核'/ALTERNATE/file,alt['render_sha256'])
        alt_obj = alt['synthetic']
        alt_info = dict(same=alt['same_pixels'],rect=alt_obj['bbox'],material=alt_obj['material'],
                        result=compare(origin,alt_im,alt_obj['bbox'],alt_obj['shape']))
    return dict(page=r['page'],source=sid,shape=shape,box=rect,measured=r.get('measured_source'),
                material=obj['material'],renderer=obj['renderer'],status=r['scene']['status'],
                reason=r['scene']['reason'],issue=r['scene']['p1_note'],
                category=r['scene']['review_group'],note=r['scene']['review_note'],
                score=obj['rc10m_check']['confidence'],gt=False,main=res,
                neutral=placebo,control=control,alt=alt_info,
                edit_queue=r['review_queue'],crossing='lost_crossing' in r['scene']['flags'])


def summary(rows):
    n = len(rows)
    def breakdown(records):
        return dict(n=len(records),active=sum(bool(x['common']) for x in records),
                    white=sum('white' in x['common'] for x in records),
                    blue_white=sum(bool(x['blue_white']) for x in records),
                    colored=sum('blue' in x['common'] or 'red' in x['common'] for x in records),
                    any_flag=sum(bool(x['flags']) for x in records),
                    flags=dict(Counter(k for x in records for k in x['flags'])))
    return dict(n=n,conditions={k:breakdown([r[k] for r in rows]) for k in ('main','control','neutral')},
                flagged_and_hold=sum(bool(r['main']['flags']) and r['status']=='hold' for r in rows),
                photometric_confirmed_by_both=sum(bool(set(r['main']['flags'])&set(r['control']['flags'])) for r in rows),
                by_shape={s:breakdown([r['main'] for r in rows if r['shape']==s]) for s in ('circle','square','triangle')},
                by_renderer={s:breakdown([r['main'] for r in rows if r['renderer']==s])
                             for s in sorted({r['renderer'] for r in rows})},
                alternate=breakdown([r['alt']['result'] for r in rows if r['alt']]),
                parents=breakdown([r['main'] for r in rows if r['alt']]),
                status=dict(Counter(r['status'] for r in rows)), crossing=sum(r['crossing'] for r in rows),
                crossing_rework=dict(Counter(r['category'] for r in rows if r['crossing'])),
                flagged_in_crossing=sum(bool(r['main']['flags']) and r['crossing'] for r in rows))


def scan(home,out):
    base = home/'platform/数据交付'
    check(not out.exists() and out.resolve().is_relative_to(home.resolve()) and
          home.resolve()==Path.home()/'ADLoop' and home.drive.upper()=='C:', 'local, new output required')
    refs = [json.loads(x) for x in verified(home/'rc11-private/truth/final/evidence.jsonl',EVIDENCE).splitlines()]
    check(len(refs)==len({r['frame_id'] for r in refs})==1060,'coverage')
    cv2.setNumThreads(1)
    with ThreadPoolExecutor(4) as pool:
        rows = sorted(pool.map(lambda r:measure(r,base),refs),key=lambda r:r['page'])
    check([x['page'] for x in rows]==list(range(1,1061)) and rows[85]['source']==SAMPLE,'page indexing')
    stats = summary(rows)
    out.mkdir(parents=True)
    save(out/'audit.json',dict(ledger=EVIDENCE,summary=stats,rows=rows))
    print(json.dumps(stats,ensure_ascii=False))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('home',type=Path)
    parser.add_argument('out',type=Path)
    args = parser.parse_args()
    scan(args.home.resolve(),args.out.resolve())
