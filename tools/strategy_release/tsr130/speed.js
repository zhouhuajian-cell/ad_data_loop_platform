function pipelineSpeed(task,fallback){
 const s=task.screen||{}, live=task.state==="running", avg=Number(s.fps??fallback?.fps),recent=Number(s.recent_fps??fallback?.recent_fps)
 const words=[]
 if(live&&recent>0)words.push("近期 "+recent.toFixed(2)+" 帧/秒")
 if(avg>0)words.push("平均 "+avg.toFixed(2)+" 帧/秒")
 if(!words.length)words.push(live?"等待首批扫描统计":"暂无速度记录")
 const h=Number(s.cache_hits),n=h+Number(s.cache_misses)
 if(n>0)words.push("检测缓存命中 "+h.toLocaleString("zh-CN")+" / "+n.toLocaleString("zh-CN")+"（"+(100*h/n).toFixed(1)+"%）")
 return words.join(" · ")
}
