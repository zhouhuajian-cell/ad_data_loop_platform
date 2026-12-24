<script setup lang="ts">
import {computed,onUnmounted,ref,watch} from "vue";
import {useRoute,useRouter} from "vue-router";

const props=defineProps<{project:string}>();
const router=useRouter(), route=useRoute();
const query=ref(""),mode=ref("auto"),busy=ref(false),message=ref("");
const page=ref<any>(null), rows=ref<any[]>([]), totals=ref<Record<string,number>>({});
const continuous=ref(false);
const samples=["夜间摩托车","前方货车","雨天路口有行人","叉车","水马或路桩","夜间雨天前方有摩托车，后面跟着大货车"];
const names:Record<string,string>={reserved:"冻结集隔离",missing_evidence:"缺少证据",invalid_evidence:"证据异常",
 vote_support:"模型支持",vote_reject:"模型反对",vote_unclear:"模型不确定",
 missing_time:"缺时间信息",missing_metric:"缺测距或速度",stale:"证据变化",insufficient_vote_frames:"复核帧不足",
 combination_limit:"组合截断",candidate_limit:"候选截断",grounded_frames:"补检帧数",missing_weather:"缺天气标签",
 missing_scene:"缺场景标签",missing_junction:"缺路口标签",missing_events:"缺事件标签"};
const stats=computed(()=>Object.entries(totals.value).filter(([k])=>!["visited","examined","frames"].includes(k))
 .map(([k,v])=>(names[k]||k)+" "+v).join(" · "));
let active:AbortController|undefined;
function reset(){
 active?.abort();active=undefined;busy.value=false;page.value=null;rows.value=[];totals.value={};message.value="";
}
watch([query,mode],reset);
onUnmounted(reset);
function stop(){active?.abort(); active=undefined;busy.value=false;continuous.value=false;}
async function search(more=false){
 if(busy.value||!query.value.trim())return;
 if(!more)reset();
 busy.value=true;message.value="";
 const request=active=new AbortController();
 try{
  const initial=rows.value.length;
  do{
  const response=await fetch("/api/clip-flow",{method:"POST",headers:{"Content-Type":"application/json"},
   signal:request.signal,body:JSON.stringify({action:"mine_scene",query:query.value.trim(),project:props.project,
   mode:page.value?.mode||mode.value,cursor:page.value?.next||"",plan_id:page.value?.plan_id})});
  const data=await response.json();
  if(request!==active)return;
  if(!data.ok)throw new Error(data.error||"挖掘失败");
  data.warnings=[...new Set([...(page.value?.warnings||[]),...data.warnings])];
  page.value=data;
  rows.value.push(...data.items);
  for(const [key,value] of Object.entries(data.coverage))totals.value[key]=(totals.value[key]||0)+Number(value);
  if(rows.value.length-initial>=100 && data.next){
   message.value="本轮已找到至少 100 段候选，可先复核或继续下一批。";
   break;
  }
  if(!data.next || !continuous.value)break;
  await new Promise(resolve=>window.setTimeout(resolve,300));
  }while(active===request);
 }catch(e:any){if(request===active)message.value=e.message;}
 finally{if(request===active)busy.value=false;}
}
function review(item:any){
 const p=page.value;
 return router.resolve({path:route.path,query:{tab:"clips",project:props.project,id:item.uid,frame:item.keyframe,
  event:p.label,evidence:item.evidence_revision,sceneQuery:p.plan.query,fromFrame:item.start,toFrame:item.end}}).href;
}
const votes:Record<string,string>={support:"模型支持",reject:"模型反对",unclear:"模型不确定"};
</script>
<template>
 <section class="scene-query" aria-label="自然语言场景挖掘">
  <form class="bar" @submit.prevent="search(false)">
   <strong>场景挖掘</strong>
   <input v-model="query" maxlength="160" placeholder="描述目标、环境或时序条件，例如夜间雨天前方有摩托车" aria-label="场景描述" />
   <select v-model="mode" aria-label="挖掘模式">
    <option value="auto">智能选择</option>
    <option value="evidence">查已有证据</option><option value="ground">开放词汇补检</option>
    <option value="vote">已有候选 + 7B 复核</option>
   </select>
   <button type="submit" class="btn" :disabled="busy||!query.trim()">{{busy?'挖掘中…':'开始挖掘'}}</button>
   <button v-if="busy" type="button" class="btn secondary" @click="stop">停止取下一批</button>
  </form>
  <div class="examples"><button v-for="s in samples" :key="s" type="button" @click="query=s">{{s}}</button></div>
  <div class="bar"><label><input type="checkbox" v-model="continuous"/> 连续取批，满 100 条候选暂停</label>
   <small class="muted">仅生成待复核候选。证据查询每批 100 段，开放词汇及多帧复核每批 2 段，仅使用空闲 GPU。</small>
  </div>
  <p v-if="message" role="alert">{{message}}</p>
  <div v-if="page" aria-live="polite">
   <div class="bar"><strong>{{page.mode==='ground'?'开放词汇':page.mode==='vote'?'多帧复核':'已有证据'}} · 候选 {{rows.length}} 段</strong>
    <span>已查 {{totals.visited||0}} 段 · 有效证据 {{totals.examined||0}} 段</span>
    <button v-if="page.next" class="btn secondary" :disabled="busy" @click="search(true)">继续下一批</button>
    <span v-else>已到项目末尾</span>
   </div>
   <small v-if="stats">{{stats}}</small>
   <div v-for="note in page.warnings" :key="note" class="muted">{{note}}</div>
   <details><summary>执行条件 · {{page.plan.version}}</summary><pre>{{JSON.stringify(page.plan.branches,null,2)}}{{page.model}}</pre></details>
   <div class="hits">
    <a v-for="x in rows" :key="x.uid" :href="review(x)" target="_blank" rel="noopener">
     <strong>{{x.uid.slice(0,12)}} · 第 {{x.keyframe+1}} 帧 ↗</strong>
     <span>触发 {{x.trigger[0]+1}}–{{x.trigger[1]+1}} 帧 · {{votes[x.vote]||'待人工复核'}}</span>
     <small>{{x.needs}} {{x.routes?.includes('image_proxy')?'（画面位置估计）':''}}</small>
    </a>
   </div>
  </div>
 </section>
</template>
<style scoped>
.scene-query{margin:12px 0;padding:12px;border:1px solid #59799855;border-radius:8px}
.scene-query form input{flex:1;min-width:210px}
.examples,.hits{display:flex;gap:8px;flex-wrap:wrap;margin:9px 0}
.examples button{color:inherit;border:1px solid #769bb550;background:transparent;border-radius:15px;cursor:pointer;padding:4px 9px}
.hits{max-height:350px;overflow:auto}
.hits a{display:grid;gap:5px;flex:1 1 230px;padding:10px;background:#729ac015;border-radius:6px;color:inherit;text-decoration:none}
.hits a:hover,.examples button:hover{background:#419bec33}
.scene-query pre{white-space:pre-wrap;overflow-wrap:anywhere}
.scene-query summary{cursor:pointer;margin-top:7px}
.scene-query [role=alert]{color:var(--warning,#eb9943)}
</style>
