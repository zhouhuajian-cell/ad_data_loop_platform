"""Patch only the pinned production frame reader and selection path."""
from pathlib import Path
import hashlib
import shutil

panel = Path("/opt/ue5_synth/dashboard")
out = Path(__file__).resolve().parent
for stem, expected in (
    ("frame_results", "9c748a44cbd7b9fc011ebcafd48ced6398a7dcb99427358eed7bae0c1f848011"),
    ("frame_delivery", "8e1eee0825f4494cb5b58f8f70c5eddbb55030d0741392713665a2add90c063a"),
):
    src = panel / (stem+".py")
    assert hashlib.sha256(src.read_bytes()).hexdigest()==expected
    shutil.copy2(src,out/("before-"+src.name))
    body = src.read_text()
    if stem=="frame_results":
        body = body.replace('hit_labels.difference_update(("OTHER","Other"))','hit_labels.discard("OTHER")')
        body = body[:body.index('    if state.get("fine35") and label=="Other":')] + body[body.index("    clock=ordering.Timeline()"):]
    else:
        start=body.index('    if label and label not in cfg.get("labels",[]):')
        end=body.index('    excluded=',start)
        body=body[:start]+'''    rows=screen.load(folder/"rows.json")
    classes=cfg.get("labels",[])
    if label and cfg.get("tsr_route") and (folder/"fine35-2.sqlite3").is_file():
        if __package__:
            from .fine35 import attach
        else:
            from fine35 import attach
        state={"config":cfg}
        attach(folder,state,rows,label)
        classes=state["fine35"]["classes"]
    if label and label not in classes:
        raise ValueError("无效类别")
''' + body[end:]
        body=body.replace('return {r["sha256"]:r for r in screen.load(folder/"rows.json")','return {r["sha256"]:r for r in rows')
    compile(body,src.name,"exec")
    (out/src.name).write_text(body)
