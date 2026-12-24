<script setup lang="ts">
import MiningControls from "./MiningControls.vue";
import {computed,onMounted,onUnmounted,ref} from "vue";
import {useRoute,useRouter} from "vue-router";

const props=defineProps<{project:string}>();
const emit=defineEmits<{change:[id:string]}>();
const router=useRouter(), route=useRoute();
const query=ref(""),mode=ref("auto"),busy=ref(false),message=ref("");
const sourcePath=ref(""),direct=ref(route.query.source==="path"||!props.project);
const paths=computed(()=>Array.from(new Set(sourcePath.value.split(/\r?\n/).map(p=>p.trim()).filter(Boolean))));
const page=ref<any>(null), totals=ref<Record<string,number>>({});
const continuous=ref(true),advanced=ref(false),expanded=ref(false),refresh=ref(false);
const goal=ref<number|''>(''),basis=ref('candidates');
const cadence=ref("second"),seconds=ref(0.5),stride=ref(5);
const sampling=computed(()=>cadence.value==="all"?{unit:"frames",value:1}:
 cadence.value==="frames"?{unit:"frames",value:stride.value}:
 {unit:"seconds",value:cadence.value==="second"?1:seconds.value});
function cadenceText(s:any){
 if(!s)return "";
 return s.unit==="seconds"?"每 "+s.value+" 秒 1 帧":s.value===1?"逐帧":"每 "+s.value+" 帧取 1 帧";
}
const modes:Record<string,string>={raw:"原始帧",hybrid:"已有证据＋按需检测",ground:"开放词汇",vote:"多帧复核",evidence:"已有证据",indexed:"共享感知索引"};
const samples=["夜间摩托车","前方货车","雨天路口有行人","叉车","水马或路桩","夜间雨天前方有摩托车，后面跟着大货车"];
const names:Record<string,string>={supplemented_clips:"已补检片段",reused_object_frames:"复用检测帧",reused_object_clips:'复用目标检测',reused_vectors:'复用视觉特征',reused_environment:'复用环境判断',reused_ground:'复用开放词汇',reused_bumps:'复用减速带',reserved:"冻结集隔离",missing_evidence:"缺少证据",invalid_evidence:"证据异常",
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
 return Math.min(100,100*task.visited/task.total).toFixed(1);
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
                   goal:goal.value||0,basis:basis.value,
                   ...(direct.value?{paths:paths.value,refresh:refresh.value,sampling:sampling.value}:{})}:{}),
     ...(["start","resume"].includes(action)?{continuous:continuous.value}:{})})});
  const data=await response.json();
  if(disposed)return;
  if(!data.ok)throw new Error(data.error||"挖掘失败");
  if(starting){
   await router.push({path:"/tasks",query:{module:"SCENE"}});
   return;
  }
  if(data.task.project!==props.project)throw Error("任务与当前项目不一致，请从任务中心重新打开");
  if(!page.value||starting){
   query.value=data.task.query;
   goal.value=data.task.goal||"";
   basis.value=data.task.basis||"candidates";
   mode.value=data.task.requested==="indexed"?"auto":data.task.requested;
   continuous.value=data.task.continuous;
  }
  const changed=starting||!!page.value&&(data.task.found!==page.value.task.found||data.task.state!==page.value.task.state);
  page.value=data;
  totals.value=data.coverage||{};

  if(changed)emit("change",data.task.id);
 }catch(e:any){message.value=e.message;}
 finally{
  busy.value=false;
  if(!disposed && (running.value||page.value?.task.goal))timer=window.setTimeout(()=>request("detail",page.value.page),running.value?3500:12000);
 }
}
onMounted(()=>{if(route.query.sceneTask)void request("detail")});
onUnmounted(()=>{disposed=true;window.clearTimeout(timer)});
</script>
<template>
 <section class="scene-query" aria-label="自然语言场景挖掘">
  <MiningControls class="controls" title="场景挖掘" :start-label="running?'新建另一任务':'开始挖掘'"
    :disabled="busy||!query.trim()||(direct?(!paths.length||paths.length>64):!project)" :advanced="advanced"
    :adjusted="(direct?refresh:mode!=='auto')||!continuous" tasks="/tasks?module=SCENE" task-label="Clip 挖掘任务"
    @start="request('start')" @toggle="advanced=!advanced">
   <select v-model="direct" aria-label="数据来源" :disabled="busy">
    <option :value="false" :disabled="!project">当前项目</option>
    <option :value="true">数据路径</option>
   </select>
   <textarea v-if="direct" class="path" rows="1" v-model="sourcePath" :disabled="busy" aria-label="数据路径"
     placeholder="目录或视频文件，每行一条" :style="{height:Math.min(120,36+22*Math.max(0,paths.length-1))+'px'}"></textarea>
   <small v-if="direct&&paths.length>1">{{paths.length>64?'最多 64 条路径':paths.length+' 条路径 · 共享目标 · 合并排队'}}</small>
   <template v-if="direct">
    <select v-model="cadence" aria-label="路径抽帧策略">
     <option value="second">每秒 1 帧</option><option value="all">逐帧</option>
     <option value="seconds">自定义秒数</option><option value="frames">自定义帧间隔</option>
    </select>
    <label v-if="cadence==='seconds'">每 <input class="step" type="number" v-model.number="seconds" required min="0.01" max="60" step="any" aria-label="抽帧秒数"/> 秒 1 帧</label>
    <label v-if="cadence==='frames'">每 <input class="step" type="number" v-model.number="stride" required min="1" max="1000" step="1" aria-label="抽帧间隔"/> 帧取 1 帧</label>
   </template>
   <input class="query" v-model="query" maxlength="160" aria-label="场景描述" placeholder="想找什么场景？例如：雨夜前方有摩托车"/>
   <input class="quota" type="number" min="1" max="1000000" step="1" aria-label="目标段数" v-model.number="goal" placeholder="目标段数" title="留空按原批次策略执行"/>
   <select v-if="goal" v-model="basis" aria-label="达标条件">
    <option value="candidates">按有效候选</option><option value="confirmed">按人工确认</option>
   </select>
  </MiningControls>
  <small v-if="goal" class="muted">按去重 Clip 计数，达标或遍历完即停。{{basis==='confirmed'?'仅人工确认计入目标。':'排除或撤回后数量不足，有剩余数据时自动续查。'}}</small>
  <small v-if="direct&&cadence!=='all'&&/减速带|减速丘|减速坎/.test(query)" class="muted">短时目标可能落在采样间隔内，重视召回时可选逐帧。</small>
  <div v-if="advanced" class="options">
   <div class="controls">
    <label v-if="!direct">模式
     <select v-model="mode" aria-label="挖掘模式">
      <option value="auto">智能选择</option>
      <option value="raw">从原始帧挖掘（无需标签）</option>
      <option value="evidence">查已有证据</option>
      <option value="ground">开放词汇补检</option>
      <option value="vote">已有候选 + 7B 复核</option>
     </select>
    </label>
    <label v-else><input type="checkbox" v-model="refresh"/> 重新推理，跳过已有感知结果</label>
    <label v-if="!goal"><input type="checkbox" v-model="continuous"/> 连续挖掘，满 100 条候选暂停</label>
   </div>
   <div class="examples"><span>试一试</span><button v-for="s in samples" :key="s" type="button" @click="query=s">{{s}}</button></div>
   <small v-if="direct" class="muted">自动登记 Clip，不复制视频。支持挂载目录、网盘 UNC、MP4、AVI、MKV、MOV、VIN 和时间戳图片序列（每组至少 30 帧）。首次读取会校验内容。</small>
   <small class="muted">仅生成待复核候选。查已有证据每批 100 段，模型推理每批 2 段，仅使用空闲 GPU。文件搬迁后提交新路径即可核对并关联。</small>
  </div>
  <p v-if="message" role="alert">{{message}}</p>
  <div v-if="page" class="status" aria-live="polite">
   <div class="controls">
    <strong>{{page.task.waiting_gpu?'等待 GPU':page.task.goal_met?'目标已达':page.task.goal&&page.task.reason==='exhausted'?'已遍历完':states[page.task.state]}}</strong>
    <progress :value="Number(progress)" max="100" aria-label="场景挖掘进度"></progress>
    <span>{{progress}}% · 已查 {{page.task.visited}} / {{page.task.total}} 段</span>
    <strong>候选 {{page.task.found}} 段</strong>
    <span v-if="page.task.sampling">{{cadenceText(page.task.sampling)}}</span>
    <span v-if="page.task.goal">{{page.task.basis==='confirmed'?'人工确认':'有效候选'}} {{page.task.counted}} / {{page.task.goal}} · 还差 {{page.task.remaining}} 段</span>
    <span v-if="totals.reused_object_clips" class="muted">复用检测 {{totals.reused_object_clips}} 段</span>
    <button v-if="running" class="btn secondary" :disabled="busy||page.task.stopping" @click="request('pause',page.page)">{{page.task.stopping?'保存中…':'暂停'}}</button>
    <button v-else-if="page.task.state!=='done'" class="btn secondary" :disabled="busy" @click="request('resume',page.page)">继续挖掘</button>
    <button class="plain" :aria-expanded="expanded" @click="expanded=!expanded">任务详情{{page.warnings?.length?' ('+page.warnings.length+')':''}} {{expanded?'▴':'▾'}}</button>
   </div>
   <p v-if="page.task.error" role="alert">{{page.task.error}}</p>
   <small v-if="page.warnings?.some((s:string)=>s.includes('本轮只查询'))" role="alert">本轮仅查已有证据，原因见任务详情。</small>
   <div class="options" v-if="expanded">
    <span>{{page.task.query}} · 有效证据 {{totals.examined||0}} 段 · {{modes[page.mode]||'准备中'}}</span>
    <small v-if="page.task.path">{{page.task.path}}</small>
    <small v-if="stats">{{stats}}</small>
    <small v-for="note in page.warnings" :key="note" class="muted">{{note}}</small>
    <details v-if="page.plan"><summary>执行条件 · {{page.plan.version}}</summary><pre>{{JSON.stringify(page.plan.branches,null,2)}}{{page.model}}</pre></details>
   </div>
  </div>
 </section>
</template>
<style scoped>
.scene-query{margin:12px 0;padding:12px 0 0;border-top:1px solid var(--border,#2a3545);min-width:0}
.controls,.examples,.controls label{display:flex;align-items:center;flex-wrap:wrap;gap:10px}
.controls input.query,.controls textarea.path{flex:1 1 235px;min-width:0;height:36px}
.controls textarea.path{resize:vertical;line-height:22px;padding:6px 10px;box-sizing:border-box}
.controls input.query{flex-grow:1.3}
.controls input.quota{width:112px;height:36px}
.controls input.step{width:76px;height:36px}
.controls select{height:36px}
.controls a,.plain{font-size:13px;white-space:nowrap;text-decoration:none;color:var(--text-muted,#9bb0c4)}
.plain{background:transparent;border:0;cursor:pointer;padding:6px}
.options{display:grid;gap:10px;border-radius:8px;background:#7995b010;padding:12px;overflow-wrap:anywhere;min-width:0}
.status,.options{margin-top:12px}
.status .controls{font-size:13px;font-variant-numeric:tabular-nums}
.status progress{flex:1 1 120px;height:12px;accent-color:#249bdc}
.examples{gap:6px;font-size:13px}
.examples button{font-size:inherit;color:inherit;border:1px solid #769bb550;background:transparent;border-radius:15px;cursor:pointer;padding:4px 9px}
.examples button:hover,.plain:hover,.controls a:hover{color:var(--text);background:#419bec23}
.scene-query pre{white-space:pre-wrap;overflow-wrap:anywhere}
.scene-query summary{cursor:pointer}
.scene-query [role=alert]{color:var(--warning,#eb9943)}
@media(max-width:720px){.controls input.query,.controls textarea.path{flex-basis:100%}.controls{gap:8px}}
</style>
