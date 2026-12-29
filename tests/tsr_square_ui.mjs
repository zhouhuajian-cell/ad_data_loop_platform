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

delete progress.square_summary
objects.splice(0,objects.length,{bbox:[1,2,30,40],frame_qc:'passed',rc10m_check:{matched:false}})
await result()
assert.ok(elements.squareSummary.hidden)
assert.match(elements.outputs.text,/整帧）　通过.*RC10M 复检　未达标/)
assert.doesNotMatch(elements.outputs.text,/方牌/)
