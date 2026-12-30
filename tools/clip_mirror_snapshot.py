"""Pin a consistent SQLite read and copy it off the active WAL before doing heavy work."""
from pathlib import Path
import sqlite3, time, shutil, json
import clip_pg_shadow as shadow

source = Path("/data/avsynth/state/clip_flow/clips.db")
dest = Path("snapshot.db")
assert not dest.exists() and source.stat().st_dev == Path.cwd().stat().st_dev
assert shutil.disk_usage(".").free > 80*1024**3
s = sqlite3.connect(source.as_uri()+"?mode=ro",uri=True,timeout=5)
assert s.execute("pragma journal_mode").fetchone()[0]=="wal"
s.execute("begin")
version=s.execute("pragma schema_version").fetchone()[0]
tables=shadow.source_tables(s)
mark=s.execute("select max(seq) from _mirror_outbox").fetchone()[0]
print("snapshot boundary",mark,version,len(tables))
def progress(status,remaining,total):
    if not remaining or remaining%100000<512:print("remaining",remaining,total)
    time.sleep(.004)
out=sqlite3.connect(str(dest))
s.backup(out,pages=512,progress=progress)
s.close()
out.close()
# SQLite backup changes its own schema cookie. Keep the original snapshot identity.
Path("source.json").write_text(shadow.json_text(dict(source=str(source),tables=tables,schema_version=version)))
print("snapshot complete",mark)
