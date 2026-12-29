"""Frozen RC10 production geometry, proposal policy, face and context heads. No fitting."""
from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
from pathlib import Path
import sys
import time
from rc11_common import (R, D, ARM, BASE, WEIGHTS_SHA, PANEL_SHA, POLICY_SHA, POLICY, check,
                         digest, key, verified, isolate, lease, guard, read_panel, save)
from rc11_schedule import SEEDS
from rc11_pair import ARMS

SOURCE = Path(__file__).resolve()
PANELS = ('native','external','site')
CHUNK = 128


def decode(identity):
    import numpy as np
    from PIL import Image
    sid, path = identity
    data = verified(Path(path),sid)
    with Image.open(io.BytesIO(data)) as im:
        return np.asarray(im.convert('RGB'))[:,:,::-1].copy()


def detector(seed,arm,smoke):
    check(seed in SEEDS,'seed not registered')
    if arm=='M':
        folder = R/'run'/('reference_check' if smoke else 'reference')
        return folder, BASE, WEIGHTS_SHA
    check(arm in ARMS and not smoke,'unknown model')
    root = R/('seed%d'%seed)/arm
    meta = json.loads((root/'done.json').read_bytes())
    stamp = json.loads((root/'identity.json').read_bytes())
    check(meta['stamp']==key(stamp) and stamp['parent']==WEIGHTS_SHA and
          stamp['arm']==arm and stamp['mode']=='fit' and stamp['seed']==seed and
          meta['stats']['total']==meta['stats']['samples']==104736,'invalid final model')
    return root/'predictions', root/'final.pt', meta['weight']


def images(pool,batch):
    for i in range(0,len(batch),16):
        yield from pool.map(decode,batch[i:i+16])


def infer_chunk(batch, model, enc, heads, params, wsha):
    from tsr_rc8_forward import infer
    from tsr_rc8_eval import attach, select
    pending = []
    orders = []
    with ThreadPoolExecutor(3) as pool:
        for (sid,_), im in zip(batch,images(pool,batch)):
            outputs = infer(model,im,1536,0,'tiles')
            outputs.update(sha=sid, single_front=True)
            pending.append((im,outputs))
            if len(pending)==8:
                orders.extend(attach(pending,enc,heads))
                pending.clear()
    if pending:
        orders.extend(attach(pending,enc,heads))
    check([rec['sha'] for rec in orders]==[sid for sid,_ in batch],'detection order')
    return [{'sha':rec['sha'],'detections':convert(select(rec['hits'],params,wsha))} for rec in orders]


def convert(hits):
    check(all(len(h['box'])==4 and all(int(x)==x for x in h['box']) for h in hits),
          'noninteger box outside frozen coordinate contract')
    return [dict(box=list(map(int,h['box'])), score=float(h['score'])) for h in hits]


def compare_check(which, results, params):
    from tsr_rc8_eval import select
    source = ARM/'features'
    stamp = json.loads((source/'ready.json').read_bytes())
    path = source/(which+'.jsonl')
    rows = [json.loads(l) for l in verified(path,stamp['outputs'][which]['digest']).splitlines()]
    known = {row['sha']:row['hits'] for row in rows}
    biggest = 0.
    n = 0
    for det in results:
        base = convert(select(known[det['sha']],params,WEIGHTS_SHA))
        check(len(base)==len(det['detections']),'reference count mismatch')
        for expected,actual in zip(base,det['detections']):
            n += 1
            check(expected['box']==actual['box'],'reference geometry mismatch')
            biggest = max(biggest,abs(expected['score']-actual['score']))
    check(biggest<1e-5,'reference confidence drift')
    return dict(frames=len(results), detections=n, max_error=biggest)


def write_jsonl(path, results):
    data = b''.join((json.dumps(x,allow_nan=False,separators=(',',':'))+'\n').encode() for x in results)
    if path.exists():
        check(path.read_bytes()==data, 'predictions changed on restart')
        return
    pending = path.with_name(path.name+'.'+str(os.getpid())+'.part')
    pending.write_bytes(data)
    os.link(str(pending),str(path))
    pending.unlink()


def sample_groups(panel):
    # Preserve the original batches of eight for the reference CPU/GPU numerical check.
    seen = set()
    taken = []
    for i,r in enumerate(panel):
        if r['country'] in seen:
            continue
        seen.add(r['country'])
        block = 8*(i//8)
        if block+8<=len(panel):
            taken.extend(range(block,block+8))
    return [panel[i] for i in sorted(set(taken))]


def run(seed,arm,mode='all'):
    isolate()
    check(mode in ('all','smoke','primary','site'), 'invalid stage')
    smoke = mode=='smoke'
    import torch
    from ultralytics import YOLO
    from tsr_rc8_face import checked_heads
    from tsr_rc8_features import encoder
    from tsr_rc10_detector import Arm
    root, path, pin = detector(seed,arm,smoke)
    verified(path,pin)
    state = json.loads(verified(POLICY,POLICY_SHA))
    params = dict(state['choice']['params'],cut=.001)
    heads = checked_heads(D/'heads1',state['face'])
    root.mkdir(exist_ok=True)
    chunks = root/'chunks'
    chunks.mkdir(exist_ok=True)
    identity = dict(arm=arm,seed=seed,smoke=smoke,script=digest(SOURCE),weight=pin,policy=POLICY_SHA,
                    panel=PANEL_SHA,face=state['face'],code=digest(SOURCE.with_name('rc11_common.py')))
    if (root/'identity.json').exists():
        check(json.loads((root/'identity.json').read_bytes())==identity,'changed forward pass')
    else:
        save(root/'identity.json',identity)
    which = PANELS[:2] if mode=='primary' else PANELS[2:] if mode=='site' else PANELS
    with lease(),torch.inference_mode():
        model = YOLO(str(path))
        Arm('rc10m').check(model.model)
        enc = encoder('cuda')
        for split in which:
            done = root/(split+'.done.json')
            dest = root/(split+'.jsonl')
            if done.exists():
                saved = json.loads(done.read_bytes())
                check(saved['identity']==key(identity) and digest(dest)==saved['sha'],'corrupt eval')
                continue
            raw = read_panel(split)
            if smoke:
                raw = sample_groups(raw)
            inputs = [(r['sha'],r['path']) for r in raw]
            del raw
            print('evaluate',seed,arm,split,len(inputs),flush=True)
            results = []
            start = time.monotonic()
            for i in range(0,len(inputs),CHUNK):
                chunk = chunks/(split+'-%06d.json'%i)
                batch = inputs[i:i+CHUNK]
                if not chunk.is_file():
                    row = infer_chunk(batch,model,enc,heads,params,pin)
                    save(chunk,dict(outputs=row,pin=key([identity,row])))
                saved = json.loads(chunk.read_bytes())
                check(saved['pin']==key([identity,saved['outputs']]),'altered prediction')
                results.extend(saved['outputs'])
                print(split,len(results),len(inputs),round(time.monotonic()-start,2),guard(),flush=True)
            check([x['sha'] for x in results]==[x[0] for x in inputs],'incomplete panel')
            write_jsonl(dest,results)
            stats = dict(identity=key(identity),n=len(results),sha=digest(dest),elapsed=time.monotonic()-start)
            if arm=='M':
                stats['reproduction'] = compare_check(split,results,params)
            save(done,stats)
            print(split, stats, flush=True)


if __name__=='__main__':
    run(int(sys.argv[1]),*sys.argv[2:])
