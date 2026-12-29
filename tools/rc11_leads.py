"""Inventory RO return leads by exact task timestamp. A lead never signs an approval."""
from collections import Counter, defaultdict
from bisect import bisect_left
import hashlib
import json
import os
from pathlib import Path
import re

TASKS = Path('/data/tsr_p0_runs/ro-p1-890de4a3-20261229/RO-890de4a3-P1/delivery/truth/tasks')
FROZEN = '3198933b2f551c705490f49518ed3f7223746a139bf35fd6aacac751915da589'
BASE = Path('/mnt/to_label_new/05_tlts/待送标')
ROOTS = {'pending':BASE/'海外-罗马尼亚','category':BASE/'感知确认/罗马尼亚_overseas_tsr'}
IMAGE = {'.jpg','.jpeg','.png'}
STAMP = re.compile(r'(?<!\d)(1\d{9})[._-]?(\d{3})(?:\d{3}|\d{6})?(?!\d)')


def parse(name):
    return set(int(a+b) for a,b in STAMP.findall(name))


def index(root):
    stack = [(root,0)]
    while stack:
        parent,depth = stack.pop()
        if depth>8 or parent.is_symlink():
            raise ValueError('unsafe depth or link')
        with os.scandir(parent) as files:
            for entry in files:
                if entry.is_file(follow_symlinks=False):
                    yield Path(entry.path)
                elif entry.is_dir(follow_symlinks=False):
                    stack.append((Path(entry.path),depth+1))
                else:
                    raise ValueError('unexpected link')


def verify_pair(path, sid):
    import cv2
    import numpy as np
    cv2.setNumThreads(1)
    target = (TASKS/(sid+'.image')).read_bytes()
    if hashlib.sha256(target).hexdigest()!=sid:
        raise ValueError('unaligned P1 source')
    extra = path.read_bytes()
    def decode(raw):
        result = cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_GRAYSCALE)
        if result is None:
            raise ValueError('decode')
        return result
    a,b = decode(target),decode(extra)
    result = dict(candidate_sha=hashlib.sha256(extra).hexdigest(),source_size=list(a.shape[::-1]),
                  candidate_size=list(b.shape[::-1]),same_gray=bool(np.array_equal(a,b)),
                  same_bytes=extra==target,geometry_support=False)
    solver = cv2.SIFT_create(nfeatures=1500)
    def descriptor(img):
        scale = min(1.,1280/max(img.shape))
        small = cv2.resize(img,None,fx=scale,fy=scale,interpolation=cv2.INTER_AREA)
        points,desc = solver.detectAndCompute(small,None)
        return np.asarray([kp.pt for kp in points],np.float32)/scale,desc
    p1,f1 = descriptor(a)
    p2,f2 = descriptor(b)
    if f1 is None or f2 is None or min(len(f1),len(f2))<10:
        return result
    pairs = cv2.BFMatcher(cv2.NORM_L2).knnMatch(f1,f2,k=2)
    strong = [a for a,b in pairs if a.distance < .7*b.distance]
    if len(strong)<10:
        return result
    x = p1[[m.queryIdx for m in strong]]
    y = p2[[m.trainIdx for m in strong]]
    cv2.setRNGSeed(101)
    matrix,mask = cv2.findHomography(x,y,cv2.RANSAC,4.0)
    if matrix is None or mask is None:
        return result
    good = mask.ravel()>0
    count = int(good.sum())
    ratio = count/len(strong)
    area = cv2.contourArea(cv2.convexHull(x[good]))/a.size
    result.update(matches=len(strong),inliers=count,inlier_fraction=round(ratio,5),
        source_coverage=round(area,5),geometry_support=bool(count>=35 and ratio>=.5 and area>=.1))
    return result


def nearest(stamps,ts):
    i = bisect_left(stamps,ts)
    options = stamps[max(i-1,0):i+1]
    if not options:
        return None
    if len(options)==2 and ts-options[0]==options[1]-ts:
        return None
    return min(options,key=lambda t:abs(t-ts))


def scan(root, frames, all_sources):
    counts = Counter()
    images = defaultdict(list)
    exact,second = defaultdict(list),set()
    seconds = defaultdict(set)
    for t in frames:
        seconds[t//1000].add(t)
    n = 0
    unparsed = 0
    for p in index(root):
        n += 1
        if n>500000:
            raise ValueError('scope guard')
        counts[p.suffix.lower()] += 1
        stamps = parse(p.stem)
        unparsed += int(not stamps)
        for ts in stamps:
            if len(stamps)==1 and p.suffix.lower() in IMAGE:
                images[ts].append(p)
            if ts in frames:
                exact[ts].append(p)
            second.update(seconds.get(ts//1000,set()))
    hits = []
    for ts,paths in sorted(exact.items()):
        sid = frames[ts]
        for path in sorted(paths):
            group = path.relative_to(root).parts[:-1]
            candidate = {'source':sid,'group':list(group),'ext':path.suffix.lower(),
                         'same_bytes':False,'verified_truth':False}
            if candidate['ext'] in IMAGE:
                raw = path.read_bytes()
                candidate['same_bytes'] = hashlib.sha256(raw).hexdigest()==sid
                if not candidate['same_bytes']:
                    from PIL import Image
                    import io
                    with Image.open(TASKS/(sid+'.image')) as orig, Image.open(io.BytesIO(raw)) as other:
                        candidate['same_pixels'] = orig.size==other.size and (
                            orig.convert('RGB').tobytes()==other.convert('RGB').tobytes())
            hits.append(candidate)
    stamps = sorted(images)
    close = []
    known = sorted(all_sources)
    for ts,sid in frames.items():
        stamp = nearest(stamps,ts)
        if stamp is None or abs(stamp-ts)>7 or len(images[stamp])!=1:
            continue
        # Only decode if the unique nearest source in the full task is our selected P1 original.
        if nearest(known,stamp)!=ts or all_sources[ts]!=1:
            continue
        path = images[stamp][0]
        close.append(dict(source=sid,delta_ms=stamp-ts,group=list(path.relative_to(root).parts[:-1]),
                          evidence=verify_pair(path,sid),verified_truth=False))
    return dict(files=n,nearby=close,extensions=dict(counts),unparsed=unparsed,exact_ms=len(exact),
                same_second=len(second),unique_equal_bytes=len({x['source'] for x in hits if x['same_bytes']}),
                unique_equal_pixels=len({x['source'] for x in hits if x['same_bytes'] or x.get('same_pixels')}),
                groups=dict(Counter('/'.join(x['group']) for x in hits)),hits=hits)


def main():
    data = (TASKS/'frames.json').read_bytes()
    if hashlib.sha256(data).hexdigest()!=FROZEN:
        raise ValueError('P1 tasks changed')
    frames = {r['timestamp_ms']:r['frame_id'] for r in json.loads(data)}
    if len(frames)!=1060:
        raise ValueError('ambiguous identity')
    sources = Path('/opt/ue5_releases/tsr-countries-20261228/ro/sources.json')
    snapshot = sources.read_bytes()
    if hashlib.sha256(snapshot).hexdigest()!='e485603f74ef29f41970737625a5932d3ea8429e9b71f423b1a03d0375faac5b':
        raise ValueError('source inventory changed')
    all_sources = Counter(ts for p in json.loads(snapshot) for ts in parse(Path(p).stem))
    if not set(frames)<=set(all_sources):
        raise ValueError('unknown timestamp')
    result = {k:scan(v,frames,all_sources) for k,v in ROOTS.items()}
    print(json.dumps(result,ensure_ascii=True,sort_keys=True))


if __name__=='__main__':
    main()
