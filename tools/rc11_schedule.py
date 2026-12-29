"""A balanced, paired 2 x 2 continuation. No eval labels participate in fitting."""
from bisect import bisect_left
from collections import Counter, defaultdict
import json
import random
from pathlib import Path

from rc11_common import (R, DATA, check, check_exclusion, digest, isolate, key, read_ro,
                         read_train, save, verified)

ARMS = ('A','B','C','D')
SEEDS = (20261229, 20261230, 20261231)
PER_PASS = 34912
STEPS = PER_PASS // 32
N_SIM = 1060
N_NEG = 80


def match_targets(rows, sim, rng):
    """One positive per frame with a similar projected short edge. No source reuse per pass."""
    pool = []
    for name,row in sorted(rows.items()):
        if row['kind'] != 'full':
            continue
        w,h = row['size']
        raw = verified(DATA/'labels/train'/(name+'.txt'),row['label_sha'])
        for idx,line in enumerate(raw.splitlines()):
            if not line.strip():
                continue
            _,_,_,bw,bh = [float(x) for x in line.split()]
            edge = min(bw*w,bh*h)/max(w,h)
            if edge>0:
                pool.append((edge,rng.random(),name,idx))
    pool.sort()
    used = set()
    chosen = []
    for name in sorted(sim):
        obj = sim[name]
        w,h = obj['size']
        edge = min(obj['bbox'][2]*w,obj['bbox'][3]*h) / max(w,h)
        right = bisect_left(pool, (edge,))
        left = right-1
        while left>=0 or right<len(pool):
            if right>=len(pool) or (left>=0 and edge-pool[left][0]<=pool[right][0]-edge):
                take = pool[left]
                left -= 1
            else:
                take = pool[right]
                right += 1
            if rows[take[2]]['sha'] not in used:
                used.add(rows[take[2]]['sha'])
                chosen.append((name,take[2],take[3],round((take[0]-edge)*1536,4)))
                break
        else:
            raise ValueError('insufficient real control targets')
    return chosen


def hard_controls(rows, measurements, rng):
    """Compare difficult and random replay from the same country and polarity."""
    by_group = defaultdict(list)
    positives, negatives = [], []
    for x in measurements:
        row = rows[x['name']]
        check(row['country']==x['country'] and (row['kind']=='negative')==x['negative']
              and row['kind'] in ('negative','full'), 'mining key')
        if x.get('excluded'):
            continue
        g = (x['country'],x['negative'])
        by_group[g].append(x['name'])
        if x['negative']:
            # Prior weak negatives stay downweighted. Skip ambiguous no-proposal crops.
            if x['conf']>.025 and row.get('negative_type',row.get('detail')) in ('ad','rear','junk'):
                negatives.append((-x['conf'],rng.random(),x['name']))
        elif x['conf']<.45:
            # First take misses (some overlap or none) then low-scoring matches.
            positives.append((x['conf'],rng.random(),x['name']))
    distinct = {g:len({rows[n]['sha'] for n in names}) for g,names in by_group.items()}
    choices = []
    used = set()
    for pool, n in ((positives,N_SIM-N_NEG),(negatives,N_NEG)):
        taken = []
        counts = Counter()
        for _,_,name in sorted(pool):
            r = rows[name]
            g = r['country'], r['kind']=='negative'
            if r['sha'] in used or (counts[g]+1)*2>distinct[g]:
                continue
            counts[g] += 1
            used.add(r['sha'])
            taken.append((g,name))
            if len(taken)==n:
                break
        check(len(taken)==n, 'insufficient real difficulty replay')
        choices.extend(taken)
    # Paired real replay replaces the same number of control samples, never the core order.
    for names in by_group.values():
        rng.shuffle(names)
    result = []
    for g,name in choices:
        group = by_group[g]
        while group and rows[group[-1]]['sha'] in used:
            group.pop()
        check(group, 'missing country controls')
        other = group.pop()
        used.add(rows[other]['sha'])
        result.append((name,other))
    return result


def construct(base, fillers, hard, sims, rng):
    """Same slot positions, augmentation seeds and update count for every arm."""
    base = base+fillers
    total = len(base) + len(hard) + len(sims)
    check(len(hard)==len(sims)==N_SIM and total==PER_PASS, 'schedule coverage')
    pairs = list(range(len(sims)))
    rng.shuffle(pairs)
    mine = list(range(len(hard)))
    rng.shuffle(mine)
    positions = rng.sample(range(total),len(hard)+len(sims))
    hard_pos = dict(zip(positions[:len(hard)],mine))
    sim_pos = dict(zip(positions[len(hard):],pairs))
    orders = {}
    for arm in ARMS:
        items = iter(base)
        order = []
        for i in range(total):
            if i in hard_pos:
                pair = hard[hard_pos[i]]
                order.append((pair[0 if arm in ('B','D') else 1],-1,'replay'))
            elif i in sim_pos:
                name,other,idx,_ = sims[sim_pos[i]]
                order.append((name,0,'target') if arm in ('C','D') else (other,idx,'target'))
            else:
                order.append((next(items),-1,'core'))
        orders[arm] = order
    return orders


def build(seed, rows, schedules, sim, measurements):
    rng = random.Random(seed)
    all_orders = {a:[] for a in ARMS}
    stats = []
    for epoch,base in enumerate(schedules):
        control = match_targets(rows,sim,rng)
        hard = hard_controls(rows,measurements,rng)
        fillers = rng.sample([n for n in base if rows[n]['kind']=='full'],24)
        orders = construct(base,fillers,hard,control,rng)
        for a,order in orders.items():
            check([x[0] for x in order if x[2]=='core']==base+fillers, 'core changed')
            check(len({x[0] for x in order if x[2]=='target'})==1060, 'not unique')
            check({x[0] for x in order if x[0].startswith('sim_')}==
                  (set(sim) if a in ('C','D') else set()), 'unexpected simulation rows')
            all_orders[a].append(order)
        stats.append({'epoch':epoch+1, 'control_error_px_max':max(abs(x[3]) for x in control),
                      'control_error_px_mean':sum(abs(x[3]) for x in control)/len(control),
                      'hard_by_country':dict(Counter(rows[x[0]]['country'] for x in hard)),
                      'extra_negative':sum(rows[x[0]]['kind']=='negative' for x in hard)})
    return all_orders,stats


def run(seed):
    isolate()
    check(seed in SEEDS,'unregistered seed')
    root = R/('seed%d'%seed)
    root.mkdir(exist_ok=True)
    audit = json.loads((R/'audit.json').read_bytes())
    rows,schedules = read_train()
    sim = read_ro()
    check(key(sim)==audit['simulation'] and check_exclusion(rows,sim)==audit['protected'], 'input drift')
    measurements = json.loads((R/'mine/all.json').read_bytes())
    mined = json.loads((R/'mine/done.json').read_bytes())
    check(key(measurements)==mined['sha'] and len(measurements)==32125 and
          len(set(x['name'] for x in measurements))==32125,'incomplete mining')
    orders,stats = build(seed,rows,schedules,sim,measurements)
    meta = dict(seed=seed,policy='frozen-rc10m',source=key(audit),miner=key(mined),
                script=digest(Path(__file__)),orders={},stats=stats,approved=False)
    for arm,order in orders.items():
        save(root/(arm+'.json'),order)
        meta['orders'][arm] = digest(root/(arm+'.json'))
    save(root/'schedule.json',meta)
    print(seed,meta)


if __name__=='__main__':
    import sys
    run(int(sys.argv[1]))
