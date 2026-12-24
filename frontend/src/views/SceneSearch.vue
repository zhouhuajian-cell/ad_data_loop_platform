<script setup lang="ts">
import {computed,onMounted,onUnmounted,ref} from "vue";
import {useRoute,useRouter} from "vue-router";

const props=defineProps<{project:string}>();
const emit=defineEmits<{change:[id:string]}>();
const router=useRouter(), route=useRoute();
const query=ref(""),mode=ref("auto"),busy=ref(false),message=ref("");
const sourcePath=ref(""),direct=ref(route.query.source==="path"||!props.project);
const page=ref<any>(null), totals=ref<Record<string,number>>({});
const continuous=ref(true);
const samples=["夜间摩托车","前方货车","雨天路口有行人","叉车","水马或路桩","夜间雨天前方有摩托车，后面跟着大货车"];
const names:Record<string,string>={reserved:"冻结集隔离",missing_evidence:"缺少证据",invalid_evidence:"证据异常",
 vote_support:"模型支持",vote_reject:"模型反对",vote_unclear:"模型不确定",
 raw_clips:"原始片段",detected_frames:"目标检测帧",environment_frames:"环境判断帧",unreadable_clips:"不可读片段",specialist_frames:"减速带专项帧",
 quality_priority:"优先复核",quality_standard:"普通",quality_uncertain:"证据不足",missing_source:"缺原始数据",
 missing_time:"缺时间信息",missing_metric:"缺测距或速度",stale:"证据变化",insufficient_vote_frames:"复核帧不足",
 missing_calibration:"缺少原始标定测距",invalid_calibration:"标定不可用",calibrated_matches:"校准匹配数",
 combination_limit:"组合截断",candidate_limit:"候选截断",grounded_frames:"补检帧数",missing_weather:"缺天气标签",
 missing_scene:"缺场景标签",missing_junction:"缺路口标签",missing_events:"缺事件标签"};
const stats=computed(()=>Object.entries(totals.value).filter(([k])=>!["visited","examined","frames"].includes(k))
 .map(([k,v])=>(names[k]||k)+" "+v).join(" · "));
let timer=0,disposed=false;
const running=computed(()=>["running","queued"].includes(page.value?.task.state));
const progress=computed(()=>{
 const task=page.value?.task;
 if(!task?.total)return "0.0";
 return task.state==="done"?"100.0":Math.min(99.9,100*task.visited/task.total).toFixed(1);
});
const states:Record<string,string>={running:"挖掘中",queued:"已排队",done:"已查完",paused:"已暂停",failed:"执行异常"};
async function request(action:string,n=1){
 if(busy.value||disposed)return;
 window.clearTimeout(timer);
 busy.value=true;message.value="";
 const starting=action==="start";
 const job=page.value?.task.id||String(route.query.sceneTask||"");
 try{
  const response=await fetch("/api/clip-flow",{method:"POST",headers:{"Content-Type":"application/json"},
   body:JSON.stringify({action:"mine_scene",job_action:action,job,page:n,
     ...(starting?{query:query.value.trim(),project:props.project,mode:direct.value?"raw":mode.value,
                   ...(direct.value?{path:sourcePath.value.trim()}:{})}:{}),
     ...(["start","resume"].includes(action)?{continuous:continuous.value}:{})})});
  const data=await response.json();
  if(disposed)return;
  if(!data.ok)throw new Error(data.error||"挖掘失败");
  if(starting&&direct.value){
   await router.push({path:"/tasks",query:{module:"SCENE"}});
   return;
  }
  if(data.task.project!==props.project)throw Error("任务与当前项目不一致，请从任务中心重新打开");
  if(!page.value||starting){
   query.value=data.task.query;
   mode.value=data.task.requested;
   continuous.value=data.task.continuous;
  }
  const changed=starting||!!page.value&&(data.task.found!==page.value.task.found||data.task.state!==page.value.task.state);
  page.value=data;
  totals.value=data.coverage||{};
  if(starting)await router.replace({path:route.path,query:{tab:"clips",project:props.project,sceneTask:data.task.id}});
  if(changed)emit("change",data.task.id);
 }catch(e:any){message.value=e.message;}
 finally{
  busy.value=false;
  if(!disposed && running.value)timer=window.setTimeout(()=>request("detail",page.value.page),3500);
 }
}
onMounted(()=>{if(route.query.sceneTask)void request("detail")});
onUnmounted(()=>{disposed=true;window.clearTimeout(timer)});
</script>
<template>
 <section class="scene-query" aria-label="自然语言场景挖掘">
  <div class="bar" style="margin-bottom:10px">
   <button class="btn" :class="{secondary:direct}" :disabled="!project||busy" @click="direct=false">当前项目</button>
   <button class="btn" :class="{secondary:!direct}" :disabled="busy" @click="direct=true">直接用路径挖掘</button>
   <input v-if="direct" v-model="sourcePath" style="flex:1;min-width:230px" aria-label="数据路径"
      placeholder="输入服务器挂载目录、网盘 UNC 路径或视频文件"/>
  </div>
  <small v-if="direct" class="muted">自动登记 Clip 后从原帧挖掘，不复制视频。支持 MP4、AVI、MKV、MOV、VIN，或时间戳命名的连续图片目录（每组至少 30 帧）。</small>
  <form class="bar" @submit.prevent="request('start')">
   <strong>场景挖掘</strong>
   <input v-model="query" maxlength="160" placeholder="描述目标、环境或时序条件，例如夜间雨天前方有摩托车" aria-label="场景描述" />
   <select v-if="!direct" v-model="mode" aria-label="挖掘模式">
    <option value="auto">智能选择</option>
    <option value="raw">从原始帧挖掘（无需标签）</option>
    <option value="evidence">查已有证据</option><option value="ground">开放词汇补检</option>
    <option value="vote">已有候选 + 7B 复核</option>
   </select>
   <button type="submit" class="btn" :disabled="busy||!query.trim()||(direct?!sourcePath.trim():!project)">{{running?'新建另一任务':'开始挖掘'}}</button>
   <router-link class="btn secondary" to="/tasks?module=SCENE">任务中心</router-link>
  </form>
  <div class="examples"><button v-for="s in samples" :key="s" type="button" @click="query=s">{{s}}</button></div>
  <div class="bar"><label><input type="checkbox" v-model="continuous"/> 后台连续挖掘，满 100 条候选暂停</label>
   <small class="muted">仅生成待复核候选。证据查询每批 100 段，开放词汇及多帧复核每批 2 段，仅使用空闲 GPU。</small>
  </div>
  <p v-if="message" role="alert">{{message}}</p>
  <div v-if="page" aria-live="polite">
   <div class="scene-progress">
    <progress :value="Number(progress)" max="100" aria-label="场景挖掘进度"></progress>
    <strong>{{progress}}%</strong>
   </div>
   <div class="bar">
    <strong>{{page.task.query}} · {{states[page.task.state]}} · 候选 {{page.task.found}} 段</strong>
    <span>已查 {{page.task.visited}} / {{page.task.total}} 段 · 有效证据 {{totals.examined||0}} 段</span>
    <span v-if="page.mode">{{page.mode==='raw'?'原始帧':page.mode==='hybrid'?'已有证据＋按需检测':page.mode==='ground'?'开放词汇':page.mode==='vote'?'多帧复核':'已有证据'}}</span>
    <button v-if="running" class="btn secondary" :disabled="busy||page.task.stopping" @click="request('pause',page.page)">{{page.task.stopping?'保存中…':'暂停'}}</button>
    <button v-else-if="page.task.state!=='done'" class="btn secondary" :disabled="busy" @click="request('resume',page.page)">继续挖掘</button>
   </div>
   <p v-if="page.task.error" role="alert">{{page.task.error}}</p>
   <small v-if="stats">{{stats}}</small>
   <div v-for="note in page.warnings" :key="note" class="muted">{{note}}</div>
   <details v-if="page.plan"><summary>执行条件 · {{page.plan.version}}</summary><pre>{{JSON.stringify(page.plan.branches,null,2)}}{{page.model}}</pre></details>
  </div>
 </section>
</template>
<style scoped>
.scene-query{margin:12px 0;padding:12px;border:1px solid #59799855;border-radius:8px}
.scene-progress{display:flex;align-items:center;gap:12px;margin:12px 0 6px;font-variant-numeric:tabular-nums}
.scene-progress progress{width:100%;height:12px;accent-color:#249bdc}
.scene-query form input{flex:1;min-width:210px}
.examples{display:flex;gap:8px;flex-wrap:wrap;margin:9px 0}
.examples button{color:inherit;border:1px solid #769bb550;background:transparent;border-radius:15px;cursor:pointer;padding:4px 9px}
.scene-query pre{white-space:pre-wrap;overflow-wrap:anywhere}
.scene-query summary{cursor:pointer;margin-top:7px}
.scene-query [role=alert]{color:var(--warning,#eb9943)}
</style>
