from pathlib import Path
import shutil

RELEASE="/opt/ue5_releases/frame-classify-ux-20261231"
OLD_RELEASE="/opt/ue5_releases/frame-classify-20261231"
base=Path.cwd()
assert base==Path(RELEASE),base

prev=base/"before"
prev.mkdir(exist_ok=True)
dash=Path("/opt/ue5_synth/dashboard")
for src,dst_name in [
    (dash/"server.py","server.py"),
    (dash/"v2/classification/index.html","index.html"),
    (dash/"v2/classification/classification.js","classification.js"),
]:
    dst=prev/dst_name
    if not dst.exists():
        shutil.copy2(src,dst)

srv=(prev/"server.py").read_text()
old_line=f'            if "{OLD_RELEASE}" not in sys.path:sys.path.append("{OLD_RELEASE}")'
new_line=f'            if "{RELEASE}" not in sys.path:sys.path.insert(0,"{RELEASE}")'
assert srv.count(old_line)==2,srv.count(old_line)
srv=srv.replace(old_line,new_line)
Path("server.py").write_text(srv)
shutil.copymode(prev/"server.py","server.py")
print("staged",len(srv))
