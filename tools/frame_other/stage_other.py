from pathlib import Path
import hashlib,shutil
P=Path('/opt/ue5_synth/dashboard')
hashes={'mining_order.py':'1a0eed8c764d32553cb87d0503f787f5e74319460e57e04f74d6b2f86d7a515b','frame_delivery.py':'508173bce0925341a03743d9489a4d0b7b7966a6237958e7a3ae62474b7ad9aa','frame_results.py':'25706a164fe7f1fcf8d5a9d762d0c022b3cbba3387c98ee32dc7d7b9ba6eec90','frame_speed.py':'43db0ec415083d09380054ad1656fc20ea9d880f59e9314df996b01570f41e2c','server.py':'ebc5ed55bbd0304520a5be59cbc07f26dc2aebdeba27fc3b5f9fd3fa4b08567f'}
def patch(name,s):
    if name=='mining_order.py':
        s=s.replace('def frames(items,', '''def frame_labels(row):
    """Mixed frames belong to their specific labels. Keep the full hit list intact."""
    labels={h["label"] for h in row["hits"]}
    if labels - {"Other", "OTHER"}:
        labels.difference_update(("Other","OTHER"))
    return labels


def frames(items,''')
        s=s.replace('if label=="OTHER" and any(h["label"]!="OTHER" for h in r["hits"]):continue',
                    'if label in ("OTHER","Other") and label not in frame_labels(r):continue')
    if name=='frame_results.py':
        a='''        hit_labels={h["label"] for h in r["hits"]}
        if len(hit_labels)>1:
            hit_labels.discard("OTHER")
        counts.update(hit_labels)'''
        assert s.count(a)==2
        s=s.replace(a,'        counts.update(ordering.frame_labels(r))')
    if name=='frame_delivery.py':
        s=s.replace('def candidates(screen,folder,cfg,label):','def candidates(screen,folder,cfg,label):\n    import mining_order')
        s=s.replace('not label or any(h["label"]==label for h in r["hits"])','not label or label in mining_order.frame_labels(r)')
    if name=='frame_speed.py':
        s=s.replace("parts=[d.name,label,order,'1']","parts=[d.name,label,order,'other-v2']").replace("'face-review.json'):","'face-review.json','review-corrections-v1.json'):")
    if name=='server.py':
        a='            if "sort" in q and "id" in q and not ({"image","selection","download"} & q.keys()):'
        s=s.replace(a,'''            if ("id" in q and set(q) <= {"id","page","filter_label"}
                    and re.fullmatch("[0-9a-f]{32}",q["id"][0])
                    and (frame_screen.job(q["id"][0]) / "fine35-2.sqlite3").is_file()):
                q["sort"]=["score_desc"]
'''+a)
    return s
if __name__=='__main__':
    Path('before').mkdir(exist_ok=True)
    for name,digest in hashes.items():
        f=P/name
        assert not f.is_symlink() and hashlib.sha256(f.read_bytes()).hexdigest()==digest
        s=f.read_text();result=patch(name,s)
        assert result!=s,name
        compile(result,name,'exec')
        shutil.copy2(f,Path('before')/name)
        Path(name).write_text(result)
    print('staged')
