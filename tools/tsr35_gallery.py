"""Offline equal-window comparison of the source and both registered renders."""
import json,cv2,hashlib
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from tsr33_run import rows

def records(d):
    rs,qs,ss=[rows(d+"/"+k+".jsonl") for k in ("result","qc","semantic")]
    assert len(rs)==len(qs)==len(ss)==43
    result={}
    for r,q,s in zip(rs,qs,ss):
        assert r["output_sha"]==q["output_sha"]==s["output_sha"]
        check="通过" if q["accepted"] and q["qc3_class_id"]==1 and s["decision"]=="support" else "待复核"
        result[r["idx"]]=r,check
    return result

def main():
    old=records("prior/noentry")
    new=records("split")
    assert old.keys()==new.keys()
    dest=Path("gallery")
    dest.mkdir()
    font=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',18)
    items=[]
    for key in sorted(old,key=lambda k:(k!="B204",k)):
        r,bo=old[key]
        s,bn=new[key]
        g=s["noentry"]
        assert all(g[k]==r["noentry"][k] for k in ("axes","center","scale"))
        assert s["sha"]==r["sha"] and s["src_box"]==r["src_box"]
        x,y,u,v=map(round,r["src_box"])
        h=round(max(u-x,v-y)*.77)
        sheet=Image.new("RGB",(1216,453),"#f4f7fa")
        draw=ImageDraw.Draw(sheet)
        for i,(p,tag,digest) in enumerate([(r["original"],"实采原图",s["sha"]),(r["path"],"V3.4",r["output_sha"]),(s["path"],"V3.5",s["output_sha"])]):
            buf=Path(p).read_bytes()
            assert hashlib.sha256(buf).hexdigest()==digest
            im=cv2.imdecode(np.frombuffer(buf,np.uint8),1)
            if not i:src=im
            else:
                # All pixels outside the sign ROI are required to be bit-identical.
                a,b=max(0,x-10),max(0,y-10)
                assert all(np.array_equal(src[sl],im[sl]) for sl in (np.s_[:b],np.s_[v+10:],np.s_[:,:a],np.s_[:,u+10:]))
            l=min(max(0,(x+u)//2-h),im.shape[1]-h*2)
            t=min(max(0,(y+v)//2-h),im.shape[0]-h*2)
            tile=Image.fromarray(im[t:t+2*h,l:l+2*h,::-1]).resize((396,396),Image.Resampling.BICUBIC)
            sheet.paste(tile,(8+i*402,48))
            draw.text((12+i*402,12),tag,font=font,fill="#006857" if i==2 else "#18314c")
        draw.text((318,12),key,font=font,fill="#456580")
        sheet.save(dest/(key+".png"),compress_level=2)
        items.append(dict(idx=key,cc=r["country"],old=bo,new=bn,size=round(g["axes"][0]),
                          sigma=round(g["luma_sigma"],2),wear=round(g["paint_variation"],1)))
    (dest/"index.html").write_text(Path("tsr35_gallery.html").read_text().replace("/*ITEMS*/",json.dumps(items,ensure_ascii=False)))
    print("verified",len(items))

if __name__=="__main__":main()
