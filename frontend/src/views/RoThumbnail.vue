<script setup lang="ts">
import { ref } from "vue";
import type { Evidence } from "../requirements";

defineProps<{id:string; evidence:Evidence}>();
const emit = defineEmits<{loaded:[ok:boolean]}>();
const dialog = ref<HTMLDialogElement>();
const large = ref<HTMLDivElement>();
const enlarged = ref(false);
const failed = ref(false);
function expand() {
  enlarged.value = true;
  dialog.value?.showModal();
}
function report(ok:boolean) {
  failed.value = !ok;
  emit("loaded",ok);
}
</script>

<template>
  <Teleport :to="large || 'body'" :disabled="!enlarged">
  <button type="button" class="preview" aria-label="放大缩略图" @click="enlarged ? dialog?.close() : expand()">
    <img loading="lazy" :src="'/api/centers/ro-images/'+id" alt="前视缩略图"
      :width="evidence.width" :height="evidence.height" @load="report(true)" @error="report(false)"/>
    <svg :viewBox="'0 0 '+evidence.width+' '+evidence.height" preserveAspectRatio="none">
      <rect v-for="({box,usable},i) in evidence.boxes" :key="i" :x="box[0]" :y="box[1]"
        :width="box[2]-box[0]" :height="box[3]-box[1]" :stroke="usable?'#38ffb5':'#ffcc40'"
        fill="none" stroke-width="2" vector-effect="non-scaling-stroke"/>
    </svg>
  </button>
  </Teleport>
  <span role="alert" v-if="failed">缩略图缺失或校验失败，禁止批准。请刷新详情。</span>
  <dialog ref="dialog" @close="enlarged=false" @click.self="dialog?.close()">
    <button class="btn secondary" @click="dialog?.close()">关闭放大</button>
    <a class="btn secondary" target="_blank" rel="noopener noreferrer"
       :href="'http://10.2.248.34:8010/api/frame-screen?id=890de4a3a0d44535826c9caf53492da4&image='+encodeURIComponent(evidence.image_sha256)">查看原图（需内网）</a>
    缩略图 · 原图 {{ evidence.width }} × {{ evidence.height }} · 绿色框可仿真，黄色框未关联
    <div ref="large" class="large"></div>
    <div v-for="(hit,i) in evidence.boxes" :key="i">
      框 {{ i+1 }} · {{ hit.box.join(', ') }} · {{ hit.score.toFixed(3) }} · {{ hit.usable ? '可仿真' : '未关联' }}
    </div>
  </dialog>
</template>

<style scoped>
.preview { display:block; position:relative; width:100%; background:#15191e; padding:0; border:0; cursor:zoom-in; }
img { display:block; width:100%; height:auto; }
svg { position:absolute; inset:0; width:100%; height:100%; }
dialog { background:var(--panel, #202631); color:var(--text); max-width:94vw; border:1px solid var(--border); }
dialog::backdrop { background:#000b; }
.large { width:min(85vw,125vh); margin:12px auto; }
[role=alert] { color:var(--danger); }
</style>
