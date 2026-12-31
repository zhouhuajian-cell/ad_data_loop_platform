<script setup lang="ts">
import {computed,ref,onMounted,onUnmounted} from "vue"
const props=defineProps<{id:string}>()
const emit=defineEmits<{(e:"close"):void}>()
const actor=ref(localStorage.getItem("tsr-label-name")||"")
const session=Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,"0")).join("")
const busy=ref(false),started=ref(false),error=ref(""),ready=ref(false)
const frame=ref<any>(null),progress=ref<any>(null),names=ref<Record<string,string>>({})
const current=ref(0),code=ref(""),image=ref<HTMLImageElement>(),zoom=ref(false)
const select=ref<HTMLSelectElement>(),saved=ref("")
const active=computed(()=>frame.value?.items[current.value])
const retry=ref(0)
const url=computed(()=>"/api/frame-screen?id="+props.id+"&sort=score_desc&tsr_image="+frame.value?.sha)
const labels:Record<string,string>={front:"正面",back:"背面",reject:"非牌",unsure:"待定"}
const status=(i:number)=>frame.value.votes[i]?.answer
const unresolved=()=>frame.value.items.map((_:any,i:number)=>i).filter((i:number)=>!status(i))
function choose(i:number){
 if(busy.value||status(i))return
 current.value=i;code.value=frame.value.items[i].label
}
function box(b:number[]){
 const f=frame.value
 return {left:100*b[0]/f.width+"%",top:100*b[1]/f.height+"%",width:100*(b[2]-b[0])/f.width+"%",height:100*(b[3]-b[1])/f.height+"%"}
}
const crop=computed(()=>{
 if(!active.value)return {}
 const [x,y,r,b]=active.value.box
 const f=frame.value
 const scale=200/Math.max(28,r-x,b-y)
 return {width:f.width*scale+"px",height:f.height*scale+"px",left:145-(x+r)*scale/2+"px",top:130-(y+b)*scale/2+"px"}
})
async function rpc(op:string,payload:any={}){
 const response=await fetch("/api/frame-screen",{method:"POST",headers:{"Content-Type":"application/json"},
   body:JSON.stringify({action:"tsr_label",id:props.id,session,actor:actor.value.trim(),op,...payload}),keepalive:op==="leave"})
 const data=await response.json()
 if(!data.ok)throw Error(data.error||"保存失败")
 return data.job
}
async function request(op:string,payload:any={}){
 if(busy.value||!actor.value.trim())return
 busy.value=true;error.value=""
 try{
  const job=await rpc(op,payload)
  const previous=frame.value?.sha
  started.value=true;localStorage.setItem("tsr-label-name",actor.value.trim())
  progress.value=job.progress;names.value=job.classes;frame.value=job.frame
  if(previous!==job.frame?.sha){ready.value=false;zoom.value=false}
  if(job.frame){
   const pending=unresolved()
   current.value=pending[0]
   code.value=active.value?.label||""
  }
  saved.value=op==="save"?"已保存":op==="undo"?"已撤销":""
 }catch(e:any){error.value=e.message}finally{busy.value=false}
}
function save(answer:string,all=false){
 if(!active.value||busy.value||!ready.value||error.value)return
 const f=frame.value
 const edits=(all?unresolved():[current.value]).map((index:number)=>({index,answer,
   code:answer==="front"?(index===current.value?code.value:f.items[index].label):""}))
 void request("save",{sha:f.sha,rev:f.rev,edits})
}
function keys(e:KeyboardEvent){
 if(e.repeat)return
 if(e.ctrlKey||e.altKey||e.metaKey)return
 if((e.target as HTMLElement)?.matches("input, select"))return
 if(e.key==="Escape"){close();return}
 if(!started.value||busy.value||!frame.value)return
 const action=["front","back","reject","unsure"][Number(e.key)-1]
 if(action){e.preventDefault();save(action);return}
 if(e.key===" "){e.preventDefault();if(unresolved().length>1)save("front",true)}
 if(e.key.toLowerCase()==="z"){e.preventDefault();void request("undo")}
 if(e.key.toLowerCase()==="c")select.value?.focus()
}
function close(){
 if(busy.value)return
 emit("close")
}
let timer:number
onMounted(()=>{
 window.addEventListener("keydown",keys)
 timer=window.setInterval(async()=>{
  if(!frame.value||busy.value||document.hidden)return
  const sha=frame.value.sha
  try{const r=await rpc("renew",{sha});if(!r.renewed&&frame.value?.sha===sha&&!busy.value)error.value="领取已超时，请重新领取"}catch{}
 },60000)
})
onUnmounted(()=>{
 window.removeEventListener("keydown",keys);clearInterval(timer)
 if(started.value)void rpc("leave").catch(()=>{})
})
</script>
<template>
<Teleport to="body">
 <div class="tr" role="dialog" aria-modal="true" aria-label="标牌快速标注">
  <header>
   <strong>标牌快速标注</strong>
   <template v-if="progress">
    <span>全组 {{progress.done}} / {{progress.frames}} 张</span>
    <progress :max="progress.boxes" :value="progress.reviewed"/>
    <span>{{progress.reviewed}} / {{progress.boxes}} 框</span>
    <span>{{actor}} · 已标 {{progress.mine}} 框</span>
    <small>{{busy?'保存中…':saved}}</small>
   </template>
   <button class="exit" :disabled="busy" @click="close">退出 Esc</button>
  </header>
  <div v-if="error" class="err">{{error}} <button v-if="started" @click="error='';retry++;ready=false;request('next')">重新领取</button></div>
  <form v-if="!started" @submit.prevent="request('next')">
   <h2>开始标注</h2>
   <p>填写自己的名字或工号，系统自动分图。每次判断都会保存。只核对已有框，无需画框。</p>
   <input v-model="actor" maxlength="32" placeholder="名字或工号" autofocus/>
   <button class="yes" :disabled="!actor.trim()||busy">开始 / 继续</button>
  </form>
  <div v-else-if="!frame" class="end">
    <h2>{{progress.done===progress.frames?'已完成全部图片':'暂无可领取图片'}}</h2>
    <p>全组待定 {{progress.unsure}} 框</p>
    <button @click="request('next')">刷新</button> <button @click="request('undo')">撤销上一步 Z</button>
  </div>
  <template v-else>
  <main>
   <section>
    <div class="picture" :class="{zoom}" :style="{aspectRatio:frame.width+'/'+frame.height,width:zoom?frame.width+'px':'min(100%, calc((100vh - 210px) * '+(frame.width/frame.height)+'))'}">
     <img ref="image" :key="frame.sha+retry" :src="url" @click="zoom=!zoom" @load="ready=true" @error="ready=false;error='原图读取失败，请检查数据源'"/>
     <button v-for="(item,i) in frame.items" :key="i" class="rect" :class="{active:Number(i)===current,marked:status(Number(i))}" :style="box(item.box)" @click="choose(Number(i))"><b>{{Number(i)+1}}</b></button>
    </div>
   </section>
   <aside>
    <div class="step">当前框 {{current+1}} / {{frame.items.length}}</div>
    <div class="crop"><img v-if="ready" :src="url" :style="crop"/></div>
    <div class="numbers"><button v-for="(_,i) in frame.items" :key="i" :class="{selected:current===Number(i)}" @click="choose(Number(i))" :disabled="!!status(Number(i))">{{Number(i)+1}} {{labels[status(Number(i))]||names[frame.items[i].label]}}</button></div>
    <label>正面类别 · 可改类 C</label>
    <select v-model="code" ref="select" :disabled="busy" @change="select?.blur()" @keydown.esc.stop="select?.blur()">
      <option v-for="(name,key) in names" :key="key" :value="key">{{name}}</option>
    </select>
    <small>正面但不在类别表内，选其他类。背面单独进仿真复核。广告、店招、车贴、色条选非牌。</small>
   </aside>
  </main>
  <footer>
    <button class="yes" :disabled="busy||!ready" @click="save('front')">1　正面 · {{names[code]}}</button>
    <button class="rear" :disabled="busy||!ready" @click="save('back')">2　背面</button>
    <button class="no" :disabled="busy||!ready" @click="save('reject')">3　非牌</button>
    <button :disabled="busy||!ready" @click="save('unsure')">4　待定</button>
    <button v-if="unresolved().length>1" :disabled="busy||!ready" @click="save('front',true)">剩余全为正面且类别正确 · 空格</button>
    <button :disabled="busy" @click="request('undo')">撤销 Z</button>
  </footer>
  </template>
 </div>
</Teleport>
</template>
<style scoped>
.tr{position:fixed;inset:0;z-index:5000;display:flex;flex-direction:column;gap:12px;background:#0b1119;color:#e4edf9;padding:16px;font:15px system-ui;overflow:auto}
header,footer,.numbers{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
header strong,.step{font-size:18px}header span{color:#bccde1}progress{accent-color:#47c7a7;max-width:16vw}
.exit{margin-left:auto}main{flex:1;display:flex;gap:14px;min-height:0}section{flex:1;overflow:auto;display:grid;background:#04080e;min-width:0;align-items:center}
.picture{position:relative;margin:auto}.picture img{position:absolute;width:100%;height:100%;inset:0;cursor:zoom-in}.zoom img{cursor:zoom-out}
button,input,select{color:inherit;background:#233348;border:1px solid #425670;border-radius:7px;font:inherit;padding:10px 14px;cursor:pointer}button:not(:disabled):hover{filter:brightness(1.24)}
button:disabled{opacity:.55;cursor:default}.rect{position:absolute;background:transparent;border:2px solid #89c5ff;border-radius:1px;padding:0;min-width:0;min-height:0}
.rect b{position:absolute;bottom:100%;left:-2px;font-size:13px;background:#155390;padding:1px 4px}.rect.active{border-color:#ffd454;box-shadow:0 0 0 2px #442f05;z-index:2}.active b{background:#ffd454;color:#0a1119}.rect.marked{border-color:#39cc98;opacity:.45}
aside{width:290px;flex:none;overflow:auto;display:flex;flex-direction:column;gap:12px;background:#15202e;padding:14px;border-radius:10px;box-sizing:content-box}
.crop{position:relative;width:290px;height:260px;flex:none;overflow:hidden;border-radius:7px;background:#080d13}.crop img{position:absolute;max-width:none;max-height:none}
.numbers{gap:6px}.numbers button{padding:5px 9px}.selected{outline:2px solid #ffd454}small{line-height:1.6;color:#a8c2dc}aside select{width:100%}
footer{justify-content:center}footer button{font-size:16px;padding:14px 16px}.yes{background:#087458}.rear{background:#205cac}.no{background:#a23442}.err{color:#ffab89}
form,.end{margin:auto}form input{margin-right:10px}form p,.end p{color:#adbed0}
@media(max-width:850px){main{flex-direction:column;min-height:600px}aside{width:auto;flex-direction:row;align-items:center;max-height:130px}.crop{transform:scale(.45);margin:0 -75px}.numbers,aside small{display:none}aside select{max-width:140px}}
</style>
