// node --test tests/ro_blind_ui.mjs
import {test} from 'node:test'
import assert from 'node:assert/strict'
import vm from 'node:vm'
import {readFileSync} from 'node:fs'

const html = readFileSync(new URL('../tools/ro_blind/index.html', import.meta.url),'utf8')
const script = html.split('<script>')[1].split('</script>')[0]
const ids = ['a'.repeat(64),'b'.repeat(64)]
const tick = () => new Promise(resolve=>setImmediate(resolve))
async function setup(){
  const images = [], posts = []
  const element = ()=>({
    style:{},clientWidth:960,clientHeight:540,value:'all',
    append(){},replaceChildren(){},removeAttribute(){},addEventListener(){},
    setPointerCapture(){},getBoundingClientRect(){return {left:0,top:0}},
    setAttribute(key,value){this[key]=value},
    click(){if(!this.disabled) return this.onclick()}
  })
  const nodes = Object.fromEntries([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],element()]))
  const state = {ids,annotations:{},revision:0,frozen:false}
  const context = vm.createContext({
    document:{getElementById:key=>nodes[key],createElementNS:element,createElement:element},
    window:{},structuredClone,confirm:()=>false,
    Image:class {constructor(){images.push(this);this.naturalWidth=1920;this.naturalHeight=1080}},
    ResizeObserver:class {observe(){}},
    fetch:(url,options)=>{
      if(url==='/api/state') return {ok:true,json:()=>structuredClone(state)}
      return new Promise(resolve=>posts.push({url,body:JSON.parse(options.body),
        respond:(status=200)=>resolve({ok:status===200,status,json:()=>structuredClone(status===200?state:{error:'失败'})})}))
    }
  })
  vm.runInContext(script,context)
  await tick()
  function draw(x,y,r,b){
    const event = (clientX,clientY)=>({pointerId:1,button:0,clientX,clientY})
    nodes.stage.onpointerdown(event(x,y))
    nodes.stage.onpointerup(event(r,b))
  }
  return {nodes,images,posts,draw,state,context}
}
test('reverse drag, resize, move, delete and undo preserve original pixels',async()=>{
  const {nodes:n,images,posts,draw}=await setup()
  images[0].onload()
  draw(100,100,50,50)
  n.edit.click()
  draw(50,50,40,40)
  draw(70,70,80,80)
  n.remove.click()
  n.undo.click()
  n.ignore.click()
  draw(930,500,990,570)
  n.empty.click()
  n.save.click()
  assert.deepEqual(posts[0].body,{id:ids[0],revision:0,record:{
    status:'positive',boxes:[[100,100,220,220]],ignore:[[1860,1000,1920,1080]]}})
})
test('late images, unsaved navigation, duplicate submits and revision conflict',async()=>{
  const {nodes:n,images,posts,draw}=await setup()
  n.next.click()
  images[0].onload()
  assert.equal(n.empty.disabled,true)
  images[1].onload()
  assert.equal(n.photo.href,'/frames/'+ids[1]+'.jpg')
  n.empty.click()
  n.prev.click()
  assert.equal(images.length,2)
  const save=n.advance.click()
  n.advance.click()
  n.prev.click()
  draw(1,2,3,4)
  assert.equal(posts.length,1)
  posts[0].respond(400)
  await save
  assert.equal(n.save.disabled,false)
  const retry=n.save.click()
  assert.deepEqual(posts[1].body,posts[0].body)
  posts[1].respond(409)
  await retry
  assert.equal(n.save.disabled,true)
  assert.match(n.summary.textContent,/未保存/)
  assert.equal(images.length,2)
})
test('save before advancing, freeze requires confirmation and locks editing',async()=>{
  const {nodes:n,images,posts,state,context}=await setup()
  for(let i=0;i<2;i++){
    images[i].onload()
    n.empty.click()
    assert.equal(n.freeze.disabled,true)
    const pending = (i?n.save:n.advance).click()
    assert.equal(posts[i].url,'/api/save')
    assert.equal(posts[i].body.revision,i)
    state.annotations[ids[i]]=posts[i].body.record
    state.revision++
    posts[i].respond()
    await pending
  }
  n.freeze.click()
  assert.equal(posts.length,2)
  context.confirm=()=>true
  const pending=n.freeze.click()
  assert.equal(posts[2].url,'/api/freeze')
  assert.deepEqual(posts[2].body,{revision:2})
  state.frozen=true
  posts[2].respond()
  await pending
  assert.equal(n.positive.disabled,true)
  assert.equal(n.freeze.disabled,true)
})

test('zoom and pan map to integer source pixels, pending drafts are allowed',async()=>{
  const {nodes:n,images,posts,draw}=await setup()
  images[0].onload()
  n.plus.click()
  n.pan.click()
  draw(100,100,152,138)
  n.boxes.click()
  draw(70,70,140,140)
  n.pending.click()
  n.save.click()
  assert.deepEqual(posts[0].body.record,{status:'pending',boxes:[[300,200,400,300]],ignore:[]})
})
