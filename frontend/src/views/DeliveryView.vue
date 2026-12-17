<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { useUiStore } from "../stores/ui";
import { useTasksStore } from "../stores/tasks";
import SlideDrawer from "../components/SlideDrawer.vue";
import SvgIcon from "../components/SvgIcon.vue";

const route = useRoute();
const ui = useUiStore();
const tasksStore = useTasksStore();

const datasets = ref<any[]>([]);
const records = ref<any[]>([]);
const loading = ref(true);
const error = ref("");
const activeTab = ref<"ALL" | "pending" | "complete" | "restricted" | "batch_export" | "records">("ALL");
const query = ref("");
const page = ref(1);
const pageSize = 15;

// Slide-Over Precheck Drawer
const precheckJob = ref("");
const precheckLoading = ref(false);
const precheckResult = ref<any>(null);
const precheckError = ref("");

// Slide-Over TSR Package Export Drawer
const exportJob = ref("");
const exportDatasetRow = ref<any>(null);
const exportMode = ref<"preview" | "prelabel" | "qc" | "formal">("preview");
const exporting = ref(false);
const exportError = ref("");
const exportResult = ref<any>(null);

// Full-Module Batch Delivery Export (OBJ / TSR / GND -> /data/delivery or V:\ / W:\)
const delivPresets = ref<Array<{ label: string; path: string }>>([
  { label: "/data/delivery", path: "/data/delivery" },
  { label: "网盘 V:\\", path: "V:\\" },
  { label: "网盘 W:\\", path: "W:\\" },
]);
const delivPath = ref("/data/delivery");
const delivCheckMsg = ref("");
const delivWritable = ref<boolean | null>(null);
const delivChecking = ref(false);
const delivModFilter = ref<"OBJ" | "TSR" | "GND">("OBJ");
const delivTaskQuery = ref("");
const pickedJobs = ref<Record<string, boolean>>({});
const batchExporting = ref(false);
const batchResults = ref<any[]>([]);
const batchSummary = ref("");

// Directory Browser Drawer (/api/delivery/browse)
const browseOpen = ref(false);
const browseLoading = ref(false);
const browseCur = ref("");
const browseParent = ref("");
const browseRoots = ref<Array<{ label: string; path: string; win?: string }>>([]);
const browseDirs = ref<Array<{ name: string; path: string; win: string }>>([]);
const browseError = ref("");

const EXPORT_MODES = [
  { key: "preview" as const, title: "预览包 (preview)", tag: "图片 + manifest" },
  { key: "prelabel" as const, title: "预标注包 (prelabel)", tag: "图片 + JSON + XML" },
  { key: "qc" as const, title: "质检通过包 (qc)", tag: "QC ≥ 90%" },
  { key: "formal" as const, title: "正式训练包 (formal)", tag: "training_eligible" },
];

const counts = computed(() => {
  const c = { ALL: datasets.value.length, pending: 0, complete: 0, restricted: 0 };
  for (const d of datasets.value) {
    if (d.quality_status === "pending_review") c.pending++;
    if (d.annotation_status === "complete") c.complete++;
    if (d.training_eligible !== true) c.restricted++;
  }
  return c;
});

const filtered = computed(() => {
  const q = query.value.trim().toLowerCase();
  return datasets.value.filter((d) => {
    if (activeTab.value === "pending" && d.quality_status !== "pending_review") return false;
    if (activeTab.value === "complete" && d.annotation_status !== "complete") return false;
    if (activeTab.value === "restricted" && d.training_eligible === true) return false;
    if (!q) return true;
    return `${d.job} ${d.dataset || ""} ${d.country || ""} ${d.source || ""}`.toLowerCase().includes(q);
  });
});

const pageCount = computed(() => Math.max(1, Math.ceil(filtered.value.length / pageSize)));
const paged = computed(() => {
  const start = (page.value - 1) * pageSize;
  return filtered.value.slice(start, start + pageSize);
});

const exportableTasks = computed(() => {
  const q = delivTaskQuery.value.trim().toLowerCase();
  return tasksStore.tasks
    .filter((t) => {
      if (t.module !== delivModFilter.value) return false;
      if (!q) return true;
      return `${t.job} ${t.displayName} ${t.source}`.toLowerCase().includes(q);
    })
    .slice(0, 120);
});

const pickedJobList = computed(() => Object.keys(pickedJobs.value).filter((k) => pickedJobs.value[k]));

watch([activeTab, query], () => {
  page.value = 1;
});

function stateCn(s?: string): string {
  return (
    {
      complete: "完整匹配",
      partial: "部分匹配",
      prelabel_only: "仅预标注",
      unknown: "未知",
      passed: "通过",
      pending_review: "待复核",
      unchecked: "未检查",
      failed: "未通过",
    } as Record<string, string>
  )[s || ""] || s || "未知";
}

function pct(v: any): string {
  return v == null ? "—" : `${(Number(v) * 100).toFixed(1)}%`;
}

async function loadRecords() {
  try {
    const r = await fetch("/api/delivery/export_records", { cache: "no-store" });
    if (r.ok) records.value = (await r.json()).records || [];
  } catch {}
}

async function checkDelivPath() {
  const p = delivPath.value.trim();
  if (!p) return;
  delivChecking.value = true;
  delivCheckMsg.value = "";
  delivWritable.value = null;
  try {
    const r = await fetch(`/api/delivery/check?path=${encodeURIComponent(p)}`, { cache: "no-store" });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || "不可写");
    delivWritable.value = Boolean(d.writable);
    delivCheckMsg.value = d.writable
      ? `可写 · 剩余 ${d.free_gb} GB / ${d.total_gb} GB`
      : d.error || "目录不可写";
  } catch (e) {
    delivWritable.value = false;
    delivCheckMsg.value = String((e as Error).message || e);
  } finally {
    delivChecking.value = false;
  }
}

async function openBrowser(targetPath = "") {
  browseOpen.value = true;
  browseLoading.value = true;
  browseError.value = "";
  try {
    const r = await fetch(`/api/delivery/browse?path=${encodeURIComponent(targetPath)}`, { cache: "no-store" });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || "读取目录失败");
    browseCur.value = d.win || d.path || "";
    browseParent.value = d.parent || "";
    browseRoots.value = d.roots || [];
    browseDirs.value = d.dirs || [];
  } catch (e) {
    browseError.value = String((e as Error).message || e);
  } finally {
    browseLoading.value = false;
  }
}

function confirmBrowsePick() {
  if (browseCur.value) {
    delivPath.value = browseCur.value;
    checkDelivPath();
  }
  browseOpen.value = false;
}

function toggleAllDelivTasks(on: boolean) {
  if (!on) {
    pickedJobs.value = {};
    return;
  }
  const next = { ...pickedJobs.value };
  for (const t of exportableTasks.value) next[t.job] = true;
  pickedJobs.value = next;
}

async function runBatchDeliveryExport() {
  const jobs = pickedJobList.value;
  if (!jobs.length) {
    ui.toast("请先勾选要导出的任务", "warn");
    return;
  }
  if (!delivPath.value.trim()) {
    ui.toast("请填写交付目标目录", "warn");
    return;
  }
  batchExporting.value = true;
  batchResults.value = [];
  batchSummary.value = "";
  try {
    const r = await fetch("/api/delivery/export", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        modules: [delivModFilter.value.toLowerCase()],
        path: delivPath.value.trim(),
        jobs,
      }),
    });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || "导出失败");
    batchResults.value = d.results || [];
    batchSummary.value = `完成 ${d.succeeded}/${d.total} → ${d.win || d.path}`;
    ui.toast(`导出完成：${d.succeeded}/${d.total}`, "success");
  } catch (e) {
    batchSummary.value = String((e as Error).message || e);
    ui.toast(batchSummary.value, "error");
  } finally {
    batchExporting.value = false;
  }
}

async function runPrecheck(jobId: string) {
  precheckJob.value = jobId;
  precheckLoading.value = true;
  precheckResult.value = null;
  precheckError.value = "";
  try {
    const r = await fetch(`/api/delivery/precheck?job=${encodeURIComponent(jobId)}`, { cache: "no-store" });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || `HTTP ${r.status}`);
    precheckResult.value = d;
  } catch (e) {
    precheckError.value = String((e as Error).message || e);
  } finally {
    precheckLoading.value = false;
  }
}

function openExportDrawer(row: any) {
  exportDatasetRow.value = row;
  exportJob.value = row.job;
  exportMode.value = row.training_eligible === true ? "formal" : "prelabel";
  exportError.value = "";
  exportResult.value = null;
}

async function runExport() {
  if (!exportJob.value || exporting.value) return;
  exporting.value = true;
  exportError.value = "";
  exportResult.value = null;
  try {
    const r = await fetch("/api/delivery/export_package", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ job: exportJob.value, mode: exportMode.value }),
    });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || `导出失败 (HTTP ${r.status})`);
    exportResult.value = d;
    ui.toast(`交付包已生成 (${d.file_count} 文件)`, "success");
    loadRecords();
  } catch (e) {
    exportError.value = String((e as Error).message || e);
  } finally {
    exporting.value = false;
  }
}

onMounted(async () => {
  try {
    const [r, pr] = await Promise.all([
      fetch("/api/delivery/datasets", { cache: "no-store" }),
      fetch("/api/delivery/presets", { cache: "no-store" }).catch(() => null),
      loadRecords(),
      tasksStore.initialized ? Promise.resolve() : tasksStore.fetchAll(true),
    ]);
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || "数据集列表不可读");
    datasets.value = d.datasets || [];
    if (pr && pr.ok) {
      const pd = await pr.json();
      if (Array.isArray(pd.presets) && pd.presets.length) delivPresets.value = pd.presets;
    }

    const qJob = String(route.query.job || "");
    if (qJob) {
      query.value = qJob;
      const found = datasets.value.find((x) => x.job === qJob);
      if (found) runPrecheck(found.job);
    }
  } catch (e) {
    error.value = String((e as Error).message || e);
  } finally {
    loading.value = false;
  }
});
</script>

<template>
  <div class="page">
    <div class="page-head">
      <h1>数据交付</h1>
      <div class="head-actions">
        <button type="button" class="btn secondary" @click="activeTab = 'batch_export'">
          OBJ / TSR / GND 批量导出
        </button>
        <button type="button" class="btn ghost" @click="activeTab = 'records'; loadRecords()">
          导出记录 ({{ records.length }})
        </button>
      </div>
    </div>

    <div v-if="loading" class="panel muted">加载中…</div>
    <div v-else-if="error" class="alert-box danger">
      <SvgIcon name="alert" :size="16" />
      <span>{{ error }}</span>
    </div>

    <template v-else>
      <div class="stat-row">
        <div class="stat-card"><span>数据集</span><b>{{ counts.ALL }}</b></div>
        <div class="stat-card warn"><span>待复核</span><b>{{ counts.pending }}</b></div>
        <div class="stat-card green"><span>XML 完整</span><b>{{ counts.complete }}</b></div>
        <div class="stat-card blue"><span>导出记录</span><b>{{ records.length }}</b></div>
      </div>

      <div class="filters">
        <div class="tabs">
          <button type="button" :class="{ active: activeTab === 'ALL' }" @click="activeTab = 'ALL'">
            全部 <small>{{ counts.ALL }}</small>
          </button>
          <button type="button" :class="{ active: activeTab === 'pending' }" @click="activeTab = 'pending'">
            待复核 <small>{{ counts.pending }}</small>
          </button>
          <button type="button" :class="{ active: activeTab === 'complete' }" @click="activeTab = 'complete'">
            完整匹配 <small>{{ counts.complete }}</small>
          </button>
          <button type="button" :class="{ active: activeTab === 'restricted' }" @click="activeTab = 'restricted'">
            训练受限 <small>{{ counts.restricted }}</small>
          </button>
          <button type="button" :class="{ active: activeTab === 'batch_export' }" @click="activeTab = 'batch_export'">
            按任务导出 (全模块)
          </button>
          <button type="button" :class="{ active: activeTab === 'records' }" @click="activeTab = 'records'; loadRecords()">
            导出记录 <small>{{ records.length }}</small>
          </button>
        </div>

        <div v-if="activeTab !== 'records' && activeTab !== 'batch_export'" class="filter-right">
          <div class="search-box">
            <SvgIcon name="search" :size="14" />
            <input v-model="query" placeholder="搜索数据集 / 任务 ID…" />
          </div>
        </div>
      </div>

      <!-- 全模块按任务交付导出（对齐旧版 OBJ/TSR/GND 格式导出 + 网盘目录浏览） -->
      <div v-if="activeTab === 'batch_export'" class="wb-layout">
        <div class="wb-main">
          <section class="panel">
            <div class="panel-head-row">
              <h2>交付目标路径</h2>
              <div style="display: flex; gap: 6px; flex-wrap: wrap">
                <button
                  v-for="pr in delivPresets"
                  :key="pr.path"
                  type="button"
                  class="chip-btn"
                  :class="{ active: delivPath === pr.path }"
                  @click="delivPath = pr.path; checkDelivPath()"
                >
                  {{ pr.label }}
                </button>
              </div>
            </div>
            <div class="path-row">
              <input v-model="delivPath" placeholder="/data/delivery 或 V:\ / W:\ 网盘目录" />
              <button type="button" class="btn secondary" @click="openBrowser('')">浏览目录</button>
              <button type="button" class="btn ghost" :disabled="delivChecking" @click="checkDelivPath">
                {{ delivChecking ? "检查中…" : "检查可写" }}
              </button>
            </div>
            <div
              v-if="delivCheckMsg"
              class="alert-box"
              :class="delivWritable ? 'info' : 'danger'"
              style="margin-top: 10px; margin-bottom: 0"
            >
              <span>{{ delivCheckMsg }}</span>
            </div>
          </section>

          <section class="panel">
            <div class="panel-head-row">
              <div class="tabs">
                <button
                  v-for="m in (['OBJ', 'TSR', 'GND'] as const)"
                  :key="m"
                  type="button"
                  :class="{ active: delivModFilter === m }"
                  @click="delivModFilter = m; pickedJobs = {}"
                >
                  {{ m }}
                </button>
              </div>
              <div style="display: flex; align-items: center; gap: 8px">
                <input v-model="delivTaskQuery" placeholder="搜索任务 ID…" style="height: 30px; width: 200px" />
                <button type="button" class="link-btn" @click="toggleAllDelivTasks(true)">全选</button>
                <button type="button" class="link-btn" @click="toggleAllDelivTasks(false)">清空</button>
              </div>
            </div>

            <div class="quota-table-wrap" style="max-height: 360px">
              <table class="quota-table">
                <thead>
                  <tr>
                    <th style="width: 38px"></th>
                    <th>任务 ID</th>
                    <th style="width: 90px">状态</th>
                    <th style="width: 90px">产出</th>
                  </tr>
                </thead>
                <tbody>
                  <tr
                    v-for="t in exportableTasks"
                    :key="t.job"
                    style="cursor: pointer"
                    @click="pickedJobs[t.job] = !pickedJobs[t.job]"
                  >
                    <td>
                      <input type="checkbox" :checked="Boolean(pickedJobs[t.job])" @click.stop="pickedJobs[t.job] = !pickedJobs[t.job]" />
                    </td>
                    <td class="mono">{{ t.job }}</td>
                    <td><span class="badge" :class="t.state">{{ t.state }}</span></td>
                    <td class="mono">{{ t.n || t.done || 0 }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>
        </div>

        <aside class="wb-rail">
          <section class="panel">
            <h2>批量导出</h2>
            <div class="kv-grid" style="margin-bottom: 12px">
              <div class="kv-item"><span>模块</span><b>{{ delivModFilter }}</b></div>
              <div class="kv-item"><span>已选任务</span><b class="mono">{{ pickedJobList.length }} 个</b></div>
              <div class="kv-item wide"><span>目标目录</span><b class="mono break">{{ delivPath }}</b></div>
            </div>
            <button
              type="button"
              class="btn"
              style="width: 100%"
              :disabled="batchExporting || !pickedJobList.length"
              @click="runBatchDeliveryExport"
            >
              {{ batchExporting ? "导出中…" : `导出选中 (${pickedJobList.length})` }}
            </button>
            <div v-if="batchSummary" class="muted mono" style="margin-top: 10px">{{ batchSummary }}</div>
            <div v-if="batchResults.length" style="margin-top: 8px; display: flex; flex-direction: column; gap: 4px; max-height: 220px; overflow-y: auto">
              <div
                v-for="(br, idx) in batchResults"
                :key="idx"
                class="mono"
                style="font-size: 11.5px"
                :style="{ color: br.ok ? 'var(--success)' : 'var(--danger)' }"
              >
                {{ br.ok ? "✓" : "✕" }} {{ br.job }} {{ br.count !== undefined ? `${br.count}/${br.total || "?"}` : br.error || "" }}
              </div>
            </div>
          </section>
        </aside>
      </div>

      <!-- 导出历史台账 -->
      <div v-else-if="activeTab === 'records'" class="table-wrap">
        <table class="data-table">
          <colgroup>
            <col style="width: 170px" />
            <col style="width: 240px" />
            <col style="width: 120px" />
            <col style="width: 90px" />
            <col />
          </colgroup>
          <thead>
            <tr>
              <th>时间</th>
              <th>任务 ID</th>
              <th>模式</th>
              <th>文件数</th>
              <th>输出目录</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(r, idx) in records" :key="idx">
              <td class="mono muted">{{ new Date((r.created || 0) * 1000).toLocaleString() }}</td>
              <td class="mono">{{ r.job }}</td>
              <td><span class="badge info mono">{{ r.mode }}</span></td>
              <td class="num">{{ r.file_count }}</td>
              <td>
                <div style="display: flex; align-items: center; gap: 6px">
                  <span class="mono truncate" :title="r.out">{{ r.out }}</span>
                  <button type="button" class="icon-btn" @click="ui.copyText(r.out, '导出目录')">
                    <SvgIcon name="copy" :size="12" />
                  </button>
                </div>
              </td>
            </tr>
            <tr v-if="!records.length">
              <td colspan="5" class="empty">暂无导出记录</td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 数据集交付表 -->
      <template v-else>
        <div class="table-wrap">
          <table class="data-table">
            <colgroup>
              <col style="width: 26%" />
              <col style="width: 80px" />
              <col style="width: 84px" />
              <col style="width: 146px" />
              <col style="width: 116px" />
              <col style="width: 150px" />
              <col style="width: 96px" />
              <col style="width: 196px" />
            </colgroup>
            <thead>
              <tr>
                <th>数据集 / 任务</th>
                <th>图片</th>
                <th>目标</th>
                <th>QC</th>
                <th>标注状态</th>
                <th>人工复核</th>
                <th>训练准入</th>
                <th class="col-sticky-right">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="d in paged" :key="d.job">
                <td>
                  <div class="task-title-cell">
                    <strong :title="d.dataset || d.job">{{ d.dataset || d.job }}</strong>
                    <span class="mono muted truncate" :title="d.job">{{ d.job }}</span>
                  </div>
                </td>
                <td class="num">{{ d.frames }}</td>
                <td class="num">{{ d.targets ?? "—" }}</td>
                <td>
                  <span class="mono">{{ pct(d.auto_qc_rate) }}</span>
                  <span class="badge" :class="d.quality_status" style="margin-left: 6px">{{ stateCn(d.quality_status) }}</span>
                </td>
                <td><span class="badge" :class="d.annotation_status">{{ stateCn(d.annotation_status) }}</span></td>
                <td class="mono muted">✓{{ d.review?.approved || 0 }} · ✕{{ d.review?.issue || 0 }} · ●{{ d.review?.pending || 0 }}</td>
                <td>
                  <span class="badge" :class="d.training_eligible === true ? 'success' : 'restricted'">
                    {{ d.training_eligible === true ? "通过" : "受限" }}
                  </span>
                </td>
                <td class="col-sticky-right">
                  <div class="row-actions">
                    <button type="button" class="btn sm secondary" @click="runPrecheck(d.job)">预检</button>
                    <button type="button" class="btn sm" @click="openExportDrawer(d)">导出</button>
                    <router-link class="link-btn" :to="`/quality/${encodeURIComponent(d.job)}`">报告</router-link>
                  </div>
                </td>
              </tr>
              <tr v-if="!filtered.length">
                <td colspan="8" class="empty">暂无匹配数据集</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="pager">
          <span>共 <b>{{ filtered.length }}</b> 个 · 第 {{ page }} / {{ pageCount }} 页</span>
          <div class="pager-btns">
            <button type="button" class="btn sm ghost" :disabled="page <= 1" @click="page = Math.max(1, page - 1)">上一页</button>
            <button type="button" class="btn sm ghost" :disabled="page >= pageCount" @click="page = Math.min(pageCount, page + 1)">下一页</button>
          </div>
        </div>
      </template>
    </template>

    <!-- 预检抽屉 -->
    <SlideDrawer :open="Boolean(precheckJob)" title="交付预检" :subtitle="precheckJob" width="520px" @close="precheckJob = ''">
      <div v-if="precheckLoading" class="panel muted">检查中…</div>
      <div v-else-if="precheckError" class="alert-box danger"><SvgIcon name="alert" :size="16" /><span>{{ precheckError }}</span></div>
      <template v-else-if="precheckResult">
        <div class="alert-box" :class="precheckResult.pass ? 'info' : 'danger'">
          <SvgIcon :name="precheckResult.pass ? 'check' : 'alert'" :size="16" />
          <strong>{{ precheckResult.pass ? "预检通过" : "存在失败项" }}</strong>
        </div>
        <section class="panel" style="padding: 0; overflow: hidden">
          <table class="quota-table">
            <thead><tr><th>检查项</th><th style="width: 76px">状态</th><th>详情</th></tr></thead>
            <tbody>
              <tr v-for="c in precheckResult.checks" :key="c.name">
                <td><strong>{{ c.name }}</strong></td>
                <td><span class="badge" :class="c.status === 'PASS' ? 'success' : c.status === 'WARN' ? 'warn' : 'danger'">{{ c.status }}</span></td>
                <td class="mono muted">{{ c.detail }}</td>
              </tr>
            </tbody>
          </table>
        </section>
      </template>
      <template #footer>
        <button type="button" class="btn ghost" @click="precheckJob = ''">关闭</button>
        <button v-if="precheckResult?.pass" type="button" class="btn" @click="const row = datasets.find((x) => x.job === precheckJob) || { job: precheckJob }; precheckJob = ''; openExportDrawer(row)">
          打包导出 →
        </button>
      </template>
    </SlideDrawer>

    <!-- 四模式导出抽屉 -->
    <SlideDrawer :open="Boolean(exportJob)" title="导出交付包" :subtitle="exportJob" width="480px" @close="exportJob = ''">
      <section class="panel">
        <div style="display: flex; flex-direction: column; gap: 8px">
          <button
            v-for="m in EXPORT_MODES"
            :key="m.key"
            type="button"
            class="strategy-card"
            :class="{ active: exportMode === m.key }"
            :disabled="m.key === 'formal' && exportDatasetRow && exportDatasetRow.training_eligible !== true"
            @click="exportMode = m.key"
          >
            <div style="display: flex; justify-content: space-between; width: 100%; align-items: center">
              <strong>{{ m.title }}</strong>
              <span v-if="m.key === 'formal' && exportDatasetRow && exportDatasetRow.training_eligible !== true" class="badge danger">受限</span>
              <span v-else class="badge neutral mono">{{ m.tag }}</span>
            </div>
          </button>
        </div>
      </section>

      <div v-if="exportError" class="alert-box danger"><SvgIcon name="alert" :size="16" /><span>{{ exportError }}</span></div>

      <div v-if="exportResult" class="check-card">
        <div class="check-head">
          <span class="check-ok"><SvgIcon name="check" :size="15" /> 导出完成</span>
          <span class="badge info mono">{{ exportResult.file_count }} 文件</span>
        </div>
        <div style="display: flex; align-items: center; gap: 6px">
          <b class="mono break" style="font-size: 12px">{{ exportResult.out }}</b>
          <button type="button" class="icon-btn" @click="ui.copyText(exportResult.out, '导出路径')"><SvgIcon name="copy" :size="13" /></button>
        </div>
      </div>

      <template #footer>
        <button type="button" class="btn ghost" @click="exportJob = ''">关闭</button>
        <button type="button" class="btn" :disabled="exporting" @click="runExport">{{ exporting ? "导出中…" : "执行导出" }}</button>
      </template>
    </SlideDrawer>

    <!-- 网盘/服务器目录浏览抽屉 (/api/delivery/browse) -->
    <SlideDrawer :open="browseOpen" title="选择交付目录" :subtitle="browseCur" width="520px" @close="browseOpen = false">
      <div style="display: flex; gap: 6px; flex-wrap: wrap">
        <button v-for="rt in browseRoots" :key="rt.path" type="button" class="chip-btn" @click="openBrowser(rt.path)">
          {{ rt.label }}
        </button>
      </div>
      <div v-if="browseLoading" class="muted">读取目录…</div>
      <div v-else-if="browseError" class="alert-box danger">{{ browseError }}</div>
      <div v-else class="obj-target-list">
        <div v-if="browseParent" class="obj-target-item" @click="openBrowser(browseParent)">
          <span class="muted">⬆ 返回上一级</span>
        </div>
        <div v-for="d in browseDirs" :key="d.path" class="obj-target-item" @click="openBrowser(d.win || d.path)">
          <span class="mono">{{ d.name }}</span>
          <span class="muted">→</span>
        </div>
      </div>
      <template #footer>
        <button type="button" class="btn ghost" @click="browseOpen = false">取消</button>
        <button type="button" class="btn" @click="confirmBrowsePick">选择此目录</button>
      </template>
    </SlideDrawer>
  </div>
</template>
