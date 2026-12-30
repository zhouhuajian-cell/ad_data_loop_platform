const fs=require("node:fs"),assert=require("node:assert/strict"),vm=require("node:vm");
const context={};
vm.runInNewContext(fs.readFileSync("tools/scene_calibrate.js","utf8"),context);
const rows=[],answers={};
for (const [group,n] of [["0001",4],["0003",2]]) {
 for(let i=0;i<n*2;i++){
  let key=group+"-"+i;
  rows.push({key,group,old:true,new:true,reviewed:true,agree:true,score:i<n?.88:.41});
  answers[key]=i<n?"yes":"no";
 }
}
assert.equal(context.report(rows,{}).fit.threshold,null);
let out=context.report(rows,answers);
assert.equal(out.fit.threshold,.45);
assert.equal(out.adjusted.p,1);
assert.equal(out.adjusted.r,1);
rows[8].score=.4;
assert.equal(context.report(rows,answers).fit.threshold,null);
answers[rows[8].key]="maybe";
assert.equal(context.report(rows,answers).n,11);
assert.equal(context.report(rows,answers).fit.threshold,null);
console.log("calibration safeguards OK");
