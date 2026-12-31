import json,hashlib,datetime,os,sqlite3,sys,collections,shutil
from pathlib import Path
from PIL import Image
sys.path.append("/opt/ue5_synth/tools")
import frame_screen as screen
assert Path.cwd()==Path('/opt/ue5_releases/frame-time-20261231/repair')
assert hashlib.sha256(Path("roads/manifest.json").read_bytes()).hexdigest()=="70745fdb2f20687c85630842441f96051b5cbf1d9f4b33a2e0b4e4242b9828ef"
rows=json.load(open("roads/manifest.json"))
root=Path('/data/avsynth/state/frame_screen')
cfg=json.load(open(root/open('new.id').read()/'config.json'))
key=screen.ScanHistory(sqlite3.connect(':memory:'),dict(cfg,stride="time:"+str(1800*10**9)),{}).key
db=sqlite3.connect((root/'scan-history.sqlite3').as_uri()+'?mode=ro',uri=True)
def verified(r):
    st=os.stat(r['path'])
    token=hashlib.sha256(os.fsencode(r["path"])+b"\0"+f"{st.st_size}:{st.st_mtime_ns}".encode()).digest()
    return db.execute('select 1 from scanned where query=? and token=?',(key,token)).fetchone() is not None
assert len(rows)==71 and sum(r["candidate"] for r in rows)==25 and all(map(verified,rows))
groups=[
("高速","中央分隔与连续多车道，路侧有护栏或硬路肩",[5,7,9,10,19,24,25,27,51,53,54,55,56,59,66]),
("高速","可见蓝色指路牌、分流标线或互通匝道",[3,6,23,40,45,47,48,50,52,57]),
("高速","隧道前后为分隔式多车道快速路",[4]),
("城市道路","建成区快速路，车道与沿街区域隔离",[31,34]),
("高速","夜间分隔式主路，相邻帧可见互通或连续车道",[61,62,63]),
("高速","夜间分流匝道，护栏与主路相连",[60,70]),
("城市道路","建成区支路，邻近信号路口和沿路设施",[2,11,14,38]),
("城市道路","有平面交叉口、斑马线或沿街交通信号",[12,13,29,33]),
("城市道路","沿街建筑、人行道或路侧停车带连续分布",[17,18,21,39,42,43,44]),
("城市道路","夜间城区道路，可见环岛、侧向出入口或照明人行道",[64,67,68,69]),
("非城市道路","非分隔乡间公路，两侧为开阔田地或植被",[20]),
("非城市道路","林地内无铺装的窄路或便道",[22]),
("非城市道路","郊外连接路的平交口，可见让行标志",[26]),
("非城市道路","夜间双向普通公路，接近聚落入口及环岛",[41]),
("非城市道路","林地弯道，沿线无连续街区，路侧有停车标线",[1]),
("不计入道路分类","停车棚、停车位或场内通道，非明确行车道路",[8,28,35,36,37,46,49,65]),
("不计入道路分类","加油站内部，未见主路",[32]),
("不计入道路分类","路外视角或静止遮挡，无法可靠判断主路",[15,16,30,71]),
("不计入道路分类","隔离锥与场地出入口，主路证据不足",[58])]
labels={i:(k,n) for k,n,ids in groups for i in ids}
assert sorted(labels)==list(range(1,72)) and sum(len(ids) for _,_,ids in groups)==71
for r in rows:
    r["kind"],r["note"]=labels[r["i"]]
    r["file"]="%02d.jpg"%r["i"]
    with Image.open("roads/"+r["file"]) as im:im.verify()
    r["date"]=r["path"].split("/ES/")[1][:8]
    r["time"]=datetime.datetime.fromtimestamp(r["ms"]/1000,datetime.timezone(datetime.timedelta(hours=1))).strftime("%m-%d %H:%M:%S")
print(collections.Counter(r["kind"] for r in rows))
print(collections.Counter(r["kind"] for r in rows if r["candidate"]))
Path("roads/classes.json").write_text(json.dumps(rows,ensure_ascii=False))
shutil.copyfile("road_gallery.html","roads/index.html")
