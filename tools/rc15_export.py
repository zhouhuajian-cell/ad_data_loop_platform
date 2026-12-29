"""Bundle only the 84 internal training-only crops and source receipts. No external pixels."""
from rc15_freeze import *
import zipfile


def export():
    local()
    f=ROOT/'real/selected.json'
    check(sha(f.read_bytes())=='0bb3a4dc7a6d4bdc1eb992958f7b4a04693138825eb7fc5f5077e5088e1ef1af','reviewed')
    source=read(f)
    original=read(ROOT/'extra/source.json')
    ix=read(ROOT/'learn/extended1501/external.json')['used']
    licenses={k:v for k,v in original['licenses'].items()}
    save(ROOT/'references.json',dict(archives=licenses,source='Panoramax',license='CC BY-SA 4.0',
        note='Auxiliary research on local real crops. Centered resize to 64 x 64. No third-party images exported.',
        labels=[original['samples'][i]for i in ix]))
    pack=ROOT/'internal-84.zip'
    entries=[]
    with zipfile.ZipFile(pack,'x') as z:
        for t in source:
            im=Path(t['path'])
            check(im.resolve()==im and ROOT in im.parents,'source')
            blob=im.read_bytes();check(sha(blob)==t['sha'],'image')
            p=Image.open(io.BytesIO(blob))
            x,y,u,v=t['box']
            dx,dy=(u-x)*.12,(v-y)*.12
            bounds=[max(0,int(x-dx)),max(0,int(y-dy)),min(p.width,math.ceil(u+dx)),min(p.height,math.ceil(v+dy))]
            buf=io.BytesIO();p.crop(bounds).save(buf,'PNG')
            data=buf.getvalue();path=t['code']+'/%03d-%02d.png'%(t['event'],t['index'])
            z.writestr(path,data)
            entries.append(dict(t,artifact=path,crop_sha256=sha(data),crop_xyxy=bounds))
        z.writestr('manifest.json',json.dumps(dict(role='Training only. Real 2M frames aligned to training XML, followed by AI visual review. Bounds use full-frame pixels. No human verification or full-frame training approval.',
                     samples=entries),ensure_ascii=False,indent=2))
    with zipfile.ZipFile(pack)as z:
        check(len(z.namelist())==85 and z.testzip() is None,'zip')
        check(all(sha(z.read(t['artifact']))==t['crop_sha256']for t in entries),'readback')
    print('verified',len(entries),sha(pack.read_bytes()))


if __name__=='__main__':export()
