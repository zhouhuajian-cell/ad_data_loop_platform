import json,sys,zipfile,csv,io,base64
from pathlib import Path
p=Path(sys.argv[1])
obj=json.load(open(p/'data.local',encoding='utf8'))
notes={
6008:'可口可乐广告，仍误判停车让行',8827:'红色商标样式，疑似广告误报',1488:'新增误报 · Ocolire 绕行指示牌',3053:'落石牌 · 已撤销施工误报，未细分',7122:'落石牌 · 仍误判施工',11603:'落石牌 · 已撤销施工误报，未细分',15718:'落石牌 · 已撤销施工误报，未细分',18591:'落石牌 · 已撤销施工误报，未细分',5019:'施工图案 · 新版漏掉了原有命中',4376:'疑似施工 · 转为其他，需复核',14431:'公交站牌 · 新增误报',18732:'公交站牌 · 新增误报',19180:'出租车标志 · 新增误报',19642:'停车指示样式 · 新增误报',2958:'旧版已有，图案模糊，待确认',13434:'城镇终点组合牌，不能确认是区域解除牌',18274:'城镇终点组合牌，不能确认是区域解除牌',3094:'新增命中 · 儿童过街',3490:'新增命中 · 儿童过街',6636:'新增命中 · 注意儿童',6742:'新增命中 · 注意儿童',8393:'新增命中 · 注意儿童',13153:'新增命中 · 注意儿童',1619:'交叉路口 · 新增儿童误报',2054:'减速带 · 新增儿童误报',13334:'黄色告示牌 · 新增儿童误报',4204:'新增命中 · 道路施工',237:'减速带 · 新增施工误报',318:'环岛 · 新增施工误报',421:'动物警告 · 新增施工误报',3225:'儿童过街 · 错补为施工',3425:'动物警告 · 新增施工误报',17543:'让行牌 · 新增施工误报'}
D=obj['D']
assert len(D)==20289 and len(obj['files'])==7932 and len(obj['images'])==203
assert len({tuple(r[:2]) for r in D})==len(D)
assert sum(r[2]!=r[3] for r in D)==141
assert all(base64.b64decode(b).startswith(b'\xff\xd8') for b in obj['images'])
with zipfile.ZipFile(p/'comparison.zip') as z:
 assert not z.testzip()
 assert len(list(csv.reader(io.TextIOWrapper(z.open('boxes.csv'),encoding='utf-8-sig'))))==len(D)+1
 z.extract('counts.csv',p)
template=Path('compare_ro.html').read_text(encoding='utf-8-sig')
template=template.replace('Object.keys(notes).map(Number)',json.dumps(list(notes)))
html=template.replace('__NOTES__',json.dumps(notes,ensure_ascii=False)).replace('__DATA__',(p/'data.local').read_text(encoding='utf8'))
(p/'罗马尼亚分类对比.html').write_text(html,encoding='utf8')
(p/'test.js').write_text(html.split('<script>')[1].split('</script>')[0],encoding='utf8')
print(len(notes),len(html))
