import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import vm from 'node:vm'

const html=readFileSync(new URL('../dashboard/static/tsr-p1/index.html',import.meta.url),'utf8')
const script=html.split('<script>')[1].split('</script>')[0]
assert.doesNotMatch(html,/innerHTML|outerHTML|document.write|insertAdjacentHTML/)
for(const file of ['RO-P1-prelabel.zip','frames.csv','exceptions.csv','audit.json']){
  assert.ok(html.includes('href="'+file+'"'))
}
class Element {
  children=[]
  textContent=''
  style={}
  value=''
  append(el){this.children.push(el)}
  replaceChildren(){this.children=[]}
  get text(){return [this.textContent,...this.children.map(x=>x.text)].join(' ').trim()}
}
function render(report){
  const nodes=Object.fromEntries([...html.matchAll(/ id="([^"]+)"/g)].map(m=>[m[1],new Element()]))
  const images=[]
  const document={
    getElementById:id=>nodes[id],
    createElement(tag){
      const el=new Element()
      if(tag==='img')images.push(el)
      return el
    }
  }
  vm.runInNewContext(script,{window:{TSR_REPORT:report},document})
  return {...nodes,images}
}
const attack='</script><img src=x onerror=alert(1)>'
const invalid=['https://example.invalid/a.jpg','//host/a.jpg','javascript:alert(1)','../x.jpg','data:image/svg+xml;base64,AAAA','\\\\host\\x.png']
const report={
  job_id:attack,state:'done',country:'RO',source_job:'synthetic',
  counts:{delivered:400,qc_passed:900,recovered:30,attempts:560,failed:20},
  delivery:{training_eligible:false,readback:true,blockers:[attack]},
  comparison:{baseline:239,target:500,retained:200,added:200,lost:39,distinct_tracks:360,duplicate_frames:13},
  geometry:{total:1120,proposed:900,rendered:800,passed:700,selected:390,reasons:{遮挡:10}},
  shapes:{圆形:300},materials:{[attack]:400},reasons:{异常:4},
  samples:Array.from({length:8},(_,i)=>({id:'item'+i,note:i===7?attack:'',group:i<6?'甲':'乙',
    before:invalid[i]??'data:image/png;base64,AAAA',after:'samples/图.png'}))
}
const ui=render(report)
assert.equal(ui.delivered.text,'400')
assert.equal(ui.rate.text,'达成 80.0%')
assert.match(ui.delta.text,/239.*\+161/)
assert.match(ui.flow.text,/900 \/ 1120.*损失 220.*损失 310/)
assert.match(ui.tracks.text,/360.*13/)
assert.match(ui.rounds.text,/370.*30/)
assert.match(ui.eligible.text,/不具备/)
assert.equal(ui.blocks.text,attack)
assert.ok(ui.distributions.text.includes(attack))
assert.equal(ui.cards.children.length,6)
assert.deepEqual(ui.images.map(x=>x.src),Array(6).fill('samples/图.png'))
ui.next.onclick()
assert.equal(ui.cards.children.length,2)
assert.equal(ui.next.disabled,true)
assert.equal(ui.images[6].src,'data:image/png;base64,AAAA')
ui.prev.onclick()
assert.equal(ui.prev.disabled,true)
ui.next.onclick()
ui.group.value='乙'
ui.group.onchange()
assert.equal(ui.page.text,'2 组 · 1 / 1')
ui.query.value='ITEM7'
ui.query.oninput()
assert.equal(ui.cards.children.length,1)
assert.ok(ui.cards.text.includes(attack))
ui.query.value='item1'
ui.query.oninput()
assert.equal(ui.cards.children.length,0)
assert.equal(render().delivered.text,'—')
assert.equal(render({counts:{delivered:0}}).delivered.text,'0')
const over=render({counts:{delivered:550},delivery:{training_eligible:true}})
assert.equal(over.progress.children[0].children[0].style.width,'100%')
assert.equal(over.eligible.text,'具备训练资格')
console.log('P1 synthetic UI checks passed')
