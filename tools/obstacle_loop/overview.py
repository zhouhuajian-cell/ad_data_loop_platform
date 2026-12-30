from cycle import *
from PIL import Image
import io,base64
def build():
    index=pool()
    ref=read('review/v1.local')
    selected=read(REG/'choice.json')['selected']
    errors=collections.defaultdict(list)
    for _,e in read(REG/'errors.local'):
        if e['arm']!='strict':errors[e['sha']].append(e)
    items=[]
    for sha,x in sorted(ref.items(),key=lambda e:e[1]['id']):
        im=Image.open(Path('images')/(sha+'.jpg')).convert('RGB').resize((960,540))
        buf=io.BytesIO();im.save(buf,format='JPEG',quality=85)
        items.append(dict(id=x['id'],cc=x['country'],arm=x['arm'],split=x['split'],gt=x['gt'],ignore=x['ignore'],
            errors=errors[sha],jpg=base64.b64encode(buf.getvalue()).decode()))
    with (REG/'pr.csv').open(encoding='utf-8-sig') as f:
        rows=[r for r in list(csv.reader(f))[1:] if r[2]!='strict']
    payload=dict(rows=rows,items=items,labels=dict(zip(CATS,NAMES)),version=VERS)
    html=Path('view.html').read_text().replace('__PAYLOAD__',json.dumps(payload,ensure_ascii=False).replace('<','\\u003c'))
    Path('results/overview.html').write_text(html)
if __name__=='__main__':build()
