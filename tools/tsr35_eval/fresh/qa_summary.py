from anchor import *
import csv
names={'max_speed':'最高限速','Warning_Child':'注意儿童','Ban_NoEntry':'禁止驶入','Other':'其他标牌'}
votes={(src,i):(names.get(target,target),names.get(got,got)) for src,i,target,got in json.load(open('qc-sem.local'))}
out=[]
for path in (Path('.'),Path('real35')):
 trials={r['i']:r for r in json.loads((path/'render.local').read_bytes())}
 cases=list(csv.reader((path/'light2.csv').open(encoding='utf-8-sig')))[1:]
 for rec in cases:
    i=int(rec[0]);trial=trials[i]
    src=cv2.imread(str(path/'images'/(trial['src']+'.jpg')))
    baseline=qc_check(src,src,trial['gt'],trial['shape'])[1]['reason']
    if rec[-1]=='pass':
        orig,got=votes[str(path),i]
        status='基础检查及给定框类别一致' if orig==got else '拦截：类别不一致'
    else:
        orig=got='—'
        status='拦截：'+{'too':'尺寸不足','geometry':'几何不一致','Gate1':'轮廓不足','Gate2':'边缘亮度差','Gate3':'亮度失配','low':'对比度过低','texture':'纹理改变'}.get(rec[-1].split('_')[0],'需核对')
    out.append(['原79例' if path==Path('.') else '实采复验',*rec,baseline,orig,got,status])
 print(path,Counter((x[-1],x[-4].split('_')[0]) for x in out[-len(cases):]))
with open('checks.csv','w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow('组别,编号,国家,形状,素材,原始阻断,重试结果,原图自检,预期类,给定框复核,结论'.split(','));w.writerows(out)
