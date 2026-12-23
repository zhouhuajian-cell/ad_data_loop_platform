#!/usr/bin/env python3
"""VLM+conf0.5 槽位扫描：只保留 VLM 确认形状、尺寸>=24、剔除亮绿/紫商业牌。"""
import glob, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import cv2, numpy as np
from replace_sign import detect_signs
import sign_shape_vlm as VLM

MIN = 24

def blacklisted(img, b):
    try:
        x1,y1,x2,y2=[int(v) for v in b]
        roi=img[max(0,y1):y2, max(0,x1):x2]
        if not roi.size: return False
        hsv=cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        h,s,v=hsv[...,0],hsv[...,1],hsv[...,2]
        green=((h>=35)&(h<=95)&(s>80)&(v>60)).mean()
        purple=((h>=125)&(h<=165)&(s>80)&(v>60)).mean()
        return green>0.35 or purple>0.35
    except Exception:
        return False

def geometry_shape_gate(img, b):
    """Geometry hint from sign-colour foreground (blue/red only).

    Broad high-saturation masks include dirt/sky and inflate fill to ~0.95;
    use traffic-sign hue bands plus S>=110 so a round sign stays ~0.78 fill.
    """
    try:
        x1,y1,x2,y2=[int(v) for v in b]
        roi=img[max(0,y1):max(0,y2), max(0,x1):max(0,x2)]
        if roi.shape[0]<8 or roi.shape[1]<8: return None
        hsv=cv2.cvtColor(roi,cv2.COLOR_BGR2HSV); h,s,v=hsv[...,0],hsv[...,1],hsv[...,2]
        blue=((h>=85)&(h<=140)&(s>110)&(v>50))
        red=(((h<=12)|(h>=168))&(s>110)&(v>55))
        for color,mk in (('blue',blue),('red',red)):
            m=(mk.astype(np.uint8)*255)
            if m.sum()==0: continue
            m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8))
            cnts,_=cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
            if not cnts: continue
            c=max(cnts,key=cv2.contourArea); area=cv2.contourArea(c); per=cv2.arcLength(c,True)
            bx,by,bw,bh=cv2.boundingRect(c)
            fill=area/float(max(1,bw*bh)); circ=4*np.pi*area/max(1,per*per); asp=bw/float(max(1,bh))
            if (0.75<=asp<=1.30 and 0.60<=fill<=0.82 and circ>=0.68 and area>100
                    and len(cv2.approxPolyDP(c,0.02*per,True))>=6):
                return 'circle'
    except Exception:
        return None
    return None


def main():
    root=sys.argv[1]; out=sys.argv[2]
    from perception_engine import frame_evidence_lookup, frame_reference, sign_candidates
    import source_frames
    evidence = frame_evidence_lookup(os.path.dirname(root)) if os.path.isfile(root) else {}
    os.makedirs(os.path.join(out,'annotations'), exist_ok=True)
    if os.path.isfile(root):
        with open(root, encoding='utf-8') as f:
            pool = json.load(f)
        fs = list(dict.fromkeys(str(frame.get('path') or '') for frame in pool.get('frames', []) if frame.get('path')))
        if not fs:
            raise ValueError('清洗池没有可用图片')
    else:
        fs=sorted(glob.glob(os.path.join(root,'**','*.jpg'), recursive=True))+sorted(glob.glob(os.path.join(root,'**','*.jpeg'), recursive=True))
    made=0
    for idx,p in enumerate(fs):
        try: img=source_frames.bgr(p)
        except Exception: img=None
        if img is None: continue
        try: dets=detect_signs(img, conf=0.5)
        except Exception: dets=[]
        item = evidence.get(os.path.realpath(p))
        dets = sign_candidates(dets, item, img.shape[1], img.shape[0], MIN)
        dets=[d for d in dets if (d.get('bbox') and len(d['bbox'])==4 and min(d['bbox'][2]-d['bbox'][0], d['bbox'][3]-d['bbox'][1])>=MIN)]
        if not dets: continue
        crops=[]
        for d in dets:
            b=d['bbox']; c=VLM.crop_from_bbox(img,b,0.12)
            crops.append(c if c is not None else np.zeros((8,8,3),np.uint8))
        try: labels=VLM.classify(crops, batch_size=min(4,len(crops)))
        except Exception as e:
            print('  vlm fail', idx, e, flush=True); continue
        objs=[]
        for d,lb in zip(dets,labels):
            sh=lb[0]
            if sh=='unknown': continue
            if blacklisted(img,d['bbox']): continue
            g=geometry_shape_gate(img,d['bbox'])
            if g is not None and g!=sh:
                continue
            objs.append({'class':str(d.get('class')),'shape':sh,'bbox':[float(v) for v in d['bbox']],'source_bbox':[float(v) for v in d['bbox']],'category':'slot_vlm'})
        if not objs: continue
        stem='V%04d__%s'%(made, os.path.splitext(os.path.basename(p))[0])
        ann={'image':p,'source_image':os.path.basename(p),'source_perception':frame_reference(item),'width':img.shape[1],'height':img.shape[0],'objects':objs}
        json.dump(ann, open(os.path.join(out,'annotations',stem+'.json'),'w',encoding='utf-8'), ensure_ascii=False)
        made+=1
        if made%100==0: print('  %s made=%d scanned=%d'%(os.path.basename(root),made,idx+1), flush=True)
    print('  DONE %s frames=%d scanned=%d'%(root,made,len(fs)), flush=True)

if __name__=='__main__':
    main()
