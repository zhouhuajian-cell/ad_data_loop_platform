/** Report metadata supplied by the job registry. Never infer it from a display name. */
export function registryId(task) {
  const id = task.screen?.task_id;
  return typeof id === "string" && id.trim() ? id.trim() : String(task.job);
}

export function registryVersion(task) {
  if(task.screen){
    const r=task.screen;
    if(!r.strategy_name||!/^v\d+\.\d+\.\d+$/.test(r.strategy_version))return "未记录";
    return r.strategy_name+" · "+r.strategy_version;
  }
  const version = task.version || task.versions?.[String(task.module).toLowerCase()];
  const raw=String(version || task.screen?.policy || "").trim();
  const m=raw.match(/(?:^|[-_])v?(\d+(?:\.\d+)+|\d+(?=-[a-f\d]{12}$))(?:-?(rc\d+))?(?:$|-[a-f\d]{12})/i);
  if(m)return "V"+m[1]+(m[2]?"-"+m[2].toUpperCase():"");
  const rc=raw.match(/(?:^|-)rc(\d+)$/i);
  if(rc)return "RC"+rc[1];
  const v=raw.match(/(?:^|-)v(\d+)(?:-|$)/i);
  return v?"V"+v[1]:"未记录";
}

export function tsrModeText(task) {
  const s=task.screen || {};
  const active=s.tsr_active ?? !!s.qc_cut;
  if(!active)return s.tsr_switch===true?"开关已开 · 未启用 TSR 路由":s.tsr_switch===false?"已关闭":"未启用";
  const how=s.tsr_switch===true?"开关已开启":s.tsr_switch===false?"开关关闭，目标触发":"已启用（按实际路由确认）";
  return how+(/rc10m-front/i.test(s.policy||"")?" · 34 类 + Other":"");
}

export function taskTarget(task) {
  const s=task.screen || {};
  const target=s.target || "";
  if(s.mode!=="object" || !(s.tsr_active ?? !!s.qc_cut))return target;
  return [target,"TSR 已启用",/rc10m-front/i.test(s.policy||"")?"34 类 + Other":""].filter(Boolean).join(" · ");
}

export function registryPolicy(task) {
  const s=task.screen || {};
  const info=[s.semantic_version?"RC10M b2 + QC3 · "+s.detector_version:s.runtime_version || s.policy,s.router];
  if(s.semantic_version)info.push("语义分类 "+s.semantic_version+" · Other 二次分类 RC3 · "+(s.classification_status==="published"?"已分类":"待分类"));
  const cuts=Object.entries(s.tsr_effective_cuts||{}).filter(([,v])=>Number.isFinite(v));
  if(Number.isFinite(s.confidence))info.push((s.tsr_active?"设置阈值 ":"检测阈值 ")+s.confidence);
  if(cuts.length)info.push("实际阈值 "+cuts.map(([cc,v])=>cc+" "+v).join(" / "));
  if(Number.isFinite(s.qc_cut))info.push("QC3 阈值 "+s.qc_cut);
  if(Number.isFinite(s.qc_iou))info.push("IoU "+s.qc_iou);
  if(s.expand)info.push("扩展召回");
  if(s.reuse_tags)info.push("复用标签");
  if(s.secondary_review)info.push("二次复核");
  if(s.release && /^perception-v/i.test(s.release))info.push("平台 "+s.release.slice(11).toUpperCase());
  return info.filter(Boolean).join(" · ");
}

export function shortRegistryId(task) {
  const id = registryId(task);
  if (id.length <= 12) return id;
  return /^[0-9a-f]{32}$/i.test(id) ? id.slice(0, 10) : id.slice(-12);
}

export function registryTerms(task) {
  return [registryId(task), registryModule(task), "#" + shortRegistryId(task), registryVersion(task), registryPolicy(task), task.screen?.policy].join(" ");
}

export function registryModule(task) {
  if(task.sceneTask || task.module==="SCENE")return "Scene_min";
  if(task.screen?.mode==="object")return "OBJ_min";
  if(task.screen?.mode==="image")return "Image_min";
  return ({TSR:"TSR_sim",OBJ:"OBJ_sim",GND:"GND_sim",CLIP:"Clip_tag",CLEAN:"Data_clean"})[task.module] || task.module;
}
export function pipelineSpeed(task,fallback){
 const s=task.screen||{}, live=task.state==="running", avg=Number(s.fps??fallback?.fps),recent=Number(s.recent_fps??fallback?.recent_fps)
 const words=[]
 if(live&&recent>0)words.push("近期 "+recent.toFixed(2)+" 帧/秒")
 if(avg>0)words.push("平均 "+avg.toFixed(2)+" 帧/秒")
 if(!words.length)words.push(live?"等待首批扫描统计":"暂无速度记录")
 const h=Number(s.cache_hits),n=h+Number(s.cache_misses)
 if(n>0)words.push("检测缓存命中 "+h.toLocaleString("zh-CN")+" / "+n.toLocaleString("zh-CN")+"（"+(100*h/n).toFixed(1)+"%）")
 return words.join(" · ")
}
