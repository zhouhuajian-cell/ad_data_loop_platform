import sys,os,json,hashlib,collections,time
from pathlib import Path
import numpy as np
sys.path.insert(0,'/opt/ue5_synth/tools')
import tsr_sem_rc16 as rc
rc._wire_paths()
from rc15_accept import ROOT,datasets,CODES,recognize,update,summarize,pr
from rc16_rare import refine
from rc16_abstain import decide,bank
from rc11_metrics import iou,short_side
R=ROOT.parent/'rc18_20261230'
load=lambda p:json.loads(Path(p).read_bytes())
def index(s):return load((R if s=='unseen_atcz' else ROOT)/'cache'/s/'index.json')
def splits():
    a=set(x['sha'] for x in index('unseen_atcz'))
    exclude=set(x['sha'] for k in ['transfer','cal','site','auxiliary','extended','hold'] for x in index(k))
    return a-exclude
