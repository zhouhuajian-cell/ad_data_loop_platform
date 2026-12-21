<script setup lang="ts">
import {computed,ref,watch,defineAsyncComponent} from "vue";
import {useRoute,useRouter} from "vue-router";
const ClipFlow=defineAsyncComponent(()=>import("./ClipFlow.vue"));
const FrameScreen=defineAsyncComponent(()=>import("./FrameScreen.vue"));
const router=useRouter(),route=useRoute();
const special=computed(()=>route.query.tab==="objects");
const mode=computed(()=>route.query.mode==="object"?"object":"image");
const projects=ref<any[]>([]);
const projectError=ref(false);
watch(special,async enabled=>{
  if(!enabled || projects.value.length)return;
  try{
    const r=await fetch("/api/mining/projects");
    if(!r.ok)throw Error();
    projects.value=(await r.json()).projects.filter((p:any)=>p.asset_count>0&&!/^E2E_SI_/i.test(p.name));
    projectError.value=false;
  }catch{projectError.value=true;}
},{immediate:true});
function sendSelection(project: string, ids: string[]) {
  sessionStorage.setItem("warehouse-clip-selection", JSON.stringify({project, ids}));
  router.push({path:"/workbench/prepare", query:{selection:"warehouse"}});
}
</script>
<template>
  <div class="page">
    <div class="page-head">
      <div class="head-actions">
        <h1>数据清洗</h1>
        <div class="tabs">
          <button :class="{active:!special}" @click="special && router.push('/cleaning')">场景清洗</button>
          <button :class="{active:special}" @click="!special && router.push('/cleaning?tab=objects')">特殊物体清洗</button>
        </div>
      <div v-if="special" class="tabs">
        <button :class="{active:mode==='image'}" @click="router.replace('/cleaning?tab=objects')">以图搜图</button>
        <button :class="{active:mode==='object'}" @click="router.replace('/cleaning?tab=objects&mode=object')">按物体筛帧</button>
      </div>
      </div>
    </div>
    <ClipFlow v-if="!special" :key="route.fullPath" @pool="sendSelection"/>
    <template v-else>
      <div v-if="projectError">项目读取失败，仍可指定源数据路径</div>
      <FrameScreen :key="mode" :mode="mode" :projects="projects"/>
    </template>
  </div>
</template>
