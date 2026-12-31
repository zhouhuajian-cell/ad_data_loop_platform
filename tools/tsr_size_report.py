"""Class-agnostic one-to-one geometry metrics. Do not hide missing or unmatched boxes."""
from math import hypot
import numpy as np
from tsr_acceptance import pairs,score


def geometry(rows):
    stats=score(rows)
    # Include half-boxes in the localization audit even when they fail IoU@.50.
    matches=[p for g,h in rows for p in pairs(g,h,.25)]
    stats["matched25"]=len(matches)
    stats["unmatched25"]=sum(len(g) for g,h in rows)-len(matches)
    values=[]
    for gt,hit,overlap in matches:
        a,b,c,d=gt["box"]
        x,y,r,s=hit["box"]
        w,h=c-a,d-b
        rw,rh=(r-x)/w,(s-y)/h
        values.append((abs(rw-1),abs(rh-1),hypot(x+r-a-c,y+s-b-d)/2,
                       (abs(x-a)+abs(y-b)+abs(r-c)+abs(s-d))/4,
                       float(min(rw,rh)<.7),float(max(rw,rh)>1.3)))
    for i,name in enumerate(("abs_width_error","abs_height_error","center_px","edge_px",
                              "undersized","oversized")):
        series=[r[i] for r in values]
        stats[name]=dict(mean=float(np.mean(series)),p90=float(np.percentile(series,90))) if series else None
    return stats
