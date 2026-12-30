from PIL import Image,ImageDraw
from pathlib import Path
import json,csv
keys={r['编码'] for r in csv.DictReader(open('pe-real.csv',encoding='utf-8-sig')) if r['真值']=='0'}
rows=json.load(open('v5/test.json'))
a=sorted([(k,i,b) for i,r in enumerate(rows) for b,k,_ in r['gt'] if k in keys])
canvas=Image.new('RGB',(900,112*((len(a)+8)//9)))
draw=ImageDraw.Draw(canvas)
for n,(k,i,b) in enumerate(a):
 if n==0 or k!=a[n-1][0]:print(n,k)
 l,t,r,u=b;pad=max(3,int(.13*max(r-l,u-t)))
 with Image.open('v5/images/'+rows[i]['sha']+'.jpg') as im:
  patch=im.crop((l-pad,t-pad,r+pad,u+pad));patch=patch.resize((94,94))
 x,y=n%9*100,n//9*112
 canvas.paste(patch,(x,y));draw.text((x,y+94),str(n))
canvas.save('v5/review.jpg',quality=94)
Path('v5/review.local').write_text(json.dumps(a))
