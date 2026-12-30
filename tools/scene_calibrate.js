"use strict";
const metrics=(rows,predict)=>{
  let tp=0,fp=0,fn=0,tn=0;
  for(const row of rows){
    if(predict(row)){if(row.positive)tp++;else fp++}
    else if(row.positive)fn++;else tn++;
  }
  return {tp,fp,fn,tn,p:tp+fp?tp/(tp+fp):null,r:tp+fn?tp/(tp+fn):null};
};
const pct=x=>x==null?"—":(100*x).toFixed(1)+"%";
const validSet=(rows,n)=>rows.filter(x=>x.positive).length>=n&&rows.filter(x=>!x.positive).length>=n;
const safe=(a,b)=>a.p!=null&&b.p!=null&&a.r!=null&&b.r!=null&&a.p>=b.p&&a.r>=b.r;
function calibrate(rows){
  // A source video stays in one partition across categories.
  const usable=rows.filter(x=>x.reviewed&&x.agree&&!x.skipped&&Number.isFinite(x.score));
  const train=usable.filter(x=>parseInt(x.group.slice(0,4),16)%3!==0);
  const hold=usable.filter(x=>parseInt(x.group.slice(0,4),16)%3===0);
  const info={train:train.length,hold:hold.length,threshold:null,state:"人工正负例不足"};
  if(!validSet(train,4)||!validSet(hold,2))return info;
  const original=metrics(train,x=>x.new);
  let best=original;
  for(const t of [.45,.5,.55,.6,.65,.7,.75,.8,.85,.9]){
    const m=metrics(train,x=>x.new&&x.score>=t);
    if(safe(m,best)&&m.p>best.p){best=m;info.threshold=t}
  }
  if(info.threshold===null)return {...info,state:"保持原门限"};
  const control=metrics(hold,x=>x.new);
  const test=metrics(hold,x=>x.new&&x.score>=info.threshold);
  if(!safe(test,control))return {...info,threshold:null,state:"留出验证未通过"};
  return {...info,state:"仅评测页生效",control,test};
}
function report(rows,answers){
  const labeled=rows.filter(x=>["yes","no"].includes(answers[x.key]))
    .map(x=>({...x,positive:answers[x.key]==="yes"}));
  const fit=calibrate(labeled);
  const adjusted=x=>x.new&&(fit.threshold===null||x.score>=fit.threshold);
  return {fit,n:labeled.length,base:metrics(labeled,x=>x.old),trial:metrics(labeled,x=>x.new),
    adjusted:metrics(labeled,adjusted),rank:[...rows].sort((a,b)=>Number(adjusted(b))-Number(adjusted(a))||(b.score||0)-(a.score||0))};
}
