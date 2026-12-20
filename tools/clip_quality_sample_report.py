#!/usr/bin/env python3
"""Generate a reproducible visual review sample from current source frames."""
import argparse, json, random, sqlite3, zlib
from pathlib import Path
from PIL import Image, ImageDraw
import source_frames

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--seed',type=int,default=20261220);p.add_argument('--per-group',type=int,default=2);p.add_argument('--all-dims',action='store_true');a=p.parse_args()
    if not 1<=a.per_group<=100: p.error('--per-group must be between 1 and 100')
    rng=random.Random(a.seed)
    c=sqlite3.connect('file:/data/avsynth/state/clip_flow/clips.db?mode=ro',uri=True,timeout=30);c.row_factory=sqlite3.Row
    categories=[('scene','verified'),('scene','pending'),('scene','unknown'),
                ('weather','verified'),('weather','pending'),('weather','unknown'),
                ('static_obstacles','verified'),('static_obstacles','unknown'),
                ('events','verified'),('events','unknown')]
    if a.all_dims:
        categories += [(dim,state) for dim in ('time','objects','traffic_sign','road_shape','road_surface','junction')
                       for state in ('verified','unknown')]
    samples=[];seen=set()
    for dim,state in categories:
        rows=c.execute("""SELECT q.id FROM clip_quality q
          JOIN evidence_records e USING(id) JOIN clips c USING(id) JOIN evidence_queue x USING(id)
          WHERE q.dim=? AND q.state=? AND q.src=c.src_hash AND e.source_hash=c.src_hash
          AND q.updated=e.updated AND c.active=1 AND x.state='done' AND x.context_state='done'
          ORDER BY q.id""",(dim,state)).fetchall()
        ids=[row['id'] for row in rows];rng.shuffle(ids)
        for uid in ids:
            row=c.execute("""SELECT q.id,q.payload,e.evidence,e.confirmed FROM clip_quality q
                  JOIN evidence_records e USING(id) JOIN clips c USING(id) JOIN evidence_queue x USING(id)
                  WHERE q.id=? AND q.dim=? AND q.state=? AND c.active=1 AND q.src=c.src_hash
                  AND e.source_hash=c.src_hash AND q.updated=e.updated AND x.state='done'
                  AND x.context_state='done'""",(uid,dim,state)).fetchone()
            if row is None:continue
            if row['id'] in seen:continue
            stored=json.loads(zlib.decompress(row['evidence']));frames=stored['detection']['frames']
            if not frames:continue
            chosen=frames[len(frames)//2]
            try:
                with source_frames.image(chosen['path']) as im:
                    im.thumbnail((480,270)); im=im.convert('RGB').copy()
            except Exception:continue
            seen.add(row['id']); samples.append((dim,state,dict(row),im))
            if sum(s[0]==dim and s[1]==state for s in samples)>=a.per_group:break
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    sheet=Image.new('RGB',(960,((len(samples)+1)//2)*310),'#222')
    draw=ImageDraw.Draw(sheet);meta=[]
    for i,(dim,state,row,im) in enumerate(samples):
        x=(i%2)*480;y=(i//2)*310;sheet.paste(im,(x,y+32))
        draw.text((x+5,y+5),f'{i+1} {dim}/{state} {row["id"][:10]}',fill='white')
        meta.append(dict(index=i+1,id=row['id'],dim=dim,state=state,quality=json.loads(row['payload']),confirmed=json.loads(row['confirmed'])))
    sheet.save(out/'contact.jpg',quality=85);(out/'samples.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf8')
    print('samples',len(samples),'output',out)

if __name__=='__main__':main()
