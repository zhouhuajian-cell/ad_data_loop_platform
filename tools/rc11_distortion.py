"""Publish aggregate signals and source-aligned zoom views without altering the three ledgers."""
from pathlib import Path
import argparse
import csv
import json
import os

from rc11_common import check, digest, save
from rc11_render_audit import EVIDENCE, PACKAGE, ALTERNATE, SAMPLE, summary

LABEL = {'white_up':'白区偏亮','white_down':'白区偏暗','bright_area':'高亮占比增加',
         'blue_contrast':'蓝白反差变化','color_shift':'红蓝区明暗变化'}


def write(audit,output):
    doc = json.loads(audit.read_bytes())
    s = doc['summary']
    rows = doc['rows']
    check(doc['ledger']==EVIDENCE and s==summary(rows) and len(rows)==1060 and
          [r['page'] for r in rows]==list(range(1,1061)) and rows[85]['source']==SAMPLE,'audit binding')
    home = Path.home()/'ADLoop'
    data = home/'platform/数据交付'
    output = output.resolve()
    check(not output.exists() and output.is_relative_to(data.resolve()) and output.drive.upper()=='C:',
          'new local report folder required')
    roots = {'source':data/'RO-890de4a3-P2-原标回流/images','main':data/'RO-890de4a3-P1'/PACKAGE,
             'alt':data/'RO-890de4a3-语义复核'/ALTERNATE, 'truth':home/'rc11-private/truth/final/index.html'}
    index = {k:os.path.relpath(p,output).replace(os.sep,'/') for k,p in roots.items()}
    for r in rows:
        for k in ('source','main','alt'):
            if k=='alt' and not r['alt']:
                continue
            check((roots[k]/(r['source']+'.jpg')).is_file(),'reference image missing')
    output.mkdir(parents=True)
    with (output/'逐图诊断.csv').open('x',encoding='utf-8-sig',newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['页号','素材','渲染版本','形状','原图标识','P1后置语义筛查','原因','专项处置','专项说明',
                         '原图白色亮度中位','P1白色亮度中位','原图蓝色亮度中位','P1蓝色亮度中位',
                         '原图白区高亮占比','P1白区高亮占比','原图蓝白反差','P1蓝白反差',
                         '相对原图提示','相对同质量JPEG重编码提示','仅JPEG重编码对照提示','专项版提示','正式资格'])
        for row in rows:
            props = row['main']['common']
            white,blue = [props.get(c,[{},{}]) for c in ['white','blue']]
            def hints(obj):
                return '、'.join(LABEL[x] for x in obj['flags']) if obj['common'] else '证据不足'
            writer.writerow([row[k] for k in ['page','material','renderer','shape','source','status','issue','category','note']] +
                            [a.get('y') for a in white+blue]+[a.get('high') for a in white]+
                            (row['main']['blue_white'] or [None,None])+
                            [hints(row[k]) for k in ('main','control','neutral')]+
                            [hints(row['alt']['result']) if row['alt'] else None,'无'])
    for r in rows:
        for k in ('control','neutral'):
            r[k]=r[k]['flags']
    obj = dict(roots=index,labels=LABEL,summary=s,records=rows)
    page = Path(__file__).with_name('rc11_distortion.html').read_text('utf8')
    check(page.count('@@INPUT@@')==1,'template')
    payload = json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<','\\u003c')
    (output/'index.html').write_text(page.replace('@@INPUT@@',payload),encoding='utf8')
    save(output/'verification.json',dict(audit=digest(audit),evidence=EVIDENCE,summary=s,
          files={f.name:digest(f) for f in output.iterdir()}))
    print('RO audit viewer',len(rows),len([r for r in rows if r['alt']]))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('data',type=Path)
    parser.add_argument('output',type=Path)
    a=parser.parse_args()
    write(a.data,a.output)
