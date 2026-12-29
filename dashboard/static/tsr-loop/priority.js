/* Secondary mining view. The server's simulation candidates remain the sole rendering input. */
(function(root){
 'use strict'
 const tabs={priority:'精准优先',reserve:'补充目标',all:'全部命中'}
 const descriptions={
   tiny98:'短边小于 16 px 的框需同时达到 0.98',
   tiny995:'短边小于 16 px 的框需同时达到 0.995',
   tiny99_small95:'短边小于 16 px 的框需达到 0.99，16 至 23 px 需达到 0.95',
   tiny995_small98:'短边小于 16 px 的框需达到 0.995，16 至 23 px 需达到 0.98',
   large16:'短边至少 16 px',
   large24:'短边至少 24 px',
   large16_small98:'短边至少 16 px，16 至 23 px 需达到 0.98',
   large16_small98_n90:'短边至少 16 px，16 至 23 px 需达到 0.98，其余至少 0.90',
   large24_n90:'短边至少 24 px，分数至少 0.90',
   large24_n95:'短边至少 24 px，分数至少 0.95',
   strict95:'分数至少 0.95', strict98:'分数至少 0.98'
 }
 function check(ok){ if(!ok)throw Error('任务与挖掘结果不一致') }
 function verify(doc,task,progress){
   const view=doc?.priority_index,m=view?.meta
   check(view?.training_eligible===false && Array.isArray(view.rows))
   check(m?.schema==='tsr-priority-1' && Object.hasOwn(descriptions,m.rule) && m.task===task &&
      /^[0-9a-f]{10}$/.test(task) && m.country===progress.country && m.cut===progress.cut &&
      m.version===progress.model && m.revision===progress.priority?.revision &&
      Object.keys(m).every(k=>progress.priority[k]===m[k]) &&
      doc.model===m.version && doc.country===m.country && doc.cut===m.cut && doc.finished===true)
   check(Array.isArray(doc.results) && doc.results.length===m.simulatable)
   const originals=new Map(doc.results.map(x=>[x.stem,x]))
   check(originals.size===doc.results.length)
   check(Array.isArray(progress.results) && progress.results.length===m.simulatable)
   const current=new Map(progress.results.map(x=>[x.stem,x]))
   check(current.size===progress.results.length)
   const seen=new Set()
   let frames=0,n=0,other=0,sim=0
   for(const row of view.rows){
     check(typeof row.path==='string' && typeof row.file==='string' && !seen.has(row.stem) &&
       typeof row.stem==='string' && row.stem.startsWith('rc10m_'+task+'_') && /^rc10m_[0-9a-f]{10}_[0-9]{6}$/.test(row.stem) &&
       typeof row.sha==='string' && /^[a-f0-9]{64}$/.test(row.sha) &&
       Number.isInteger(row.width) && row.width>0 && Number.isInteger(row.height) && row.height>0 &&
       Array.isArray(row.boxes) && row.boxes.length)
     seen.add(row.stem)
     let primary=0,eligible=false
     for(const b of row.boxes){
       check(Array.isArray(b.bbox) && b.bbox.length===4 && b.bbox.every(Number.isFinite))
       const [x,y,r,t]=b.bbox
       check(x>=0 && y>=0 && r>x && t>y && r<=row.width && t<=row.height &&
         typeof b.usable==='boolean' && ['priority','reserve'].includes(b.group) && Number.isFinite(b.conf) &&
         b.conf>=m.cut && b.conf<=1)
       if(b.group==='priority'){n++;primary++}else other++
       if(b.usable)eligible=true
     }
     check(primary===row.primary && eligible===row.simulatable)
     for(const parent of [originals.get(row.stem),current.get(row.stem)]){
       check(Boolean(parent)===eligible)
       if(!parent)continue
       check(parent.path===row.path && parent.sha===row.sha && parent.file===row.file &&
         parent.width===row.width && parent.height===row.height && parent.model===m.version &&
         parent.cut===m.cut && parent.task===task && parent.country===m.country &&
         parent.usable===row.boxes.filter(b=>b.usable).length &&
         Array.isArray(parent.dets) && parent.dets.length===row.boxes.length)
       row.boxes.forEach((b,i)=>{
         const o=parent.dets[i]
         check(o.conf===b.conf && o.usable===b.usable && o.shape===b.shape &&
           Array.isArray(o.bbox) && o.bbox.length===4 && o.bbox.every((v,j)=>v===b.bbox[j]))
       })
     }
     frames+=Number(primary>0);sim+=Number(eligible)
   }
   check(n===m.primary_boxes && other===m.reserve_boxes && frames===m.primary &&
      seen.size===m.primary+m.reserve_only && seen.size===progress.hits && sim===m.simulatable && sim===progress.usable)
   return view
 }
 function filter(view,tab){
   check(Object.hasOwn(tabs,tab))
   const records=[]
   for(const row of view.rows){
     const boxes=row.boxes.filter(b=>tab==='all'||b.group===tab)
     if(boxes.length)records.push({stem:row.stem,path:row.path,file:row.file,sha:row.sha,
       width:row.width,height:row.height,boxes,simulatable:boxes.some(b=>b.usable),frame_simulatable:row.simulatable})
   }
   return records
 }
 function init({element,request,pic,src,go}){
   let version=0,view=null,tab='priority',index=0,current=[]
   function node(tag,text){
     const n=document.createElement(tag)
     if(text!=null)n.textContent=text
     return n
   }
   function reset(){
     version++;view=null;current=[];index=0;tab='priority'
     element.replaceChildren();element.hidden=true
   }
   function download(){
     if(!view||!current.length)return
     const doc={schema:'tsr-mining-export-1',source:view.meta,selection:tab,
       selected_frames:current.length,selected_boxes:current.reduce((a,b)=>a+b.boxes.length,0),
       training_eligible:false,labels_complete:false,rows:current}
     const url=URL.createObjectURL(new Blob([JSON.stringify(doc)],{type:'application/json'}))
     const link=node('a');link.href=url;link.download='TSR-'+view.meta.task+'-'+tab+'.json'
     link.click();setTimeout(()=>URL.revokeObjectURL(url),30000)
   }
   function draw(){
     const m=view.meta
     current=filter(view,tab)
     const pages=Math.ceil(current.length/12)
     index=Math.max(0,Math.min(index,pages-1))
     const bar=node('div');bar.className='priority-tabs row'
     for(const [k,label] of Object.entries(tabs)){
       const b=node('button',label);b.setAttribute('aria-pressed',String(k===tab))
       b.onclick=()=>{index=0;tab=k;draw()};bar.append(b)
     }
     const exportBtn=node('button','导出当前集合 JSON');exportBtn.disabled=!current.length
     exportBtn.onclick=download;bar.append(exportBtn)
     const status=node('div','精准优先 '+m.primary+' 张 · 仅补充 '+m.reserve_only+' 张 · 共 '+view.rows.length+
       ' 张命中　／　可仿真 '+m.simulatable+' 张')
     status.className='bar';status.setAttribute('aria-live','polite')
     const note=node('p','先应用本次阈值 '+m.cut+'，再优先显示'+descriptions[m.rule]+'的目标。较小或分数不足的目标仍在补充列表，混合帧可能出现在两组。仿真资格独立判断。分层不保证本次任务的实际精确率。')
     const grid=node('div');grid.className='priority-grid'
     for(const row of current.slice(index*12,index*12+12)){
       const card=node('article'),link=pic(src(row.path,5000),row.file,src(row.path,720))
       for(const h of row.boxes){
         const [x,y,r,b]=h.bbox,i=node('i')
         i.className=h.group==='priority'?'priority-box':'dim'
         i.style.cssText='left:'+100*x/row.width+'%;top:'+100*y/row.height+'%;width:'+100*(r-x)/row.width+'%;height:'+100*(b-y)/row.height+'%'
         link.append(i)
       }
       const cap=node('div');cap.className='meta'
       cap.append(node('b',row.file))
       const info=row.boxes.map(h=>{const [x,y,r,b]=h.bbox;return h.conf.toFixed(3)+' · '+(r-x)+'×'+(b-y)}).join(' / ')
       cap.append(node('small',info))
       if(row.simulatable){
         const locate=node('button','定位到仿真候选')
         locate.onclick=()=>go(row.stem)
         cap.append(locate)
       }else cap.append(node('small',row.frame_simulatable?'当前所示框不可仿真，同帧另有合格目标':'仅检测命中，未通过仿真尺寸或形状要求'))
       card.append(link,cap);grid.append(card)
     }
     const nav=node('div');nav.className='row'
     const prev=node('button','上一页'),next=node('button','下一页')
     prev.disabled=index===0;next.disabled=index+1>=pages
     prev.onclick=()=>{index--;draw();element.scrollIntoView()}
     next.onclick=()=>{index++;draw();element.scrollIntoView()}
     nav.append(prev,node('small',current.length?((index+1)+' / '+pages+'　·　当前集合 '+current.length+' 张'):'本组没有命中，可查看其他集合'),next)
     element.replaceChildren(node('h2','标牌挖掘结果'),status,note,bar,grid,nav,
       node('small','蓝框为优先目标，黄框为补充目标。结果用于挖掘与复核，不授予训练资格。版本 '+m.revision))
     element.hidden=false
   }
   async function load(task,s){
     reset()
     const own=version
     if(!s.priority){
       if(s.priority_error){element.hidden=false;element.textContent=s.priority_error}
       return
     }
     try{
       const doc=await request(task)
       if(own!==version)return
       view=verify(doc,task,s);draw()
     }catch(e){
       if(own===version){element.hidden=false;element.textContent='精准优先列表暂不可用，请刷新任务。原仿真候选仍可查看。'}
     }
   }
   return {load,reset}
 }
 root.TsrPriority=Object.freeze({init,verify,filter})
})(globalThis)
