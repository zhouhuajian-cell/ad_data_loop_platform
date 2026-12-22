<script setup lang="ts">
import {computed,ref,onMounted} from 'vue'
const project=ref(''),state=ref('human'),labels=ref<string[]>([])
const states:Record<string,string>={human:'人工确认',auto:'自动确认',candidate:'候选',rejected:'已驳回'}
const data=ref<any>({items:[],stats:[],projects:[]}),picture=ref<any>(),error=ref(''),loading=ref(false)
const stats=computed(()=>data.value.stats.filter((s:any)=>s.state===state.value))
const pages=ref<number[]>([0])
let seq=0
async function load(stack=[0]){
 const n=++seq
 loading.value=true;error.value='';picture.value=null
 const q=new URLSearchParams({tags:'1',project:project.value,state:state.value,before:String(stack[stack.length-1])})
 labels.value.forEach(l=>q.append('label',l))
 try{
  const res=await fetch('/api/frame-screen?'+q,{cache:'no-store'})
  const d=await res.json()
  if(!res.ok||!d.ok)throw Error(d.error||'标签读取失败')
  if(n===seq){data.value=d;project.value=d.project;pages.value=stack}
 }catch(e:any){if(n===seq){error.value=e.message;data.value.items=[]}}
 finally{if(n===seq)loading.value=false}
}
function filter(l:string){labels.value=labels.value.includes(l)?labels.value.filter(x=>x!==l):[...labels.value,l];void load()}
function reset(s=state.value){state.value=s;labels.value=[];void load()}
const reviews=ref<any[]>([])
async function inspect(row:any){
 picture.value=row;reviews.value=[]
 try{
  const result=await fetch('/api/frame-screen?tag_history='+row.id,{cache:'no-store'})
  const body=await result.json()
  if(!body.ok)throw Error(body.error||'复核历史读取失败')
  if(picture.value?.id===row.id)reviews.value=body.reviews
 }catch(e:any){if(picture.value?.id===row.id)error.value=e.message}
}
function image(id:number){return '/api/frame-screen?tag_frame='+id}
function summary(r:any){return r.tags.filter((t:any)=>t.state===state.value).map((t:any)=>t.label).join(' · ')}
onMounted(()=>load())
</script>
<template>
<section class="tag-index" @keydown.esc="picture=null">
 <div class="tools">
  <select aria-label="标签项目" v-model="project" @change="reset()"><option v-for="p in data.projects" :key="p">{{p}}</option></select>
  <button v-for="(title,s) in states" :key="s" class="btn sm" :class="{secondary:s!==state}" @click="reset(String(s))">{{title}}</button>
  <button class="btn sm secondary refresh" @click="load()" :disabled="loading">刷新</button>
 </div>
 <div class="tools" v-if="stats.length">
  <button class="btn sm" :class="{secondary:!labels.includes(t.label)}" v-for="t in stats" :key="t.label" @click="filter(t.label)">{{t.label}} · {{t.n}}</button>
  <small class="muted">多选须同时满足</small><button v-if="labels.length" class="btn sm secondary" @click="reset()">清空</button>
 </div>
 <p v-if="error" class="alert-box danger">{{error}}</p>
 <p v-else-if="loading">正在读取标签…</p>
 <p v-else-if="!data.items.length" class="muted">暂无匹配帧。可在特殊物体清洗的大图中逐个复核目标。</p>
 <div class="cards" v-else>
  <button v-for="r in data.items" :key="r.id" @click="inspect(r)" :title="r.path"><img loading="lazy" :src="image(r.id)+'&thumb=1'" alt="源帧不可用或已变化"/><b>{{summary(r)}}</b><small>{{r.path.split('/').pop()}}</small></button>
 </div>
 <div class="tools" v-if="data.next||pages.length>1"><button class="btn secondary" :disabled="pages.length===1||loading" @click="load(pages.slice(0,-1))">上一页</button>{{pages.length}}<button class="btn secondary" :disabled="!data.next||loading" @click="load([...pages,data.next])">下一页</button></div>
 <div v-if="picture" class="overlay" @click.self="picture=null">
  <button class="btn" @click="picture=null">关闭</button>
  <img :src="image(picture.id)" alt="源帧不可用或已变化"/>
  <div v-for="t in picture.tags" :key="t.label"><b>{{t.label}} · {{states[t.state]}}</b>　{{t.policy}}　{{t.model}}　{{t.hit.structure}}　{{t.reason}}　任务 {{t.job}}</div>
  <small>{{picture.asset_id}}　{{picture.path}}</small>
  <details v-if="reviews.length"><summary>复核历史 · {{reviews.length}}</summary>
   <div v-for="r in reviews" :key="r.id">{{new Date(r.created*1000).toLocaleString()}}　{{r.label}} {{r.slot<0?"帧标签":"#"+(r.slot+1)}}　{{r.decision==='yes'?'确认':r.decision==='no'?'驳回':'撤销'}}　{{r.reason}}　{{r.policy}}</div>
  </details>
 </div>
</section>
</template>
<style scoped>
.tag-index{display:grid;gap:16px}.tools{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.refresh{margin-left:auto}
select,.cards button{color:inherit;background:#161f2a;border:1px solid var(--border);border-radius:8px;padding:8px}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:12px}
.cards button{cursor:zoom-in;min-width:0;text-align:left}.cards button:hover{border-color:#3988ff}
.cards img{width:100%;aspect-ratio:16/9;object-fit:contain}.cards small,.cards b{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;margin-top:5px}
.overlay{position:fixed;inset:0;z-index:9999;display:flex;flex-direction:column;align-items:center;gap:10px;overflow:auto;background:#080e16fa;padding:20px;overflow-wrap:anywhere}.overlay img{max-width:100%;max-height:74vh}.overlay small{max-width:96%;user-select:text}
</style>
