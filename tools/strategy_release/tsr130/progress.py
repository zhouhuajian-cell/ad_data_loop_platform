from pathlib import Path
import hashlib,sys
root=Path('/opt/ue5_synth/dashboard/v2')
entry=root/'index.html'
old='TaskCenter-Pipeline-01b3a4b0665a13.js'
s=Path(old).read_text()
assert s==(root/'assets'/old).read_text()
def change(a,b):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,b)
change('const finished=new Set();','const finished=new Set(),samples=new Map();')
change('const p=await res.json();\n          if(p.published)', '''const p=await res.json();
          const now=Date.now(),last=samples.get(t.job);
          let rate=last?.rate||"";
          if(!last||p.done<last.done){samples.set(t.job,{now,done:p.done,rate:""})}
          else if(now-last.now>=14000){
            rate=p.done>last.done?" · 近段分类 "+((p.done-last.done)*1000/(now-last.now)).toFixed(2)+" 帧/秒":"";
            samples.set(t.job,{now,done:p.done,rate})
          }
          if(p.published)''')
change('title:"自动分类 "+p.done+" / "+p.total+" 帧"', 'title:"自动分类 "+p.done+" / "+p.total+" 帧"+rate')
change('function registryPolicy(task) {','function registryPolicy(task,run) {')
change('s.classification_status==="published"?"已分类":"待分类"','s.classification_status==="published"?"已分类":run?.label||"待分类"')
change('o(registryPolicy(r.value))','o(registryPolicy(r.value,classRun.value[r.value.job]))')
change('pipelineSpeed(r.value,ve.value[r.value.job])','pipelineSpeed(r.value,ve.value[r.value.job],classRun.value[r.value.job])')
change('function pipelineSpeed(task,fallback){','function pipelineSpeed(task,fallback,run){')
change('words.push("平均 "+avg','words.push("扫描平均 "+avg')
change(' return words.join(" · ")',' if(run?.title)words.push(run.title);return words.join(" · ")')
name='TaskCenter-Progress-'+hashlib.sha256(s.encode()).hexdigest()[:14]+'.js'
Path('speed.mjs').write_text(s)
assert Path('entry.html').read_bytes()==entry.read_bytes()
if 'publish' in sys.argv:
 assert sys.argv[-1]==hashlib.sha256(s.encode()).hexdigest()
 (root/'assets'/name).write_text(s)
 nextpage=entry.read_bytes().replace(old.encode(),name.encode())
 assert nextpage!=entry.read_bytes()
 tmp=root/'.progress-stage'
 assert not tmp.exists()
 tmp.write_bytes(nextpage);tmp.replace(entry)
 Path('entry.html').write_bytes(nextpage)
print(name)
