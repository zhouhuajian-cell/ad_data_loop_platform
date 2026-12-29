import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import vm from 'node:vm'
const script = readFileSync(new URL('../dashboard/static/tsr-loop/priority.js',import.meta.url),'utf8')
class Node {
  children=[]
  hidden=false
  style={}
  textContent=''
  append(...ns){this.children.push(...ns)}
  replaceChildren(...ns){this.textContent='';this.children=ns}
  setAttribute(k,v){this[k]=v}
  set innerHTML(x){assert.fail('unsafe content')}
  get text(){return this.textContent+this.children.map(c=>c.text).join('')}
}
const document={createElement:()=>new Node()}
const ctx=vm.createContext({document})
vm.runInContext(script,ctx)
const {verify,filter,init}=ctx.TsrPriority
const task='dddddddddd',meta={task,cut:.89,country:'RO',version:'m',revision:'1',
  schema:'tsr-priority-1',rule:'large16',primary:1,reserve_only:1,primary_boxes:1,reserve_boxes:2,simulatable:1}
const progress={country:'RO',cut:.89,model:'m',priority:meta,hits:2,usable:1}
const hit={bbox:[2,2,35,37],conf:.93,group:'priority',usable:true}
const small={bbox:[0,0,15,17],conf:.9,group:'reserve',usable:false}
const malicious='<img onerror=alert(1)>'
const row={stem:'rc10m_'+task+'_000000',file:malicious,path:'local',sha:'f'.repeat(64),
  width:200,height:120,boxes:[hit,small],primary:1,simulatable:true}
const rows=[row,{...row,stem:'rc10m_'+task+'_000001',boxes:[small],primary:0,simulatable:false}]
const original={...row,task,model:'m',cut:.89,country:'RO',usable:1,dets:[hit,small]}
progress.results=[original]
const input={results:[original],country:'RO',model:'m',cut:.89,finished:true,priority_index:{meta,rows,training_eligible:false}}
const view=verify(input,task,progress)
assert.equal(filter(view,'priority').length,1)
assert.throws(()=>verify(input,task,{...progress,results:[{...original,sha:'1'.repeat(64)}]}))
assert.equal(filter(view,'priority')[0].boxes.length,1)
assert.equal(filter(view,'reserve').length,2)
assert.equal(filter(view,'reserve')[0].simulatable,false)
assert.equal(filter(view,'reserve')[0].frame_simulatable,true)
assert.throws(()=>verify({...input,results:[]},task,progress))
assert.throws(()=>verify({...input,results:[{...original,path:'other'}]},task,progress))
assert.equal(filter(view,'all')[0].boxes.length,2)
assert.equal(row.boxes.length,2)
for(const p of [{country:'BR'},{model:'changed'},{cut:.9},{hits:1},{usable:0}])
  assert.throws(()=>verify(input,task,{...progress,...p}))
for(const bad of [{width:-2},{sha:'x'},{boxes:[{...hit,conf:true}]},{boxes:[{...hit,bbox:[0,0,111,150]}]}]){
  const copy=structuredClone(input)
  Object.assign(copy.priority_index.rows[0],bad)
  assert.throws(()=>verify(copy,task,progress))
}
const element=new Node()
let called=0, delayed=false,release
const controller=init({element,pic:()=>new Node(),src:()=>'',go:()=>{},request:()=>{
  called++
  return delayed?new Promise(resolve=>{release=resolve}):input
}})
await controller.load(task,{})
assert.equal(called,0)
assert.equal(element.hidden,true)
await controller.load(task,progress)
assert.equal(element.hidden,false)
assert.ok(element.text.includes(malicious))
assert.ok(element.text.includes('精准优先 1 张'))
assert.ok(element.text.includes('定位到仿真候选'))
controller.reset()
delayed=true
const pending=controller.load(task,progress)
controller.reset()
release(input)
await pending
assert.equal(element.hidden,true)
console.log('priority list checks passed')
