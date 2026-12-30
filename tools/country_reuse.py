"""Optional SigLIP priority on logs_new. The input set never changes."""
import hashlib
import itertools
import os
from pathlib import Path
import sqlite3
from contextlib import closing
import numpy as np

ROOT = Path("/data/avsynth/state/visual-country-v1/db")
VERSION = "siglip-so400m-384@9fdffc58afc957d1a03a25b10dba0329ab15c2a3:rgb-normalized-f16-v1"
WINDOW = 32
ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUV"


def eligible(p):
    return str(p).startswith("/mnt/logs_new/") and ".." not in Path(p).parts


def key(path):
    path = str(path)
    if "/.ad-ref-v1/" in path:
        source, rest = path.rsplit("/.ad-ref-v1/", 1)
        return rest.rsplit("/", 1)[0], source
    return "", path


def lookup(paths):
    """No file creation. An unreadable or stale shard never removes candidates."""
    groups = {}
    for p in paths:
        if not eligible(p):
            continue
        ref, source = key(p)
        codes = [part for part in Path(source).parts if len(part)==2 and part.isascii() and part.isalpha() and part.isupper()]
        if not codes:
            continue
        if ref:
            tag, idx = ref.split("/")
            token = hashlib.sha256(os.fsencode(source)).hexdigest()[:16]
            canonical = f"{source}/.ad-ref-v1/{ref}/{token}_{int(idx):010d}.jpg"
        else:
            canonical = source
        groups.setdefault(codes[-1], {})[canonical] = str(p)
    found = {}
    for cc, names in groups.items():
        shard = ROOT/(cc+".sqlite")
        if not shard.is_file() or shard.is_symlink():
            continue
        with closing(sqlite3.connect(shard.as_uri()+"?mode=ro", uri=True, timeout=.08)) as db:
            if db.execute("SELECT v FROM meta WHERE k='model'").fetchone() != (VERSION,):
                continue
            if __package__:from . import visual_sq8
            else:import visual_sq8
            quantizer = visual_sq8.get(db)
            items = list(names)
            for start in range(0,len(items),300):
                chunk = items[start:start+300]
                sql = "SELECT path,stamp,vector FROM frames WHERE vector IS NOT NULL AND path IN ("+",".join("?"*len(chunk))+")"
                for path, stamp, blob in db.execute(sql, chunk):
                    if quantizer:
                        blob = quantizer.decode(blob)
                    if len(blob)!=2304:
                        continue
                    try:
                        st = os.stat(key(path)[1])
                    except OSError:
                        continue
                    if stamp != f"{st.st_size}:{st.st_mtime_ns}":
                        continue
                    v = np.frombuffer(blob,dtype="<f2").astype("f")
                    if abs(float(np.linalg.norm(v))-1)<.005:
                        found[names[path]]=v
    return found


def order(groups, query, metrics):
    default = list(range(len(groups)))
    try:
        hits = lookup(itertools.chain.from_iterable(groups))
        if not hits:
            return default
        text = np.atleast_2d(np.asarray(query(),dtype="f"))
        if text.shape[1]!=1152 or not np.isfinite(text).all():
            return default
        values = np.stack(list(hits.values())) @ text.T
        scores = dict(zip(hits,values.max(1)))
        priority = [max((scores.get(str(p),-2.) for p in paths), default=-2.) for paths in groups]
        metrics["country_vectors"] = metrics.get("country_vectors",0)+len(hits)
        return sorted(default,key=lambda i:-priority[i])
    except Exception:
        metrics["country_index_fallback"] = metrics.get("country_index_fallback",0)+1
        return default


def ordered_frames(paths,matcher,status):
    def query():
        condition = getattr(matcher,"condition",None)
        if condition is not None:
            return condition.text[:1].detach().cpu().numpy()
        return matcher.text[[matcher.names.index(x) for x in matcher.cfg["labels"]]].detach().cpu().numpy()
    source=iter(paths)
    while True:
        batch=list(itertools.islice(source,256))
        if not batch:
            return
        for i in order([[p] for p in batch],query,status):
            yield batch[i]


def unpack_cursor(cursor):
    if not cursor:
        return 0,"","",""
    count,base,signature,remaining=cursor.split(".")
    if len(count)!=12 or not count.isdigit() or not count.startswith("0") or len(base)>64:
        raise ValueError("Invalid country cursor")
    return int(count),base,signature,remaining


def clip_page(rows,cursor,size,unpack,plan,model,metrics):
    """Freeze each permutation in the cursor, even if new vectors arrive mid-job."""
    step,base,checksum,remaining=unpack_cursor(cursor)
    more=len(rows)>WINDOW
    block=rows[:WINDOW]
    if not block:
        return [],[]
    digest=hashlib.sha256("".join(r["id"] for r in block).encode()).hexdigest()[:16]
    if remaining:
        if checksum!=digest or len(set(remaining))!=len(remaining):
            raise ValueError("Clip set changed during indexed scan")
        indices=[ALPHABET.index(c) for c in remaining]
    else:
        def query():
            import scene_raw
            terms={t for b in plan["branches"] for t in b["targets"]}
            for b in plan["branches"]:
                for field,value in b.get("tags",{}).items():
                    term=scene_raw.ENV.get(field,{}).get(value)
                    if term:terms.add(term)
                if not terms and b.get("semantic_hint"):terms.add(b["semantic_hint"])
            phrases=sorted(terms)
            return model.texts(["a dashcam view of "+t for t in phrases[:4]]) if phrases else []
        try:
            groups=[unpack(r["payload"]).get("frame_paths",[]) for r in block]
            indices=order(groups,query,metrics)
        except Exception:
            metrics["country_index_fallback"]+=1
            indices=list(range(len(block)))
    cursors=[]
    for n in range(1,min(len(indices),size)+1):
        left="".join(ALPHABET[i] for i in indices[n:])
        prefix=f"{step+n:012d}."
        cursors.append(prefix+base+"."+digest+"."+left if left else prefix+block[-1]["id"]+".." if more else "")
    return [block[i] for i in indices[:size]],cursors


def camera_clips(pictures):
    """Use actual millisecond timestamps for LYNK front-camera JPEG names."""
    import re
    from raw_intake import _clip_groups
    if not pictures or not eligible(pictures[0]):
        return []
    timed=[]
    for p in pictures:
        m=re.fullmatch(r"(\d+)_(\d{13})_(\d+)_\d+",p.stem)
        if not m:
            return []
        timed.append((int(m[2]),p))
    timed.sort()
    result=[]
    runs=[]
    for t,p in timed:
        if not runs or t-runs[-1][-1][0]>2000 or t<=runs[-1][-1][0]:
            runs.append([])
        runs[-1].append((t,p))
    offset=0
    for run in runs:
        for group in _clip_groups(run):
            times=[t/1000 for t,_ in group]
            result.append(dict(clip_id=pictures[0].parent.name+"-"+str(offset),
                video_id=str(pictures[0].parent),source_type="timestamped_images",
                start_timestamp=times[0],end_timestamp=times[-1],frame_paths=[str(p) for _,p in group],
                frame_timestamps=times,source_frame_indices=list(range(offset,offset+len(group)))))
            offset+=len(group)
        if len(run)<30:
            offset+=len(run)
    return result
