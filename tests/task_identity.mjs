import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {test} from 'node:test'
import vm from 'node:vm'
import {registryId, shortRegistryId, registryTerms, registryVersion} from '../frontend/src/taskIdentity.js'
import {fitTaskPage} from '../frontend/src/taskPageFit.js'

const full = '0123456789abcdef0123456789abcdef'
const task = {job:'legacy', version:'fallback', screen:{task_id:full, runtime_version:'RC10M b2 · QC3 · RC16 Lite v2'}}

test('screen metadata controls the copied id and the searchable version', () => {
  assert.equal(registryId(task), full)
  assert.equal(shortRegistryId(task), '0123456789')
  assert.equal(registryVersion(task), task.screen.runtime_version)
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
  const b=text.indexOf(']),s("td",null,o(We(t))',a)
  assert.ok(a>0 && b>a)
  let copied,opened
  const element=vm.runInNewContext(text.slice(a,b), {
    s:(tag,attrs,children)=>({tag,attrs,children}), o:String, h:x=>x, t:task, H:()=> 'test', R:x=>x,
    m:{copyText:id=>copied=id}, ue:row=>opened=row, S:()=>'', zn:[], shortRegistryId,registryId,registryVersion
  })
  const [name,id,version]=element.children
  id.attrs.onClick()
  assert.equal(copied,full)
  assert.equal(opened,undefined)
  name.attrs.onClick()
  assert.equal(opened,task)
  assert.equal(version.children,'版本 · '+task.screen.runtime_version)
})
