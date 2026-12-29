"""Opt-in RC10M profile for the platform's prescreen and render-selected workers."""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from rc10m_infer import VERSION, WEIGHT, POLICY

BASE=Path('/data/avsynth/state/rc10m-loop')
PROFILE='RC10M:'
EXT={'.jpg','.jpeg','.png'}
SHAPES={'circle','triangle','square','rect','diamond','hexagon','octagon'}


def save(path, payload):
    path=Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent,mode='w',delete=False) as f:
        json.dump(payload,f,ensure_ascii=False,allow_nan=False)
    os.replace(f.name,path)


def files(root,limit):
    for folder,dirs,names in os.walk(root):
        dirs[:]=sorted(x for x in dirs if not x.startswith('.') and not os.path.islink(os.path.join(folder,x)))
        for name in sorted(names):
            path=Path(folder)/name
            if path.suffix.lower() in EXT and not path.is_symlink() and path.is_file():
                yield path
                limit-=1
                if not limit:return


class Inference:
    child=None
    def infer(self,path,sha):
        dest=BASE/VERSION/(sha+'.json')
        if dest.is_file():
            return json.loads(dest.read_bytes()),True
        if self.child is None:
            self.child=subprocess.Popen([sys.executable,'-Bu',str(Path(__file__).with_name('rc10m_infer.py'))],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
            if self.child.stdout.readline().strip()!='READY':
                raise RuntimeError('RC10M 启动失败，请检查 GPU 占用及模型版本')
        print(json.dumps(dict(path=str(path),sha=sha)),file=self.child.stdin,flush=True)
        msg=self.child.stdout.readline()
        if not msg:raise RuntimeError('RC10M 推理中断')
        scores=json.loads(msg)
        save(dest,scores)
        return scores,False

    def close(self):
        if self.child:
            self.child.stdin.close()
            try:self.child.wait(timeout=15)
            except subprocess.TimeoutExpired:
                self.child.terminate()
                self.child.wait(timeout=10)


def screen(a):
    import cv2,numpy as np
    from batch_replace import std_shape
    model=Inference()
    state=dict(model=VERSION,done=0,total=0,hits=0,usable=0,unreadable=0,cached=0,finished=False)
    records=[]
    try:
        from rc10m_countries import choose, rules, threshold, capability
        config=rules()
        requested,_,mode=a.pin_class[len(PROFILE):].partition(':')
        country=choose(requested,a.dir,config)
        default=threshold(country,config)
        if mode=='DEFAULT' or requested=='AUTO':a.conf=default
        elif mode:raise ValueError('未知阈值模式')
        if not .01<=a.conf<=.99 or not 16<=a.min_px<=512 or not 1<=a.limit<=3000:
            raise ValueError('请选择支持的国家，阈值 0.01–0.99，最小边 16–512，数量 1–3000')
        root=Path(a.dir).resolve(strict=True)
        if not any(base in (root,*root.parents) for base in map(Path,('/mnt','/data','/opt/ue5_releases/tsr-loop-rc10m-20261228/demo'))):
            raise ValueError('仅支持数据目录')
        task=re.fullmatch(r'prescreen_([a-f0-9]{10})[.]json',Path(a.out).name)[1]
        (BASE/VERSION).mkdir(mode=0o700,parents=True,exist_ok=True)
        (BASE/'jobs').mkdir(mode=0o700,exist_ok=True)
        sources=list(files(root,a.limit))
        for path in sources:
            choose(country,path.parent,config)
        review_required=country not in config['existing']
        state.update(total=len(sources),country=country,cut=a.conf,min_px=a.min_px,
                     review_required=review_required,default_cut=default,
                     threshold_source='country' if country in config['thresholds'] else 'generic')
        # This supplementary view never changes the threshold, canonical job record or simulation.
        priority=None
        try:
            from tsr_precision_index import PriorityIndex,load_profile
            selected=load_profile(VERSION,WEIGHT,POLICY)
            if selected is not None:
                priority=PriorityIndex(selected,task,country,a.conf)
        except Exception:
            state['priority_error']='优先结果配置不可用，已保留原始检测'
        save(a.progress,state)
        samples=[]
        sample_idx={int((i+.5)*len(sources)/min(60,len(sources))) for i in range(min(60,len(sources)))}
        for i,path in enumerate(sources):
            try:
                raw=path.read_bytes()
                im=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR|cv2.IMREAD_IGNORE_ORIENTATION)
                if im is None:raise ValueError('无法解码')
                from PIL import Image
                import io
                with Image.open(io.BytesIO(raw)) as pic:
                    if pic.getexif().get(274,1)!=1:raise ValueError('EXIF orientation')
            except (ValueError,OSError,cv2.error):
                state['unreadable']+=1
                state['done']=i+1
                save(a.progress,state)
                continue
            sha=hashlib.sha256(raw).hexdigest()
            dets,cached=model.infer(path,sha)
            state['cached']+=int(cached)
            H,W=im.shape[:2]
            accepted=[]
            for det in dets:
                x,y,u,v=det['bbox']
                if not (a.conf<=det['conf']<=1 and 0<=x<u<=W and 0<=y<v<=H):continue
                shape=std_shape(im,det['bbox'])
                use=min(u-x,v-y)>=a.min_px and shape in SHAPES
                accepted.append(dict(det,**{'class':'traffic sign'},w=u-x,h=v-y,shape=shape,usable=use))
            count=sum(h['usable'] for h in accepted)
            state['hits']+=int(bool(accepted))
            state['usable']+=int(bool(count))
            stem=f'rc10m_{task}_{i:06d}'
            if priority is not None:
                try:
                    priority.add(stem,path,sha,W,H,accepted)
                except Exception:
                    state['priority_error']='优先结果记录异常，已保留原始检测'
                    priority=None
            if i in sample_idx:
                samples.append(dict(sha=sha,path=str(path),stem=stem,
                                    score=max((v['conf'] for v in dets),default=0)))
            if count:
                rec=dict(stem=stem,path=str(path),file=path.name,seq=path.parent.name,sha=sha,
                         width=W,height=H,n=len(accepted),usable=count,dets=accepted,country=country,
                         model=VERSION,cut=a.conf,min_px=a.min_px,task=task,review_required=review_required)
                save(BASE/'jobs'/(stem+'.json'),rec)
                records.append(rec)
            state['done']=i+1
            if i%5==0:save(a.progress,state)
        if not sources:raise ValueError('未找到 JPG 或 PNG 图片')
        if state['unreadable']==len(sources):raise ValueError('没有可读的正向图片')
        state.update(materials=capability(country),samples=samples,source_dir=str(root))
        extra={}
        if priority is not None:
            try:
                view=priority.finish(state)
                state['priority']=view['meta']
                extra['priority_index']=view
            except Exception:
                state['priority_error']='优先结果校验失败，已保留原始检测'
        save(a.out,dict(state,ok=True,usable_hits=state['usable'],dir=str(root),finished=True,
                        results=records,**extra))
        state['finished']=True
    except Exception as exc:
        state.update(error=str(exc)[:240],finished=True,ok=False)
        import traceback
        traceback.print_exc()
    finally:
        save(a.progress,state)
        model.close()
    return int('error' in state)


def restore(stem,path,country,raw,im):
    if not re.fullmatch(r'rc10m_[a-f0-9]{10}_[0-9]{6}',stem):raise ValueError('invalid frame key')
    rec=json.loads((BASE/'jobs'/(stem+'.json')).read_bytes())
    if (rec['path']!=path or rec['country']!=country or rec['model']!=VERSION or rec['stem']!=stem or
        rec['sha']!=hashlib.sha256(raw).hexdigest() or [rec['height'],rec['width']]!=list(im.shape[:2])):
        raise ValueError('源图、模型或国家已变化，请重新检测')
    return rec


def materials(table,shape,pin,seed):
    from tsr_shape_guard import allowed_material,asset_geometry
    options=sorted(table.items())
    if not options:return
    start=int(seed[:8],16)%len(options)
    for cls,path in options[start:]+options[:start]:
        if pin and cls!=pin:continue
        if allowed_material(path) and asset_geometry(path)[0]==shape:
            yield cls,path


def verify_render(model,path,objects,cut):
    """Match the final JPEG to rendered regions, without altering independent QC."""
    from quality_contract import iou
    sha=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    remaining=list(model.infer(path,sha)[0])
    for obj in objects:
        best=max(remaining,key=lambda v:iou(obj['bbox'],v['bbox']),default=None)
        overlap=float(iou(obj['bbox'],best['bbox'])) if best else 0.
        if overlap>=.50:remaining.remove(best)
        obj['rc10m_check']=dict(iou=round(overlap,4),cut=cut,
            confidence=best['conf'] if overlap>=.50 else None,
            matched=bool(overlap>=.50 and best['conf']>=cut))
    return sha
