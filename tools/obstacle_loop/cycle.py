"""Append-only country batches and source-bound, exhaustive review intake."""
from relay import *
from evaluate import save,write,pr,scope,CATS,NAMES,PIN
from core import predict,score_frame,valid
import sys,shutil,math,subprocess
VERS='3937dbf493a75021'
REG=Path('versions')/VERS
def ensure():
    if Path.cwd().resolve()!=Path('/data/avsynth/experiments/obstacle-loop-20261230'):raise RuntimeError('unexpected working directory')
    if shutil.disk_usage('.').free<100*1024**3:raise RuntimeError('disk reserve')
    if subprocess.check_output(['findmnt','-T','.', '-no','FSTYPE']).strip()!=b'ext4':raise RuntimeError('local required')
    if subprocess.check_output(['findmnt','-T','/mnt/logs_new','-no','SOURCE']).strip()!=b'//192.168.20.206/logs_new':raise RuntimeError('mapping')
    if 'ro' not in subprocess.check_output(['findmnt','-T','/mnt/logs_new','-no','VFS-OPTIONS']).decode().strip().split(','):raise RuntimeError('read-only required')
    manifest=read(REG/'manifest.json')
    if any(digest(f)!=v for f,v in manifest['tool'].items()):raise RuntimeError('frozen version changed')
    for d in ['batches','inbox','human','alerts']:Path(d).mkdir(exist_ok=True)
def pool():
    rows=read('panel.json')['rows']+read('supp.json')['rows']
    for file in sorted(Path('batches').glob('*.json')):
        rows.extend(read(file)['rows'])
    if len({r['sha'] for r in rows})!=len(rows):raise ValueError('unexpected duplicate')
    return {r['sha']:r for r in rows}
def output(folder,events):
    dest=Path(folder)
    tmp=dest.with_suffix('.part')
    tmp.write_text(json.dumps(events,sort_keys=True,ensure_ascii=False,indent=2));tmp.replace(dest)
def review_records(index):
    by={};invalid=[]
    current=Path('human/current.json')
    if current.exists():
        previous=read(current)['version']
        by=read(Path('human')/previous/'manifest.json')['accepted']
        for sha,v in by.items():
            if not v['withdrawn'] and digest(Path('images')/(sha+'.jpg'))!=sha:raise ValueError('source changed')
    for file in sorted(Path('inbox').glob('*.json')):
        try:
            r=read(file);sha=r['sha'];ref=index[sha]
            if r['run']!=VERS or r['source']!='human' or not r['reviewer'].strip():raise ValueError('identity')
            if r['scope']!='near-v1' or r['country']!=ref['country'] or r['segment']!=ref['segment']:raise ValueError('wrong source')
            if type(r['revision'])!=int or r['revision']<1 or type(r['withdrawn'])!=bool:raise ValueError('revision')
            if not r['withdrawn']:
                if set(r['complete'])!=set(CATS):raise ValueError('not exhaustive')
                if any(not scope(b,c) for c,b in r['gt']):raise ValueError('outside reviewed size')
                score_frame(CATS,r['gt'],r['ignore'],[])
                if digest(Path('images')/(sha+'.jpg'))!=sha:raise ValueError('content changed')
            if sha not in by or r['revision']>by[sha]['revision']:by[sha]=r
            elif r['revision']==by[sha]['revision'] and r!=by[sha]:raise RuntimeError('conflicting revisions')
        except (KeyError,ValueError,TypeError,OSError,IndexError) as err:
            invalid.append([file.name,str(err)])
    output('alerts/invalid.json',invalid)
    if invalid:raise ValueError('incomplete human import; prior published snapshot preserved')
    return by
def prepared(index):
    for sha,r in index.items():
        p=Path('results')/(sha+'-960.json')
        if not p.exists():continue
        x=read(p)
        if x['sha']!=sha or x['weights']!=PIN or x['imgsz']!=960:raise ValueError('prediction binding')
        yield sha,predict('base',x['boxes'],[])
def training_candidates(index,accepted):
    # Approval is separate from scoring. Keep the entire recording out of training if any frame is audit.
    reserved={r['segment'] for r in index.values() if 'random' in r['arm']}
    approved=[]
    for sha,a in sorted(accepted.items()):
        if a['withdrawn'] or a.get('approve_training') is not True:continue
        if index[sha]['segment'] in reserved or index[sha]['arm'].endswith('random'):continue
        if a.get('ignore'):continue
        approved.append(dict(sha=sha,revision=a['revision'],country=a['country'],gt=a['gt'],segment=a['segment']))
    return approved
def ingest(db):
    index=pool();accepted=review_records(index)
    rows=[];errs=[];total=collections.defaultdict(collections.Counter)
    candidates=[];split_by_segment={}
    for sha,pp in prepared(index):
        ref=index[sha];cc=ref['country'];ann=accepted.get(sha)
        partition='audit' if 'random' in ref['arm'] else 'dev'
        if not ann or ann['withdrawn']:
            candidates.append(dict(sha=sha,country=cc,segment=ref['segment'],arm=ref['arm'],partition=partition,run=VERS,scope='near-v1'))
            continue
        if split_by_segment.setdefault(ref['segment'],partition)!=partition:raise ValueError('segment leakage')
        counts,_,mistakes=score_frame(CATS,ann['gt'],ann['ignore'],pp)
        for c,v in counts.items():
            total[cc,c,partition].update(v)
        for e in mistakes:
            errs.append(dict(sha=sha,country=cc,revision=ann['revision'],partition=partition,arm='base',run=VERS,
                             source='human',state='confirmed',**e))
        rows.append((sha,key(ann),key(pp)))
    output('review/pending.local',candidates)
    revision=key([VERS,rows,sorted((k,key(r)) for k,r in accepted.items()),digest(__file__)])
    metrics=[]
    for cc in sorted(p.stem for p in (INDEX/'db').glob('??.sqlite')):
        for group in ('dev','audit'):
            for c,name in zip(CATS,NAMES):
                v=total[cc,c,group]
                metrics.append([cc,group,name,v['frames']]+([v[x] for x in ('gt','pred','tp','fp','fn')]+list(pr(v))+list(pr(v,'img_')) if v['frames'] else [None]*11))
    d=Path('human')/revision;d.mkdir(exist_ok=True)
    save(d/'manifest.json',dict(run=VERS,policy='base',revision=revision,records=rows,accepted=accepted))
    save(d/'approved.local',training_candidates(index,accepted))
    write(d/'pr.csv',['国家','分组','类别','已审核图','真值框','预测框','TP','FP','FN','框P','框R','框F1','图P','图R','图F1'],metrics)
    with db:
        db.execute("delete from head where source='human'")
        for e in errs:record(db,'human',key(e),revision,e)
    output('human/current.json',dict(version=revision,verified_frames=len(rows),awaiting=len(candidates),errors=len(errs)))
    return len(rows),len(candidates)
def cycle():
    ensure()
    with contextlib.closing(sqlite3.connect('feedback.sqlite')) as db:
        refresh(db);a=ingest(db)
        counts=[list(r) for r in db.execute('select source,country,category,kind,count(*) from current_feedback group by 1,2,3,4 order by 1,2,3,4')]
        output('feedback-status.json',dict(updated=time.strftime('%F %T'),counts=counts,human_and_pending=a))
        print(time.strftime('%F %T'),a,len(counts),flush=True)
if __name__=='__main__':
    import fcntl
    lease=open('cycle.lock','a');fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
    cycle()
