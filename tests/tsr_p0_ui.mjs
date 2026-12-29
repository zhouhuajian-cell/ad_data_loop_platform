// Run with node tests/tsr_p0_ui.mjs. Synthetic data only.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import vm from 'node:vm'

const html=readFileSync(new URL('../dashboard/static/tsr-p0/index.html',import.meta.url),'utf8')
const script=html.split('<script>')[1].split('</script>')[0]
class Element {
  style={}
  children=[]
  textContent=''
  append(...nodes){this.children.push(...nodes)}
  replaceChildren(...nodes){this.children=nodes}
  get text(){return this.textContent+this.children.map(x=>x.text??x).join(' ')}
}
const report={
  job_id:'synthetic',state:'running',country:'RO',controls:true,
  counts:{scanned:100,valid:80,detected:40,candidates:10,done:8,rendered:6,qc_passed:4,delivered:3},
  delivery:{mode:'prelabel',readback:true,training_eligible:false,blockers:['缺少标注']},
  batches:Array.from({length:9},(_,i)=>({id:'batch'+i,total:1})),
  samples:[{before:'https://outside.invalid/x',after:'data:image/png;base64,AA=='}]
}
async function start(offline){
  const nodes=Object.fromEntries([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],new Element()]))
  const calls=[]
  const ctx=vm.createContext({
    location:new URL(offline?'file:///test.html':'http://localhost/'),
    document:{getElementById:id=>nodes[id],createElement:()=>new Element()},
    window:{TSR_REPORT:report},AbortController,URL,setTimeout,clearTimeout,
    setInterval(fn,ms){assert.equal(ms,15000);ctx.tick=fn},
    confirm:()=>false,
    async fetch(path,opt){calls.push([path,opt]);return {ok:true,json:async()=>report}}
  })
  vm.runInContext(script,ctx)
  await new Promise(resolve=>setImmediate(resolve))
  assert.match(nodes.delivery.text,/预标注.*已回读.*未获训练资格.*缺少标注/)
  assert.doesNotMatch(nodes.delivery.text,/缺口/)
  assert.match(nodes.flow.text,/80.0%.*50.0%.*25.0%.*80.0%.*75.0%.*66.7%.*75.0%.*100.0%/)
  assert.equal(nodes.batches.children.length,8)
  nodes.pages.children[2].onclick()
  assert.match(nodes.batches.text,/batch8/)
  assert.match(nodes.sample.text,/来源受限/)
  assert.equal(ctx.safeImage('javascript:alert(1)'),'')
  assert.equal(ctx.safeImage('/pic'),offline?'':'http://localhost/pic')
  return {nodes,ctx,calls}
}
const local=await start(true)
local.ctx.confirm=()=>true
await local.nodes.stop.onclick()
assert.equal(local.calls.length,0)
assert.equal(local.ctx.tick,undefined)
const {nodes,ctx,calls}=await start(false)
assert.equal(calls[0][0],'/api/summary')
await nodes.stop.onclick()
assert.equal(calls.length,1)
ctx.confirm=()=>true
for(const action of ['stop','resume']){
  await nodes[action].onclick()
  const [path,opt]=calls.at(-2)
  assert.equal(path,'/api/'+action)
  assert.equal(opt.method,'POST')
  assert.deepEqual(JSON.parse(opt.body),{job_id:'synthetic'})
}
report.controls='true'
report.target=10
await ctx.tick()
assert.match(nodes.delivery.text,/缺口 7/)
assert.equal(nodes.controls.hidden,true)
const before=calls.length
await nodes.stop.onclick()
assert.equal(calls.length,before)
const saved=nodes.flow.text
ctx.fetch=async()=>{throw Error()}
await ctx.tick()
assert.match(nodes.sync.text,/保留/)
assert.equal(nodes.flow.text,saved)
console.log('TSR P0 UI checks passed')
