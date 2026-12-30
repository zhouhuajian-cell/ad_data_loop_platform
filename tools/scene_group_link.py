"""Match distinct pedestrians across frames in ego-compensated space."""
from math import dist
from itertools import combinations


def _points(frame):
    points=[]
    for d in sorted(frame,key=lambda d:-d["score"]):
        if not d.get("world_xy") or d.get("lidar_points",0)<3:
            continue
        if any(dist(d["world_xy"],p["world_xy"])<.32 for p in points):
            continue
        points.append(d)
    return points


def _links(a,b):
    # One-to-one bipartite assignment. An observation cannot count twice.
    edges={}
    for i,d in enumerate(a):
        l,t,r,y=d["box"]
        for j,e in enumerate(b):
            dt=e["obs_ts"]-d["obs_ts"]
            if not .025<=dt<=2:
                continue
            gap=dist(d["world_xy"],e["world_xy"])
            if gap>.7+2.5*dt:
                continue
            x,u,z,v=e["box"]
            if dt<.3 and (abs(x+z-l-r)/2>.05+max(r-l,z-x) or abs(v-y)>.12):
                continue
            if min(v-u,y-t)<.45*max(v-u,y-t):
                continue
            edges.setdefault(i,[]).append((gap,j))
    match={}
    def assign(i,seen):
        for _,j in sorted(edges.get(i,())):
            if j in seen:
                continue
            seen.add(j)
            if j not in match or assign(match[j],seen):
                match[j]=i
                return True
        return False
    for i in edges:
        assign(i,set())
    return [(a[i],b[j]) for j,i in match.items()]


def support(frames):
    best=0
    for a,b in combinations([_points(frame) for frame in frames],2):
        if min(len(a),len(b))<=best:
            continue
        for p in a:
            left=[d for d in a if dist(p["world_xy"],d["world_xy"])<=6.8]
            if len(left)<=best:
                continue
            for q in b:
                if dist(p["world_xy"],q["world_xy"])>3:
                    continue
                right=[e for e in b if dist(q["world_xy"],e["world_xy"])<=6.8]
                if len(right)>best:
                    best=max(best,len(_links(left,right)))
    return best

def keep_candidate(original_hit, tile_hit, frames, required_count=4):
    """Isolated tile supplement. Preserve earlier hits; missing depth is inconclusive."""
    if original_hit:
        return True
    return bool(tile_hit and support(frames) >= required_count+1)
