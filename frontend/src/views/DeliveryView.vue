<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

const datasets = ref<any[]>([]);
const loading = ref(true);
const error = ref("");
const query = ref("");
const filter = ref("ALL");
const precheckJob = ref("");
const precheckLoading = ref(false);
const precheckResult = ref<any>(null);
const precheckError = ref("");
const exportJob = ref("");
const exportMode = ref("preview");
const exporting = ref(false);
const exportError = ref("");
const exportResult = ref<any>(null);
const records = ref<any[]>([]);
const showRecords = ref(false);

const counts = computed(() => {
  const c: Record<string, number> = { ALL: datasets.value.length, pending: 0, prelabel: 0, complete: 0, restricted: 0 };
  for (const d of datasets.value) {
    if (d.quality_status === "pending_review") c.pending++;
    if (d.annotation_status === "prelabel_only") c.prelabel++;
    if (d.annotation_status === "complete") c.complete++;
    if (d.training_eligible !== true) c.restricted++;
  }
  return c;
});

const filtered = computed(() => {
  const q = query.value.trim().toLowerCase();
  return datasets.value.filter((d) => {
    if (filter.value === "pending" && d.quality_status !== "pending_review") return false;
    if (filter.value === "prelabel" && d.annotation_status !== "prelabel_only") return false;
    if (filter.value === "complete" && d.annotation_status !== "complete") return false;
    if (filter.value === "restricted" && d.training_eligible === true) return false;
    if (!q) return true;
    return `${d.job} ${d.dataset} ${d.source}`.toLowerCase().includes(q);
  });
});

function stateCn(s?: string) {
  return ({
    complete: "完整匹配", partial: "部分匹配", prelabel_only: "仅预标注", unknown: "未知",
    passed: "通过", pending_review: "待复核", unchecked: "未检查", failed: "未通过",
  } as Record<string, string>)[s || ""] || s || "未知";
}
function pct(v: any) {
  return v == null ? "—" : `${(Number(v) * 100).toFixed(1)}%`;
}

async function runPrecheck(job: string) {
  precheckJob.value = job;
  precheckLoading.value = true;
  precheckResult.value = null;
  precheckError.value = "";
  try {
    const r = await fetch(`/api/delivery/precheck?job=${encodeURIComponent(job)}`, { cache: "no-store" });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || `HTTP ${r.status}`);
    precheckResult.value = d;
  } catch (e) {
    precheckError.value = String((e as Error).message || e);
  } finally {
    precheckLoading.value = false;
  }
}

function openExport(job: string) {
  exportJob.value = job;
  exportMode.value = "preview";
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
    if (!r.ok || !d.ok) throw new Error(d.error || `HTTP ${r.status}`);
    exportResult.value = d;
  } catch (e) {
    exportError.value = String((e as Error).message || e);
  } finally {
    exporting.value = false;
  }
}

onMounted(async () => {
  try {
    const r = await fetch("/api/delivery/datasets", { cache: "no-store" });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || "数据集列表不可读");
    datasets.value = d.datasets || [];
  } catch (e) {
    error.value = String((e as Error).message || e);
  } finally {
    loading.value = false;
  }
});

async function loadRecords() {
  showRecords.value = true;
  try {
    const r = await fetch("/api/delivery/export_records", { cache: "no-store" });
    if (r.ok) records.value = (await r.json()).records || [];
  } catch (_) {}
}
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1>数据交付</h1>
        <p class="sub">2.0.0 起步 · 数据集交付前检查视图；正式导出暂仍使用旧版导出入口</p>
      </div>
      <a class="btn ghost" href="/legacy/">旧版导出</a>
    </div>
    <div v-if="loading" class="panel muted">加载数据集…</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <template v-else>
      <div class="stat-row">
        <div class="stat-card"><span>数据集总数</span><b>{{ counts.ALL }}</b></div>
        <div class="stat-card blue"><span>待复核</span><b>{{ counts.pending }}</b></div>
        <div class="stat-card green"><span>XML 完整匹配</span><b>{{ counts.complete }}</b></div>
        <div class="stat-card red"><span>训练受限</span><b>{{ counts.restricted }}</b></div>
      </div>
      <div class="filters">
        <div class="tabs">
          <button :class="{ active: filter === 'ALL' }" @click="filter = 'ALL'">全部</button>
          <button :class="{ active: filter === 'pending' }" @click="filter = 'pending'">待复核</button>
          <button :class="{ active: filter === 'prelabel' }" @click="filter = 'prelabel'">仅预标注</button>
          <button :class="{ active: filter === 'complete' }" @click="filter = 'complete'">完整匹配</button>
          <button :class="{ active: filter === 'restricted' }" @click="filter = 'restricted'">训练受限</button>
        </div>
        <div class="filter-right">
          <input v-model="query" placeholder="搜索任务 / 数据集 / 路径…" />
          <button class="btn ghost" @click="loadRecords">导出记录</button>
        </div>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>数据集 / 任务</th><th>图片</th><th>目标</th><th>QC</th>
              <th>标注状态</th><th>人工复核</th><th>训练资格</th><th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="d in filtered" :key="d.job">
              <td>
                <strong>{{ d.dataset || d.job }}</strong>
                <div class="mono muted">{{ d.job }}</div>
              </td>
              <td class="num">{{ d.frames }}</td>
              <td class="num">{{ d.targets ?? "—" }}</td>
              <td class="num" :class="{ 'warn-text': d.quality_status === 'pending_review' }">{{ pct(d.auto_qc_rate) }} · {{ stateCn(d.quality_status) }}</td>
              <td>{{ stateCn(d.annotation_status) }}</td>
              <td>通过{{ d.review?.approved || 0 }} / 问题{{ d.review?.issue || 0 }} / 待复核{{ d.review?.pending || 0 }}</td>
              <td>{{ d.training_eligible === true ? "通过" : "受限" }}</td>
              <td class="ops">
                <router-link class="link-btn" :to="`/quality/${encodeURIComponent(d.job)}`">质量报告</router-link>
                <router-link class="link-btn" :to="`/results/${encodeURIComponent(d.job)}`">结果</router-link>
                <button class="link-btn" @click="runPrecheck(d.job)">预检</button>
                <button class="link-btn" @click="openExport(d.job)">导出</button>
                <a class="link-btn" href="/legacy/">旧版导出</a>
              </td>
            </tr>
            <tr v-if="!filtered.length"><td colspan="8" class="empty">暂无匹配数据集</td></tr>
          </tbody>
        </table>
      </div>
      <p class="muted" style="margin-top: 10px">
        导出包支持 preview / prelabel / qc / formal，生成 manifest 校验和与导出记录；正式包仍受 training_eligible 限制。
      </p>
      <section v-if="showRecords" class="panel" style="margin-top: 14px">
        <div class="detail-head">
          <strong>导出记录（最近 200 条）</strong>
          <button class="link-btn" @click="showRecords = false">关闭</button>
        </div>
        <div v-if="!records.length" class="muted">暂无导出记录。</div>
        <table v-else class="quota-table">
          <thead><tr><th>时间</th><th>任务</th><th>模式</th><th>文件数</th><th>输出目录</th></tr></thead>
          <tbody>
            <tr v-for="(r, i) in records" :key="i">
              <td>{{ new Date((r.created || 0) * 1000).toLocaleString() }}</td>
              <td class="mono">{{ r.job }}</td>
              <td>{{ r.mode }}</td>
              <td>{{ r.file_count }}</td>
              <td class="break">{{ r.out }}</td>
            </tr>
          </tbody>
        </table>
      </section>
      <section v-if="precheckJob" class="panel precheck-panel">
        <div class="detail-head">
          <strong>交付预检 · {{ precheckJob }}</strong>
          <button class="link-btn" @click="precheckJob = ''; precheckResult = null">关闭</button>
        </div>
        <div v-if="precheckLoading" class="muted">检查中…</div>
        <div v-else-if="precheckError" class="error">{{ precheckError }}</div>
        <template v-else-if="precheckResult">
          <div class="precheck-summary" :class="precheckResult.pass ? 'pass' : 'fail'">
            {{ precheckResult.pass ? "✓ 预检通过" : "✗ 预检存在失败项" }}
          </div>
          <table class="quota-table">
            <thead><tr><th>检查项</th><th>状态</th><th>详情</th></tr></thead>
            <tbody>
              <tr v-for="c in precheckResult.checks" :key="c.name">
                <td>{{ c.name }}</td>
                <td :class="'check-' + String(c.status).toLowerCase()">{{ c.status }}</td>
                <td>{{ c.detail }}</td>
              </tr>
            </tbody>
          </table>
        </template>
      </section>
      <section v-if="exportJob" class="panel precheck-panel">
        <div class="detail-head">
          <strong>导出交付包 · {{ exportJob }}</strong>
          <button class="link-btn" @click="exportJob = ''; exportResult = null">关闭</button>
        </div>
        <div class="filters" style="margin-bottom: 8px">
          <select v-model="exportMode" class="state-filter">
            <option value="preview">预览包（仅图片 + manifest）</option>
            <option value="prelabel">预标注包（图片 + annotations + XML）</option>
            <option value="qc">质检通过包（需 QC ≥ 90%）</option>
            <option value="formal">正式交付包（需 training_eligible=true）</option>
          </select>
          <button class="btn" :disabled="exporting" @click="runExport">{{ exporting ? "导出中…" : "执行导出" }}</button>
        </div>
        <p class="muted">导出写入 /data/delivery/v2/&lt;job&gt;/&lt;mode&gt;_时间/，硬链接优先避免重复占用空间，并生成 manifest.json 与 export_records.jsonl。</p>
        <div v-if="exportError" class="error">{{ exportError }}</div>
        <div v-if="exportResult" class="check-card">
          <strong>导出成功</strong>
          <div class="kv" style="margin-top: 8px">
            <span>输出目录</span><b class="break">{{ exportResult.out }}</b>
            <span>文件数量</span><b>{{ exportResult.file_count }}</b>
            <span>模式</span><b>{{ exportResult.mode }}</b>
          </div>
        </div>
      </section>
    </template>
  </div>
</template>
