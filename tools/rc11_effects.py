"""Paired split-aware effects for a completed factorial. Keep images paired across all arms."""
import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

ARMS = 'MABCD'
CONTRASTS = {
    'A-M': (-1,1,0,0,0), 'B-M': (-1,0,1,0,0), 'C-M': (-1,0,0,1,0), 'D-M': (-1,0,0,0,1),
    'C-A': (0,-1,0,1,0), 'D-B': (0,0,-1,0,1), 'B-A': (0,-1,1,0,0), 'D-C': (0,0,0,-1,1),
    'simulation': (0,-.5,-.5,.5,.5), 'hard': (0,-.5,.5,-.5,.5),
    'interaction': (0,1,-1,-1,1)
}
METRICS = ('image_p','image_r','box_p','box_r')
SIGNS = tuple(CONTRASTS)
COEF = np.array(list(CONTRASTS.values()),dtype=np.float64)
SEED = 920261229


def require(ok, name):
    if not ok:
        raise ValueError(name)


def load(path):
    return json.loads(path.read_bytes())


def points(sums):
    # sums shape ... x arm x (image TP,FP,FN,box TP,FP,FN)
    tp = sums[..., [0,0,3,3]].astype(float)
    total = tp+sums[..., [1,2,4,5]]
    return np.divide(tp,total,out=np.full_like(tp,np.nan),where=total>0)


def differences(matrix):
    # Ignore undefined metrics only on arms with exactly zero weight in a contrast.
    result = np.einsum('ij,...jk->...ik',COEF,np.nan_to_num(matrix,nan=0.))*100
    unknown = np.einsum('ij,...jk->...ik',(COEF!=0).astype(int),np.isnan(matrix).astype(int))
    result[unknown>0] = np.nan
    return result


def scalar(x):
    return None if not np.isfinite(x) else round(float(x),8)


def describe(point, samples):
    result = {}
    for j,label in enumerate(SIGNS):
        result[label] = {}
        for k,metric in enumerate(METRICS):
            value = point[j,k]
            cell = dict(pp=scalar(value))
            if samples is not None and np.isfinite(value):
                draw = samples[:,j,k]
                ok = np.isfinite(draw)
                cell['valid'] = int(ok.sum())
                if ok.mean()>=.9:
                    cell['lo'],cell['hi'] = map(scalar,np.percentile(draw[ok],[2.5,97.5]))
            result[label][metric] = cell
    return result


def paired_counts(rows, start, end):
    first,last = rows[start],rows[end]
    wins = losses = rescue = extra = new_fp = lost_fp = 0
    for a,b in zip(first,last):
        wins += int(a['image']['tp'] < b['image']['tp'])
        losses += int(a['image']['tp'] > b['image']['tp'])
        extra += int(a['image']['fp'] < b['image']['fp'])
        rescue += int(a['image']['fp'] > b['image']['fp'])
        new_fp += max(0,b['box']['fp']-a['box']['fp'])
        lost_fp += max(0,a['box']['fp']-b['box']['fp'])
    return dict(gained=wins,lost=losses,extra_fp=extra,removed_fp=rescue,
                box_fp_delta=new_fp-lost_fp)


def process_panel(by_arm, groups, panel, reps, rng):
    index = {}
    for arm in ARMS:
        index[arm] = {r['sha']:r for r in by_arm[arm]}
        require(len(index[arm])==len(by_arm[arm])>0 and index[arm].keys()==index['M'].keys(),
                'missing or duplicate prediction frame')
    require(panel=='external' or index['M'].keys()==groups.keys(), 'group coverage')
    countries = defaultdict(list)
    for sid,ref in index['M'].items():
        countries[ref['country']].append(sid)
        for arm in ARMS:
            item = index[arm][sid]
            require(all(ref[k]==item[k] for k in ('country','panel','threshold','positive','empty'))
                    and item['panel']==panel,'panel alignment')
            for what in ('image','box'):
                require(ref[what]['tp']+ref[what]['fn']==item[what]['tp']+item[what]['fn'],
                        'inconsistent ground truth')
    overall = np.zeros((len(ARMS),6),np.int64)
    bootstrap = np.zeros((reps,len(ARMS),6),np.int64)
    results = {}
    cc_points,cc_draws = [],[]
    total_groups = 0
    for cc,sids in sorted(countries.items()):
        unit = sorted({groups.get(s,s) for s in sids})
        ids = {s:i for i,s in enumerate(unit)}
        total_groups += len(unit)
        counts = np.zeros((len(unit),len(ARMS),6),np.int64)
        rows = {a:[] for a in ARMS}
        for sid in sids:
            i = ids[groups.get(sid,sid)]
            for j,arm in enumerate(ARMS):
                r = index[arm][sid]
                rows[arm].append(r)
                counts[i,j] += [r[v][n] for v in ('image','box') for n in ('tp','fp','fn')]
        total = counts.sum(axis=0)
        overall += total
        draw = np.empty((reps,len(ARMS),6),np.int64)
        # Chunking bounds temporary memory on the larger external panel.
        for start in range(0,reps,128):
            weights = rng.multinomial(len(unit), [1/len(unit)]*len(unit),size=min(128,reps-start))
            draw[start:start+len(weights)] = (weights @ counts.reshape(len(unit),-1)).reshape(-1,len(ARMS),6)
        bootstrap += draw
        point,draws = points(total),points(draw)
        cc_points.append(point)
        cc_draws.append(draws)
        pairs = {p:paired_counts(rows,p[0],p[2]) for p in ('M-A','M-B','M-C','M-D','A-C','B-D')}
        outcomes = describe(differences(point),differences(draws) if len(unit)>1 else None)
        results[cc] = dict(frames=len(sids),units=len(unit),effects=outcomes,pairs=pairs)
    for method,score,sample in [('micro',points(overall),points(bootstrap)),
                                ('macro',np.mean(cc_points,axis=0),np.mean(cc_draws,axis=0))]:
        results[method] = dict(frames=len(index['M']),units=total_groups,
                               effects=describe(differences(score),differences(sample)))
    return results


def collect(root, group_file, panels, reps):
    require(reps>=500,'at least 500 draws')
    groups = load(group_file)['panel_groups']
    by_arm = {}
    summaries = {}
    hashes = {}
    for arm in ARMS:
        folder = root/arm
        summaries[arm] = load(folder/'summary.json')
        rows = (folder/'frames.jsonl').read_bytes()
        hashes[arm] = hashlib.sha256(rows).hexdigest()
        by_arm[arm] = defaultdict(list)
        for line in rows.splitlines():
            row = json.loads(line)
            by_arm[arm][row['panel']].append(row)
    effects = {}
    for panel in panels:
        rng = np.random.default_rng(SEED+['native','external','site'].index(panel))
        rows = {k:v[panel] for k,v in by_arm.items()}
        effects[panel] = process_panel(rows,groups[panel],panel,reps,rng)
        for cc,result in effects[panel].items():
            for contrast,coef in CONTRASTS.items():
                for metric in METRICS:
                    what,measure = metric.split('_')
                    values = []
                    for i,arm in enumerate(ARMS):
                        if not coef[i]:
                            continue
                        data = summaries[arm]['panels'][panel]
                        item = data[cc] if cc in ('micro','macro') else data['countries'][cc]
                        if item[what][measure] is None:
                            values = None
                            break
                        values.append(coef[i]*item[what][measure])
                    if values is not None:
                        diff = result['effects'][contrast][metric]['pp']
                        if cc!='macro' or diff is not None:
                            require(abs(diff-100*sum(values))<1e-6,'independent recomputation')
    return dict(draws=reps,seed=SEED,arm_frame_hashes=hashes,groups_sha=hashlib.sha256(group_file.read_bytes()).hexdigest(),
                summaries=summaries,panels=effects)


def export(data,out):
    out.mkdir(exist_ok=False,parents=True)
    (out/'effects.json').write_text(json.dumps(data,allow_nan=False,ensure_ascii=False),encoding='utf8')
    with (out/'paired.csv').open('x',encoding='utf-8-sig',newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['panel','country','frames','units','contrast','metric','delta_pp','lo95_pp','hi95_pp','draws_valid'])
        for panel,by_cc in data['panels'].items():
            for cc,result in by_cc.items():
                for contrast,values in result['effects'].items():
                    for metric,cell in values.items():
                        writer.writerow([panel,cc,result['frames'],result['units'],contrast,metric,
                                         cell['pp'],cell.get('lo'),cell.get('hi'),cell.get('valid')])


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('groups',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--panels',nargs='+',default=['native','external','site'])
    parser.add_argument('--draws',default=4000,type=int)
    args = parser.parse_args()
    export(collect(args.root,args.groups,args.panels,args.draws),args.out)
