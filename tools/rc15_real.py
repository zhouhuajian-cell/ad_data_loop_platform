"""Read only the 2M streams around training events. No prediction or validation imagery."""
import bisect,datetime as dt
from rc15_freeze import *
from rc15_samples import WEAK

BASE=Path('/mnt/logs_new/018_LYNK01-001/overseas/Europe')
DEST=ROOT/'real'
SECS=120


def distance(t,stamps):
    i=bisect.bisect_left(stamps,t)
    return min((abs(t-z) for z in stamps[max(0,i-1):i+1]),default=float('inf'))


def dates(path):
    return dt.datetime.utcfromtimestamp(float(Path(path).stem)+28800).strftime('%Y%m%d')


def guard(p):
    check(BASE in p.parents and p.resolve()==p and os.statvfs(p).f_flag & os.ST_RDONLY,'read-only source')


def locate(cc,date):
    base=BASE/cc
    if cc=='DE':base=base/'2026'/str(int(date[4:6]))
    elif cc=='CZ':base=base/'2026'
    day=base/date
    if not day.exists():return []
    result=[]
    def visit(p,d):
        if p.is_symlink():return
        if p.name=='cam_st_x2f_front':
            guard(p)
            for t in p.iterdir():
                m=re.fullmatch(r'M57_2M_.+_(2026\d{4})_(\d{6})_(\d{3,})',t.name)
                if not m:continue
                start=dt.datetime.strptime(m[1]+m[2],'%Y%m%d%H%M%S').replace(tzinfo=dt.timezone(dt.timedelta(hours=8))).timestamp()
                result.append((start+60*int(m[3]),str(t)))
            return
        if d<=0:return
        for f in p.iterdir():
            if (f.name.lower()=='vin_device_2m' or f.name=='cam_st_x2f_front' or
                    re.fullmatch(r'\d{4}-\d+(?:_2[mM])?',f.name)) and f.is_dir():visit(f,d-1)
    visit(day,5)
    return result


def mine():
    local()
    check(DEST.resolve()==DEST and os.statvfs(BASE).f_flag&os.ST_RDONLY,'local output/read-only share')
    (DEST/'frames').mkdir(parents=True,exist_ok=True)
    road=ROOT/'road'
    stamps=[float(Path(t['path']).stem) for t in map(json.loads,(SIGN/'sign-data/val.jsonl').read_bytes().splitlines())]
    stamps+=[t['time'] for t in map(json.loads,(road/'manifest.jsonl').read_bytes().splitlines())]
    for file in [OLD/'panels1/native.jsonl',OLD/'negcal1/negative.jsonl']:
        stamps.extend(r['time'] for r in map(json.loads,file.read_bytes().splitlines()) if 'time' in r)
    stamps.sort()
    old=existing()
    rows=[]
    for r in map(json.loads,(SIGN/'sign-data/train.jsonl').read_bytes().splitlines()):
        if r['code'] not in WEAK or r['country'] not in ['AT','CZ','SK','DE']:continue
        t=float(Path(r['path']).stem)
        if distance(t,stamps)<SECS+3:continue
        rows.append((t,r))
    groups=[]
    for t,r in sorted(rows,key=lambda a:a[0]):
        if not groups or groups[-1][-1][1]['code']!=r['code'] or t-groups[-1][-1][0]>4:groups.append([])
        groups[-1].append((t,r))
    inventory=read(road/'inventory.json')
    clips=defaultdict(list)
    for v in inventory:clips[v['country']].append((v['start'],v['path']))
    groups.sort(key=lambda g:(g[0][1]['country'] not in ('AT','CZ'),g[0][1]['code']=='E_SIGN_CITY_LIMIT',g[0][0]))
    print('events',Counter((g[0][1]['country'],g[0][1]['code'])for g in groups))
    pages={};seen=set();outputs=[]
    for i,g in enumerate(groups):
        center,r=max(g,key=lambda z:min(z[1]['box'][2]-z[1]['box'][0],z[1]['box'][3]-z[1]['box'][1]))
        cc=r['country'];code=r['code'];date=dates(r['path'])
        if cc in ('DE','SK') and (cc,date) not in clips:
            clips[cc,date]=locate(cc,date)
            print('inventory',cc,date,len(clips[cc,date]))
        eligible=clips[cc]+clips[cc,date]
        entries=[]
        for start,name in sorted(eligible,key=lambda x:abs(x[0]+30-center))[:5]:
            if abs(start+30-center)>130:continue
            if name not in pages:
                p=Path(name);guard(p)
                pages[name]=[(int(m[1])/1000,p/k) for k in os.listdir(p)
                    if (m:=re.fullmatch(r'\d+_(\d{13})_13_\d+\.jpg',k))]
            entries.extend((t,f) for t,f in pages[name] if abs(t-center)<2.5 and distance(t,stamps)>SECS)
        if not entries:continue
        selected=[]
        for step in range(-9,8):
            t,f=min(entries,key=lambda a:abs(a[0]-center-step*.18))
            if abs(t-center-step*.18)>.12 or f in seen:continue
            seen.add(f);guard(f);img=f.read_bytes();sid=sha(img)
            if sid in old:continue
            old[sid].add('real')
            with Image.open(io.BytesIO(img)) as im:
                if im.size!=(1920,1080):continue
                im.verify()
            write(DEST/'frames'/(sid+'.jpg'),img)
            selected.append(dict(sha=sid,time=t,source=str(f),gap=distance(t,stamps)))
        if selected:
            event=dict(id=i,country=cc,code=code,anchor=r,center=center,frames=selected)
            save(DEST/('event-%03d.json'%i),event);outputs.append(event)
            print('event',i,cc,code,len(selected))
    save(DEST/'events.json',outputs)
    print('finished',len(outputs),sum(len(e['frames']) for e in outputs))


if __name__=='__main__':mine()
