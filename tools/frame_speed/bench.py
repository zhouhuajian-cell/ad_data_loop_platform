import sys,time,statistics,json,io,hashlib
sys.path.extend(['/opt/ue5_synth/dashboard','/opt/ue5_synth/tools'])
import frame_results as r,frame_screen as s,frame_speed as fs
d=s.job('1f4c8401b82b42e691cc183e8aaab991')
def run(d,n,label='',order='score_desc'):
    t=time.monotonic()
    old=r.detail(s,d,n,label,order)
    u=time.monotonic()
    new=r.fast_detail(s,d,n,label,order)
    v=time.monotonic()
    assert new==old,[k for k in old if old[k]!=new.get(k)]
    print('match',d.name[:5],n,order,old['filtered'],round(u-t,3),round(v-u,3))
    return old
first=run(d,1)
for n in [2,2100,4165]:run(d,n)
def timed(f):
    t=time.monotonic();a=f()
    return a,(time.monotonic()-t)*1000
def stats(a):return [round(x,2) for x in (statistics.median(a),sorted(a)[int(len(a)*.95)],max(a))]
print('page ms',stats([timed(lambda:r.fast_detail(s,d,1+i*37,'','score_desc'))[1] for i in range(100)]))
def thumb(row):
    return fs.thumb(s,dict(id=[d.name],image=[row['sha256']]))
lat=[]
for row in first['rows']:
    data,t=timed(lambda:thumb(row))
    lat.append(t)
    raw,im,_=s.read_image(row['path'])
    im.thumbnail((480,320))
    out=io.BytesIO();im.save(out,format='JPEG',quality=88)
    assert s.sha(raw)==row['sha256'] and data==out.getvalue()
print('15 exact cold ms',stats(lat))
print('hot ms',stats([timed(lambda:thumb(row))[1] for _ in range(4) for row in first['rows']]))
run(d,2,'','priority')
run(d,1,max(first['label_counts'],key=first['label_counts'].get))
for f in sorted(s.ROOT.glob('*/rows.json'),key=lambda f:f.stat().st_size):
    if (f.parent/'approved.json').exists() and f.stat().st_size>10000:
        run(f.parent,1);break
