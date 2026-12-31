"""API for the separate classification tab, integrated with the existing job registry."""
import csv,fcntl,hashlib,io,json,os,re,subprocess,sys,time,uuid,zipfile
from pathlib import Path

HERE=Path(__file__).resolve().parent
from classify_common import VERSION,PRESETS,UNMATCHED,config,load,put,selected,summarize,row_labels

def local(root):
    if root.resolve()!=root:raise ValueError("本地目录不可用")
    st=root.stat()
    dev="%d:%d"%(os.major(st.st_dev),os.minor(st.st_dev))
    with open("/proc/self/mountinfo") as f:
        if not any(l.split()[2]==dev and l.split(" - ")[1].split()[0] in ("ext4","xfs") for l in f):
            raise ValueError("结果仅可写入本地磁盘")


def job(screen,key):
    folder=screen.job(key)
    if folder.resolve()!=folder or folder.parent!=screen.ROOT:raise ValueError("错误的任务路径")
    cfg=load(folder/"config.json",{})
    if cfg.get("policy")!=VERSION:raise ValueError("未找到分类任务")
    return folder


def _known_sources(screen):
    """Collect deduplicated existing source directories from platform projects for quick UI fill."""
    sources=[]
    seen=set()
    try:
        listing=screen.listing() if hasattr(screen,"listing") else {}
        for p in (listing.get("projects") or []):
            dirs=[d for d in (p.get("directories") or ([p.get("directory")] if p.get("directory") else [])) if isinstance(d,str) and d.strip()]
            if not dirs:continue
            sig=tuple(dirs)
            if sig in seen:continue
            seen.add(sig)
            sources.append(dict(name=str(p.get("name") or p.get("id") or dirs[0])[:80],directories=dirs))
    except Exception:
        pass
    return sources[:40]


def _normalize_dirs(raw_dirs):
    return [("/mnt/logs_new/"+s.strip()[3:].replace(chr(92),"/"))
            if isinstance(s,str) and s.strip()[:3].lower() in ("s:/","s:"+chr(92)) else s for s in raw_dirs]


def create(screen,body):
    from screen_project_removal import submission
    cfg=config(body)
    records=screen.projects() if hasattr(screen,"projects") else {}
    gid=cfg.get("group") or ""
    rec=records.get(gid) if gid and isinstance(records,dict) and not records.get(gid,{}).get("deleted") else None
    raw_dirs=body.get("directories")
    if rec:
        cfg["group"]=gid
        cfg["group_name"]=str(rec.get("name") or cfg["group_name"])[:80]
        if not raw_dirs and rec.get("project"):
            proj_name=str(rec["project"]).strip()
            if next(screen.inputs({"project":proj_name}),None) is None:
                raise ValueError("所选仓库项目暂无可读图片")
            cfg.update(project=proj_name,directory="",directories=[],source_root="",source_roots=[])
        elif not raw_dirs:
            raw_dirs=rec.get("directories") or ([rec["directory"]] if rec.get("directory") else [])
    if not cfg.get("project"):
        if not isinstance(raw_dirs,list) or not 1<=len(raw_dirs)<=100:
            raise ValueError("请选择挖掘项目或填写 1 至 100 个目录")
        roots=screen.directory_roots({"directories":_normalize_dirs(raw_dirs)})
        if not roots:raise ValueError("数据目录不能为空")
        root_strs=list(map(str,roots))
        if not rec and isinstance(records,dict):
            for cand_id,cand in records.items():
                if not isinstance(cand,dict) or cand.get("deleted") or cand.get("project"):continue
                cdirs=cand.get("directories") or ([cand["directory"]] if cand.get("directory") else [])
                if not cdirs:continue
                try:
                    if list(map(str,screen.directory_roots({"directories":_normalize_dirs(cdirs)})))==root_strs:
                        cfg["group"]=cand_id
                        cfg["group_name"]=str(cand.get("name") or cfg["group_name"])[:80]
                        break
                except Exception:
                    continue
        cfg.update(directory=root_strs[0],directories=root_strs,source_root=root_strs[0],source_roots=root_strs)
    local(screen.ROOT);local(HERE)
    with submission(screen.ROOT):
        key=uuid.uuid4().hex
        folder=screen.job(key)
        folder.mkdir(mode=0o700)
        state=dict(id=key,config=cfg,created=time.time(),state="queued",scanned=0,matched=0,hit_count=0,
                   planned=0,unreadable=0,duplicates=0,phase_name="排队中")
        put(folder/"config.json",cfg)
        put(folder/"approved.json",[])
        put(folder/"rows.json",[])
        env=dict(os.environ,AD_VIN_DISK_CACHE="0",HF_HUB_OFFLINE="1",TMPDIR=str(HERE/"tmp"),
                 XDG_CACHE_HOME=str(HERE/"tmp"),HF_HOME="/root/.cache/huggingface",
                 OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",PYTHONDONTWRITEBYTECODE="1",
                 FRAME_SCREEN_DIR=str(screen.ROOT))
        with (folder/"worker.log").open("ab") as log:
            proc=subprocess.Popen(["/opt/ad_mining/venv/bin/python","-Bu",str(HERE/"classify_worker.py"),key],
                cwd=folder,env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
        state["pid"]=proc.pid
        put(folder/"status.json",state)
    return dict(id=key)


def view(screen,key,label="",subset=False,uncertain=False):
    folder=job(screen,key)
    state=screen.status(folder)
    cfg=state["config"]
    if label and label not in cfg["labels"]:raise ValueError("分类不存在")
    rows=load(folder/"rows.json",[])
    picks=summarize(state,rows)
    def visible():
        for i,row in enumerate(rows):
            # If user explicitly clicked '未命中' or '其他', always inspect all rows of that fallback class
            use_sub=subset and label!=UNMATCHED and not (cfg.get("exclude_other") and label=="其他")
            labels=picks.get(i,[]) if use_sub else row["classes"]
            if not labels or (label and label not in labels) or (uncertain and not row.get("ambiguous")):
                continue
            yield dict(row,number=i,export_classes=labels if not label else [label])
    return state,list(visible())


def _validate_classes(cfg,names):
    if (not isinstance(names,list) or not names or any(k not in cfg["labels"] for k in names)
        or len(set(names))!=len(names) or (not cfg["multi"] and len(names)!=1)):
        raise ValueError("类别数量或名称不符合当前任务")


def correct(screen,body):
    folder=job(screen,body["id"])
    with (folder/"review.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        state=screen.status(folder)
        if state["state"] not in ("review","stopped"):raise ValueError("请在分类结束后纠正")
        cfg=state["config"]
        names=body.get("classes")
        _validate_classes(cfg,names)
        rows=load(folder/"rows.json")
        i=body.get("number")
        if type(i)!=int or not 0<=i<len(rows) or rows[i]["sha256"]!=body.get("sha256"):
            raise ValueError("该帧已更新，请刷新")
        if rows[i].get("corrected")!=body.get("revision"):
            raise ValueError("已有其他复核修改，请先刷新")
        row=rows[i]
        row_labels(row,cfg["labels"],names)
        row.update(corrected=time.time(),ambiguous=False)
        feedback=load(folder/"classification-feedback.json",{})
        feedback[row["sha256"]]=names
        summarize(state,rows)
        put(folder/"rows.json",rows)
        put(folder/"classification-feedback.json",feedback)
        put(folder/"status.json",state)
    return {}


def batch_correct(screen,body):
    folder=job(screen,body["id"])
    items=body.get("items")
    if not isinstance(items,list) or not 1<=len(items)<=200:
        raise ValueError("请选择 1 至 200 张图片进行批量改判")
    with (folder/"review.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        state=screen.status(folder)
        if state["state"] not in ("review","stopped"):raise ValueError("请在分类结束后纠正")
        cfg=state["config"]
        names=body.get("classes")
        _validate_classes(cfg,names)
        rows=load(folder/"rows.json")
        feedback=load(folder/"classification-feedback.json",{})
        now=time.time()
        updated=0
        for it in items:
            if not isinstance(it,dict):continue
            i=it.get("number")
            if type(i)!=int or not 0<=i<len(rows) or rows[i]["sha256"]!=it.get("sha256"):
                raise ValueError("选中帧状态已更新，请刷新后重试")
            row=rows[i]
            row_labels(row,cfg["labels"],names)
            row.update(corrected=now,ambiguous=False)
            feedback[row["sha256"]]=names
            updated+=1
        summarize(state,rows)
        put(folder/"rows.json",rows)
        put(folder/"classification-feedback.json",feedback)
        put(folder/"status.json",state)
    return dict(updated=updated)


def download(h,screen,state,rows,kind):
    from frame_paths_export import split_path,safe_name,cell
    if not rows:raise ValueError("此范围没有可导出的图片")
    if kind not in ("paths","images"):raise ValueError("导出方式无效")
    names={}
    used=set()
    groups={}
    buf=io.StringIO(newline="")
    writer=csv.writer(buf)
    writer.writerow(["分类","原始路径","UNC共享路径","服务器路径","视频帧号","原始帧引用","SHA256","人工纠正","待复核"])
    for r in rows:
        win,unc,src,index=split_path(r["path"])
        for name in r["export_classes"]:
            if name not in names:names[name]=safe_name(name,used)
            groups.setdefault(name,[]).append(win)
            writer.writerow([cell(v) for v in (name,win,unc,src,index,r["path"],r["sha256"],bool(r.get("corrected")),r["ambiguous"])])
    h._class_stream=True
    h.send_response(200)
    h.send_header("Content-Type","application/zip")
    h.send_header("Content-Disposition",'attachment; filename="classification-'+state["id"][:8]+'-'+kind+'.zip"')
    h.send_header("Cache-Control","no-store")
    h.send_header("Connection","close")
    h.end_headers()
    h.close_connection=True
    with zipfile.ZipFile(h.wfile,"w",allowZip64=True) as z:
        if kind=="images":
            for r in rows:
                raw=screen.verified_source(r)
                for name in r["export_classes"]:
                    z.writestr(names[name]+"/%07d_%s.%s"%(r["number"]+1,r["sha256"][:12],r["ext"]),raw)
        for k,paths in groups.items():
            z.writestr("分类路径/"+names[k]+".txt",("\r\n".join(paths)+"\r\n").encode("utf-8-sig"),compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("分类汇总.csv",buf.getvalue().encode("utf-8-sig"),compress_type=zipfile.ZIP_DEFLATED)


def api(h,screen,q):
    def param(k,default=""):return q.get(k,[default])[0]
    if h.command=="POST":
        if h.headers.get("X-Classification")!="1" or not 0<int(h.headers.get("Content-Length",0))<=256000:
            raise ValueError("无效请求")
        body=h._body()
        if body.get("action")=="start":return create(screen,body)
        if body.get("action")=="correct":return correct(screen,body)
        if body.get("action")=="batch_correct":return batch_correct(screen,body)
        if body.get("action")=="stop":
            job(screen,body["id"])
            screen.command({"action":"stop","id":body["id"]})
            return {}
        raise ValueError("未知操作")
    if not param("id"):
        jobs=[]
        for p in screen.ROOT.glob("*/status.json"):
            try:
                st_raw=load(p)
                if st_raw.get("config",{}).get("policy")==VERSION:
                    s=screen.status(job(screen,p.parent.name))
                    scfg=s["config"]
                    jobs.append(dict(
                        id=s["id"],name=scfg["task_name"],created=s["created"],state=s["state"],
                        single_target=bool(scfg.get("single_target")),
                        multi=bool(scfg.get("multi")),
                        label_count=1 if scfg.get("single_target") else len(scfg.get("labels",[])),
                        matched=s.get("matched",0),
                        hit_count=s.get("hit_count",s.get("matched",0)),
                        selected_count=s.get("selected_count",0),
                    ))
            except (ValueError,OSError,KeyError):continue
        return dict(presets=PRESETS,sources=_known_sources(screen),jobs=sorted(jobs,key=lambda x:-x["created"]))
    state,rows=view(screen,param("id"),param("label"),param("subset")=="1",param("uncertain")=="1")
    if param("download"):
        return download(h,screen,state,rows,param("download"))
    ps=min(48,max(12,int(param("size","12"))))
    page=max(1,min(int(param("page","1")),max(1,(len(rows)+ps-1)//ps)))
    return dict(job=state,filtered=len(rows),page=page,page_size=ps,rows=rows[(page-1)*ps:page*ps])


def endpoint(h,screen,q):
    try:
        result=api(h,screen,q)
    except (BrokenPipeError,ConnectionResetError):
        return
    except (OSError,ValueError,TypeError,KeyError,RuntimeError,AttributeError) as exc:
        if getattr(h,"_class_stream",False):
            h.close_connection=True
            return
        return h._send(400,dict(ok=False,error=str(exc)[:200]))
    if result is not None:return h._send(200,dict(**result,ok=True))
