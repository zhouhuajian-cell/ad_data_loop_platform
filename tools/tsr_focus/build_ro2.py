import json,sys,zipfile,csv,io
from pathlib import Path
root=Path(sys.argv[1]);out=root/'rc2'
data=json.loads((root/'data.local').read_bytes());pred=json.loads((out/'pred.json').read_bytes())
assert len(pred)==len(data['D'])==20289
notes={6008:'可口可乐广告，已排除停车让行',8827:'同一采集片段的广告标志',1488:'绕行指路牌，撤回停车让行',881:'路线编号牌，撤回停车让行',14431:'公交站牌，撤回快速路起点',18732:'公交站牌，撤回快速路起点',19180:'出租车标志，撤回快速路起点',19642:'停车指示样式，撤回快速路起点',7122:'落石，纠正施工误报',3053:'落石，从其他标牌细分',11603:'落石，补充细分',18591:'落石，补充细分',3225:'儿童过街，纠正施工误报',5019:'恢复上一版漏掉的施工牌',3094:'注意儿童，保留上轮补回结果',8393:'儿童过街，保留上轮补回结果',4204:'施工，保留上轮补回结果',2669:'仍误判施工，实际是路滑警告',13434:'城镇终点组合牌，撤回区域解除',18274:'城镇终点组合牌，撤回区域解除',237:'减速带，撤回施工误报',318:'环岛，撤回施工误报',421:'动物警告，撤回施工误报',1619:'交叉路口，撤回儿童误报',2054:'减速带，撤回儿童误报',17543:'让行牌，撤回施工误报',2958:'画面模糊，撤回快速路起点待核实',5686:'红色广告标志，标记为非交通牌',12658:'广告标志，撤回禁止驶入',17957:'保留儿童过街判断'}
with zipfile.ZipFile(out/'compare-rc2.zip') as z:
 assert z.testzip() is None
 rows=list(csv.reader(io.TextIOWrapper(z.open('boxes.csv'),encoding='utf-8-sig')))[1:]
 for name in ['counts.csv','external.csv']:z.extract(name,out)
 assert len(rows)==len(pred)
 for i,(r,d,(c,gt,part)) in enumerate(zip(rows,data['D'],pred)):
  assert int(r[0])==i and r[3:6]==[data['labels'][v] for v in [d[2],d[3],c]]
  d.extend([c,gt,part])
assert sum(r[3]!=r[7] for r in data['D'])==94
s=Path('compare_ro.html').read_text(encoding='utf-8-sig')
def edit(a,b):
 global s
 assert a in s,a
 s=s.replace(a,b)
edit('旧版与候选版对照','三版同框复核')
edit('RC16 Lite v3 → Semantic35 1.0.0-rc.1','原版 → RC1 → RC2　·　点击下方类别可查看三版涉及的全部框')
edit('仅供复核。','仅供复核。')
edit('“其他标牌”含未能明确分类的候选。','“其他标牌”含暂不判定。分组复核框未入本轮训练，但参与过调参。')
edit('<div id="stats">','<p>补扫 2,281 个额外候选，未确认本任务有解除区域限速正例。外部诊断集同类命中 87/135 → 125/135，新增 1 个误报。施工命中 95/135 → 81/135，儿童 82/135 → 76/135。</p><div id="stats">')
edit('num(D.filter(r=>r[2]!==r[3]).length)','num(D.filter(r=>r[3]!==r[7]).length)')
edit('个分类变化','个框相对 RC1 变化')
edit("+' → '+D.filter(r=>r[3]===k).length","+' → '+D.filter(r=>r[3]===k).length+' → '+D.filter(r=>r[7]===k).length")
edit("?'旧版 · 全部类别':'新版 · 全部类别'","?'RC1 · 全部类别':'RC2 · 全部类别'")
edit('const pins=Object.keys(notes).map(Number)','const pins='+json.dumps(list(notes)))
edit('let [row,j,x,y,r]=D[i]','let [row,j,base,x,r,,,y]=D[i]')
edit('cat<0||x===cat','cat<0||base===cat||x===cat')
edit('mode===3&&r','mode===3&&(r||x!==y)')
edit('const [row,j,x,y,r,box]=D[id]','const [row,j,base,x,r,box,,y,gt,part]=D[id]')
edit("add('strong',labels[x]+' → ');","add('small','原版 · '+labels[base]);add('strong',labels[x]+' → ');")
edit("add('p',notes[id]","if(part)add('small',part+' · 参考 '+labels[gt]);add('p',notes[id]")
edit('需复核','复核队列')
edit('minmax(130px','minmax(150px')
edit('font-size:20px','font-size:17px')
edit('__NOTES__',json.dumps(notes,ensure_ascii=False))
edit('__DATA__',json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c'))
(out/'RO3511-RC2.html').write_text(s,encoding='utf8')
(out/'test.js').write_text(s.split('<script>')[1].split('</script>')[0],encoding='utf8')
print('verified',len(rows),len(notes))
