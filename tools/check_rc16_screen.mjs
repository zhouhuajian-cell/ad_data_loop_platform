import {readFileSync} from "node:fs";
import assert from "node:assert/strict";
import vm from "node:vm";
const src=readFileSync(process.argv[2],"utf8");
const helper=src.slice(src.indexOf("const semStatus=f(null)"),src.indexOf("function ut(t){a.value=t,"));
const ref=value=>({value});
const job={id:"a".repeat(32),created:1798596206,matched:12,config:{tsr_route:{}},state:"review"};
let updates=0;
const context=vm.createContext({
  f:ref, a:ref(job), document:{hidden:false}, W:ref(false),oe:ref(false),Xe:null,
  K:ref(-1),c:ref(false),ne:ref(1),AbortSignal,
  fetch:async()=>({ok:true,json:async()=>({version:"rc16sem-lite-v1",done:5,total:12})}),
  ue:async id=>{assert.equal(id,job.id);updates++}
});
vm.runInContext(helper,context);
await context.semUpdate();
assert.match(context.semText(job),/5 .*12/);
assert.equal(updates,0);
context.fetch=async()=>({ok:true,json:async()=>({published:true})});
context.K.value=1;
await context.semUpdate();
assert.equal(updates,0);
context.K.value=-1;
await context.semUpdate();
assert.equal(updates,1);
job.fine35={completed:true};
await context.semUpdate();
assert.equal(updates,1);
console.log("PASS progress, review guard, auto refresh, stop");
