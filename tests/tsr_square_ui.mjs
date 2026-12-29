// node tests/tsr_square_ui.mjs — synthetic gallery only, no network
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import vm from 'node:vm'

const html = readFileSync(new URL('../dashboard/static/tsr-loop/index.html', import.meta.url), 'utf8')
const script = html.split('<script>')[1].split('</script>')[0]
new vm.Script(script)
assert.match(html, /宽裁剪仅辅助定位，不代表验收通过/)

class Element {
  children = []
  style = {}
  textContent = ''
  get firstChild(){ return this.children[0] }
  set innerHTML(value){ assert.fail('Unsafe HTML assignment') }
  append(...elements){ this.children.push(...elements) }
  replaceChildren(){ this.children = [] }
  scrollIntoView(){}
  get text(){ return [this.textContent, ...this.children.map(child => child.text)].join(' ') }
}
const elements = {}
const document = {
  createElement: () => new Element(),
  getElementById: id => elements[id] ??= new Element()
}
const attack = '<img src=x onerror=alert(1)>'
const cases = [
  ['wide','review_located','宽裁剪已定位','已定位，待复核'],
  ['missing','review_missing','未定位','未定位，待复核'],
  ['original','original_pass','原质检已定位','原质检通过'],
  ['unavailable','review_defect','不可用','缺陷待复核'],
  ['blocked','blocked','已阻断','已阻断']
]
const objects = cases.map(([location, decision], i) => ({
  bbox:[1,2,30,40], material:attack, frame_qc:i===2?'passed':'unchecked',
  rc10m_check:i===1?{unavailable:true}:{matched:true,iou:0.9,confidence:0.81},
  square_qc:{location, decision, semantic:i===3?'conflict':'unverified',
    defects:i===3?[attack,'边缘']:[], class_id:i?null:0, iou:i?null:0.6, confidence:i?null:0}
}))
const progress = {phase:'done',ok:1,total:1,done:1,square_summary:{
  total:5,wide:1,review_located:1,review_missing:1,original_pass:1,review_defect:1,blocked:1
}}
const api = async name => name==='walk_progress'?progress:{
  items:[{stem:'sample',width:500,height:400,objects}]
}
const result = vm.runInNewContext([
  ...['const $=', 'const node=', 'const endpoint=', 'function pic(', 'const raw='].map(
    prefix => script.split('\n').find(line => line.startsWith(prefix))),
  script.slice(script.indexOf('function squareProgress('),script.indexOf("$('sim').onclick")),
  'result'
].join('\n'), {document,api,job:'test',rows:[{stem:'sample'}],URLSearchParams})
await result()
assert.match(elements.squareSummary.text,/方牌目标共 5 个（其中宽裁剪定位 1 个）/)
assert.match(elements.rstatus.text,/进度（帧） 1 \/ 1/)
const panels = elements.outputs.firstChild.children.filter(e => e.className==='meta')
cases.forEach(([, ,location,decision],i) => {
  assert.ok(panels[i].text.includes('方牌定位（非验收）　'+location))
  assert.ok(panels[i].text.includes('方牌判定　'+decision))
})
assert.match(panels[0].text,/整帧）　待复核.*RC10M 复检　命中.*类别 ID 0.*置信度 0\.000.*语义未核验/)
assert.match(panels[1].text,/RC10M 复检　不可用/)
assert.ok(panels[3].text.includes('缺陷提示 2 项（待复核）　'+attack+' · 边缘'))
assert.match(panels[3].text,/语义冲突/)

assert.match(html,/RC10M 新任务已启用方牌独立补检 QC3.*0\.75/)
const summary=progress.square_summary
Object.assign(summary,{qc3_checked:0,qc3_hits:0,qc3_unavailable:0,qc3_candidate:0,qc3_hold:0,qc3_exception:0})
await result()
assert.match(elements.squareSummary.text,/QC3 已补检 0 · 命中 0 · 不可用 0.*补检候选 0 · 自动暂存 0 · 异常核查 0/)
assert.doesNotMatch(elements.squareSummary.text,/待复核/)

const hit={matched:true,unavailable:false,confidence:0.75,iou:0.5,class_id:0,mode:'crop'}
objects[0].qc3_check={...hit,route:'candidate'}
objects[1].qc3_check={matched:false,unavailable:true,route:'exception'}
objects[3].qc3_check={...hit,mode:'full',route:'hold'}
objects.push({...objects[0],qc3_check:{matched:false,unavailable:false,route:'hold'}})
Object.assign(summary,{total:6,wide:2,qc3_checked:3,qc3_hits:2,qc3_unavailable:1,qc3_candidate:1,qc3_hold:2,qc3_exception:1})
await result()
assert.match(elements.squareSummary.text,/QC3 已补检 3 · 命中 2 · 不可用 1.*补检候选 1 · 自动暂存 2 · 异常核查 1/)
const updated=elements.outputs.firstChild.children.filter(e=>e.className==='meta').map(e=>e.text)
assert.match(updated[0],/QC3 方牌定位（非验收）　已定位（裁剪）.*类别 ID 0.*IoU 0.5.*置信度 0\.750.*补检候选（不自动交付）/)
assert.match(updated[1],/QC3 .*不可用.*异常核查（建议人工核查）/)
assert.match(updated[2],/方牌判定　原质检通过/)
assert.match(updated[3],/已定位（整图）.*自动暂存.*语义冲突/)
assert.ok(updated[3].includes('缺陷提示 2 项　'+attack))
assert.match(updated[5],/QC3 .*未定位.*自动暂存/)
for(const i of [0,1,3,5]) assert.doesNotMatch(updated[i],/待复核|方牌判定/)
for(const i of [0,3,5]) assert.doesNotMatch(updated[i],/人工/)

delete progress.square_summary
objects.splice(0,objects.length,{bbox:[1,2,30,40],frame_qc:'passed',rc10m_check:{matched:false}})
await result()
assert.ok(elements.squareSummary.hidden)
assert.match(elements.outputs.text,/整帧）　通过.*RC10M 复检　未达标/)
assert.doesNotMatch(elements.outputs.text,/方牌/)

// Live RO advisory remains independent of both detector decisions and QC3.
assert.ok(elements.roNotice.hidden)
objects[0].ro_notice={schema:'tsr-ro-notice-1',advice:'hold',reasons:['crossing_loss_risk','blue_white_overexposure'],brightness:[{white:214},{white:246}]}
await result()
assert.match(elements.outputs.text,/原过街提示可能丢失.*白色区域过亮.*214 → 246/)
assert.match(elements.outputs.text,/整帧）　通过.*RC10M 复检　未达标/)
assert.match(elements.roNotice.text,/1 张中 1 张/)
assert.equal(elements.roNotice.hidden,false)
elements.onlyRisk.onclick()
assert.equal(elements.outputs.firstChild.hidden,false)
objects[0].ro_notice={schema:'tsr-ro-notice-1',advice:'no_signal',reasons:[]}
await result()
assert.ok(elements.onlyRisk.hidden)
assert.doesNotMatch(elements.outputs.text,/失真风险/)
objects[0].ro_notice={schema:'tsr-ro-notice-1',advice:'unavailable',reasons:['notice_unavailable']}
await result()
assert.match(elements.outputs.text,/外观检查未完成.*外观检查不可用/)
delete objects[0].ro_notice
await result()
assert.ok(elements.roNotice.hidden)
assert.ok(elements.onlyRisk.hidden)

objects[0].ro_notice={schema:'tsr-ro-notice-1',advice:'no_signal',context:'crossing_source_unconfirmed',reasons:[]}
await result()
assert.match(elements.outputs.text,/原图未找到可靠过街依据/)
assert.match(elements.roNotice.text,/1 张新增过街图案缺少原图依据/)
assert.ok(elements.onlyRisk.hidden)
assert.doesNotMatch(elements.outputs.text,/建议暂存/)
