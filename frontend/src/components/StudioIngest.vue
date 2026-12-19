<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from "vue";

const props = defineProps<{ review?: boolean }>();
const emit = defineEmits<{ (e: "published"): void; (e: "show-review"): void; (e: "show-ingest"): void }>();
const busy = ref("");
const method = ref<"model" | "image" | "flat" | "blend">("model");
const methods = [
  {key:"model", label:"GLB 导入 / 校正"},
  {key:"image", label:"图片生成 3D"},
  {key:"flat", label:"二维标牌与标线"},
  {key:"blend", label:"BlendKit 素材"},
] as const;
const imageOriginal = ref("");
let imageOriginalUrl = "";

const message = ref("");
const error = ref("");
const task = ref("");
const version = ref("");
const preview = ref<any>(null);
const rawModelUrl = ref("");
const modelUrl = ref("");
const modelError = ref("");
const viewerModuleError = ref("");
const viewerContainer = ref<HTMLElement | null>(null);
let localModelUrl = "";
function setModelUrl(url: string, local = false) {
  if (localModelUrl) URL.revokeObjectURL(localModelUrl);
  localModelUrl = local ? url : "";
  rawModelUrl.value = url; modelUrl.value = url; modelError.value = "";
}
const modelClass = ref("car");
const dimensionMode = ref("proportional");
const axis = ref("x");
const size = ref(4.5);
const dimensions = ref([4.5, 1.8, 1.5]);
const yaw = ref(0);
const displayName = ref("");
const source = ref("");
const license = ref("");
const fixedPose = ref(false);
const imageFile = ref<File | null>(null);
const imagePreview = ref("");
const imageTask = ref(localStorage.getItem("studio-image3d-task") || localStorage.getItem("psim.studio.image3d.task") || "");
const imageStatus = ref<any>(null);
const usePreprocess = ref(false);
const module2d = ref<"tsr" | "gnd">("tsr");
const task2d = ref("");
const inspect2d = ref<any>(null);
const country = ref("FI");
const name2d = ref("");
const length2d = ref(1);
const width2d = ref(0.15);
const searchText = ref("");
const blendType = ref<"model" | "material" | "hdr">("model");
const searchPage = ref(1);
const searchNext = ref(false);
const freeOnly = ref(true);
const searchItems = ref<any[]>([]);
const blendTasks = ref<any[]>([]);
const blendConfigured = ref<boolean | null>(null);
const classes = ["car", "suv", "pickup", "van", "truck", "bus", "tricycle", "motorcycle", "bicycle", "rickshaw", "low_speed_ev", "scooter", "skateboard", "pedestrian", "rider", "child", "camel", "kangaroo", "animal", "cone", "barrier"];
const orientationIssue = computed(() => {
  const lwh=preview.value?.meta?.lwh;
  return Array.isArray(lwh) && ["car","suv","pickup","van","truck","bus","motorcycle","bicycle"].includes(modelClass.value)
    && Number(lwh[1]) > Number(lwh[0])*1.2;
});
watch([modelClass, dimensionMode, axis, size, dimensions, yaw, source, license], () => { version.value = ""; preview.value = null; modelUrl.value = rawModelUrl.value; }, { deep: true });

async function api(url: string, options?: RequestInit) {
  const r = await fetch(url, options);
  const d = await r.json();
  if (!r.ok || d.ok === false) throw new Error(d.error || `请求失败 (${r.status})`);
  return d;
}
function json(body: unknown): RequestInit {
  return { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
}
async function run(key: string, fn: () => Promise<void>) {
  if (busy.value) return;
  busy.value = key; error.value = ""; message.value = "";
  try { await fn(); } catch (e) { error.value = String((e as Error).message || e); }
  finally { busy.value = ""; }
}
function chooseFile(event: Event): File | null {
  return (event.target as HTMLInputElement).files?.[0] || null;
}
async function uploadModel(file: Blob) {
  const d = await api("/api/studio/v2/upload", { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: file });
  task.value = d.task; version.value = ""; preview.value = null;
  method.value = "model";
  setModelUrl(URL.createObjectURL(file), true);
  message.value = "模型已上传，请设置类别与尺寸并生成预览。";
}
async function selectModel(event: Event) {
  const file = chooseFile(event); if (!file) return;
  await run("upload", () => uploadModel(file));
  (event.target as HTMLInputElement).value = "";
}
async function dropModel(event: DragEvent) {
  const file = event.dataTransfer?.files?.[0];
  if (!file || busy.value) return;
  if (!file.name.toLowerCase().endsWith(".glb")) { error.value = "请选择 GLB 模型文件。"; return; }
  await run("upload", () => uploadModel(file));
}
async function startEdit(uid: string) {
  await run("edit", async () => {
    const d = await api("/api/studio/v2/edit-asset", json({ uid }));
    task.value = d.task; version.value = ""; preview.value = null;
    method.value = "model";
    setModelUrl(`/api/studio/v2/model?task=${encodeURIComponent(d.task)}&version=source`);
    modelClass.value = d.cls || "car"; yaw.value = Number(d.yaw) || 0;
    if (Array.isArray(d.lwh) && d.lwh.length === 3) { dimensions.value = d.lwh.map(Number); size.value = Number(d.lwh[0]); }
    source.value = d.source || ""; license.value = d.license || "";
    message.value = "已载入原始模型，调整参数并重新预览。";
  });
}
defineExpose({ startEdit });
async function previewModel() {
  await run("preview", async () => {
    const params = () => ({ task: task.value, cls: modelClass.value, axis: axis.value, size: size.value, yaw: yaw.value, dimension_mode: dimensionMode.value, dimensions: [...dimensions.value], source: source.value, license: license.value });
    const snapshot = params();
    const d = await api("/api/studio/v2/preview", json(snapshot));
    if (JSON.stringify(params()) !== JSON.stringify(snapshot)) throw new Error("参数已变更，请重新生成预览。");
    version.value = d.version; preview.value = d; modelError.value = "";
    modelUrl.value = `/api/studio/v2/model?task=${encodeURIComponent(task.value)}&version=${encodeURIComponent(version.value)}`;
    message.value = "校正预览已生成，检查后可入库。";
  });
}
async function publishModel() {
  await run("publish", async () => {
    const d = await api("/api/studio/v2/publish", json({ task: task.value, version: version.value, display_name: displayName.value, fixed_pose: fixedPose.value }));
    message.value = `素材已入库 ${d.uid || d.asset?.uid || ""}`; version.value = ""; task.value = ""; preview.value = null; setModelUrl(""); emit("published");
  });
}
function setImage(event: Event) {
  imageFile.value = chooseFile(event);
  usePreprocess.value = false;
  imagePreview.value = "";
  if (imageOriginalUrl) URL.revokeObjectURL(imageOriginalUrl);
  imageOriginalUrl = imageFile.value ? URL.createObjectURL(imageFile.value) : "";
  imageOriginal.value = imageOriginalUrl;
}
async function preprocessImage() {
  if (!imageFile.value) return;
  await run("preprocess", async () => { const d = await api("/api/studio/v2/image3d-preprocess", { method: "POST", body: imageFile.value }); imagePreview.value = `data:image/png;base64,${d.png_base64}`; message.value = (d.preprocess?.warnings || []).join("；") || "预处理完成。"; });
}
async function generateImage() {
  if (!imageFile.value) return;
  await run("generate", async () => {
    const d = await api(`/api/studio/v2/image3d-submit?preprocess=${usePreprocess.value ? 1 : 0}`, { method: "POST", body: imageFile.value });
    imageTask.value = d.task; localStorage.setItem("studio-image3d-task", d.task); message.value = "任务已提交，可在此查看进度。"; await refreshImage();
  });
}
async function refreshImage() {
  if (!imageTask.value) return;
  try { imageStatus.value = await api(`/api/studio/v2/image3d-status?task=${encodeURIComponent(imageTask.value)}`); }
  catch (e) { error.value = String((e as Error).message || e); }
}
async function useGeneratedModel() {
  await run("generated", async () => {
    const r = await fetch(`/api/studio/v2/image3d-model?task=${encodeURIComponent(imageTask.value)}`);
    if (!r.ok) { const d = await r.json(); throw new Error(d.error || "模型读取失败"); }
    await uploadModel(await r.blob());
  });
}
async function upload2d(event: Event) {
  const file = chooseFile(event); if (!file) return;
  await run("2d-upload", async () => { const d = await api(`/api/studio/v2/2d-upload?module=${module2d.value}`, { method: "POST", body: file }); task2d.value = d.task; inspect2d.value = d; message.value = "图片已检查，请填写素材信息。"; });
  (event.target as HTMLInputElement).value = "";
}
async function publish2d() {
  await run("2d-publish", async () => { const d = await api("/api/studio/v2/2d-publish", json({ task: task2d.value, country: country.value, name: name2d.value, length_m: length2d.value, width_m: width2d.value, source: source.value, license: license.value })); message.value = `素材已入库 ${d.key || d.file || ""}`; task2d.value = ""; inspect2d.value = null; emit("published"); });
}
async function searchBlend(reset = false) {
  if (reset) searchPage.value = 1;
  await run("search", async () => { const q = new URLSearchParams({ q: searchText.value, type: blendType.value, page: String(searchPage.value), free: freeOnly.value ? "1" : "0" }); const d = await api(`/api/blendkit/search?${q}`); searchItems.value = d.items || []; searchNext.value = Boolean(d.has_next); message.value = `第 ${searchPage.value} 页，共 ${d.total || 0} 个结果。`; });
}
async function refreshBlend() {
  try { const d = await api("/api/blendkit/tasks"); blendTasks.value = d.items || []; blendConfigured.value = Boolean(d.configured); }
  catch (e) { error.value = String((e as Error).message || e); }
}
async function importBlend(id: string) {
  await run("blend-import", async () => { const d = await api("/api/blendkit/import", json({ asset_id: id })); message.value = d.reused ? "已找到下载记录。" : "已加入下载队列。"; await refreshBlend(); });
}
function useBlend(t: any) {
  task.value = t.studio_task; version.value = ""; preview.value = null;
  method.value = "model";
  setModelUrl(t.model_url || `/api/blendkit/model?task=${encodeURIComponent(t.task)}`);
  if (t.suggested_class && classes.includes(t.suggested_class)) modelClass.value = t.suggested_class;
  source.value = t.url || source.value; license.value = t.license || license.value;
  message.value = "已载入下载模型，请设置类别与尺寸并生成预览。";
}
const fullscreen = ref(false);
function syncFullscreen() {
  fullscreen.value = document.fullscreenElement === viewerContainer.value;
}
async function toggleFullscreen() {
  try {
    if (fullscreen.value) await document.exitFullscreen();
    else await viewerContainer.value?.requestFullscreen();
  } catch (e) {
    error.value = "全屏切换失败：" + String((e as Error).message || e);
  }
}
let timer: number | undefined;
onMounted(() => {
  document.addEventListener("fullscreenchange",syncFullscreen);
  const viewerModule = "/static/model-viewer.min.js";
  import(/* @vite-ignore */ viewerModule).catch(() => { viewerModuleError.value = "三维预览组件加载失败，请检查网络后刷新页面。"; });
  refreshImage(); refreshBlend(); timer = window.setInterval(() => { if (!document.hidden) { if (imageTask.value && !["completed", "failed"].includes(imageStatus.value?.state)) refreshImage(); refreshBlend(); } }, 5000);
});
onUnmounted(() => { document.removeEventListener("fullscreenchange",syncFullscreen); if (timer) window.clearInterval(timer); if (localModelUrl) URL.revokeObjectURL(localModelUrl); if (imageOriginalUrl) URL.revokeObjectURL(imageOriginalUrl); });
</script>

<template>
  <div class="studio-ingest">
    <div class="tabs studio-methods" aria-label="素材制作方式">
      <button v-for="item in methods" :key="item.key" type="button" :class="{active: !props.review && method === item.key}"
        :disabled="Boolean(busy)" @click="method=item.key; emit('show-ingest')">{{item.label}}</button>
      <button type="button" :class="{active:props.review}" :disabled="Boolean(busy)" @click="emit('show-review')">已入库素材</button>
    </div>
    <div v-show="!props.review" class="studio-work-content">
    <div v-if="error" class="alert-box danger" role="alert">{{ error }}</div>
    <div v-if="message" class="studio-status" role="status">{{ message }}</div>
    <section v-show="method==='model'" class="panel studio-panel">
      <h2>三维模型制作与入库</h2>
      <p class="muted">导入模型，校正尺寸及朝向，检查预览后入库。</p>
      <div class="studio-drop" @dragover.prevent @drop.prevent="dropModel">
        <label class="btn secondary" style="display:inline-flex;cursor:pointer">选择 GLB 文件<input type="file" accept=".glb,model/gltf-binary" hidden :disabled="Boolean(busy)" @change="selectModel" /></label>
        <span class="muted" style="margin-left:10px">也可拖入 GLB 文件</span>
        <span v-if="task" class="mono muted" :title="task" style="margin-left:10px">任务 {{ task.slice(0,8) }}</span>
      </div>
      <div v-if="modelUrl || task" ref="viewerContainer" class="studio-workspace" style="margin-top:14px">
        <div v-if="modelUrl" class="studio-viewer-pane">
          <div class="muted" style="margin-bottom:6px;display:flex;align-items:center;justify-content:space-between;gap:8px">
            <span>{{ version ? '校正后模型' : '原始模型' }} · 拖动旋转 / 滚轮缩放</span>
            <button type="button" class="btn sm secondary" @click="toggleFullscreen">{{fullscreen?"退出全屏":"全屏校正"}}</button>
          </div>
          <component :is="'model-viewer'" :src="modelUrl" class="studio-model-canvas" camera-controls touch-action="pan-y" shadow-intensity="1" exposure="1" camera-orbit="45deg 70deg auto" @error="modelError = '无法加载模型预览，可尝试生成校正预览后查看。'" @load="modelError = ''" />
          <div v-if="viewerModuleError || modelError" class="alert-box danger">{{ viewerModuleError || modelError }}</div>
        </div>
        <div v-if="task" class="studio-params-pane">
          <h3 class="studio-param-title">模型参数</h3>
          <div v-if="fullscreen && error" class="alert-box danger" role="alert">{{error}}</div>
          <div v-else-if="fullscreen && message" class="studio-status" role="status">{{message}}</div>
          <div class="studio-fields">
            <label>素材类别<select v-model="modelClass"><option v-for="c in classes" :key="c" :value="c">{{ c }}</option></select></label>
            <label>尺寸方式<select v-model="dimensionMode"><option value="proportional">等比例</option><option value="independent">分别设置长宽高</option></select></label>
            <label>朝向角度（度）<input v-model.number="yaw" type="number" /></label>
            <template v-if="dimensionMode === 'proportional'"><label>基准轴<select v-model="axis"><option value="x">长度 X</option><option value="y">宽度 Y</option><option value="z">高度 Z</option></select></label><label>基准尺寸（米）<input v-model.number="size" type="number" min="0.05" max="100" step="0.1" /></label></template>
            <template v-else><label v-for="(label, i) in ['长度 X（米）', '宽度 Y（米）', '高度 Z（米）']" :key="label">{{ label }}<input v-model.number="dimensions[i]" type="number" min="0.05" max="100" step="0.1" /></label></template>
            <label>显示名称（可选）<input v-model="displayName" /></label><label>素材来源（可选）<input v-model="source" /></label><label>授权信息（可选）<input v-model="license" /></label>
          </div>
          <div v-if="preview" class="studio-param-summary"><strong>校正尺寸</strong><span>{{preview.meta?.lwh?.map((n:number)=>Number(n).toFixed(2)).join(' × ')||'—'}} m</span></div>
          <div v-if="orientationIssue" class="studio-axis-warning" role="alert">
            长轴仍在 Y 方向，请旋转后重新生成校正预览。
            <button type="button" class="btn sm secondary" :disabled="Boolean(busy)" @click="yaw=Number(yaw)+90">旋转 +90°</button>
          </div>
          <div style="margin-top:12px;display:flex;gap:10px;align-items:center;flex-wrap:wrap"><label v-if="['pedestrian','child','rider'].includes(modelClass)"><input v-model="fixedPose" type="checkbox" /> 固定人体姿态</label><button class="btn secondary" :disabled="Boolean(busy)" @click="previewModel">{{ busy === 'preview' ? '生成预览中…' : '生成校正预览' }}</button><button class="btn" :disabled="Boolean(busy) || !version || orientationIssue" @click="publishModel">确认入库</button></div>
        </div>
      </div>
      <div v-if="preview" class="studio-preview"><img :src="preview.thumb_url" alt="模型校正预览" /><div><strong>校正预览</strong><p class="muted">长宽高 {{ preview.meta?.lwh?.map((n: number) => Number(n).toFixed(2)).join(' × ') || '见预览' }} 米</p><p v-if="preview.meta?.source_lwh" class="muted">原模型包围盒 {{ preview.meta.source_lwh.map((n: number) => Number(n).toFixed(2)).join(' × ') }}（源文件单位）</p><a :href="`/api/studio/v2/model?task=${encodeURIComponent(task)}&version=${encodeURIComponent(version)}`" target="_blank" rel="noopener">下载预览模型</a></div></div>
    </section>
    <section v-show="method==='image'" class="panel studio-panel">
      <h2>图片生成 3D</h2>
      <p class="muted">支持 PNG、JPG、WebP，短边至少 256 像素。默认使用原图生成，完成后校正并入库。</p>
      <input type="file" accept="image/png,image/jpeg,image/webp" @change="setImage" />
      <label style="margin-left:12px"><input v-model="usePreprocess" type="checkbox" /> 生成前预处理（可选）</label>
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px"><button class="btn secondary" :disabled="!imageFile || Boolean(busy)" @click="preprocessImage">预览预处理</button><button class="btn" :disabled="!imageFile || Boolean(busy)" @click="generateImage">{{ busy === 'generate' ? '提交中…' : '开始生成' }}</button></div>
      <div v-if="imageOriginal || imagePreview" class="studio-image-preview">
        <figure v-if="imageOriginal"><img :src="imageOriginal" alt="上传图片" /><figcaption>原始图片</figcaption></figure>
        <figure v-if="imagePreview"><img :src="imagePreview" alt="预处理结果" /><figcaption>预处理结果</figcaption></figure>
      </div>
      <div v-if="imageTask" class="studio-task"><span class="mono" :title="imageTask">任务 {{ imageTask.slice(0,8) }}</span><span>{{ imageStatus?.state || '查询中' }} {{ imageStatus?.stage || '' }} {{ imageStatus?.error || imageStatus?.message || '' }}</span><button v-if="imageStatus?.state === 'completed'" class="btn sm" :disabled="Boolean(busy)" @click="useGeneratedModel">载入模型并校正</button><button class="btn sm ghost" @click="refreshImage">刷新</button></div>
    </section>
    <section v-show="method==='flat'" class="panel studio-panel">
      <h2>二维标牌与标线导入</h2>
      <div class="studio-fields"><label>素材类型<select v-model="module2d" @change="task2d = ''; inspect2d = null"><option value="tsr">TSR 标牌</option><option value="gnd">GND 标线</option></select></label><label>选择图片<input type="file" accept=".png,.jpg,.jpeg,.webp,.svg" :disabled="Boolean(busy)" @change="upload2d" /></label><label>国家代码<input v-model="country" placeholder="FI" /></label><label>类别英文名<input v-model="name2d" placeholder="speed_limit_50" /></label><template v-if="module2d === 'gnd'"><label>实际长度（米）<input v-model.number="length2d" type="number" step="0.1" /></label><label>实际宽度（米）<input v-model.number="width2d" type="number" step="0.01" /></label></template></div>
      <div v-if="inspect2d" class="studio-preview"><img :src="inspect2d.thumb_url" alt="二维素材预览" /><span class="muted">{{ inspect2d.inspection?.width }} × {{ inspect2d.inspection?.height }}</span></div>
      <button class="btn" style="margin-top:12px" :disabled="!task2d || !name2d || Boolean(busy)" @click="publish2d">确认入库</button>
    </section>
    <section v-show="method==='blend'" class="panel studio-panel">
      <h2>BlendKit 素材检索</h2>
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center"><select v-model="blendType" aria-label="素材类型"><option value="model">三维模型</option><option value="material">PBR 材质</option><option value="hdr">HDRI 环境</option></select><input v-model="searchText" placeholder="搜索素材" @keyup.enter="searchBlend(true)" /><label><input v-model="freeOnly" type="checkbox" /> 仅免费</label><button class="btn secondary" :disabled="Boolean(busy)" @click="searchBlend(true)">搜索</button><span class="muted">{{ blendConfigured === null ? '' : blendConfigured ? '账户凭据已配置' : '未配置账户凭据' }}</span></div>
      <div v-if="searchItems.length" class="studio-results"><article v-for="item in searchItems" :key="item.id" class="studio-result"><img v-if="item.thumbnail" :src="item.thumbnail" :alt="item.name" loading="lazy" /><strong>{{ item.name }}</strong><small class="muted">{{ item.author }} · {{ item.license || '授权未提供' }}</small><button class="btn sm secondary" :disabled="Boolean(busy)" @click="importBlend(item.id)">下载到工坊</button><a :href="item.url" target="_blank" rel="noopener">查看来源</a></article></div>
      <div v-if="searchItems.length" style="display:flex;gap:8px;margin-top:10px"><button class="btn sm ghost" :disabled="searchPage <= 1 || Boolean(busy)" @click="searchPage--; searchBlend()">上一页</button><button class="btn sm ghost" :disabled="!searchNext || Boolean(busy)" @click="searchPage++; searchBlend()">下一页</button></div>
      <div v-if="blendTasks.length" style="margin-top:16px"><strong>下载任务</strong><div v-for="t in blendTasks" :key="t.task" class="studio-task"><span>{{ t.name || t.asset_id }}</span><span class="muted">{{ t.state }} {{ t.progress || 0 }}% {{ t.error || t.message || '' }}</span><button v-if="t.state === 'completed' && t.studio_task" class="btn sm secondary" @click="useBlend(t)">载入模型并校正</button><a v-if="t.state === 'completed'" :href="`/api/blendkit/source?task=${encodeURIComponent(t.task)}`">下载原始文件</a></div></div>
    </section>
    </div>
  </div>
</template>

<style>
.studio-ingest { display:grid; gap:14px; min-width:0; }
.studio-ingest .studio-work-content {display:grid;gap:12px;min-width:0;}
.studio-ingest .studio-status {color:#a4c9ff;font-size:13px;padding:7px 10px;border-left:3px solid #3b82f6;background:#172235;border-radius:4px;}
.studio-ingest .studio-param-title {margin:0 0 12px;font-size:14px;}
.studio-ingest .studio-axis-warning {display:flex;align-items:center;gap:8px;flex-wrap:wrap;color:#f6b85a;font-size:12px;margin-top:10px;}
.studio-ingest .studio-param-summary {display:flex;flex-wrap:wrap;gap:8px;justify-content:space-between;color:#a4c9ff;font-size:12px;margin-top:12px;}
.studio-ingest .studio-methods { width:fit-content; max-width:100%; flex-wrap:wrap; }
.studio-ingest .studio-panel { padding:20px; min-width:0; }
.studio-ingest .studio-panel h2 { margin:0 0 12px; }
.studio-ingest .studio-workspace {display:grid;grid-template-columns:minmax(0,1fr) minmax(220px,280px);gap:18px;align-items:start;}
.studio-ingest .studio-viewer-pane,.studio-ingest .studio-params-pane { min-width:0; }
.studio-ingest .studio-model-canvas {height:clamp(360px,52vh,620px);}
.studio-ingest .studio-fields {display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-top:14px;}
.studio-ingest .studio-params-pane .studio-fields{margin-top:0;grid-template-columns:1fr;gap:9px;}
.studio-ingest .studio-fields label {display:flex;flex-direction:column;gap:5px;color:var(--text-muted,#9caec5);font-size:12px;}
.studio-ingest .studio-fields input,.studio-ingest .studio-fields select { width:100%; min-width:0; }
.studio-ingest .studio-preview {display:flex;gap:14px;align-items:center;margin-top:14px;flex-wrap:wrap;}
.studio-ingest .studio-preview img {width:160px;height:120px;object-fit:contain;background:#0a0f16;border-radius:6px;}
.studio-ingest .studio-image-preview {display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,320px));gap:12px;margin-top:16px;}
.studio-ingest .studio-image-preview figure {margin:0;}
.studio-ingest .studio-image-preview img {width:100%;height:220px;object-fit:contain;background:#0a0f16;border-radius:8px;}
.studio-ingest .studio-image-preview figcaption {font-size:12px;color:#9caec5;margin-top:6px;}
.studio-ingest .studio-task {display:flex;gap:10px;flex-wrap:wrap;align-items:center;padding:10px 0;border-bottom:1px solid var(--border);}
.studio-ingest .studio-results {display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:10px;margin-top:14px;}
.studio-ingest .studio-drop {padding:18px;border:1px dashed var(--border);border-radius:8px;}
.studio-ingest .studio-result {display:flex;flex-direction:column;gap:6px;padding:10px;border:1px solid var(--border);border-radius:6px;}
.studio-ingest .studio-result img {width:100%;height:110px;object-fit:contain;}
@media(max-width:1100px){.studio-ingest .studio-workspace:not(:fullscreen) {grid-template-columns:1fr;}}
.studio-ingest .studio-workspace:fullscreen {
  display:grid;grid-template-columns:minmax(0,1fr) minmax(230px,290px);align-items:stretch;
  gap:16px;padding:16px;box-sizing:border-box;width:100vw;height:100vh;overflow:hidden;background:#0d1117;
}
.studio-ingest .studio-workspace:fullscreen .studio-viewer-pane {display:flex;flex-direction:column;min-width:0;min-height:0;height:100%;}
.studio-ingest .studio-workspace:fullscreen .studio-model-canvas {flex:1;min-height:0;height:100% !important;width:100%;}
.studio-ingest .studio-workspace:fullscreen .studio-params-pane {height:100%;overflow-y:auto;box-sizing:border-box;padding:16px;}
.studio-ingest .studio-workspace:fullscreen .studio-fields {display:grid;grid-template-columns:1fr;gap:8px;}

</style>
