"""Frozen CPU candidate. Only proposals, pixels and classifier scores are used."""
from expert import WEAK,short_side

def weak_candidate(h):
    if not h:return None
    code,s,lead,near,alt,context,probe,ensemble=h
    if s<.35 or lead<.12:return None
    if near>.75 and near-alt>.12:return code
    if code==WEAK[0] and ensemble>.2 and probe>.6 and s>=.48:return code
    if code==WEAK[1] and s>.52 and lead>.25 and probe>.30:return code
    return None

def predict(info,h,tag,box,q,views,cut):
    old,reason,_,avg,probe,agree=info
    side=short_side(box)
    if tag and ((old=='max_speed' and tag in ('height','weight','outside')) or
                (old=='Warning_Child' and tag in ('rocks','outside'))):
        return ('Other' if q>=cut else None),'reject'
    if old=='Other' and reason not in ('negative','invalid') and side>=11:
        strong=weak_candidate(h)
        if strong and (q>=cut or (q>=.55 and h[1]>=.48)):
            return strong,'specialist'
    if q>=cut:return old,'original'
    if side<24 and old!='Other' and agree and avg>=.72 and (probe>=.32 or avg>=.92):
        if q>=.52 or (q>=.32 and len(views)>=2 and avg>=.88 and probe>=.60):
            return old,'small'
    return None,'skip'
