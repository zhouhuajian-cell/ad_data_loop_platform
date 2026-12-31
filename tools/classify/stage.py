import hashlib, json, re, shutil
from pathlib import Path

RELEASE = "/opt/ue5_releases/frame-classify-integrated-20261231"
OLD_RELEASES = (
    "/opt/ue5_releases/frame-classify-ux-20261231",
    "/opt/ue5_releases/frame-classify-20261231",
)


def sub(src, target, replacement):
    cnt = src.count(target)
    assert cnt == 1, f"Expected 1 occurrence of {target[:80]!r}, got {cnt}"
    return src.replace(target, replacement)


def hashed_asset(prefix, content, ext=".js"):
    h = hashlib.sha256(content.encode("utf-8")).hexdigest()[:14]
    return f"{prefix}-{h}{ext}"


def stage_all(base: Path, dash: Path, clean_3tab_src: Path):
    prev = base / "before"
    prev.mkdir(exist_ok=True)
    for src, name in [
        (dash / "server.py", "server.py"),
        (dash / "v2/index.html", "index.html"),
        (dash / "v2/classification/index.html", "classify-iframe.html"),
    ]:
        dst = prev / name
        if src.exists() and not dst.exists():
            shutil.copy2(src, dst)

    html = (prev / "index.html").read_text(encoding="utf-8")
    m = re.search(r'<script[^>]*type="importmap"[^>]*>(.*?)</script>', html, re.S)
    assert m, "missing importmap in v2/index.html"
    imap_raw = m.group(1)
    imap = json.loads(imap_raw)
    imports = imap["imports"]

    cur_fs_rel = imports["/v2/assets/FrameScreen-CdhvJA46.js"]
    cur_tc_rel = imports["/v2/assets/TaskCenterView-BORrlagj.js"]
    cur_fs_path = dash / cur_fs_rel.lstrip("/")
    cur_tc_path = dash / cur_tc_rel.lstrip("/")
    if not (prev / cur_fs_path.name).exists():
        shutil.copy2(cur_fs_path, prev / cur_fs_path.name)
    if not (prev / cur_tc_path.name).exists():
        shutil.copy2(cur_tc_path, prev / cur_tc_path.name)
    if not (prev / clean_3tab_src.name).exists():
        shutil.copy2(clean_3tab_src, prev / clean_3tab_src.name)

    # 1. Embed JS & CSS assets
    embed_js_src = (base / "classification_embed.js").read_text(encoding="utf-8")
    embed_css_src = (base / "classification_embed.css").read_text(encoding="utf-8")
    embed_js_name = hashed_asset("ClassificationEmbed", embed_js_src, ".js")
    embed_css_name = hashed_asset("ClassificationEmbed", embed_css_src, ".css")
    (base / embed_js_name).write_text(embed_js_src, encoding="utf-8")
    (base / embed_css_name).write_text(embed_css_src, encoding="utf-8")

    # 2. DataCleaningView: restore clean 3-tab header + auto-redirect legacy ?tab=classify
    dc_src = (prev / clean_3tab_src.name).read_text(encoding="utf-8")
    dc_src = sub(
        dc_src,
        ";w(t,async r=>{",
        ';w(()=>c.query.tab,tab=>{if(tab==="classify"){i.replace({path:"/cleaning",query:{tab:"objects",mode:"object",...(c.query.id?{screenJob:String(c.query.id)}:{classify:"1"})}})}},{immediate:!0});w(t,async r=>{',
    )
    dc_name = hashed_asset("DataCleaning-Unified", dc_src, ".js")
    (base / dc_name).write_text(dc_src, encoding="utf-8")

    # 3. TaskCenter: route classification-v1 directly into 指定物体挖掘 with group & screenJob
    tc_src = (prev / cur_tc_path.name).read_text(encoding="utf-8")
    tc_src = sub(
        tc_src,
        'if(n.screen?.policy==="classification-v1"){se.push({path:"/cleaning",query:{tab:"classify",id:n.job}});return}',
        'if(n.screen?.policy==="classification-v1"){se.push({path:"/cleaning",query:{tab:"objects",mode:"object",group:n.screen.group||"legacy",screenJob:n.job}});return}',
    )
    tc_name = hashed_asset("TaskCenter-Unified", tc_src, ".js")
    (base / tc_name).write_text(tc_src, encoding="utf-8")

    # 4. FrameScreen: unified 3-mode switch (通用物体 | TSR 挖掘 | 分类挖掘) + popup modal + context strip + full-width classification workspace
    fs_src = (prev / cur_fs_path.name).read_text(encoding="utf-8")

    # 4a. Top ES module import
    fs_src = (
        f'import{{ClassificationModal,ClassificationWorkspace,createDefaultDraft,summarizeDraft,buildClassifyPayload,callClassifyApi}}from"./{embed_js_name}";\n'
        + fs_src
    )

    # 4b. Classification mode state & submit/modal logic
    classify_logic = """const tsrSwitch=f(false);let previousPrompt;
    const classifyMode=f(false),classifyOpen=f(false),classifyDraft=createDefaultDraft();
    function setMiningKind(kind){
        if(d.value||P.value)return;
        Ge();
        if(kind==="tsr"){
            classifyMode.value=false;
            if(!tsrSwitch.value)toggleTsr();
        }else if(kind==="classify"){
            if(tsrSwitch.value)toggleTsr();
            if(!classifyMode.value&&Te.value==="second"){Te.value="interval";Ke.value=300;sampleUnit.value="frame";}
            classifyMode.value=true;
            classifyOpen.value=true;
        }else{
            classifyMode.value=false;
            if(tsrSwitch.value)toggleTsr();
        }
    }
    async function startClassify(){
        if(d.value||P.value)return;
        d.value=true;V.value="";ol.value="";
        try{
            let grpId=F.value,grpName=(Ae.value&&Ae.value.name)||"",dirs=qa.value;
            if(oe.value){
                const be=await Fa();
                grpId=be.id;grpName=be.name;dirs=xl(be);
                F.value=be.id;localStorage.setItem("screen-group",be.id);
                ge.value=[be,...ge.value.filter(x=>x.id!==be.id)];
                oe.value=false;
            }else if(!Ae.value||F.value==="legacy"){
                throw Error("请先选择挖掘项目，或切至数据路径填写目录");
            }
            const ivSpec=Te.value==="second"?{value:1,unit:"s"}:Te.value==="all"?{value:1,unit:"frame"}:{value:Math.max(1,Math.round(Number(Ke.value)||300)),unit:sampleUnit.value};
            const payload=buildClassifyPayload(classifyDraft,ivSpec,{group:grpId,groupName:grpName,directories:dirs});
            const created=await callClassifyApi({},payload);
            classifyOpen.value=false;
            const M=await se("?group="+encodeURIComponent(grpId)+"&mode="+_.mode);
            Se.value=M.jobs.filter(Q=>Q.config.mode===_.mode);
            await ue(created.id);
            ol.value="已启动分类挖掘 · "+(grpName||created.id.slice(0,8));
        }catch(err){
            V.value=err.message||String(err);
        }finally{
            d.value=false;
        }
    }
    Le(()=>pe.query.classify,val=>{if(val==="1"&&!P.value){setMiningKind("classify");}},{immediate:!0});"""
    fs_src = sub(fs_src, "const tsrSwitch=f(false);let previousPrompt;", classify_logic)

    # 4c. MiningControls start-label, disabled, and onStart
    fs_src = sub(
        fs_src,
        '"start-label":Ue.value.length?"提交 "+(Ue.value.length+1)+" 个项目":P.value?"开始搜图":"开始挖掘",disabled:d.value||!zt.value||!Ma.value||!Ne.value.length||P.value&&(!Ye.value||yl.value<.5||yl.value>1)||(oe.value?!Cl.value.length:!Ae.value||F.value==="legacy")',
        '"start-label":!P.value&&classifyMode.value?summarizeDraft(classifyDraft).submitText:Ue.value.length?"提交 "+(Ue.value.length+1)+" 个项目":P.value?"开始搜图":tsrSwitch.value?"开始 TSR 挖掘":"开始挖掘",disabled:d.value||!zt.value||(oe.value?!Cl.value.length:!Ae.value||F.value==="legacy")||(!(!P.value&&classifyMode.value)&&(!Ma.value||!Ne.value.length||P.value&&(!Ye.value||yl.value<.5||yl.value>1)))',
    )
    fs_src = sub(
        fs_src,
        'onStart:e[21]||(e[21]=l=>{Ge(),ke("search")})',
        'onStart:e[21]||(e[21]=l=>{Ge(),!P.value&&classifyMode.value?startClassify():ke("search")})',
    )

    # 4d. 3-Mode Segmented Pill Switch + Classification Scheme Popup Trigger Pill
    old_tsr_btn = 'n("button",{class:"tsr-toggle",type:"button",role:"switch","aria-checked":tsrSwitch.value,disabled:d.value,onClick:toggleTsr},"TSR 挖掘",8,["aria-checked","disabled"]),'
    new_mode_seg = (
        'n("div",{class:"mining-mode-seg",role:"tablist","aria-label":"挖掘模式"},['
        'n("button",{type:"button",class:J({active:!tsrSwitch.value&&!classifyMode.value}),disabled:d.value,onClick:()=>setMiningKind("object")},"通用物体",10,["disabled"]),'
        'n("button",{type:"button",class:J({active:tsrSwitch.value}),role:"switch","aria-checked":tsrSwitch.value,disabled:d.value,onClick:()=>setMiningKind("tsr")},"TSR 挖掘",10,["aria-checked","disabled"]),'
        'n("button",{type:"button",class:J({active:classifyMode.value}),disabled:d.value,onClick:()=>setMiningKind("classify")},"分类挖掘",10,["disabled"])'
        ']),'
        'classifyMode.value?(s(),u("div",{key:"cls-slot",class:"classify-inline-slot"},['
        'n("button",{type:"button",class:"classify-scheme-pill",disabled:d.value,onClick:()=>{classifyOpen.value=true},title:"点击弹窗设置单类、二分类或多类方案与配额"},['
        'n("span",{class:"cs-tag"},o(summarizeDraft(classifyDraft).tag),1),'
        'n("span",{class:"cs-text"},o(summarizeDraft(classifyDraft).text),1),'
        'n("span",{class:"cs-edit"},"⚙ 配置方案")'
        '],8,["disabled"])'
        '])):r("",!0),'
    )
    fs_src = sub(fs_src, old_tsr_btn, new_mode_seg)

    # Hide generic target-field, object-picker, and single amount input when classifyMode is active
    fs_src = sub(
        fs_src,
        'O(n("input",{class:"target-field"',
        'classifyMode.value?r("",!0):O(n("input",{class:"target-field"',
    )
    fs_src = sub(
        fs_src,
        'n("details",{ref_key:"picker"',
        'classifyMode.value?r("",!0):n("details",{ref_key:"picker"',
    )
    fs_src = sub(
        fs_src,
        'Bl.value?r("",!0):O((s(),u("input",{key:5,type:"number",class:"amount"',
        '(Bl.value||(!P.value&&classifyMode.value))?r("",!0):O((s(),u("input",{key:5,type:"number",class:"amount"',
    )

    # 4e. Unified Context Strip: 项目任务 (with [分类]/[TSR]/[物体] prefix) + source folder badge + quick 编辑项目 link
    old_task_row = '!oe.value&&Se.value.length?(s(),u("div",Os,[n("label",null,[k("项目任务 · "+o(Se.value.length)+" ",1),n("select",{"aria-label":"项目任务",value:(Gl=a.value)==null?void 0:Gl.id,disabled:d.value,onChange:e[42]||(e[42]=l=>ue(l.target.value))},[(s(!0),u(g,null,j(Se.value,l=>(s(),u("option",{key:l.id,value:l.id},o(l.config.task_name||(P.value?"以图搜图":l.config.labels.join(" / ")))+" · "+o(Kt[l.state])+" · "+o(new Date(l.created*1e3).toLocaleString()),9,Ls))),128))],40,Ps)])])):r("",!0)'
    new_task_row = (
        '(!oe.value&&(Se.value.length||Ae.value))?(s(),u("div",{class:"context-strip"},['
        'n("div",{class:"ctx-left"},['
        'Se.value.length?n("label",{class:"ctx-task-label"},['
        'k("项目任务 · "+o(Se.value.length)+" ",1),'
        'n("select",{"aria-label":"项目任务",value:(Gl=a.value)==null?void 0:Gl.id,disabled:d.value,onChange:e[42]||(e[42]=l=>ue(l.target.value))},['
        '(s(!0),u(g,null,j(Se.value,l=>(s(),u("option",{key:l.id,value:l.id},'
        'o((P.value?"":l.config.policy==="classification-v1"?"[分类] ":(l.config.tsr_route||l.config.tsr_switch)?"[TSR] ":"[物体] ")+(l.config.task_name||(P.value?"以图搜图":(l.config.labels||[]).join(" / "))))+" · "+o(Kt[l.state]||l.state)+" · "+o(new Date(l.created*1e3).toLocaleString()),9,Ls))),128))'
        '],40,Ps)'
        ']):n("span",{style:"color:#7f95b0"},"当前项目暂无挖掘任务")'
        ']),'
        'Ae.value&&F.value!=="legacy"?n("div",{class:"ctx-right"},['
        'n("span",{class:"ctx-dir-badge",title:qa.value.join("\\n")||Ae.value.project||""},'
        'o(qa.value.length?("目录 · "+qa.value.length+" 个 · "+String(qa.value[0]).split(/[\\\\/]/).slice(-3).join("/")):(Ae.value.project?"仓库 · "+Ae.value.project:"")),1),'
        '!P.value?n("button",{type:"button",class:"ctx-link",disabled:d.value,onClick:()=>Lt(!0)},"编辑项目",8,["disabled"]):r("",!0)'
        ']):r("",!0)'
        '])):r("",!0)'
    )
    fs_src = sub(fs_src, old_task_row, new_task_row)

    # 4f. Mount ClassificationModal + render full-width ClassificationWorkspace for classification-v1 tasks (and keep results visible even when switching path input!)
    old_result_head = 'a.value&&!il.value&&!oe.value?(s(),u(g,{key:5},['
    new_result_head = (
        'Tt(ClassificationModal,{'
        'open:classifyOpen.value&&!P.value,'
        'draft:classifyDraft,'
        'sourceSummary:oe.value?(Cl.value.length?"临时数据路径 · "+Cl.value.length+" 个目录":"请在顶栏填写数据路径"):(Ae.value&&F.value!=="legacy"?"项目："+Ae.value.name+(qa.value.length?" ("+qa.value.length+"目录)":Ae.value.project?" ("+Ae.value.project+")":""):"请先选择挖掘项目"),'
        'sourceReady:oe.value?Cl.value.length>0:Boolean(Ae.value&&F.value!=="legacy"),'
        'sampleMode:Te.value,'
        'sampleValue:Number(Ke.value)||300,'
        'sampleUnit:sampleUnit.value,'
        'submitting:d.value,'
        'externalError:V.value,'
        'onClose:()=>{classifyOpen.value=false},'
        'onUpdateSample:sp=>{Te.value=sp.mode;if(sp.mode==="interval"){Ke.value=sp.value;sampleUnit.value=sp.unit;}},'
        'onSubmit:startClassify'
        '},null,8,["open","sourceSummary","sourceReady","sampleMode","sampleValue","sampleUnit","submitting","externalError"]),'
        'a.value&&!il.value?(a.value.config&&a.value.config.policy==="classification-v1"?(s(),Ul(ClassificationWorkspace,{'
        'key:"cw-"+a.value.id,'
        'jobId:a.value.id,'
        'onOpenConfig:()=>{classifyMode.value=true;classifyOpen.value=true;},'
        'onJobSync:sj=>{if(a.value&&a.value.id===sj.id)Object.assign(a.value,sj);const idx=Se.value.findIndex(x=>x.id===sj.id);if(idx>=0)Se.value[idx]={...Se.value[idx],...sj};}'
        '},null,8,["jobId"])):(s(),u(g,{key:5},['
    )
    fs_src = sub(fs_src, old_result_head, new_result_head)

    # Close the ternary branch added at `a.value&&!il.value?(` right at the matching `:r("",!0)` of `key:5`!
    # Let's locate the exact closing of key:5 at the end of FrameScreen render!
    old_end = '"下一张 →",8,Hi)])],2)):r("",!0)],64)):r("",!0)])}}}),Yi=Ea(Fi,'
    new_end = '"下一张 →",8,Hi)])],2)):r("",!0)],64))):r("",!0)])}}}),Yi=Ea(Fi,'
    fs_src = sub(fs_src, old_end, new_end)

    fs_name = hashed_asset("FrameScreen-Unified", fs_src, ".js")
    (base / fs_name).write_text(fs_src, encoding="utf-8")

    # 5. Update importmap and CSS link in v2/index.html
    imports["/v2/assets/DataCleaningView-VQms5i7P.js"] = f"/v2/assets/{dc_name}"
    imports["/v2/assets/TaskCenterView-BORrlagj.js"] = f"/v2/assets/{tc_name}"
    imports["/v2/assets/FrameScreen-CdhvJA46.js"] = f"/v2/assets/{fs_name}"
    new_html = html.replace(imap_raw, json.dumps(imap, ensure_ascii=False))
    css_tag = f'<link rel="stylesheet" href="/v2/assets/{embed_css_name}">'
    if css_tag not in new_html:
        new_html = sub(new_html, "</head>", f"  {css_tag}\n</head>")
    (base / "index-panel.html").write_text(new_html, encoding="utf-8")

    # 6. Update server.py release path
    srv = (prev / "server.py").read_text(encoding="utf-8")
    replaced = 0
    for old_rel in OLD_RELEASES:
        for pat in (
            f'if "{old_rel}" not in sys.path:sys.path.insert(0,"{old_rel}")',
            f'if "{old_rel}" not in sys.path:sys.path.append("{old_rel}")',
        ):
            if pat in srv:
                replaced += srv.count(pat)
                srv = srv.replace(pat, f'if "{RELEASE}" not in sys.path:sys.path.insert(0,"{RELEASE}")')
    assert replaced == 2, f"Expected 2 server.py hooks, replaced {replaced}"
    (base / "server.py").write_text(srv, encoding="utf-8")
    shutil.copymode(prev / "server.py", base / "server.py")

    manifest = {
        "assets": [embed_js_name, embed_css_name, dc_name, tc_name, fs_name],
        "release": RELEASE,
    }
    (base / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("staged", json.dumps(manifest))
    return manifest


if __name__ == "__main__":
    base = Path.cwd()
    assert base == Path(RELEASE), base
    stage_all(
        base=base,
        dash=Path("/opt/ue5_synth/dashboard"),
        clean_3tab_src=Path("/opt/ue5_synth/dashboard/v2/assets/DataCleaningView-Mining258102082187.js"),
    )
