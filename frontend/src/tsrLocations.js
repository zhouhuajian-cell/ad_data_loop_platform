export function signMeaning(obj,side) {
  const real=side==="原图";
  const verified=real?obj.display_source:obj.display_target;
  if(verified)return verified;
  const key=String(real?(obj.orig_class||obj.source_class||obj.detected_as||""):(obj.class||obj.cls||"")).toLowerCase();
  const speed=/^(?:max_speed|speed_limit)_(\d{1,3})$/.exec(key);
  if(speed)return "限速 "+speed[1];
  const labels={prohibition_no_entry:"禁止驶入",ban_noentry:"禁止驶入",ban_turnleft:"禁止左转",
    ban_turnright:"禁止右转",prohibition_no_left:"禁止左转",prohibition_no_right:"禁止右转",
    warning_child:"注意儿童",warning_constructionsign:"道路施工",warning_roadwork:"道路施工",
    prohibition_no_overtaking:"禁止超车",speed_limit:"限速待核实",warning:"警告牌待核实",prohibition:"禁令待核实"};
  return labels[key]||"牌义待核实";
}

export function signCaption(frame,obj,index,side) {
  const box=side==="原图"?obj.source_bbox:obj.bbox||obj.bbox2d_sim||obj.bbox2d;
  const mismatch=side==="仿真"&&obj.display_mismatch;
  const left=!!box&&box[0]+box[2]>frame.width;
  return {text:(index+1)+" · "+signMeaning(obj,side)+(mismatch?" · 错配":""),left,mismatch};
}

// Both panels use the same crop. Reserve a small margin around every target.
export function signArea(frame) {
  const width=+frame.width||1920,height=+frame.height||1080;
  const boxes=(frame.objects||[]).flatMap(o=>[o.source_bbox,o.bbox||o.bbox2d_sim||o.bbox2d])
    .filter(b=>Array.isArray(b)&&b.length===4&&b.every(Number.isFinite)&&b[2]>b[0]&&b[3]>b[1]);
  const extent=(start,size)=>{
    if(!boxes.length)return [0,1];
    const lo=Math.max(0,Math.min(...boxes.map(b=>b[start]))/size-.025);
    const hi=Math.min(1,Math.max(...boxes.map(b=>b[start+2]))/size+.025);
    return lo<hi?[lo,hi]:[0,1];
  };
  const [l,r]=extent(0,width),[t,b]=extent(1,height);
  return {"--frame-ratio":width/height,"--sx":l,"--ex":r,"--sy":t,"--ey":b};
}

export async function viewerScreen(el,active) {
  if(!el)return;
  if(document.fullscreenElement){
    await document.exitFullscreen();
    return;
  }
  if(active.value){active.value=false;return;}
  try{
    if(!el.requestFullscreen||!document.fullscreenEnabled)throw Error();
    await el.requestFullscreen();
    active.value=true;
  }catch{active.value=true;}
}
