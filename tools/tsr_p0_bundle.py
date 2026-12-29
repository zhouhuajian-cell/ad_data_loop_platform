"""Check both received packages and build a portable dashboard/CSV bundle."""
import argparse
import csv
from pathlib import Path
import hashlib
import json
import zipfile
from collections import Counter

if __package__:
    from .tsr_p0_report import write_html
    from .tsr_p0_package import readback
else:
    from tsr_p0_report import write_html
    from tsr_p0_package import readback


def load(p):
    return json.loads(p.read_bytes())


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):
            h.update(block)
    return h.hexdigest()


def table(path,rows):
    with path.open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.writer(stream)
        writer.writerow(["批次","原图SHA256","尝试次数","首轮结果","终态原因","处理去向","回读","新标牌","保留原标牌","标注文件","尝试记录摘要"])
        for row in rows:
            writer.writerow(["'"+v if isinstance(v,str) and v.startswith(("=","+","-","@")) else v for v in row])


def receipt(root, cc, template):
    here=root/cc
    summary=load(here/"summary.json")
    audit=load(here/"audit.json")
    delivery=load(here/"receipt.json")
    ledger=load(here/"frame-trace.json")
    attempts=load(here/"rework-audit.json")
    receipt_id=delivery["package_name"]
    require(len(receipt_id)==64 and all(c in "0123456789abcdef" for c in receipt_id),"invalid receipt")
    package=here/receipt_id
    manifest=readback(package)
    require(manifest["country"]==summary["country"]==audit["country"]==cc,"country drift")
    require(delivery["job_id"]==summary["job_id"] and delivery["mode"]==manifest["mode"]
            and summary["delivery"]["package_name"]==receipt_id and audit["ok"] is True,"mismatched receipts")
    labels={row["frame_id"]:row for row in manifest["frames"]}
    require(len(ledger)==len({r["frame_id"] for r in ledger})==summary["counts"]["done"]
            and summary["counts"]["delivered"]==len(labels)==audit["package"]["frames"],"frame coverage")
    require(set(labels)=={r["frame_id"] for r in ledger if r["status"]=="passed"},"non-winner delivered")
    require([r["frame_id"] for r in attempts["audit"]]==[r["frame_id"] for r in ledger],"attempt order")
    require(audit["batches"]==summary["batches"],"batch coverage")
    rows=[]
    for frame,events in zip(ledger,attempts["audit"]):
        fid=frame["frame_id"]
        require(len(events["attempts"])==frame["tries"] and events["attempts"][-1]["reason"]==frame["final"],
                "attempt history")
        path=fid+".json" if fid in labels else ""
        objects=[]
        if path:
            ann=load(package/path)
            require(ann["record"]["batch_id"]==frame["batch_id"],"unbound batch")
            objects=ann["objects"]
        new=sum(o["synthetic"] for o in objects)
        rows.append([frame["batch_id"],fid,frame["tries"],frame["initial"],frame["final"],frame["route"],
                     "通过" if path else "未交付",new,len(objects)-new,path,frame["ledger_sha256"]])
    archive=root/(cc+"-"+manifest["mode"]+".zip")
    require(archive.name in ("RO-prelabel.zip","DE-formal.zip"),"scope")
    files={receipt_id+"/"+f.name:f for f in package.iterdir()}
    files["receipt.json"]=here/"receipt.json"
    if not archive.exists():
        with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=2) as z:
            for name,file in files.items():
                z.write(file,name)
    with zipfile.ZipFile(archive) as z:
        require(len(files)==len(z.namelist()) and files.keys()==set(z.namelist()),"package inventory")
        for name,file in files.items():
            require(z.read(name)==file.read_bytes(),"zip mismatch")
    table(here/"frames.csv",rows)
    table(here/"exceptions.csv",[r for r in rows if r[5]=="exception"])
    require(sum(r[7]+r[8] for r in rows)==manifest["object_count"],"label coverage")
    summary["local_bundle"]=True
    summary["controls"]=False
    write_html(summary,template,here/"report.html")
    return {"archive":archive.name,"sha256":sha(archive),"manifest":receipt_id,
            "frames":len(labels),"replaced":sum(r[7] for r in rows),"retained":sum(r[8] for r in rows),
            "routes":dict(Counter(r[5] for r in rows))}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    parser.add_argument("--template",type=Path,default=Path(__file__).resolve().parents[1]/"dashboard/static/tsr-p0/index.html")
    args=parser.parse_args()
    report=[receipt(args.folder,c,args.template) for c in ("RO","DE")]
    (args.folder/"verified.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print(json.dumps(report))
