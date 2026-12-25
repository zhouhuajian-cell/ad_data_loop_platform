<script setup lang="ts">
import {computed,ref,onMounted,defineAsyncComponent} from 'vue'
import {useRoute} from 'vue-router'
const FrameScreen=defineAsyncComponent(()=>import("./FrameScreen.vue"))
const route=useRoute()
const road=ref(route.query.roadReview==="rc3")
const task=ref(String(route.query.deliveryJob||''))
const project=ref(''),state=ref('delivery'),labels=ref<string[]>([])
const states:Record<string,string>={delivery:'已确认交付',human:'人工确认标签',auto:'自动确认',candidate:'候选',rejected:'已驳回'}
const delivery=computed(()=>state.value==='delivery')
const data=ref<any>({items:[],stats:[],projects:[]}),picture=ref<any>(),error=ref(''),loading=ref(false)
const stats=computed(()=>delivery.value?[]:(data.value.stats||[]).filter((s:any)=>s.state===state.value))
const currentTask=computed(()=>data.value.tasks?.find((t:any)=>t.id===task.value))
const pages=ref<number[]>([0])
let seq=0
async function load(stack=[0]){
 const n=++seq
 loading.value=true;error.value='';picture.value=null
 const cursor=String(stack[stack.length-1])
 const q=delivery.value?new URLSearchParams({delivery_frames:'1',task:task.value,offset:cursor}):new URLSearchParams({tags:'1',project:project.value,state:state.value,before:cursor})
 labels.value.forEach(l=>q.append('label',l))
 try{
  const res=await fetch('/api/frame-screen?'+q,{cache:'no-store'})
  const d=await res.json()
  if(!res.ok||!d.ok)throw Error(d.error||'标签读取失败')
  if(n===seq){
   data.value=d;pages.value=stack
   if(delivery.value)task.value=d.task
   else project.value=d.project
  }
 }catch(e:any){if(n===seq){error.value=e.message;data.value.items=[]}}
 finally{if(n===seq)loading.value=false}
}
function filter(l:string){labels.value=labels.value.includes(l)?labels.value.filter(x=>x!==l):[...labels.value,l];void load()}
function reset(s=state.value){
 if(s!==state.value)data.value={items:[],stats:[],projects:[],tasks:[]}
 state.value=s;labels.value=[];void load()
}
const reviews=ref<any[]>([])
async function inspect(row:any){
 picture.value=row;reviews.value=[]
 if(delivery.value)return
 try{
  const result=await fetch('/api/frame-screen?tag_history='+row.id,{cache:'no-store'})
  const body=await result.json()
  if(!body.ok)throw Error(body.error||'复核历史读取失败')
  if(picture.value?.id===row.id)reviews.value=body.reviews
 }catch(e:any){if(picture.value?.id===row.id)error.value=e.message}
}
function image(id:number|string){return delivery.value?'/api/frame-screen?delivery_only=1&id='+encodeURIComponent(task.value)+'&image='+id:'/api/frame-screen?tag_frame='+id}
function summary(r:any){return delivery.value?currentTask.value?.title:r.tags.filter((t:any)=>t.state===state.value).map((t:any)=>t.label).join(' · ')}
onMounted(()=>{if(!road.value)void load()})
</script>
<template>
<section class="tag-index" @keydown.esc="picture=null">
 <div class="tools">
  <button v-for="(title,s) in states" :key="s" class="btn sm" :class="{secondary:road||s!==state}" @click="road=false;reset(String(s))">{{title}}</button>
  <button class="btn sm" :class="{secondary:!road}" @click="road=true;picture=null">道路三类 · 帧标注</button>
  <button v-if="!road" class="btn sm secondary refresh" @click="load()" :disabled="loading">刷新</button>
 </div>
 <FrameScreen v-if="road" review-batch mode="object" :projects="[]"/>
 <template v-else>
 <div class="tools" v-if="delivery">
  <select v-if="data.tasks?.length" aria-label="已确认交付任务" v-model="task" @change="reset()">
   <option v-if="!currentTask" value="">选择清洗任务</option>
   <option v-for="t in data.tasks" :key="t.id" :value="t.id">{{t.name}} · {{t.title}} · {{t.count}} 帧 · {{t.id.slice(0,6)}}</option>
  </select>
  <router-link v-if="currentTask" class="btn sm secondary" :to="{path:'/cleaning',query:{tab:'objects',mode:currentTask.mode,group:currentTask.group,screenJob:currentTask.id}}">返回清洗任务</router-link>
  <small class="muted">这里展示整帧确认交付的图片。逐个目标的复核结果见「人工确认标签」。</small>
 </div>
 <select v-else aria-label="标签项目" v-model="project" @change="reset()"><option v-for="p in data.projects" :key="p" :value="p">{{data.project_names?.[p]||p}}</option></select>
 <div class="tools" v-if="stats.length">
  <button class="btn sm" :class="{secondary:!labels.includes(t.label)}" v-for="t in stats" :key="t.label" @click="filter(t.label)">{{t.label}} · {{t.n}}</button>
  <small class="muted">多选须同时满足</small><button v-if="labels.length" class="btn sm secondary" @click="reset()">清空</button>
 </div>
 <p v-if="error" class="alert-box danger">{{error}}</p>
 <p v-else-if="loading">正在读取标签…</p>
 <p v-else-if="!data.items.length" class="muted">{{delivery?'暂无已确认交付的图片，请选择其他清洗任务。':'暂无匹配帧。可在特殊物体清洗的大图中逐个复核目标。'}}</p>
 <div class="cards" v-else>
  <button v-for="r in data.items" :key="r.id" @click="inspect(r)" :title="r.path"><img loading="lazy" :src="image(r.id)+'&thumb=1'" alt="源帧不可用或已变化"/><b>{{summary(r)}}</b><small>{{r.path.split('/').pop()}}</small></button>
 </div>
 <div class="tools" v-if="data.next||pages.length>1"><button class="btn secondary" :disabled="pages.length===1||loading" @click="load(pages.slice(0,-1))">上一页</button>{{pages.length}}<button class="btn secondary" :disabled="!data.next||loading" @click="load([...pages,data.next])">下一页</button></div>
 <div v-if="picture" class="overlay" @click.self="picture=null">
  <button class="btn" @click="picture=null">关闭</button>
  <img :src="image(picture.id)" alt="源帧不可用或已变化"/>
  <b v-if="delivery">{{currentTask?.name}} · {{currentTask?.title}} · 已确认交付</b>
  <div v-for="t in picture.tags||[]" :key="t.label"><b>{{t.label}} · {{states[t.state]}}</b>　{{t.policy}}　{{t.model}}　{{t.hit.structure}}　{{t.reason}}　任务 {{t.job}}</div>
  <small>{{picture.asset_id}}　{{picture.path}}</small>
  <details v-if="reviews.length"><summary>复核历史 · {{reviews.length}}</summary>
   <div v-for="r in reviews" :key="r.id">{{new Date(r.created*1000).toLocaleString()}}　{{r.label}} {{r.slot<0?"帧标签":"#"+(r.slot+1)}}　{{r.decision==='yes'?'确认':r.decision==='no'?'驳回':'撤销'}}　{{r.reason}}　{{r.policy}}</div>
  </details>
 </div>
 </template>
</section>
</template>
<style scoped>
.tag-index{min-width:0}.tag-index select{max-width:100%;min-width:0}
.tag-index{display:grid;gap:16px}.tools{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.refresh{margin-left:auto}
select,.cards button{color:inherit;background:#161f2a;border:1px solid var(--border);border-radius:8px;padding:8px}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:12px}
.cards button{cursor:zoom-in;min-width:0;text-align:left}.cards button:hover{border-color:#3988ff}
.cards img{width:100%;aspect-ratio:16/9;object-fit:contain}.cards small,.cards b{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;margin-top:5px}
.overlay{position:fixed;inset:0;z-index:9999;display:flex;flex-direction:column;align-items:center;gap:10px;overflow:auto;background:#080e16fa;padding:20px;overflow-wrap:anywhere}.overlay img{max-width:100%;max-height:74vh}.overlay small{max-width:96%;user-select:text}
</style>
