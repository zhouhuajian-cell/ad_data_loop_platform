"""Read-only path lists for FrameScreen results. Never open the source files."""
from collections import defaultdict
import csv
import io
import json
from pathlib import Path
import re
import zipfile


def load(path):
    return json.loads(path.read_bytes())


def split_path(path):
    if not isinstance(path,str) or not path or any(s in path for s in "\r\n\0"):
        raise ValueError("源路径缺失或含有换行符")
    src,mark,suffix=path.rpartition("/.ad-ref-v1/")
    if not mark:src=path
    index=""
    if mark and not suffix.startswith("image/"):
        parts=suffix.split("/",2)
        if len(parts)!=3 or not parts[1].isdigit():
            raise ValueError("无法解析视频帧号")
        index=parts[1]
    unc=src
    if src.startswith("/mnt/"):
        unc="\\\\192.168.20.206\\"+src[5:].replace("/","\\")
    win="S:\\"+src[len("/mnt/logs_new/"):].replace("/","\\") if src.startswith("/mnt/logs_new/") else unc
    return win,unc,src,index


def safe_name(name,used):
    name=re.sub(r'[\x00-\x1f<>:"/\\|?*]',"_",name).strip(" .")[:70] or "未分类"
    if re.fullmatch(r"(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\..*)?",name):
        name="_"+name
    unique=name
    i=1
    while unique.casefold() in used:
        i+=1
        unique=name+"-"+str(i)
    used.add(unique.casefold())
    return unique


def cell(value):
    return "'"+value if isinstance(value,str) and value.lstrip().startswith(("=","+","-","@")) else value


def export(folder,label="",keys=None):
    import fine35,mining_order
    if not isinstance(label,str) or len(label)>256:
        raise ValueError("类别无效")
    if keys is not None and (not isinstance(keys,list) or not keys or
            any(not isinstance(k,str) or not re.fullmatch("[a-f0-9]{64}",k) for k in keys)):
        raise ValueError("请重新勾选要导出的图片")
    selection=None if keys is None else set(keys)
    cfg=load(folder/"config.json")
    if cfg.get("mode")!="object":
        raise ValueError("仅支持指定物体挖掘")
    rows=load(folder/"rows.json")
    before=load(folder/"excluded.json") if (folder/"excluded.json").exists() else []
    excluded=set(before)
    state={"config":cfg}
    fine35.attach(folder,state,rows,label)
    section=(state.get("faces") or {}).get("section")
    groups=defaultdict(dict)
    found=set()
    for r in rows:
        k=r["sha256"]
        if k in excluded or (selection is not None and k not in selection):
            continue
        labels=mining_order.frame_labels(r)
        if label and label!=section:
            labels=labels.intersection([label])
        if not labels:continue
        ref=r["path"]
        info=split_path(ref)
        found.add(k)
        for name in labels:
            groups[name][ref]=(*info,k)
    if selection is not None and found!=selection:
        raise ValueError("所选图片已变化、被排除或不在当前分类，请重新勾选")
    if not groups:raise ValueError("当前范围没有可导出的原始路径")
    out=io.BytesIO()
    csvbuf=io.StringIO(newline="")
    writer=csv.writer(csvbuf)
    writer.writerow(["分类","原始路径","UNC共享路径","服务器源路径","视频帧号（从0开始）","完整帧引用","SHA256"])
    used=set()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        for name in sorted(groups):
            paths={}
            for ref,(win,unc,src,idx,k) in sorted(groups[name].items()):
                paths[win]=None
                writer.writerow([cell(x) for x in (name,win,unc,src,idx,ref,k)])
            z.writestr("按分类/"+safe_name(name,used)+".txt",("\r\n".join(paths)+"\r\n").encode("utf-8-sig"))
        z.writestr("原始路径汇总.csv",csvbuf.getvalue().encode("utf-8-sig"))
    return out.getvalue()


def endpoint(handler,screen):
    try:
        if not 0<int(handler.headers.get("Content-Length",0))<=7500000:
            raise ValueError("请求为空或过大")
        body=handler._body()
        if not isinstance(body,dict) or "keys" not in body or "filter_label" not in body:
            raise ValueError("导出范围不完整")
        folder=screen.job(body.get("id"))
        if folder.is_symlink() or folder.resolve().parent!=screen.ROOT.resolve():
            raise ValueError("无效任务目录")
        payload=export(folder,body["filter_label"],body["keys"])
    except (OSError,KeyError,ValueError,TypeError,RuntimeError) as exc:
        return handler._send(400,dict(ok=False,error=str(exc)[:180]))
    handler.send_response(200)
    handler.send_header("Content-Type","application/zip")
    handler.send_header("Content-Disposition",'attachment; filename="source-paths-'+folder.name+'.zip"')
    handler.send_header("Content-Length",str(len(payload)))
    handler.send_header("Cache-Control","no-store")
    handler.end_headers()
    handler.wfile.write(payload)
