from pathlib import Path
import sys,json,hashlib,shutil
T=Path('/opt/ue5_synth/tools')
web=T.parent/'dashboard/v2'
A=web/'assets'
src=T/'frame_screen.py'
def sha(b):return hashlib.sha256(b).hexdigest()
def once(s,a,b):
 assert s.count(a)==1,a
 return s.replace(a,b)
def speed_patch(s):
    return once(s,'phase=phase,unreadable=s["unreadable"],fps=s.get("fps"),','phase=phase,unreadable=s["unreadable"],fps=s.get("fps"),\n                    cache_hits=s.get("cache_hits"),cache_misses=s.get("cache_misses"),')
def view_patch(s):
    s=once(s,'r.value.screen.fps?(l(),','r.value.screen?(l(),')
    s=once(s,'o(h(bn)(ve.value[r.value.job]||r.value.screen,r.value.done,r.value.state==="running"))','o(pipelineSpeed(r.value,ve.value[r.value.job]))')
    return s+'\n'+Path('speed.js').read_text()

def patch(s):
 s=speed_patch(s)
 s=once(s,'def _strategy_release(config):','''# Append a release here only when the deployed pipeline changes.
# (effective Unix time, detector contract, semantic version, overall version)
_TSR_PIPELINES = (
    (1798703272, 'rc10m-front-v1-4178ea42ca6b-acb72cb22996+qc3-075-b2',
     'semantic35-1.0.0-rc.3', 'v1.3.0'),
)


def _strategy_release(config, runtime=None, created=0, has_overlay=False):''')
 return once(once(s,'    return dict(strategy_name=item[0], strategy_version=item[1])','''    result = dict(strategy_name=item[0], strategy_version=item[1])
    if not route or not runtime:
        return result
    for since, detector, semantic, overall in reversed(_TSR_PIPELINES):
        if policy != detector:
            continue
        if has_overlay:
            if not runtime.endswith((" + " + semantic, " + " + semantic + "-full")):
                continue
            model = runtime.rsplit(" + ", 1)[-1]
        elif float(created or 0) >= since:
            model = semantic
        else:
            continue
        result.update(strategy_version=overall, detector_version=item[1],
                      semantic_version=model, classification_status="published" if has_overlay else "planned")
        break
    return result'''),'**_strategy_release(c),','**_strategy_release(c,runtime,s["created"],(path.parent/"fine35-2.sqlite3").is_file()),')
def read(f,h):
 b=f.read_bytes();assert sha(b)==h,f
 return b.decode()
def emit(prefix,s):
 n=prefix+'-'+sha(s.encode())[:14]+'.js';Path(n).write_text(s);return n
if __name__=='__main__':
 if 'local' in sys.argv:
  f=Path('tools/frame_screen.py');f.write_text(patch(f.read_text(encoding='utf8')),encoding='utf8');sys.exit()
 s=patch(read(src,'068d6cb7212cec26ab212193fc236b2a42d7d711f17c78bbb61198c8a873b257'))
 compile(s,'frame_screen.py','exec');Path('frame_screen.py').write_text(s)
 entry=read(web/'index.html','6063ded7838527b0b008d87828c37773b92ff741619ab6e1f333bf67cdcb79d5')
 t='TaskCenter-SemVer-0fecffa2e1d349.js';c='Catalog-SemVer-8d2e6660362d89.js';w='Warehouse-SemVer-cf88f293cca880.js'
 js=read(A/t,'0fecffa2e1d349ba1d994ea7944da3434a0e0dbf235f44db38f7b7c2b9197191')
 js=once(js,'const info=[s.runtime_version || s.policy,s.router];','''const info=[s.semantic_version?"RC10M b2 + QC3 · "+s.detector_version:s.runtime_version || s.policy,s.router];
  if(s.semantic_version)info.push("语义分类 "+s.semantic_version+" · Other 二次分类 RC3 · "+(s.classification_status==="published"?"已分类":"待分类"));''')
 js=once(js,'s("dt",null,"检测策略",-1)','s("dt",null,"策略明细",-1)')
 task=emit('TaskCenter-Pipeline',view_patch(js))
 js=read(A/c,'8d2e6660362d89a3fe08a102e93a64aa28cdf8340ec40d77703819a1f2426886')
 js=once(js,'每套策略独立编号。任务参数、地区和后续模型复核不改变策略版本。','标牌挖掘使用整体版本，包含检测、语义分类和 Other 二次分类。地区、阈值和重复运行不升版。')
 js=once(js,'策略|版本|策略标识|附加路由",[["标牌挖掘"','策略|版本|策略标识|分类模型或附加路由",[["标牌挖掘","v1.3.0","RC10M b2 + QC3 · 检测 v1.2.0","Semantic35 1.0.0-rc.3 · Other 二次分类 RC3"],["标牌挖掘"')
 cat=emit('Catalog-Pipeline',js)
 warehouse=emit('Warehouse-Pipeline',once(read(A/w,'cf88f293cca880f82d2721cbbdf6e3ffb0483db04240eaa1e2e057e4575ab0ba'),c,cat))
 Path('files.json').write_text(json.dumps([task,cat,warehouse]))
 Path('entry.html').write_text(once(once(entry,t,task),w,warehouse))
 print(task,cat,warehouse)
