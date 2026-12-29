"""Receive the sealed RO release in an ignored local directory, verify all files, then compress."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path,PurePosixPath
import re
import subprocess
import tarfile
import zipfile

if __package__:
    from .tsr_p0_package import readback
    from .tsr_p0_report import write_html
else:
    from tsr_p0_package import readback
    from tsr_p0_report import write_html

FILES=("receipt.json","audit.json","frames.csv","exceptions.csv","selection.json","summary.json",
       "calibration.json","comparison.json")
SOURCE="/data/tsr_p0_runs/ro-p1-890de4a3-20261229/RO-890de4a3-P1/delivery"


def require(ok,message):
    if not ok:
        raise ValueError(message)


def parse(p):
    return json.loads(p.read_bytes())


def sha_file(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):
            h.update(b)
    return h.hexdigest()


def fetch(folder, expected, reuse=None):
    require(re.fullmatch("[a-f0-9]{64}",expected),"bad manifest pin")
    names=list(FILES)
    remote="packages/"+expected+"/"
    if reuse is None:
        names.append(remote)
    else:
        manifest=subprocess.check_output(["ssh","-o","BatchMode=yes","root@10.2.248.34","cd "+SOURCE+" && cat "+remote+"manifest.json"])
        require(hashlib.sha256(manifest).hexdigest()==expected,"package pin")
        names.append(remote+"manifest.json")
        for f in json.loads(manifest)["frames"]:
            fid=f["frame_id"]
            require(re.fullmatch("[a-f0-9]{64}",fid),"frame ID")
            for suffix,key in ((".jpg","image_sha256"),(".json","json_sha256"),(".xml","xml_sha256")):
                name=fid+suffix
                cached=reuse/name
                target=folder/expected/name
                require(not target.is_symlink() and target.resolve().parent==target.parent.resolve(),"link")
                if cached.is_file() and not cached.is_symlink() and sha_file(cached)==f[key]:
                    if target.exists():
                        require(sha_file(target)==f[key],"local hash drift")
                    else:
                        import shutil
                        shutil.copyfile(cached,target)
                else:
                    names.append(remote+name)
    cmd="cd "+SOURCE+" && tar cf - --null --verbatim-files-from -T -"
    import tempfile
    with tempfile.TemporaryFile() as request:
        request.write(b"".join(n.encode("ascii")+bytes(1) for n in names))
        request.seek(0)
        _unpack(folder,expected,cmd,request)


def _unpack(folder,expected,cmd,request):
    with subprocess.Popen(["ssh","-o","BatchMode=yes","root@10.2.248.34",cmd],stdin=request,stdout=subprocess.PIPE) as ssh:
        with tarfile.open(fileobj=ssh.stdout,mode="r|") as tar:
            seen=set()
            for m in tar:
                if m.isdir():
                    continue
                name=m.name
                require(m.isfile() and m.size<32*1024*1024 and name not in seen,"unsafe tar item")
                seen.add(name)
                prefix="packages/"+expected+"/"
                if name in FILES:
                    path=folder/name
                else:
                    require(name.startswith(prefix),"foreign package")
                    base=name[len(prefix):]
                    require(base=="manifest.json" or re.fullmatch(r"[0-9a-f]{64}\.(jpg|json|xml)",base),
                            "unexpected entry")
                    path=folder/expected/base
                require(not path.is_symlink() and path.parent==path.resolve().parent,"link")
                raw=tar.extractfile(m).read()
                require(len(raw)==m.size,"truncated file")
                if path.exists():
                    require(path.read_bytes()==raw,"existing output differs")
                else:
                    with path.open("xb") as f:
                        f.write(raw)
                if len(seen)%750==0:
                    print("received",len(seen),flush=True)
        require(not ssh.wait(),"transfer interrupted")


def validate(folder,expected):
    receipt=parse(folder/"receipt.json")
    report=parse(folder/"summary.json")
    audit=parse(folder/"audit.json")
    selected=parse(folder/"selection.json")
    require(report["delivery"]["package_name"]==receipt["package_name"]==expected and audit["ok"] is True,
            "untrusted receipt")
    dest=folder/expected
    m=readback(dest)
    require(m["frame_count"]==len(set(selected))==len(selected)==report["counts"]["delivered"]
            and selected==[f["frame_id"] for f in m["frames"]],"wrong selection")
    require(m["mode"]=="prelabel" and not m["training_eligible"] and m["country"]=="RO","incorrect scope")
    tracks=set()
    for row in m["frames"]:
        r=parse(dest/(row["frame_id"]+".json"))["record"]
        require(r["input_screen"]["reasons"]==[],"unsafe content")
        for o in r["objects"]:
            key=r["track_evidence"][o["target_id"]]["track_id"]
            require(key not in tracks and o["rc10m_check"]["matched"] and
                    o["visual_check"]["accepted"] and not o["semantic_verified"],"object evidence")
            proof=r["symbol_check"]
            expected_symbol=re.sub(r"_v[0-9]+$","",Path(o["material"]).stem)
            pred=proof["prediction"]
            require(proof["target_id"]==o["target_id"] and proof["expected"]==expected_symbol==pred["label"] and
                    pred["score"]>=.54 and pred["margin"]>=.025,"unconfirmed symbol")
            tracks.add(key)
    require(len(tracks)==m["object_count"]==audit["distinct_tracks"],"track count")
    with (folder/"frames.csv").open(encoding="utf-8-sig",newline="") as f:
        frame_log=list(csv.reader(f))[1:]
    require(len({r[0] for r in frame_log})==len(frame_log) and
            {r[0] for r in frame_log if r[7]}==set(selected),"ledger/frame mismatch")
    require(max(report["materials"].values())<=audit["material_cap"],"quota overflow")
    require(report["geometry"]["same"]+report["geometry"]["other"]==report["geometry"]["selected"],
            "attribution drift")
    return report


def pack(folder,expected):
    package=folder/expected
    filename=folder/"RO-P1-prelabel.zip"
    files={expected+"/"+p.name:p for p in package.iterdir()}
    files["receipt.json"]=folder/"receipt.json"
    if not filename.exists():
        tmp=folder/(".prelabel-"+str(os.getpid())+".partial")
        with zipfile.ZipFile(tmp,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
            for name,p in sorted(files.items()):
                z.write(p,name)
        tmp.rename(filename)
    with zipfile.ZipFile(filename) as z:
        require(len(z.namelist())==len(files) and set(z.namelist())==files.keys(),"ZIP inventory")
        for key,path in files.items():
            require(path.read_bytes()==z.read(key),"ZIP content")
    result={"archive":filename.name,"sha256":sha_file(filename),"bytes":filename.stat().st_size,
            "manifest":expected,"files":len(files)}
    (folder/"verified.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    parser.add_argument("manifest")
    parser.add_argument("--local",action="store_true")
    parser.add_argument("--reuse",type=Path)
    args=parser.parse_args()
    require(re.fullmatch("[a-f0-9]{64}",args.manifest),"invalid manifest")
    (args.folder/args.manifest).mkdir(parents=True,exist_ok=True)
    if not args.local:
        fetch(args.folder,args.manifest,args.reuse)
    data=validate(args.folder,args.manifest)
    write_html(data,Path(__file__).resolve().parents[1]/"dashboard/static/tsr-p1/index.html",args.folder/"report.html")
    print(json.dumps(pack(args.folder,args.manifest)),flush=True)
