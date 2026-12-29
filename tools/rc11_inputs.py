"""Freeze every known edited target; retain unknown context as ignore-only."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import io
import json
from rc11_common import (R, P, PACKAGE, BASE, POLICY, DATA_SHA, WEIGHTS_SHA, POLICY_SHA,
    isolate, check, check_exclusion, verified, key, read_train, read_ro, read_real, save, Path)


def audit_target(row):
    from PIL import Image
    sid = row['sha']
    source = verified(P/'truth/tasks'/(sid+'.image'), sid)
    target = verified(PACKAGE/(sid+'.jpg'), row['image_sha'])
    with Image.open(io.BytesIO(source)) as orig, Image.open(io.BytesIO(target)) as sim:
        check(orig.size == sim.size == tuple(row['size']), 'image size')
        orig.load()
        sim.load()
        data = json.loads((PACKAGE/(sid+'.json')).read_bytes())['record']
        obj = data['objects'][0]
        check(Path(obj['material']).name == obj['material'], 'nonlocal material')
        verified(Path('/data/tsr_library_v2/RO')/obj['material'], row['material'])
        check(orig.crop(tuple(obj['bbox'])).convert('RGB').tobytes() !=
              sim.crop(tuple(obj['bbox'])).convert('RGB').tobytes(), 'unchanged replacement')
        return len(data['frame']['targets']) - 1


def audit_real(row):
    from PIL import Image
    image, targets = read_real(row)
    with Image.open(io.BytesIO(image)) as im:
        check(im.width>0 and im.height>0, 'bad image')
        if 'size' in row:
            check(list(im.size)==row['size'], 'real size')
    return len(targets)


def run():
    isolate()
    verified(BASE, WEIGHTS_SHA)
    verified(POLICY, POLICY_SHA)
    real, orders = read_train()
    sim = read_ro()
    protected = check_exclusion(real, sim)
    with ThreadPoolExecutor(4) as pool:
        extras = list(pool.map(audit_target, sim.values()))
        info = dict(simulation=key(sim), count=len(sim), package=PACKAGE.name,
                    shape=dict(Counter(r['shape'] for r in sim.values())),
                    material_count=len({r['material'] for r in sim.values()}),
                    other_proposals=sum(extras), other_frames=sum(n>0 for n in extras),
                    negative_supervision=False, full_ground_truth=0, formal_eligible=0)
        print('validated P1',info, flush=True)
        nboxes = sum(pool.map(audit_real, real.values()))
    info.update(dataset=DATA_SHA, train=len(real), boxes=nboxes, exposures=sum(map(len,orders)),
                protected=protected, base=WEIGHTS_SHA, policy=POLICY_SHA)
    save(R/'audit.json', info)
    print(info)


if __name__=='__main__':
    run()
