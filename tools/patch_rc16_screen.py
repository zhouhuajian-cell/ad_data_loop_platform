"""Apply a narrow, reproducible patch to the deployed 8010 Vue chunk (not the older repo build)."""
import hashlib
import sys
from pathlib import Path

source, dest, since = sys.argv[1:]
raw = Path(source).read_bytes()
if hashlib.sha256(raw).hexdigest() != "95353419b0b94acb0f2e1208289766d08d5f6db6b65a7ec62277c2f0026a08ef":
    raise ValueError("unexpected FrameScreen release")
text = raw.decode()


def replace(old, new):
    global text
    if text.count(old) != 1:
        raise ValueError(old)
    text = text.replace(old, new)


helper = """
const semStatus=f(null);
let semBusy=false;
function semPending(job) {
  return job?.config?.tsr_route && job.created >= SINCE &&
    ["review","ready"].includes(job.state) && job.matched>0 && !job.fine35;
}
async function semUpdate(){
  const job=a.value;
  if(semBusy || !semPending(job) || document.hidden || W.value || oe.value ||
     Xe || K.value>=0 || c.value || !/^[a-f0-9]{32}$/.test(job.id))return;
  semBusy=true;
  try{
    const response=await fetch("/static/rc16/"+job.id+".json",{cache:"no-store",signal:AbortSignal.timeout(8000)});
    const status=response.ok ? await response.json() : {};
    if(job!==a.value || Xe || K.value>=0 || c.value)return;
    semStatus.value={...status,id:job.id};
    if(status.published || !response.ok)await ue(job.id,ne.value,-1,job.filter_label||"",true);
  }catch(error){console.warn("TSR progress",error)}
  finally{semBusy=false}
}
function semText(job){
  const data=semStatus.value;
  if(data?.id!==job.id || !data.total && !data.retries)return "35 类语义 · 等待自动分类";
  if(data.retries)return "35 类语义 · 失败 "+data.retries+" 次，等待自动重试";
  return data.version+" · 分类中 "+data.done+" / "+data.total+" 张";
}
""".replace("SINCE", str(float(since)))
replace("function ut(t){a.value=t,", helper+"function ut(t){a.value=t,")
replace("Wt=window.setInterval(()=>{var t,e;", "Wt=window.setInterval(()=>{var t,e;void semUpdate();")
replace('a.value.fine35?(n(),s("div",vu,', 'semPending(a.value)?(n(),s("div",{key:"sem-progress"},o(semText(a.value)),1)):a.value.fine35?(n(),s("div",vu,')
replace('"通用 35 类 · "+o(a.value.fine35.completed', '"通用 35 类 · "+o(a.value.fine35.version)+" · "+o(a.value.fine35.completed')
Path(dest).write_bytes(text.encode())
