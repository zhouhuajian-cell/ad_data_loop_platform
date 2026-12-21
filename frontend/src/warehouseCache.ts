// Session-local snapshots. Never share a project or filter response under another key.
const saved = new Map<string,{time:number,data:any}>();
const pending = new Map<string,Promise<any>>();
export let lastProject = "";
export function rememberProject(name:string) { lastProject=name; }
export const dimsUrl=(project:string,scope="accepted") =>
  "/api/clip-flow?all_dims=1&scope="+encodeURIComponent(scope)+(project?"&project="+encodeURIComponent(project):"");
export const projects="/api/mining/projects", pools="/api/mining/pools";
export async function snapshot(key:string, apply:(data:any)=>void, force=false) {
  const prev=saved.get(key);
  if(prev && Date.now()-prev.time<300000){
    apply(prev.data);
    if(!force && Date.now()-prev.time<20000)return;
  }
  let request=pending.get(key);
  if(!request){
    request=fetch(key,{signal:AbortSignal.timeout(20000)}).then(async r=>{
      const data=await r.json();
      if(!r.ok || data.ok===false)throw new Error(data.error||"加载失败");
      const entry={time:Date.now(),data};
      saved.set(key,entry);
      if(data.project && key===dimsUrl(""))saved.set(dimsUrl(data.project),entry);
      while(saved.size>32)saved.delete(saved.keys().next().value!);
      return data;
    }).finally(()=>pending.delete(key));
    pending.set(key,request);
  }
  apply(await request);
}
export function warmWarehouse(){
  for(const key of [projects,pools,dimsUrl(lastProject)])
    void snapshot(key,()=>{}).catch(()=>{});
}
