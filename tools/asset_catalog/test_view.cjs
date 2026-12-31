const fs=require('fs'),vm=require('vm'),assert=require('assert'),fields={},doc={getElementById:id=>fields[id]??={value:'',innerHTML:'',append(){}},querySelectorAll:()=>[],createElement:()=>({})},context={document:doc}
const script=fs.readFileSync(process.argv[2],'utf8').split('<script>')[1].split('</script>')[0]
vm.runInNewContext(script,context)
assert(fields.list.innerHTML.includes('20260916'));fields.country.value='RO';fields.country.onchange();assert(!fields.list.innerHTML.includes('20260902'))
for(let i=1;i<5;i++){context.show(i);assert(fields.body.innerHTML.includes('<table>'))}
console.log(fields.asof.textContent)
