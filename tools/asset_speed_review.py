"""Cross-check declared numeric speeds with two independent encoders, advisory only."""
import json
from pathlib import Path
import argparse
from PIL import Image


def verify(source,out):
    import clip_ru_crop_semantics as models
    rows=[r for r in map(json.loads,source.read_text().splitlines()) if 'claimed_speed' in r and r['status']!='blocked']
    labels={str(n):f'a circular maximum speed limit sign displaying the number {n}' for n in sorted(set(r['claimed_speed'] for r in rows))}
    labels.update(end='end of speed limit sign with black diagonal stripes across the digits',zone='rectangular speed zone traffic sign with text below a circle',other='direction sign, parking sign or non-speed sign')
    models.PROMPTS['speed_audit']=labels
    try:
        model=models.Classifier()
        with out.open('w') as dest:
            for start in range(0,len(rows),24):
                batch=rows[start:start+24]
                images=[]
                for row in batch:
                    with Image.open(row['path']) as src:
                        rgba=src.convert('RGBA')
                        img=Image.new('RGB',rgba.size,'gray')
                        img.paste(rgba,mask=rgba.getchannel('A'))
                        images.append(img)
                for row,votes in zip(batch,model.score('speed_audit',images)):
                    row.update(votes=votes,agreement=len(votes)>=2 and all(v['label']==str(row['claimed_speed']) for v in votes))
                    dest.write(json.dumps(row)+'\n')
                dest.flush()
    finally:
        del models.PROMPTS['speed_audit']


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('inventory',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    verify(a.inventory,a.output)
