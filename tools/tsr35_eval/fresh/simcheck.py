from pathlib import Path
import os,sys,json,collections
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
import cv2,numpy as np
from geometry import metrics
cv2.setNumThreads(1)
sys.path.insert(0,'/opt/ue5_synth/tools')
from tsr_sign_render import render_sign
from tsr_xml_review import resolve,bounds,export_annotation
from pipeline6 import _guess_asset_shape
import tsr_sim_v2
from delivery_export import export_tsr_frame
capture=[]
native=tsr_sim_v2.clean_2d_render
def record(*args,**kw):
    pair=native(*args,**kw)
    if pair[0] is not None:capture.append(pair[0][2])
    return pair
tsr_sim_v2.clean_2d_render=record
load=lambda p:json.loads(Path(p).read_bytes())
srcs={(Path(k).parent.name,Path(k).name):Path(k) for k in load('selected-inputs.json')}
byid={x['sha']:x for x in map(json.loads,open('panel.jsonl'))}
T=Path('boxlab');T.mkdir(exist_ok=True)
assets=Path('/data/tsr_library_v2')
def pick(country,shape):
    base=assets/country
    choices={'circle':['speed_limit_40','speed_limit_60','speed_limit_30','speed_limit_20','prohibition_no_entry'],'triangle':['warning_children','warning_child','warning_construction_sign'],'rect':['speed_limit_zone_30','speed_limit_zone_50']}
    for tag in choices.get(shape,[]):
        f=base/(tag+'.png')
        if not f.is_file():continue
        a=cv2.imread(str(f),-1)
        if a.ndim==3 and a.shape[2]==4 and _guess_asset_shape(a)==shape:return tag,a
    return None
def prepare(z):
    sha,cc,b,t,c=z
    if sha not in byid:return
    r=byid[sha];p=srcs[r['group'],r['source']]
    xml=T/(sha+'.xml')
    if not xml.exists():xml.write_bytes(p.read_bytes())
def run():
    records=[]
    selected=[z for z in load('geo.local') if z[4] in ['max_speed','Ban_NoEntry','Ban_TurnLeft','Ban_TurnRight','Ban_Turn','Warning_Child','Warning_SideWalk','Warning_ConstructionSign','WARNING_TURNLEFT','WARNING_TURNRIGHT','WARNING_WINDINGROAD','E_SIGN_PROHIBITION_SPEED_LIMIT_ZONE'] and z[0] in byid]
    with ThreadPoolExecutor(3) as pool:list(pool.map(prepare,{z[0]:z for z in selected}.values()))
    print('selected',len(selected),flush=True)
    for ix,(sha,cc,b,t,c) in enumerate(selected):
        path=Path('images')/(sha+'.jpg')
        xml=T/(sha+'.xml')
        nodes=ET.parse(xml).findall('.//TrafficSign/Object')
        try:node=resolve(b,nodes)
        except ValueError:continue
        if node is None or metrics(bounds(node),t)[0]<.99:continue
        shape={'CIRCLE':'circle','TRIANGLE':'triangle','RECTANGLE':'rect'}.get(node.get('shape'))
        asset=pick(cc,shape)
        if not asset:continue
        tag,a=asset
        image=cv2.imread(str(path));h,w=image.shape[:2]
        others=[bounds(n) for n in nodes if n is not node and n.get('edgePts01X')]
        capture.clear()
        try:out,info=render_sign(image,b,a,shape,coverage_bbox=b,neighbors=others)
        except Exception as e:
            print('render failure',type(e).__name__,str(e)[:70],flush=True);continue
        if not info.get('ok'):continue
        z={'i':ix,'src':sha,'cc':cc,'gt':t,'det':b,'draw':list(map(float,info['bbox'])),'fit':info.get('fit_mode'),'cls':tag,'shape':shape}
        if capture and info.get('fit_mode')=='tsr_sim_v2':
            ys,xs=np.where(capture[-1]>0)
            z['mask']=[int(xs.min()),int(ys.min()),int(xs.max()+1),int(ys.max()+1)]
        l,y,u,v=map(int,info['bbox'])
        z['metrics']=metrics(z['draw'],t)
        records.append(z)
        np.savez_compressed(T/(str(ix)+'.npz'),patch=out[y:v,l:u],mask=capture[-1][y:v,l:u] if capture else np.empty((0,0)))
    Path('render.local').write_text(json.dumps(records))
    print('tested',len(records),collections.Counter((z['shape'],z['fit']) for z in records),flush=True)
    if records:print(np.mean([z['metrics'] for z in records],0))
if __name__=='__main__':run()
