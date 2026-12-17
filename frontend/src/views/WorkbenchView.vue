<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { useRoute } from "vue-router";

const route = useRoute();
const moduleName = ref("tsr");
const path = ref("");
const country = ref("FI");
const limit = ref(500);
const conf = ref(0.25);
const minSign = ref(40);
const mode = ref<"auto" | "pin" | "quota">("auto");
const checking = ref(false);
const checkResult = ref<any>(null);
const checkError = ref("");
const submitting = ref(false);
const submitError = ref("");
const job = ref("");
const jobKind = ref<"walk" | "quota">("walk");
const progress = ref<any>({});
const showAdvanced = ref(false);
const libraryCountries = ref<any[]>([]);
const templates = ref<any[]>([]);
const selectedTemplate = ref("");
const parentJob = ref("");
const quotaRows = ref<any[]>([]);
const selectedPinClass = ref("");
const quotaImportText = ref("");
let pollTimer: number | null = null;

const classOptions = computed(() => {
  const cc = country.value.trim().toUpperCase();
  const row = libraryCountries.value.find((c) => c.country === cc);
  return row ? row.classes || [] : [];
});
const quotaTotal = computed(() => quotaRows.value.reduce((sum, r) => sum + (Number(r.quota) || 0), 0));
const selectedTemplateInfo = computed(() =>
  templates.value.find((t) => t.id === selectedTemplate.value) || null
);
const requestedFamilies = computed(() => {
  const out: Record<string, number> = {};
  for (const r of quotaRows.value) {
    const f = r.shape_family || r.shape || "unknown";
    out[f] = (out[f] || 0) + (Number(r.quota) || 0);
  }
  return out;
});
const familyLabel: Record<string, string> = {
  circle: "圆形", rect_or_square: "方/矩形", triangle_up: "三角",
  octagon: "八角", diamond: "菱形", hexagon: "六角",
};
const familyKeys = computed(() =>
  selectedTemplateInfo.value?.capacity
    ? Object.keys(selectedTemplateInfo.value.capacity).filter((k) => k !== "images_total")
    : []
);

const QUOTA_PLACEHOLDER: Record<string, string> = {
  circle: "圆形", triangle: "三角", rect: "矩形", square: "方形",
  octagon: "八角", diamond: "菱形", hexagon: "六角",
};

function applyTemplate(id: string) {
  const t = templates.value.find((x) => x.id === id);
  quotaRows.value = t ? t.classes.map((c: any) => ({ ...c })) : [];
}

function setAllQuota(v: number) {
  quotaRows.value.forEach((r) => { r.quota = v; });
}

function clearQuota() {
  quotaRows.value.forEach((r) => { r.quota = 0; });
}

function exportQuota() {
  const t = templates.value.find((x) => x.id === selectedTemplate.value);
  const obj = {
    dataset_id: t?.id || "FI_CUSTOM",
    country: country.value.trim().toUpperCase(),
    classes: quotaRows.value.map((r) => ({
      class: r.class, label_zh: r.label_zh, material: r.material,
      shape: r.shape, shape_family: r.shape_family, quota: Number(r.quota) || 0,
    })),
  };
  const blob = new Blob([JSON.stringify(obj, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `${obj.dataset_id}_quota.json`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function importQuota() {
  try {
    const d = JSON.parse(quotaImportText.value);
    if (!Array.isArray(d.classes)) throw new Error("缺少 classes");
    quotaRows.value = d.classes.map((c: any) => ({ ...c, quota: Number(c.quota) || 0 }));
  } catch (e) {
    submitError.value = "导入配额 JSON 失败：" + String((e as Error).message || e);
  }
}

watch(path, () => {
  checkResult.value = null;
  checkError.value = "";
});

async function checkData() {
  if (!path.value.trim()) {
    checkError.value = "请输入本地挂载路径或网络共享路径";
    return;
  }
  checking.value = true;
  checkError.value = "";
  checkResult.value = null;
  try {
    const r = await fetch(`/api/tsr/path_info?path=${encodeURIComponent(path.value.trim())}`, { cache: "no-store" });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || `HTTP ${r.status}`);
    checkResult.value = d;
    if (d.country) country.value = d.country;
  } catch (e) {
    checkError.value = String((e as Error).message || e);
  } finally {
    checking.value = false;
  }
}

onMounted(async () => {
  try {
    const [lr, tr] = await Promise.all([
      fetch("/api/tsr/library", { cache: "no-store" }),
      fetch("/api/tsr/quota_templates", { cache: "no-store" }),
    ]);
    if (lr.ok) libraryCountries.value = (await lr.json()).countries || [];
    if (tr.ok) {
      templates.value = (await tr.json()).templates || [];
      if (templates.value.length) {
        selectedTemplate.value = templates.value[0].id;
        applyTemplate(selectedTemplate.value);
      }
    }
    const pid = String(route.query.parent || "");
    if (pid) {
      parentJob.value = pid;
      const pr = await fetch(`/api/tsr/job_detail?job=${encodeURIComponent(pid)}`, { cache: "no-store" });
      if (pr.ok) {
        const pd = await pr.json();
        const t = templates.value.find((x) => x.id === pd.dataset);
        if (t) {
          selectedTemplate.value = t.id;
          applyTemplate(t.id);
        }
        const shortfall = pd.quota_shortfall || {};
        quotaRows.value.forEach((r) => {
          r.quota = Number(shortfall[r.class] || 0);
        });
        mode.value = "quota";
      }
    }
  } catch (_) {}
});

async function poll() {
  if (!job.value) return;
  try {
    const endpoint = jobKind.value === "quota" ? "/api/tsr/quota_progress" : "/api/tsr/walk_progress";
    const r = await fetch(`${endpoint}?job=${encodeURIComponent(job.value)}`, { cache: "no-store" });
    if (r.ok) {
      progress.value = await r.json();
      const phase = String(progress.value.phase || "");
      if (["done", "failed", "stopped", "cancelled"].includes(phase)) {
        if (pollTimer) window.clearTimeout(pollTimer);
        pollTimer = null;
        submitting.value = false;
        return;
      }
    }
  } catch (_) {}
  pollTimer = window.setTimeout(poll, 2500) as unknown as number;
}

async function start() {
  if (submitting.value) return;
  if (!path.value.trim()) {
    submitError.value = "请先填写数据来源";
    return;
  }
    if (mode.value === "pin" && !selectedPinClass.value) {
      submitError.value = "请选择指定标牌";
      return;
    }
    if (mode.value === "quota") {
      if (!quotaRows.value.length) {
        submitError.value = "配额表为空，请选择模板或导入 JSON";
        return;
      }
      if (quotaRows.value.some((r) => !Number.isInteger(Number(r.quota)) || Number(r.quota) < 0)) {
        submitError.value = "配额必须为非负整数";
        return;
      }
      if (quotaTotal.value <= 0) {
        submitError.value = "至少保留一个配额大于 0 的类别";
        return;
      }
  }
  submitting.value = true;
  submitError.value = "";
  job.value = "";
  progress.value = {};
    try {
    let r: Response;
    if (mode.value === "quota") {
      r = await fetch("/api/tsr/quota_start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          template_id: selectedTemplate.value,
          quotas: Object.fromEntries(quotaRows.value.map((x) => [x.class, Number(x.quota)])),
          parent_job: parentJob.value || undefined,
        }),
      });
      jobKind.value = "quota";
    } else {
      r = await fetch("/api/tsr/walk", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        root: path.value.trim(),
        country: country.value.trim().toUpperCase(),
        limit: Number(limit.value) || 500,
        conf: Number(conf.value) || 0.25,
        min_sign: Number(minSign.value) || 40,
        vary_class: true,
        pin_class: mode.value === "pin" ? selectedPinClass.value : "",
        pin_material: mode.value === "pin" ? `${selectedPinClass.value}.png` : "",
      }),
      });
      jobKind.value = "walk";
    }
    const d = await r.json();
    if (!r.ok || d.error) throw new Error(d.error || `HTTP ${r.status}`);
    job.value = d.job || d.tag || "";
    if (!job.value) throw new Error("任务已提交但未返回 job id");
    poll();
  } catch (e) {
    submitError.value = String((e as Error).message || e);
    submitting.value = false;
  }
}

function progressPct() {
  const p = progress.value || {};
  if (p.phase === "done") return 100;
  if (p.phase === "failed") return 100;
  if (p.phase === "staging") return 88;
  if (p.phase === "xml") return 75;
  if (p.phase === "auditing") return 55;
  if (p.phase === "running") return 25;
  if (p.phase === "queued") return 5;
  if (!p.total) return 0;
  return Math.max(0, Math.min(99, Math.round((Number(p.done) || 0) / Number(p.total) * 100)));
}

onUnmounted(() => {
  if (pollTimer) window.clearTimeout(pollTimer);
});
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1>仿真工作台</h1>
        <p class="sub">1.20.0 迁移试点 · 当前开放 TSR 快速仿真；OBJ / GND 请在旧版工作台操作</p>
      </div>
      <a class="btn ghost" href="/legacy/">旧版工作台</a>
    </div>
    <div class="tabs module-tabs">
      <button :class="{ active: moduleName === 'tsr' }" @click="moduleName = 'tsr'">交通标牌 TSR</button>
      <button :class="{ active: moduleName === 'obj' }" @click="moduleName = 'obj'">目标障碍物 OBJ</button>
      <button :class="{ active: moduleName === 'gnd' }" @click="moduleName = 'gnd'">道路标线 GND</button>
    </div>
    <div v-if="moduleName !== 'tsr'" class="panel notice">
      {{ moduleName.toUpperCase() }} 工作台将在本版本后续迭代迁移。
      <a class="link-btn" href="/legacy/">前往旧版工作台</a>
    </div>
    <div v-else class="wb-grid">
      <section class="panel">
        <h2>数据来源</h2>
        <div v-if="parentJob" class="parent-note">
          补齐父任务 <b>{{ parentJob }}</b> 的缺额；配额已按父任务 quota_shortfall 预填
          <router-link class="link-btn" :to="`/tasks`">返回任务中心</router-link>
        </div>
        <label class="field-label">服务器挂载路径 / 网络共享路径</label>
        <div class="path-row">
          <input v-model="path" placeholder="例如 /mnt/to_label_new/.../芬兰(FI)-已仿真/day_2212" />
          <button class="btn" :disabled="checking" @click="checkData">{{ checking ? "检查中…" : "检查数据" }}</button>
        </div>
        <p v-if="checkError" class="error-inline">{{ checkError }}</p>
        <div v-if="checkResult" class="check-card">
          <strong>✓ 数据可用</strong>
          <div class="check-grid">
            <span>图片数量</span><b>{{ checkResult.images }}</b>
            <span>识别国家</span><b>{{ checkResult.country || "未识别" }}</b>
            <span>目录</span><b class="break">{{ checkResult.path }}</b>
          </div>
        </div>
        <label class="field-label" style="margin-top: 14px">国家地区</label>
        <input v-model="country" maxlength="2" class="small-input" placeholder="FI" />
      </section>
      <section class="panel">
        <h2>仿真策略</h2>
        <label class="radio"><input type="radio" value="auto" v-model="mode" /> 自动匹配（同形状素材）</label>
        <label class="radio"><input type="radio" value="pin" v-model="mode" /> 指定标牌</label>
        <label class="radio"><input type="radio" value="quota" v-model="mode" /> 按类配额</label>
        <div v-if="mode === 'pin'" class="mode-box">
          <label class="field-label">指定标牌（{{ country || "—" }} 素材库）</label>
          <select v-model="selectedPinClass" class="full-select">
            <option value="">请选择</option>
            <option v-for="c in classOptions" :key="c" :value="c">{{ c }}</option>
          </select>
          <img v-if="selectedPinClass" class="pin-preview"
               :src="`/api/tsr/library/thumb?country=${encodeURIComponent(country)}&class=${encodeURIComponent(selectedPinClass)}`" />
        </div>
        <div v-if="mode === 'quota'" class="mode-box">
          <label class="field-label">配额模板</label>
          <select v-model="selectedTemplate" class="full-select" @change="applyTemplate(selectedTemplate)">
            <option v-for="t in templates" :key="t.id" :value="t.id">
              {{ t.name }} · {{ t.total }} 张
            </option>
          </select>
          <div class="quota-table-wrap">
            <table class="quota-table">
              <thead><tr><th>素材</th><th>标牌</th><th>形状</th><th>目标数量</th></tr></thead>
              <tbody>
                <tr v-for="r in quotaRows" :key="r.class">
                  <td><img :src="`/api/tsr/library/thumb?country=${encodeURIComponent(country)}&class=${encodeURIComponent(r.class)}`" loading="lazy" /></td>
                  <td>{{ r.label_zh }}<small>{{ r.class }}</small></td>
                  <td>{{ QUOTA_PLACEHOLDER[r.shape] || r.shape || "—" }}</td>
                  <td><input type="number" min="0" v-model.number="r.quota" /></td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-if="selectedTemplateInfo?.capacity" class="capacity">
            <span class="muted">可用槽位：</span>
            <span v-for="f in familyKeys" :key="f">{{ familyLabel[f] || f }} {{ selectedTemplateInfo.capacity[f] || 0 }}</span>
            <span class="muted">需求：</span>
            <span v-for="(n, f) in requestedFamilies" :key="'need' + f"
                  :class="{ warn: n > (selectedTemplateInfo.capacity[f] || 0) }">
              {{ familyLabel[f] || f }} {{ n }}
            </span>
          </div>
          <div class="quota-summary">
            <span>目标总量 <b>{{ quotaTotal }}</b></span>
            <button class="link-btn" @click="setAllQuota(50)">全部设为 50</button>
            <button class="link-btn" @click="clearQuota">清空</button>
            <button class="link-btn" @click="exportQuota">导出 JSON</button>
            <button class="link-btn" @click="quotaImportText = quotaImportText ? '' : ' '">导入 JSON</button>
          </div>
          <div v-if="quotaImportText !== ''" class="quota-import">
            <textarea v-model="quotaImportText" placeholder='粘贴 {"classes":[{"class":"...","quota":50}]}'></textarea>
            <button class="btn" @click="importQuota">解析导入</button>
          </div>
          <p class="muted">提交后后台按 review → audit → XML → staging 运行，完成后自动进入任务中心与结果查看器。</p>
        </div>
        <button class="link-btn" @click="showAdvanced = !showAdvanced">{{ showAdvanced ? "收起" : "展开" }}高级参数</button>
        <div v-if="showAdvanced" class="adv-grid">
          <label>数量上限<input v-model.number="limit" type="number" /></label>
          <label>检测置信度<input v-model.number="conf" type="number" step="0.05" /></label>
          <label>最小标牌尺寸<input v-model.number="minSign" type="number" /></label>
        </div>
        <p v-if="submitError" class="error-inline">{{ submitError }}</p>
        <div class="actions">
          <button class="btn" :disabled="submitting" @click="start">{{ submitting ? "已提交…" : "开始仿真" }}</button>
          <span v-if="submitting" class="muted">任务运行中，页面会自动轮询进度</span>
        </div>
        <div v-if="job" class="job-box">
          <div class="job-head">
            <strong>{{ job }}</strong>
            <router-link v-if="progress.phase === 'done'" class="link-btn" :to="`/results/${encodeURIComponent(job)}`">查看结果</router-link>
          </div>
          <div class="progress"><i :style="{ width: progressPct() + '%' }"></i></div>
          <div class="muted">
            {{ progress.phase || "提交成功" }}<template v-if="progress.step"> · {{ progress.step }}</template>
            <template v-if="jobKind === 'walk'"> · {{ progress.done || 0 }} / {{ progress.total || 0 }}</template>
            <template v-if="progress.error"> · {{ progress.error }}</template>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>
