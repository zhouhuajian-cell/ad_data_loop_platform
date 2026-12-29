"""RO-only independent cautions for newly rendered final JPEGs. No edit or approval."""
from pathlib import Path
import hashlib
import math
import json

SCHEMA = 'tsr-ro-notice-1'
GUARD_SOURCE = Path(__file__).with_name('rc11_render_guard.py')


def active(country):
    if str(country).upper()!='RO':
        return False
    from rc10m_infer import VERSION, WEIGHT, POLICY
    from tsr_precision_index import load_profile
    profile=load_profile(VERSION,WEIGHT,POLICY)
    if not profile or not profile.get('notice_sha'):
        return False
    if hashlib.sha256(GUARD_SOURCE.read_bytes()).hexdigest()!=profile['notice_sha']:
        raise ValueError('notice code changed')
    return True


def annotate(raw,delivered,objects):
    """Add advisory data only after existing verification. Do not read any signed-off labels."""
    import cv2
    import numpy as np
    from rc11_render_guard import assess_render
    source = cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
    if source is None or source.shape!=delivered.shape:
        raise ValueError('source image mismatch')
    source.setflags(write=False)
    target=delivered.view()
    target.setflags(write=False)
    notices=[]
    for obj in objects:
        if 'ro_notice' in obj:
            raise ValueError('duplicate notice')
        warning=assess_render(source,target,obj)
        item=dict(schema=SCHEMA,advice=warning['advice'],reasons=list(warning['reasons']),
                  source_cues=list(warning['source_cues']),semantic_verified=False)
        # A source detector cannot prove the absence of a crosswalk. Explain the
        # missing evidence separately, without changing the frozen guard decision.
        if warning['replacement']=='crossing' and not item['source_cues']:
            item['context']='crossing_source_unconfirmed'
        palette=warning.get('exposure') or {}
        if palette.get('comparable'):
            before,after=palette['colors']
            if all(math.isfinite(x[key]) for x in (before,after) for key in ('white','blue','highlights')):
                item['brightness']=[dict(white=x['white'],blue=x['blue'],highlights=x['highlights'])
                                    for x in (before,after)]
        notices.append(item)
    json.dumps(notices,allow_nan=False)
    for obj,item in zip(objects,notices):
        obj['ro_notice']=item


def after_checks(country,raw,delivered,objects):
    """Fail independently so missing ancillary code cannot promote or drop a render."""
    if str(country).upper()!='RO':
        return
    try:
        if active(country):
            annotate(raw,delivered,objects)
    except Exception:
        for obj in objects:
            obj.setdefault('ro_notice',dict(schema=SCHEMA,advice='unavailable',
                                             reasons=['notice_unavailable'],semantic_verified=False))
