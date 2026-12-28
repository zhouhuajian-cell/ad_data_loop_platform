// Shared by the page and the country routing regression suite.
function countryHints(path, countries, aliases) {
 const found=new Set(), parts=path.trim().split(/[\\/]+/)
 const names=new Map(Object.entries(aliases).map(([k,v])=>[k.toLowerCase(),v]))
 for(const [key,c] of Object.entries(countries)){
  for(const label of [c[0],c[2]]) if(label)names.set(label.toLowerCase(),key)
 }
 parts.forEach((word,i)=>{
  const cc=word.toUpperCase(),parent=(parts[i-1]||'').toLowerCase()
  if(names.has(word.toLowerCase()))found.add(names.get(word.toLowerCase()))
  else if(Object.hasOwn(countries,cc)&&(word===cc||['europe','asia','africa','oceania','america','overseas','country','countries'].includes(parent)))found.add(cc)
 })
 return [...found]
}
function materialEntry(lib,code){
 const exact=lib.find(x=>x.country===code)
 if(exact)return exact
 const choices=lib.filter(x=>!/备份|废弃|停用/.test(x.country)&&new RegExp('^'+code+'(?:_[\\u3400-\\u9fff].*)?$','i').test(x.country))
 return choices.length===1?choices[0]:null
}
function evaluateFrames(samples,cut){
 const yes=samples.filter(x=>x.positive).length
 const measure=k=>{
  let tp=0,fp=0
  for(const v of samples)if(v.score>=k){if(v.positive)tp++;else fp++}
  return {cut:k,tp,fp,precision:tp+fp?tp/(tp+fp):null,recall:yes?tp/yes:null}
 }
 let best=null
 for(let i=1;i<100;i++){
  const v=measure(i/100)
  if(v.tp&&100*v.tp>=95*(v.tp+v.fp)&&(!best||v.tp>best.tp||v.tp===best.tp&&v.fp<best.fp))best=v
 }
 return {yes,negative:samples.length-yes,current:measure(cut),best}
}
