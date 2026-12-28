<script setup lang="ts">
import { computed, ref, shallowRef, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import RoThumbnail from "./RoThumbnail.vue";
import { canApprove, evidenceFor, handoff, loadEvidence, needsEvidence, pageRows, pageSize, reviewTargets, simStem, type Snapshot, type Candidate, Conflict, decisions, detail, exclusion, manifest, toggleVisible, useRequirements,
  type Detail, type Requirement } from "../requirements";

const router = useRouter();
const route = useRoute();
const query = route.query;
const context: Record<string,string> = {
  warehouse:"数据中心", mining:"挖掘中心", quality:"质量中心", simulation:"仿真中心", delivery:"交付中心"
};
const from = context[String(query.from)];
const { rows, busy, error, load, source } = useRequirements();


const fields = {
  project:"项目", demand_id:"需求编号", revision:"修订号", line_id:"行号", country:"国家代码",
  target:"目标", scene:"场景", acceptance:"验收标准", output_format:"输出格式", owner:"负责人", deadline:"截止日期"
};
const numbers = {quantity:"独立图片数", min_real_pct:"最低实采 (%)", max_synthetic_pct:"最高合成 (%)"};
const draft = ref<Requirement>({
  project:String(query.project || ""), country:String(query.country || ""), demand_id:"", revision:"1", line_id:"1",
  target:String(query.target || ""), scene:String(query.scene || ""), acceptance:"", output_format:"", owner:"",
  deadline:"", quantity:1, min_real_pct:100, max_synthetic_pct:0
});
const creating = ref(false);
const current = shallowRef<Detail>();
const line = computed(() => current.value?.requirement);
const fault = ref("");
const notice = ref("");
const conflict = ref(false);
const selected = ref<string[]>([]);
const batch = ref<string[]>([]);
const reviewer = ref("");
const note = ref("");
const search = ref("");
const origin = ref(query.origin === "synthetic" || from === "仿真中心" ? "synthetic" : query.origin === "real" ? "real" : "");
const status = ref("");
const snapshot = shallowRef<Snapshot>();
const evidenceError = ref("");
const summary = computed(() => snapshot.value?.summary);
const verified = computed(() => {
  const map = new Map<string, Snapshot["items"][string]>();
  for (const row of current.value?.items || []) {
    const e = evidenceFor(row,snapshot.value);
    if (e) map.set(row.id,e);
  }
  return map;
});
const stats = computed(() => {
  let boxes = 0, usable = 0;
  for (const e of verified.value.values()) {
    boxes += e.boxes.length;
    for (const hit of e.boxes) if (hit.usable) usable++;
  }
  return {boxes,usable};
});
const minimum = ref<number|"">("");
const simOnly = ref(false);
const page = ref(1);
const epoch = ref(0);
const loaded = ref(new Set<string>());
const filtered = computed(() => {
  const needle = search.value.trim().toLowerCase();
  return (current.value?.items || []).filter(r =>
    (!origin.value || r.origin === origin.value) &&
    (!status.value || (status.value === "selected" ? r.selected : r.decision === status.value)) &&
    (minimum.value === "" || (verified.value.get(r.id)?.score ?? -1) >= minimum.value) &&
    (!simOnly.value || simStem(verified.value.get(r.id))) &&
    (!needle || [r.id,r.name,r.source_id,r.camera,r.task_id,r.image_sha256].join(" ").toLowerCase().includes(needle)));
});
const chosen = computed(() => new Set(selected.value));
const dirty = computed(() => current.value?.items.some(r => chosen.value.has(r.id) !== r.selected));
const pages = computed(() => Math.max(1,Math.ceil(filtered.value.length/pageSize)));
const visible = computed(() => pageRows(filtered.value,page.value));
watch([search,origin,status,minimum,simOnly], () => { page.value = 1; batch.value = []; });
watch(pages, max => { page.value = Math.min(page.value,max); });
watch(page, () => { batch.value = []; });
const targets = computed(() => reviewTargets(visible.value,batch.value));
const canReview = computed(() => !dirty.value && targets.value.length && reviewer.value.trim());
const allowed = computed(() => targets.value.every(r => canApprove(r,verified.value.get(r.id),loaded.value.has(r.id))));
function jump(event:Event) {
  const input = event.target as HTMLInputElement;
  if (input.validity.valid && input.value) page.value = input.valueAsNumber;
  input.value = String(page.value);
}
function selectRow(r:Candidate) {
  selected.value = toggleVisible(selected.value,[r],!chosen.value.has(r.id));
}
async function show(data:Detail) {
  page.value = current.value?.id === data.id ? page.value : 1;
  loaded.value.clear();
  snapshot.value = undefined;
  evidenceError.value = "";
  if (data.items.some(needsEvidence) || (data.requirement.country === "RO" && data.manifests.length)) {
    try { snapshot.value = await loadEvidence(); }
    catch (e) {
      if (data.items.some(needsEvidence)) evidenceError.value = "证据加载失败，相关图片禁止批准。" + (e as Error).message;
    }
  }
  epoch.value++;
  accept(data);
}

function resetFilter() {
  minimum.value = ""; simOnly.value = false;
  search.value = origin.value = status.value = "";
}
function accept(data: Detail) {
  current.value = data;
  selected.value = data.items.filter(r => r.selected).map(r => r.id);
  batch.value = [];
  note.value = "";
  creating.value = conflict.value = false;

}
async function run(work: () => Promise<void>, message = "") {
  if (busy.value) return;
  busy.value = true;
  notice.value = fault.value = "";
  try {
    await work();
    notice.value = message;
  } catch (e) {
    if (e instanceof Conflict && current.value) conflict.value = true;
    fault.value = (e as Error).message + (e instanceof Conflict
      ? (current.value ? "。版本冲突，请刷新详情后重新选择。" : "。请刷新列表核对需求编号、修订号和行号。") : "");
  } finally { busy.value = false; }
}
watch(() => route.query.id, async id => {
  if (!id && current.value) return back();
  if (!rows.value.length) await load();
  if (typeof id === "string" && id && !error.value) {
    if (rows.value.some(row => row.id === id)) open(id);
    else fault.value = "未找到指定需求，请从列表选择。";
  }
}, {immediate:true});
function open(id: string) {
  run(async () => show(await detail(id)));
}
function back() {
  current.value = undefined;
  snapshot.value = undefined;
  if (route.query.id) void router.replace({query:{...route.query,id:undefined}});
  creating.value = conflict.value = false;
  fault.value = notice.value = "";
  resetFilter();
  void load();
}
function create() {
  run(async () => show(await detail("", undefined, draft.value)), "已打开需求。");
}
function change(action: "select" | "review" | "freeze", decision = "") {
  const d = current.value;
  if (!d || conflict.value) return;
  if (action === "review" && (!canReview.value || (decision === "approved" && !allowed.value))) return;
  const version = d.version;
  const payload: NonNullable<Parameters<typeof detail>[1]> = action === "select" ? {action, version, ids:selected.value}
    : action === "review" ? {action, version, decision, ids:targets.value.map(r => r.id), reviewer:reviewer.value.trim(), note:note.value}
    : {action, version};
  run(async () => show(await detail(d.id, payload)),
    action === "select" ? "已保存选择。" : action === "review" ? "已提交复核。" : "已冻结，相同内容沿用原快照。");
}
function download(id: string, simulation = false) {
  run(async () => {
    let json = await manifest(current.value!.id, id);
    if (simulation) json = JSON.stringify(handoff(json,snapshot.value!),null,2);
    const url = URL.createObjectURL(new Blob([json], {type:"application/json"}));
    const a = document.createElement("a");
    a.href = url;
    a.download = (simulation ? "仿真交接-" : "内部复核-") + id + ".json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  });
}
</script>

<template>
  <div class="page requirements">
    <header class="bar">
      <h1>需求工作台</h1>
      <strong class="accent">{{ source }}</strong>
      <span v-if="from">来自{{ from }}</span>
      <button class="btn secondary" v-if="current || creating" :disabled="busy" @click="back">返回列表</button>
      <button class="btn secondary" :disabled="busy" @click="current ? open(current.id) : load()">
        {{ current ? '刷新详情' : '刷新列表' }}
      </button>
    </header>
    <div class="feedback" v-if="busy || error || fault || notice" aria-live="polite">
      <span v-if="busy">处理中…</span>
      <span v-else-if="error || fault" role="alert">{{ error || fault }}</span>
      <span v-else>{{ notice }}</span>
      <button v-if="conflict && current" :disabled="busy" class="btn secondary" @click="open(current.id)">刷新详情</button>
    </div>
    <fieldset :disabled="busy || conflict" v-if="!error">
      <form v-if="creating" class="panel" @submit.prevent="create">
        <h2>新建需求 · 独立图片</h2>
        <p>全部必填。项目、需求编号、修订号和行号共同标识一条需求。</p>
        <div class="grid">
          <label v-for="(label,key) in fields" :key="key">{{ label }}
            <input required v-model.trim="draft[key]" :type="key === 'deadline' ? 'date' : 'text'" />
          </label>
          <label v-for="(label,key) in numbers" :key="key">{{ label }}
            <input type="number" required step="1" :min="key === 'quantity' ? 1 : 0"
              :max="key === 'quantity' ? undefined : 100" v-model.number="draft[key]" />
          </label>
        </div>
        <button class="btn">创建需求</button>
      </form>
      <template v-else-if="current && line">
        <section class="panel">
          <h2>{{ line.project }} / {{ line.demand_id }} · 修订 {{ line.revision }} · 行 {{ line.line_id }}</h2>
          <p>{{ line.country }} · {{ line.target }} · {{ line.scene }} ｜ {{ line.owner }} · {{ line.deadline }} {{ line.demand_id==='RO-RC10M-890DE4A3' ? '盘点' : '截止' }}</p>
          <p v-if="line.demand_id==='RO-RC10M-890DE4A3'">内部盘点单。目标数是本批待核验的图片总数，缺口表示尚未计入的数量，不代表客户订单或补采要求。</p>
          <p>验收 {{ line.acceptance }} ｜ 格式 {{ line.output_format }} ｜ 最低实采 {{ line.min_real_pct }}% · 最高合成 {{ line.max_synthetic_pct }}%</p>
          <h3>当前估算 · 版本 {{ current.version }} · 目标 {{ line.quantity }} 张</h3>
          <div class="metrics">
            <span>实采 <b>{{ current.quota.real }}</b></span>
            <span>合成 <b>{{ current.quota.synthetic }}</b></span>
            <span class="accent">缺口 <b>{{ current.quota.gap }}</b></span>
            <span>至少补实采 <b>{{ current.quota.real_needed }}</b></span>
            <span>合成剩余额度 <b>{{ current.quota.synthetic_remaining }}</b></span>
          </div>
          <p>已选 {{ current.selected_count }} · 已批准 {{ current.approved_count }} · 去重后计入 {{ current.quota.real + current.quota.synthetic }} 张</p>
        </section>
        <section class="panel">
          <h2>库存选择与人工复核</h2>
          <p>按国家、目标和场景匹配。先保存库存选择，再勾选复核对象。翻页或筛选保留库存选择，清空本页复核对象。</p>
          <p role="alert" v-if="evidenceError">{{ evidenceError }}</p>
          <template v-if="summary">
            <h3>罗马尼亚 · RC10M 实采 · {{ summary.state === 'review' ? '扫描完成，待复核' : summary.state }}</h3>
            <p>任务 {{ summary.task_id }} · {{ summary.model }} · 阈值 {{ summary.cut }}</p>
            <progress :value="summary.scanned" :max="summary.planned || 1"></progress>
            已扫描 {{ summary.scanned }} / {{ summary.planned }} · {{ summary.scanned < summary.planned ? '部分进度' : '扫描达到计划量' }}
            <div class="metrics">
              <span>命中 {{ summary.matched }} 张</span><span>候选 {{ summary.available }} 张</span>
              <span>可仿真 {{ summary.sim_ready }} 张</span><span>排除 {{ summary.excluded }} 张</span>
            </div>
            <details><summary>排除原因</summary>
              <div v-for="(count,reason) in summary.reasons" :key="reason">{{ reason === 'path' ? '采集路径不符合范围（含无用数据目录）' : reason }} · {{ count }}</div>
            </details>
            <p>本需求匹配证据 {{ verified.size }} 张 · 检测 {{ stats.boxes }} 框 · 可仿真 {{ stats.usable }} 框。
              点击缩略图放大，绿色框可仿真。模型候选待人工确认，缩略图加载成功后方可批准。</p>
            <div class="bar">
              <label>图片最低分 <input type="number" min="0" max="1" step="0.01" v-model.number="minimum"/></label>
              <label><input type="checkbox" v-model="simOnly"/> 仅可仿真</label>
            </div>
          </template>
          <div class="bar">
            <input type="search" aria-label="搜索库存" placeholder="文件名、来源、相机或编号" v-model="search"/>
            <select aria-label="来源" v-model="origin"><option value="">全部来源</option><option value="real">实采</option><option value="synthetic">合成</option></select>
            <select aria-label="状态" v-model="status"><option value="">全部状态</option><option value="selected">已选库存</option>
              <option v-for="(label,key) in decisions" :value="key" :key="key">{{ label }}</option>
            </select>
            <button class="btn secondary" @click="resetFilter">重置筛选</button>
          </div>
          <div class="bar">
            <span>{{ filtered.length }} / {{ current.items.length }} 张</span>
            <button class="btn secondary" @click="selected = toggleVisible(selected, visible, true)">全选本页</button>
            <button class="btn secondary" @click="selected = toggleVisible(selected, visible, false)">取消本页选择</button>
            <button class="btn" :disabled="!dirty" @click="change('select')">保存全部页选择（{{ selected.length }}）</button>
            <span v-if="dirty" class="accent">尚未保存，刷新或返回将丢弃更改</span>
          </div>
          <p v-if="!filtered.length">{{ current.items.length ? '没有符合筛选条件的图片。' : '暂无匹配库存，请核对需求条件或等待登记。' }}</p>
          <div class="bar" v-if="pages > 1">
            <button class="btn secondary" :disabled="page <= 1" @click="page--">上一页</button>
            第 {{ page }} / {{ pages }} 页 · 每页 {{ pageSize }} 张
            <button class="btn secondary" :disabled="page >= pages" @click="page++">下一页</button>
            <label>跳至 <input type="number" min="1" :max="pages" :value="page"
              @change="jump" /></label>
          </div>
          <div class="inventory" :key="epoch+'-'+page">
            <article v-for="r in visible" :key="r.id">
              <div>
                <label><input type="checkbox" :checked="chosen.has(r.id)" @change="selectRow(r)"/> 选择 {{ needsEvidence(r) ? '实采图片' : r.id }}</label>
                <template v-if="verified.has(r.id)">
                  <RoThumbnail :id="r.id" :evidence="verified.get(r.id)!"
                    @loaded="ok => ok ? loaded.add(r.id) : loaded.delete(r.id)"/>
                  最高分 {{ verified.get(r.id)?.score.toFixed(3) }} · {{ verified.get(r.id)?.boxes.length }} 框
                  <strong v-if="simStem(verified.get(r.id))" class="counted">可仿真</strong>
                </template>
                <span v-else-if="needsEvidence(r)" role="alert">证据缺失或不匹配，禁止批准</span>
              </div>
              <details>
                <summary>{{ r.name }} · {{ r.origin === 'real' ? '实采' : r.origin === 'synthetic' ? '合成' : r.origin }}</summary>
                库存 {{ r.id }}<br/>来源 {{ r.source_id }} / {{ r.asset_key }}<br/>相机 {{ r.camera }} · {{ r.captured_at }}<br/>
                任务 {{ r.task_id }} · 目标 {{ r.target_id }} · 复核 {{ r.review_id }}<br/>
                资产摘要 {{ r.asset_sha256 }}<br/>图片摘要 {{ r.image_sha256 }}
              </details>
              <span>{{ decisions[r.decision] }}</span>
              <strong :class="{counted:r.included}">{{ exclusion(r) }}</strong>
              <label><input type="checkbox" v-model="batch" :disabled="dirty || !r.selected" :value="r.id"/> 复核</label>
            </article>
          </div>
          <div class="bar">
            <button class="btn secondary" :disabled="dirty" @click="batch = visible.filter(r => r.selected).map(r => r.id)">勾选本页已选项复核</button>
            <button class="btn secondary" @click="batch = []">清空复核对象</button>
            <span>仅复核本页 {{ targets.length }} 张</span>
          </div>
          <div class="bar">
            <input v-model="reviewer" placeholder="复核人（必填）" aria-label="复核人"/>
            <input v-model="note" placeholder="复核说明（选填）" aria-label="复核说明"/>
            <button class="btn" :disabled="!canReview || !allowed" @click="change('review','approved')">批准</button>
            <button class="btn secondary" :disabled="!canReview" @click="change('review','rejected')">拒绝</button>
            <button class="btn secondary" :disabled="!canReview" @click="change('review','withdrawn')">撤回</button>
          </div>
          <p class="accent" v-if="!allowed">含不可读、质量未达标、证据无效或缩略图尚未加载的图片，请从复核对象中移除后再批准。</p>
        </section>
        <section class="panel">
          <h2>冻结与历史下载</h2>
          <p>仅供内部复核，禁止用于训练。允许冻结有缺口的非空清单。后续撤回不改变历史快照。</p>
          <button class="btn" :disabled="dirty || !(current.quota.real + current.quota.synthetic)" @click="change('freeze')">冻结当前清单</button>
          <p v-if="!current.manifests.length">暂无冻结记录</p>
          <div class="bar snapshot" v-for="m in current.manifests" :key="m.manifest_id">
            <span>版本 {{ m.version }} · 实采 {{ m.quota.real }} · 合成 {{ m.quota.synthetic }} · 缺口 {{ m.quota.gap }}</span>
            <small>{{ m.manifest_id }}</small>
            <button class="btn secondary" @click="download(m.manifest_id)">下载完整内部 JSON</button>
            <button v-if="snapshot" class="btn secondary" @click="download(m.manifest_id,true)">导出仿真交接 JSON（仅快照内已批准且可仿真，不提交）</button>
          </div>
        </section>
      </template>
      <section v-else-if="!busy" class="panel">
        <div class="bar"><h2>需求列表 · {{ rows.length }}</h2><button class="btn" @click="creating = true">新建需求</button></div>
        <p v-if="!rows.length">暂无需求，新建后可从匹配库存中选择图片。</p>
        <button v-for="r in rows" :key="r.id" class="record" @click="open(r.id)">
          <strong>{{ r.requirement.project }} / {{ r.requirement.demand_id }} · 修订 {{ r.requirement.revision }} · 行 {{ r.requirement.line_id }}</strong>
          <span>{{ r.requirement.country }} · {{ r.requirement.target }} · {{ r.requirement.scene }}</span>
          <span>当前估算缺口 {{ r.quota.gap }} / {{ r.requirement.quantity }} · {{ r.manifest_id ? '已有快照' : '未冻结' }} ›</span>
        </button>
      </section>
    </fieldset>
  </div>
</template>

<style scoped>
.requirements { max-width:1250px; overflow-wrap:anywhere; }
fieldset { min-width:0; border:0; padding:0; margin:0; }
h1 { font-size:22px; }
h2, h3 { margin:0; font-size:16px; }
p, small, details { color:var(--muted); line-height:1.7; }
summary { cursor:pointer; color:var(--text); }
.panel { padding:18px; margin-top:14px; }
.bar, .metrics, .record { display:flex; align-items:center; gap:10px; flex-wrap:wrap; }
.bar { margin:12px 0; }
.bar > *, input, select { max-width:100%; min-width:0; }
.metrics { margin:14px 0; }
.metrics span { flex:auto; background:var(--panel-subtle); padding:12px; border-radius:8px; }
.metrics b { font-size:20px; margin-left:6px; }
.grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,210px),1fr)); gap:14px; margin:18px 0; }
.grid input { display:block; width:100%; margin-top:6px; }
input[type=date] { color:var(--text); background:var(--input); padding:8px; border:1px solid var(--border); border-radius:6px; }
.inventory { max-height:52vh; overflow:auto; }
article, .record, .snapshot { border-top:1px solid var(--border); padding:13px 0; }
article { display:grid; grid-template-columns:1fr 2fr .65fr 1fr 74px; align-items:start; gap:10px; }
.record { background:none; color:inherit; width:100%; justify-content:space-between; text-align:left; cursor:pointer; border-width:1px 0 0; }
.record:hover, article:hover { background:var(--panel-hover); }
.feedback { position:sticky; top:0; background:var(--nav); padding:12px; z-index:2; }
.accent { color:var(--warn); }
.counted, .feedback { color:var(--success); }
[role=alert] { color:var(--danger); }
@media(max-width:1000px) {
  article { grid-template-columns:1fr 1fr; }
  details { grid-column:1/-1; grid-row:2; }
  article label:last-child { grid-column:2; grid-row:1; }
}
@media(max-width:720px) {
  :global(.shell:has(.requirements) .sidebar) { width:52px; flex:0 0 52px; overflow:hidden; }
  :global(.shell:has(.requirements) .nav-item) { padding:0; justify-content:center; }
  :global(.shell:has(.requirements) .nav-label), :global(.shell:has(.requirements) .nav-badge),
  :global(.shell:has(.requirements) .side-version-bar) { display:none; }
  .requirements, .panel { padding:10px; }
  .bar input:not([type=checkbox]) { width:100%; }
}
</style>
