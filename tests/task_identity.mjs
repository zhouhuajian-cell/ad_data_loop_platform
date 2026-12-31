import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {test} from 'node:test'
import vm from 'node:vm'
import {registryModule, registryId, shortRegistryId, registryTerms, registryPolicy, registryVersion, taskTarget, tsrModeText} from '../frontend/src/taskIdentity.js'
import {fitTaskPage} from '../frontend/src/taskPageFit.js'

const full = '0123456789abcdef0123456789abcdef'
const task = {job:'legacy', version:'fallback', screen:{task_id:full,release:"perception-v5.7-rc1",strategy_name:"标牌挖掘",strategy_version:"v1.2.0", runtime_version:'RC10M b2 · QC3 · RC16 Lite v2'}}

test('screen metadata controls the copied id and the searchable version', () => {
  assert.equal(registryId(task), full)
  assert.equal(shortRegistryId(task), '0123456789')
  assert.equal(registryVersion(task), "标牌挖掘 · v1.2.0")
  for (const q of [full,'#0123456789','012345','rc16 lite']) {
    assert.ok(registryTerms(task).toLowerCase().includes(q))
  }
})

test('historic records cannot derive a version from an optimistic title', () => {
  const row={job:'objtask_20261217_163824_7120b2',displayName:'RC99'}
  assert.equal(registryId(row),row.job)
  assert.equal(registryVersion(row),'未记录')
  assert.equal(shortRegistryId(row),row.job.slice(-12))
  assert.equal(registryVersion({...row, version:'V1'}),'V1')
})

test('pagination fits actual identity height and reserves the floating pager', () => {
  let height=42
  const identity={closest:()=>({}),getBoundingClientRect:()=>({height})}
  const header={getBoundingClientRect:()=>({height:34})}
  const pager={offsetHeight:42}
  const wrap={clientHeight:800,offsetHeight:802,getBoundingClientRect:()=>({top:196,left:180,width:1200}),
    querySelector:t=>t==='thead'?header:identity}
  const root={isConnected:true,children:[wrap],closest:()=>null,
    querySelector:t=>t==='.pager'?pager:wrap,style:{setProperty(){}}}
  let schedule
  const sizes=[]
  class Watcher {
    constructor(fn){schedule=fn}
    observe(){} unobserve(){} disconnect(){}
  }
  const ctx=vm.createContext({window:{scrollY:0,innerHeight:900,addEventListener(){},removeEventListener(){}},
    document:{querySelector:()=>root},ResizeObserver:Watcher,MutationObserver:Watcher,
    getComputedStyle:()=>({paddingTop:3,paddingBottom:3,borderTopWidth:0,borderBottomWidth:1}),
    requestAnimationFrame:fn=>fn(),cancelAnimationFrame(){}})
  vm.runInContext(fitTaskPage.toString(),ctx)
  const cleanup=ctx.fitTaskPage(n=>sizes.push(n))
  height=54
  schedule()
  assert.deepEqual(sizes,[12,9])
  cleanup()
})

if (process.env.TASK_IDENTITY_BUNDLE) test('patched controls copy the complete ID and open the selected screen', () => {
  const text=readFileSync(process.env.TASK_IDENTITY_BUNDLE,'utf8')
  const a=text.indexOf('s("div",{class:"task-identity"},[')
  const b=text.indexOf(']),s("td",{class:S(["task-version"',a)
  assert.ok(a>0 && b>a)
  let copied,opened
  const element=vm.runInNewContext(text.slice(a,b), {
    s:(tag,attrs,children)=>({tag,attrs,children}), o:String, h:x=>x, t:task, H:()=> 'test', R:x=>x,
    m:{copyText:id=>copied=id}, ue:row=>opened=row, S:()=>'', zn:[], shortRegistryId,registryId,registryPolicy,registryVersion
  })
  const [name]=element.children
  assert.equal(element.children.length,1)
  assert.ok(!text.includes('class:"task-no"'))
  const pos=text.indexOf('s("button",{onClick:c=>h(m).copyText(registryId(t)')
  assert.ok(pos>0)
  const id=vm.runInNewContext(text.slice(pos,text.indexOf(',t.screen&&',pos)),{
    s:(tag,attrs,children)=>({tag,attrs,children}), o:String,h:x=>x,t:task,ls:[],
    m:{copyText:id=>copied=id},shortRegistryId,registryId
  })
  assert.equal(id.children,"复制任务号 #0123456789")
  id.attrs.onClick()
  assert.equal(copied,full)
  assert.equal(opened,undefined)
  name.attrs.onClick()
  assert.equal(opened,task)
  assert.ok(text.includes('s("th",null,"任务名称"),s("th",null,"版本"),s("th",null,"模块")'))
  assert.ok(text.includes('o(registryVersion(t)),11,["title"]),s("td",null,o(We(t)),1)'))
})

test('display the recorded release separately from detection evidence',()=>{
  assert.equal(registryVersion({module:'TSR',versions:{tsr:'1.9.1'}}),'V1.9.1')
  assert.equal(registryVersion({screen:{policy:'rc10m-front-v1-4178ea42ca6b-acb72cb22996'}}),'未记录')
  assert.equal(registryVersion({job:'demo'}),'未记录')
  assert.match(registryPolicy({screen:{...task.screen,qc_cut:.75,qc_iou:.5}}),/RC16 Lite v2 · QC3 阈值 0.75 · IoU 0.5/)
})

test('simulation and mining stay distinct in labels and searches',()=>{
  for(const [task,expected] of [[{module:"TSR"},"TSR_sim"],[{module:"GND"},"GND_sim"],
    [{module:"OBJ"},"OBJ_sim"],[{module:"SCENE"},"Scene_min"],
    [{module:"CLEAN",screen:{mode:"object"}},"OBJ_min"],[{module:"CLEAN",screen:{mode:"image"}},"Image_min"]]){
    assert.equal(registryModule(task),expected)
    assert.ok(registryTerms(task).includes(expected))
  }
})

test('TSR route, switch and operating thresholds remain distinct',()=>{
  const screen={tsr_active:true,policy:'rc10m-front-v1',confidence:.35,tsr_effective_cuts:{RO:.89}}
  assert.match(tsrModeText({screen}),/按实际路由确认/)
  assert.match(registryPolicy({screen}),/设置阈值 0.35 · 实际阈值 RO 0.89/)
  assert.match(tsrModeText({screen:{...screen,tsr_switch:true}}),/开关已开启/)
  assert.match(tsrModeText({screen:{...screen,tsr_switch:false}}),/目标触发/)
  assert.equal(tsrModeText({screen:{tsr_active:false,tsr_switch:false}}),'已关闭')
})

test('only active TSR adds a compact target suffix',()=>{
  const screen={mode:'object',target:'交通标识',policy:'rc10m-front-v1',tsr_active:true}
  assert.equal(taskTarget({screen}),'交通标识 · TSR 已启用 · 34 类 + Other')
  assert.equal(taskTarget({screen:{...screen,tsr_active:false,target:'路桩'}}),'路桩')
  assert.equal(taskTarget({screen:{...screen,mode:'image'}}),'交通标识')
})
