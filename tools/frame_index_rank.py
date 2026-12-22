"""Read-only prioritization of existing SigLIP IndexFlatIP projects."""
from pathlib import Path
import struct
import numpy as np


def ranked_ids(index, queries, k=512):
    import faiss
    queries = np.ascontiguousarray(queries, dtype="float32")
    if queries.ndim != 2 or not np.isfinite(queries).all():
        raise ValueError("Invalid query vectors")
    with Path(index).open("rb") as stream:
        header = stream.read(45)
        magic, dim, count = struct.unpack_from("<4siq", header)
        if (magic != b"IxFI" or dim != queries.shape[1] or count <= 0
                or struct.unpack_from("<Q", header, 37)[0] != count * dim
                or stream.seek(0, 2) != 45 + count * dim * 4):
            raise ValueError("Unsupported or inconsistent IndexFlatIP")
        # Read small blocks; read_index would allocate another multi-GB copy.
        vectors = np.memmap(stream, mode="r", offset=45, dtype="<f4", shape=(count,dim))
        best = np.empty((len(queries),0),np.float32)
        ids = np.empty((len(queries),0),np.int64)
        for start in range(0,count,32768):
            block = vectors[start:start+32768]
            scores, indices = faiss.knn(queries,block,min(k,len(block)),metric=faiss.METRIC_INNER_PRODUCT)
            best = np.concatenate((best,scores),axis=1)
            ids = np.concatenate((ids,indices+start),axis=1)
            keep = np.argsort(-best,axis=1)[:,:k]
            best = np.take_along_axis(best,keep,axis=1)
            ids = np.take_along_axis(ids,keep,axis=1)
        return ids


def prioritize(paths, ranking, window=8192):
    # Reorder only after timestamp sampling. Never remove an unranked frame.
    from itertools import islice
    source = iter(paths)
    while True:
        chunk = list(islice(source,window))
        if not chunk:
            return
        yield from sorted(chunk,key=lambda p: ranking.get(p,float("inf")))

def project_order(cfg, queries):
    from mining_bridge import MINING_DB, _ro_conn
    from contextlib import closing
    root = Path("/opt/ad_mining/index_store").resolve()
    folder = (root/cfg["project"]).resolve()
    if folder.parent!=root:
        return {}
    index = folder/"index.faiss"
    if not index.is_file():
        return {}
    try:
        ids = ranked_ids(index,queries)
    except (ValueError,OSError,RuntimeError,ImportError) as exc:
        cfg["index_fallback"] = type(exc).__name__
        return {}
    ranking = {}
    with closing(_ro_conn(MINING_DB)) as db:
        pid = db.execute("SELECT id FROM projects WHERE name=?",(cfg["project"],)).fetchone()[0]
        order = list(dict.fromkeys(map(int,ids.T.flatten())))
        for start in range(0,len(order),300):
            chunk = order[start:start+300]
            positions = {v:start+j for j,v in enumerate(chunk)}
            sql = ("SELECT vector_id,image_path FROM assets WHERE project_id=? AND vector_id IN ("
                   + ",".join("?" for _ in chunk) + ")")
            for i,path in db.execute(sql,[pid]+chunk):
                if path:
                    ranking[path] = min(ranking.get(path,float("inf")),positions[i])
    cfg["index_candidates"] = len(ranking)
    return ranking
