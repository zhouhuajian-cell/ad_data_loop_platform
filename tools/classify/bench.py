from classify_worker import *
from classify_common import config
assert Path.cwd()==Path('/opt/ue5_releases/frame-classify-20261231')
rows=load(Path('/opt/ue5_releases/frame-time-20261231/repair/road-types.json'))
cfg=config(dict(scheme="道路类型",labels=["城市道路","非城市道路","高速"],interval=dict(value=30,unit="min"),review7b=True))
folder=HERE/'test'/'bench'
folder.mkdir(exist_ok=True)
s=dict(config=cfg,scanned=0,matched=0,unreadable=0)
execute(folder,s,[x['path'] for x in rows])
print(s)
