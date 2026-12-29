"""Build a self-contained Chinese RC11 report from verified, completed local score sets."""
import argparse
import csv
from datetime import datetime, timezone, timedelta
import json
import math
import os
import shutil
from pathlib import Path

from rc11_common import check, digest, WEIGHTS_SHA, POLICY_SHA
from rc11_collect import verify
from rc11_metrics import PANEL_SHA, COUNTRY_SHA

TEMPLATE = Path(__file__).with_name('rc11_report.html')
CC = dict(AT='奥地利',BR='巴西',CZ='捷克',DE='德国',ID='印度尼西亚',RO='罗马尼亚',RU='俄罗斯',SK='斯洛伐克',TH='泰国')
PANELS = dict(native='实采',external='外部',site='旧验证')
ARMS = dict(M='RC10M',A='普通续训',B='实采难例',C='仿真',D='难例与仿真')
CONTRASTS = {'C-A':'普通续训下加仿真','D-B':'难例条件下加仿真','simulation':'仿真平均贡献',
             'hard':'难例平均贡献','interaction':'交互','A-M':'A 相对原版','B-M':'B 相对原版',
             'C-M':'C 相对原版','D-M':'D 相对原版','B-A':'无仿真时加难例','D-C':'有仿真时加难例'}
TYPES = {'image':'图级','box':'框级'}
STATUS = {'native':572,'external':1468,'site':6666}


def load(path):
    return json.loads(path.read_bytes())


def checked_summary(folder, required):
    meta = load(folder/'summary.json')
    check(meta['manifest_sha256']==PANEL_SHA and meta['country_sha256']==COUNTRY_SHA
          and meta['validation_only'] and meta['score_floor']==.001, 'unexpected scoring protocol')
    for fname in ('metrics.csv','frames.jsonl'):
        check(meta['files'][fname]==digest(folder/fname), 'changed frame or summary data')
    for p in required:
        stat = meta['panels'][p]
        check(stat['micro']['n']==sum(c['n'] for c in stat['countries'].values())==STATUS[p], 'count')
        for obj in list(stat['countries'].values())+[stat['micro']]:
            for metric in TYPES:
                t = obj[metric]
                for f,d in (('p','fp'),('r','fn')):
                    denom = t['tp']+t[d]
                    check((t[f] is None and denom==0) or
                          (denom and math.isclose(t[f],t['tp']/denom,rel_tol=1e-12)), 'metric ratio')
    return meta


def study(private,seed,scope):
    root = private/('seed'+str(seed))
    panels = list(PANELS)[:{'native-only':1,'primary':2,'all':3}[scope]]
    folder = root/scope
    effects = load(root/('analysis-'+scope)/'effects.json')
    check(set(effects['panels'])==set(panels),'effect panels')
    check(effects['groups_sha']==digest(private/'check/split-v2.json'),'group key')
    summary,models = {},{}
    for arm in ARMS:
        scores = checked_summary(folder/arm,panels)
        check(effects['arm_frame_hashes'][arm]==scores['files']['frames.jsonl'] and
              effects['summaries'][arm]==scores, 'effect alignment')
        evidence = root/'evidence'/arm if arm!='M' else private/'metrics/ref-v2'
        weights = WEIGHTS_SHA if arm=='M' else verify(evidence,seed,arm,panels,False)
        models[arm] = weights
        summary[arm] = {}
        for p in panels:
            stat = scores['panels'][p]
            check(stat['predictions_sha256']==digest(evidence/'predictions'/(p+'.jsonl')), 'prediction bind')
            summary[arm][p] = stat
            if arm!='M':
                base = summary['M'][p]
                check(stat['labels_sha256']==base['labels_sha256'],'label drift')
                for cc,r in stat['countries'].items():
                    b = base['countries'][cc]
                    check(all(r[x]==b[x] for x in ('threshold','n','positive','empty')), 'country drift')
    return dict(seed=seed,scope=scope,models=models,data=summary,effects=effects['panels'],draws=effects['draws'])


def original(private):
    folder = private/'metrics/ref-v2'
    baseline = checked_summary(folder,list(PANELS))
    for p in PANELS:
        check(digest(folder/'predictions'/(p+'.jsonl'))==baseline['panels'][p]['predictions_sha256'],'baseline drift')
    return dict(seed=0,scope='all',models={'M':WEIGHTS_SHA},data={'M':baseline['panels']},effects={})


def calc(x,y=0):
    return None if x is None or y is None else round((x-y)*100,6)


def score_rows(runs):
    yield ['种子','面板','国家','国码','样本数','正例','空帧','操作阈值','方案','指标层级',
           'TP','FP','FN','精确率%','召回率%','精确率比RC10M变化(百分点)','召回率比RC10M变化(百分点)',
           '同集扫描P95阈值','同集P95精确率%','同集P95召回率%','同集P95预测数',
           '小于24像素框真值数','小于24像素框召回率%','广告区域误框','背面区域误框']
    for run in runs:
        for a,panels in run['data'].items():
            for p,data in panels.items():
                for cc,stat in list(data['countries'].items())+[('micro',data['micro']),('macro',data['macro'])]:
                    base = run['data']['M'][p]
                    ref = base[cc] if cc in ('micro','macro') else base['countries'][cc]
                    for what,level in TYPES.items():
                        z = stat[what]
                        high = stat.get('p95',{}).get(what) or {}
                        small = stat.get('small24',{}) if what=='box' else {}
                        yield [run['seed'] or '',PANELS[p],dict(CC,micro='微平均',macro='宏平均')[cc],cc,
                               stat['n'],stat.get('positive'),stat.get('empty'),stat.get('threshold'),
                               (a+' '+ARMS[a]) if a!='M' else 'RC10M',level,z.get('tp'),z.get('fp'),z.get('fn'),
                               calc(z['p']),calc(z['r']),calc(z['p'],ref[what]['p']),calc(z['r'],ref[what]['r']),
                               high.get('threshold'),calc(high.get('p')),calc(high.get('r')),high.get('predicted'),
                               small.get('n'),calc(small.get('r')),stat.get('ad_fp') if what=='box' else None,
                               stat.get('rear_fp') if what=='box' else None]


def effect_rows(runs):
    yield ['种子','面板','国码','样本数','采集组或帧数','对照','说明','层级','指标',
           '变化(百分点)','95%下界','95%上界','有效轮数','总重抽次数']
    for run in runs:
        for p,data in run['effects'].items():
            for cc,obj in data.items():
                for name,values in obj['effects'].items():
                    for f,r in values.items():
                        metric,stat = f.split('_')
                        yield [run['seed'],PANELS[p],cc,obj['frames'],obj['units'],name,CONTRASTS[name],
                               TYPES[metric],dict(p='精确率',r='召回率')[stat],r['pp'],r.get('lo'),
                               r.get('hi'),r.get('valid'),run['draws']]


def generate(private,out,specs,stamp=None,repeats=None,appearance=None):
    private,out = private.resolve(),out.resolve()
    check(not out.exists(), 'create a fresh report')
    check(out.is_relative_to(private.parent.resolve()) and out.drive.lower()==private.drive.lower(),
          'use an independent local project directory')
    runs = [study(private,s,scope) for s,scope in specs] or [original(private)]
    check(len(set(r['seed'] for r in runs))==len(runs),'duplicate seeds')
    t = load(private/'truth/final/summary.json')
    check(t['frames']==1060 and t['replacement_boxes']==1060 and not t['approved_full_frames'],
          'truth coverage changed')
    links = {k:os.path.relpath(p,out).replace(os.sep,'/') for k,p in {
        'truth':private/'truth/final/index.html',
        'evidence':private/'truth/final/review.csv',
        'protocol':private.parent/'platform/docs/rc11-study.md',
        'distortion':private.parent/'platform/数据交付/RC11-RO/失真核查/index.html',
        'p1':private.parent/'platform/数据交付/RO-890de4a3-P1/report.html'}.items() if p.is_file()}
    check(set(links)=={'truth','protocol','p1','evidence','distortion'},'missing local references')
    stamp = stamp or datetime.now(timezone(timedelta(hours=8))).strftime('%Y-%m-%d %H:%M')
    view = dict(asof=stamp,cc=CC,panels=PANELS,arms=ARMS,links=links,runs=runs)
    extra_files = []
    if repeats:
        multiple = load(repeats/'repeats.json')
        check(multiple['seeds']==[r['seed'] for r in runs] and multiple['models']==[r['models'] for r in runs],
              'repeat model binding')
        view['repeats'] = multiple
        extra_files.append(repeats/'多种子复算.csv')
    if appearance:
        pair = load(appearance/'appearance.json')
        origin = next((r for r in runs if r['seed']==pair['seed']),None)
        check(origin and pair['restored']==419 and
              all(pair['models'][a]==origin['models'][a] for a in 'MCD'), 'appearance binding')
        view['appearance'] = {k:v for k,v in pair.items() if k!='summaries'}
        extra_files.append(appearance/'同画面牌面干预.csv')
    template = TEMPLATE.read_text('utf8')
    check(template.count('@@REPORT@@')==1,'template')
    encoded = json.dumps(view,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<','\\u003c')
    out.mkdir(parents=True)
    (out/'index.html').write_text(template.replace('@@REPORT@@',encoded),encoding='utf8')
    files = {'逐国指标.csv':score_rows(runs)}
    if specs:
        files['仿真与难例贡献.csv'] = effect_rows(runs)
    for name,rows in files.items():
        with (out/name).open('x',encoding='utf-8-sig',newline='') as f:
            csv.writer(f).writerows(rows)
    for f in extra_files:
        shutil.copyfile(f,out/f.name)
    from rc11_gallery import build as gallery
    gallery(private,out/'gallery.html',specs)
    evidence = dict(asof=stamp,panels=PANEL_SHA,thresholds=COUNTRY_SHA,policy=POLICY_SHA,
                    trials=[dict(seed=r['seed'],scope=r['scope'],models=r['models']) for r in runs],
                    files={f.name:digest(f) for f in out.iterdir() if f.is_file()})
    (out/'verification.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf8')
    return out/'index.html'


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('private',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('runs',nargs='*',help='seed:native-only, seed:primary or seed:all')
    parser.add_argument('--repeats',type=Path)
    parser.add_argument('--appearance',type=Path)
    args = parser.parse_args()
    spec = []
    for run in args.runs:
        seed,scope = run.split(':')
        check(scope in ('native-only','primary','all'),'unknown scope')
        spec.append((int(seed),scope))
    print(generate(args.private,args.out,spec,repeats=args.repeats,appearance=args.appearance))
