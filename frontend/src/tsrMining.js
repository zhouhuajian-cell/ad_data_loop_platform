// Preview the installed RC10M country floors. The worker resolves each actual path.
export function tsrFloor(paths,confidence,multiple=false){
  if(multiple||!paths?.length)return "门槛按帧确定";
  const floors={BR:.85,DE:.85,AT:.92,CZ:.90,RU:.47,SK:.74,TH:.92,ID:.89,RO:.89};
  const aliases={"巴西":"BR","德国":"DE","奥地利":"AT","捷克":"CZ","印尼":"ID","泰国":"TH",
    "indonesia":"ID","czechia":"CZ","austria":"AT","germany":"DE","thailand":"TH","brazil":"BR","俄罗斯":"RU","slovakia":"SK"};
  const codes=new Set();
  for(const path of paths){
    const parts=String(path).split(/[\\/]+/);
    const hits=parts.map((v,i)=>aliases[v.toLowerCase()]||
        (v===v.toUpperCase()||/^(overseas|asia|africa|europe|oceania|america|countries|country)$/i.test(parts[i-1])?v.toUpperCase():""))
      .filter(v=>Object.hasOwn(floors,v));
    if(!hits.length)return "门槛按帧确定";
    hits.forEach(v=>codes.add(v));
  }
  if(codes.size!==1)return "门槛按帧确定";
  const country=[...codes][0];
  return country+" 预计 ≥ "+Math.max(Number(confidence)||.35,floors[country]).toFixed(2);
}
export function tsrStatus(job){
  const cuts=job?.tsr_effective_cuts;
  if(cuts&&Object.keys(cuts).length)return Object.entries(cuts).map(([cc,v])=>cc+" ≥ "+Number(v).toFixed(2)).join(" / ");
  if(!job?.config?.tsr_route?.policy?.startsWith("rc10m-front-v1"))return "";
  return tsrFloor(job.config.source_roots||job.config.directories,job.config.confidence);
}
