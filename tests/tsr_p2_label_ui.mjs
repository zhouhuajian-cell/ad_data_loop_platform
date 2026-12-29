import assert from 'node:assert/strict'
import {createRequire} from 'node:module'
import {mkdtempSync, mkdirSync, writeFileSync, readFileSync, rmSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {pathToFileURL} from 'node:url'

const {chromium}=createRequire(import.meta.url)('playwright-core')
const template=readFileSync(new URL('../tools/tsr_p2_label/index.html',import.meta.url),'utf8')
const taxonomy=JSON.parse(readFileSync(new URL('../configs/tsr/taxonomy_35.json',import.meta.url)))
const token='__TSR_P2_INPUT__'
assert.equal(template.split(token).length,2)
const frames=[1,2,3,4].map(i=>({
  frame_id:String(i).repeat(64),source_job:'fixture',camera:'test',timestamp_ms:i,
  width:i===4?801:800,height:500,path_sha256:'a'.repeat(64)
}))
const browser=await chromium.launch({channel:process.env.CHANNEL||'msedge',args:['--disable-background-networking']})
const dir=mkdtempSync(join(tmpdir(),'tsr-p2-'))
try{
  const page=await browser.newPage({offline:true})
  page.setDefaultTimeout(4000)
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push(r.url())})
  mkdirSync(join(dir,'images'))
  const jpeg=await page.screenshot({type:'jpeg',clip:{x:0,y:0,width:800,height:500}})
  for(const i of [0,1,3])writeFileSync(join(dir,'images',frames[i].frame_id+'.jpg'),jpeg)
  const load=async dataset=>{
    const file=join(dir,dataset+'.html')
    writeFileSync(file,template.replace(token,()=>JSON.stringify({frames,taxonomy,dataset})))
    await page.goto(pathToFileURL(file).href)
    await ready()
  }
  const ready=()=>page.waitForSelector('#draw:enabled')
  const click=id=>page.click('#'+id)
  const state=async s=>assert.equal(await page.textContent('#state'),s)
  const download=async id=>{
    const [d]=await Promise.all([page.waitForEvent('download'),click(id)])
    return JSON.parse(readFileSync(await d.path()))
  }
  await load('A')
  await click('finish')
  await state('待标')
  const rect=await page.locator('canvas').boundingBox()
  const drag=async(x,y,u,v,button='left')=>{
    await page.mouse.move(rect.x+x,rect.y+y)
    await page.mouse.down({button})
    await page.mouse.move(rect.x+u,rect.y+v,{steps:3})
    await page.mouse.up({button})
  }
  await click('plus')
  await drag(200,200,230,230,'right')
  await drag(200,200,300,300)
  await page.fill('#sign','fixture')
  await page.selectOption('#category','Other')
  await click('finish')
  await state('待标')
  await page.selectOption('#category','max_speed')
  await click('finish')
  await state('待标')
  await page.fill('#speed','50')
  await click('move')
  const before=(await download('backup')).rows[0].boxes[0].bbox
  await drag(300,300,320,320)
  const after=(await download('backup')).rows[0].boxes[0].bbox
  assert.ok(after[2]>before[2]&&after[3]>before[3])
  await click('draw')
  await drag(400,300,450,350)
  await page.selectOption('#category','non_speed')
  await click('finish')
  await state('已标全')
  await click('del')
  await state('待标')
  await click('undo')
  await click('finish')
  await click('next')
  await ready()
  await click('doubt')
  assert.equal((await download('export')).length,1)
  await page.reload()
  await ready()
  await state('存疑')
  await page.fill('#sign','second')
  await click('finish')
  await state('确认空帧')
  const draft=await download('backup')
  const restore=async()=>{
    const dialog=page.waitForEvent('dialog')
    await page.setInputFiles('#file',{name:'draft.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(draft))})
    const d=await dialog
    await d.accept()
    return d.type()
  }
  await click('pending')
  assert.equal(await restore(),'confirm')
  await ready()
  const result=await download('export')
  const objects=result[0].objects
  assert.deepEqual(objects.map(o=>o.category),['speed_limit_50','non_speed'])
  for(const {bbox:[x,y,u,v]} of objects)assert.ok(x>=0&&x<u&&u<=800&&y>=0&&y<v&&v<=500)
  assert.deepEqual(result,[0,1].map(i=>({...frames[i],origin:'human_original_tsr',complete:true,
    review_id:i?'second':'fixture',objects:i?[]:objects.map(({category,bbox})=>({category,bbox}))})))
  await click('next')
  await page.waitForSelector('#msg:text("缺失")')
  await click('next')
  await page.waitForSelector('#msg:text("尺寸不符")')
  assert.ok(await page.isDisabled('#finish'))
  await load('B')
  assert.equal(await restore(),'alert')
  assert.ok(await page.isDisabled('#export'))
  assert.deepEqual(errors,[])
  console.log('TSR P2 offline UI passed')
}finally{
  await browser.close()
  rmSync(dir,{recursive:true,force:true})
}
