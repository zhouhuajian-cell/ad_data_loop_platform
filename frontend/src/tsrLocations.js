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
