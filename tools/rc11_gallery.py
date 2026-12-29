"""Read-only visual audit of the complete native holdout, at frozen decision thresholds."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path

from PIL import Image
from rc11_images import manifest
from rc11_common import check, digest
from rc11_metrics import indexed, rank, match, pinned, COUNTRY_SHA
from rc11_report import CC, ARMS, checked_summary

TEMPLATE = Path(__file__).with_name('rc11_gallery.html')


def project(label, predictions, cut):
    ranked,_ = rank(label,predictions)
    selected = [r for r in ranked if r[0]>=cut]
    assigned = match(selected,.5)
    return [dict(b=box,c=score,g=gt) for (score,box,_),gt in zip(selected,assigned)]


def frame_stats(gt,preds):
    matched = [x['g'] for x in preds if x['g'] is not None]
    check(len(matched)==len(set(matched)), 'duplicate match')
    image_tp = int(bool(matched))
    return dict(box=[len(matched),len(preds)-len(matched),len(gt)-len(matched)],
                image=[image_tp,int(bool(preds))-image_tp,int(bool(gt))-image_tp])


def part(private,seed,scope,arm,rows,config):
    if arm=='M':
        evidence = scores = private/'metrics/ref-v2'
    else:
        base = private/('seed%d'%seed)
        evidence,scores = base/'evidence'/arm,base/scope/arm
    summary = checked_summary(scores,['native'])['panels']['native']
    predfile = evidence/'predictions/native.jsonl'
    check(summary['predictions_sha256']==digest(predfile),'prediction binding')
    preds = indexed(predfile.read_bytes(),'native')
    metrics = {x['sha']:x for x in map(json.loads,(scores/'frames.jsonl').read_bytes().splitlines())
               if x['panel']=='native'}
    check(set(metrics)==set(preds)=={r['sha'] for r in rows}, 'panel mismatch')
    population = {}
    for r in rows:
        sid = r['sha']
        cut = config['thresholds'].get(r['country'],config['generic'])
        boxes = project(r['labels'],preds[sid]['detections'],cut)
        check(metrics[sid]['threshold']==cut,'country cut')
        for name,n in frame_stats(r['labels']['front'],boxes).items():
            check(n==[metrics[sid][name][k] for k in ('tp','fp','fn')],'different visible counts')
        population[sid] = boxes
    return population


def build(private,out,specs,arms='ABCD'):
    check(arms in ('AC','ABCD'), 'unsupported model set')
    private,out = private.resolve(),out.resolve()
    check(out.is_relative_to(private.parent) and not out.exists(),'use a fresh offline viewer')
    metrics = private/'metrics'
    orig = metrics/'native-inputs'
    rows = manifest(metrics/'panels1')
    cfg = pinned(metrics/'config/countries.json',COUNTRY_SHA)
    amounts = Counter(r['country'] for r in rows)
    check(set(amounts)==set(CC) and amounts['RO']==120,'countries')
    relative = os.path.relpath(orig,out.parent).replace(os.sep,'/')
    reference = part(private,0,None,'M',rows,cfg)
    seeds = {str(seed):{a:part(private,seed,scope,a,rows,cfg) for a in arms} for seed,scope in specs}
    frames = []
    for row in rows:
        cc,sid = row['country'],row['sha']
        path = orig/(row['name']+'.jpg')
        check(digest(path)==sid,'image identity')
        with Image.open(path) as im:
            size = im.size
        frames.append(dict(name=row['name'],cc=cc,size=size,cut=cfg['thresholds'].get(cc,cfg['generic']),
                           gt=row['labels']['front'],ignore=row['labels']['ignore'],base=reference[sid],
                           tests={s:{a:v[sid] for a,v in models.items()} for s,models in seeds.items()}))
    payload = dict(root=relative,cc=CC,arms=ARMS,frames=frames,seeds=list(seeds),active=arms)
    encoded = json.dumps(payload,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<','\\u003c')
    template = TEMPLATE.read_text('utf8')
    check(template.count('@@GALLERY@@')==1,'gallery contents')
    out.parent.mkdir(exist_ok=True,parents=True)
    out.write_text(template.replace('@@GALLERY@@',encoded),encoding='utf8')
    print('gallery',len(frames),'frames',len(seeds),'trials',digest(out))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('private',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('runs',nargs='*')
    args = parser.parse_args()
    specs = []
    for run in args.runs:
        seed,scope = run.split(':')
        check(scope in ('primary','all'),'panel set')
        specs.append((int(seed),scope))
    build(args.private,args.output,specs)
