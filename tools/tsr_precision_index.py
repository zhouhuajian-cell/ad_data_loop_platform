"""Optional hit tiers for fresh TSR runs. Does not own eligibility or change the inference cache."""
import hashlib
import json
import re
from pathlib import Path

from rc11_priority import RULES, route, valid

CONFIG=Path(__file__).with_name('tsr_precision_profile.json')
FORMAT='tsr-priority-1'


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_profile(model,weight,policy,config=CONFIG):
    if not config.exists():
        return None
    if config.is_symlink() or not config.is_file():
        raise ValueError('invalid profile path')
    raw=config.read_bytes()
    spec=json.loads(raw)
    rule=spec.get('rule')
    if (spec.get('schema')!=FORMAT or spec.get('version')!=model or spec.get('weight')!=weight
            or spec.get('policy')!=policy or spec.get('gate_sha')!=checksum(Path(__file__).with_name('rc11_priority.py'))
            or spec.get('validation')!='accepted' or rule not in RULES or rule=='preserve'
            or not re.fullmatch('[a-f0-9]{64}',spec.get('receipt',''))):
        raise ValueError('priority version mismatch')
    evidence=config.with_name('tsr_priority_receipt.json')
    if not evidence.is_file() or evidence.is_symlink():
        raise ValueError('missing approval receipt')
    blob=evidence.read_bytes()
    receipt=json.loads(blob)
    if (hashlib.sha256(blob).hexdigest()!=spec['receipt'] or receipt.get('schema')!='tsr-approval-1'
            or receipt.get('accepted') is not True or
            any(receipt.get(k)!=spec[k] for k in ('version','weight','policy','rule','gate_sha'))):
        raise ValueError('unbound approval receipt')
    active=dict(rule=rule,version=model,revision=hashlib.sha256(raw).hexdigest()[:16])
    if receipt.get('notice_sha'):
        active['notice_sha']=receipt['notice_sha']
    return active


class PriorityIndex:
    def __init__(self,profile,task,country,cut):
        if not re.fullmatch('[0-9a-f]{10}',task) or not re.fullmatch('[A-Z]{2}',country):
            raise ValueError('task or country')
        if not valid(cut) or not .01<=cut<=.99 or profile['rule'] not in RULES:
            raise ValueError('unregistered operating point')
        self.rows=[]
        self.seen=set()
        self.meta=dict(schema=FORMAT,rule=profile['rule'],version=profile['version'],
                       revision=profile['revision'],country=country,cut=cut,task=task,
                       primary=0,reserve_only=0,primary_boxes=0,reserve_boxes=0,simulatable=0)

    def add(self,stem,path,sha,width,height,detections):
        if not detections:
            return
        if (not re.fullmatch('rc10m_'+self.meta['task']+'_[0-9]{6}',stem)
                or not re.fullmatch('[0-9a-f]{64}',sha) or stem in self.seen):
            raise ValueError('binding error')
        boxes=[]
        for d in detections:
            box,score=d['bbox'],d['conf']
            status=route(box,score,self.meta['cut'],self.meta['rule'])
            if (status=='excluded' or box[2]>width or box[3]>height or type(d['usable']) is not bool):
                raise ValueError('inconsistent detection')
            boxes.append(dict(bbox=list(box),conf=score,group=status,usable=d['usable'],shape=d['shape']))
        n=sum(d['group']=='priority' for d in boxes)
        can_sim=any(d['usable'] for d in boxes)
        item=dict(stem=stem,path=str(path),file=Path(path).name,sha=sha,width=width,height=height,
                  boxes=boxes,primary=n,simulatable=can_sim)
        self.rows.append(item)
        self.seen.add(stem)
        self.meta['primary']+=int(n>0)
        self.meta['reserve_only']+=int(n==0)
        self.meta['primary_boxes']+=n
        self.meta['reserve_boxes']+=len(boxes)-n
        self.meta['simulatable']+=int(can_sim)

    def finish(self,state):
        if (state['hits']!=len(self.rows) or state['hits']!=self.meta['primary']+self.meta['reserve_only']
                or state['usable']!=self.meta['simulatable'] or state['country']!=self.meta['country']
                or state['cut']!=self.meta['cut'] or state['model']!=self.meta['version']):
            raise ValueError('incomplete priority index')
        return dict(meta=dict(self.meta),rows=self.rows,training_eligible=False)
