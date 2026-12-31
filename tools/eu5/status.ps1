$ErrorActionPreference="Stop"
$remote=@'
cd /data/avsynth/state/visual-country-v1
python3 -B - <<'PY'
import sqlite3,time,json
print(time.strftime("%F %T"),"   AT > CZ > BG > DE > ES")
print("Country  State                Registered      Reused   Vectors   Pending    Retry")
for r in json.load(open("eu5-20261231/queue.json")):
    cc=r["country"]
    db=sqlite3.connect("file:db/"+cc+".sqlite?mode=ro",uri=True)
    missing,errors=db.execute("select count(*),count(error) from frames where vector is null").fetchone()
    if r['status']=='scanning' or r['status']=='encoding':
        vectors=db.execute("select count(*) from frames").fetchone()[0]-missing
        n=vectors-r["baseline"]+r["reused"]
    else:
        n=r["registered"]-r["errors"]
    print("%-8s %-20s %10d %10d %9d %9d %8d"%(cc,r["status"],r["registered"],r["reused"],n,missing,errors))
    if r.get("reason"):print(" ",r["reason"])
PY
systemctl is-active adloop-eu5-index adloop-visual-country-v1
'@
ssh -o BatchMode=yes root@10.2.248.34 $remote
