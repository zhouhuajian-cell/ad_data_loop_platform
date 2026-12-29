"""Auditable routing. Base detector confidence is immutable, all ordinary hits are preserved."""
import math
from typing import NamedTuple


class Rule(NamedTuple):
    tiny: float
    small: float
    normal: float


# 16 px is the platform's absolute simulation minimum. 24 px is the default.
# These are fixed global policies, never inferred from a country name or held-out sample.
RULES = {
    'preserve': Rule(0.,0.,0.),
    'tiny98': Rule(.98,0.,0.),
    'tiny995': Rule(.995,0.,0.),
    'tiny99_small95': Rule(.99,.95,0.),
    'tiny995_small98': Rule(.995,.98,0.),
    'large16': Rule(1.01,0.,0.),
    'large24': Rule(1.01,1.01,0.),
    'large16_small98': Rule(1.01,.98,0.),
    'large16_small98_n90': Rule(1.01,.98,.90),
    'large24_n90': Rule(1.01,1.01,.90),
    'large24_n95': Rule(1.01,1.01,.95),
    'strict95': Rule(.95,.95,.95),
    'strict98': Rule(.98,.98,.98),
}


def valid(value):
    return type(value) in (int,float) and math.isfinite(value)


def route(box,score,base,name):
    if name not in RULES:
        raise ValueError('unknown precision rule')
    if not (valid(score) and 0<=score<=1 and valid(base) and 0<base<1):
        raise ValueError('score or country cut invalid')
    if not isinstance(box,(list,tuple)) or len(box)!=4 or not all(valid(x) for x in box):
        raise ValueError('invalid target')
    x,y,r,b = box
    if not (0<=x<r and 0<=y<b):
        raise ValueError('inverted target')
    edge = min(r-x,b-y)
    tiny,small,regular = RULES[name]
    floor = tiny if edge<16 else small if edge<24 else regular
    if score<base:
        return 'excluded'
    if score>=floor:
        return 'priority'
    return 'reserve'


def annotate(detections,cut,name):
    output = []
    for record in detections:
        status = route(record['bbox'],record['conf'],cut,name)
        if status=='excluded':
            raise ValueError('expected a base accepted detection')
        output.append(dict(record,precision=status))
    return output
