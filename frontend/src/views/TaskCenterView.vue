<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { useTasksStore, type TaskRow } from "../stores/tasks";

const store = useTasksStore();
const activeModule = ref("ALL");
const activeState = ref("ALL");
const query = ref("");
const timer = ref<number | null>(null);
const page = ref(1);
const pageSize = 15;
const selectedJob = ref("");

const filtered = computed(() => {
  const q = query.value.trim().toLowerCase();
  return store.tasks.filter((t) => {
    if (activeModule.value !== "ALL" && t.module !== activeModule.value) return false;
    if (activeState.value !== "ALL") {
      const s = t.state || "";
      if (activeState.value === "failed" ? !(s === "failed" || s === "stopped") : s !== activeState.value) return false;
    }
    if (!q) return true;
    return `${t.job} ${t.module} ${t.source || ""}`.toLowerCase().includes(q);
  });
});

const paged = computed(() => {
  const start = (page.value - 1) * pageSize;
  return filtered.value.slice(start, start + pageSize);
});

const pageCount = computed(() => Math.max(1, Math.ceil(filtered.value.length / pageSize)));
const selectedDetail = computed(() => store.details[selectedJob.value] || null);
const stats = computed(() => {
  let running = 0, done = 0, failed = 0;
  for (const t of store.tasks) {
    const s = t.state || "";
    if (s === "running" || s === "queued") running++;
    else if (s === "failed" || s === "stopped") failed++;
    else if (s === "done") done++;
  }
  return { total: store.tasks.length, running, done, failed };
});

watch([activeModule, activeState, query], () => {
  page.value = 1;
});

const counts = computed(() => {
  const out: Record<string, number> = { ALL: store.tasks.length, TSR: 0, OBJ: 0, GND: 0 };
  for (const t of store.tasks) out[t.module] = (out[t.module] || 0) + 1;
  return out;
});

function stateLabel(s?: string) {
  return (
    { done: "已完成", running: "运行中", queued: "排队中", failed: "失败", stopped: "已停止" } as Record<string, string>
  )[s || ""] || s || "未知";
}

function openLegacy(t: TaskRow) {
  window.location.href = "/";
}

function selectTask(t: TaskRow) {
  selectedJob.value = t.job;
  store.fetchDetail(t.job);
}

function stateCn(s?: string) {
  return (
    {
      done: "完成",
      running: "运行",
      queued: "排队",
      failed: "失败",
      stopped: "停止",
      unknown: "未知",
      satisfied: "已满足",
      unmet: "未满足",
      none: "无配额",
      passed: "通过",
      failed_quality: "未通过",
      pending_review: "待复核",
      unchecked: "未检查",
      complete: "完整",
      partial: "部分",
      prelabel_only: "仅预标注",
      not_exported: "未导出",
    } as Record<string, string>
  )[s || ""] || s || "未知";
}

function pct(v?: number) {
  return v == null ? "—" : `${(v * 100).toFixed(1)}%`;
}

onMounted(() => {
  store.fetchAll();
  timer.value = window.setInterval(() => {
    if (!document.hidden) store.fetchAll();
  }, 15000) as unknown as number;
});
onUnmounted(() => {
  if (timer.value) window.clearInterval(timer.value);
});
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1>任务中心</h1>
        <p class="sub">PerceptionSim 2.0 试点壳 · 任务列表只读接入，创建入口仍在旧版工作台</p>
      </div>
      <div class="head-actions">
        <span class="sync-note">最近同步 {{ store.lastSync ? new Date(store.lastSync).toLocaleTimeString() : "—" }}</span>
        <button class="btn" @click="store.fetchAll()" :disabled="store.loading">
          {{ store.loading ? "刷新中…" : "刷新" }}
        </button>
      </div>
    </div>
    <div v-if="store.error" class="error">加载失败：{{ store.error }}</div>
    <div class="stat-row">
      <div class="stat-card"><span>全部任务</span><b>{{ stats.total }}</b></div>
      <div class="stat-card blue"><span>运行 / 排队</span><b>{{ stats.running }}</b></div>
      <div class="stat-card green"><span>已完成</span><b>{{ stats.done }}</b></div>
      <div class="stat-card red"><span>失败 / 停止</span><b>{{ stats.failed }}</b></div>
    </div>
    <div class="filters">
      <div class="tabs">
        <button
          v-for="m in ['ALL', 'TSR', 'OBJ', 'GND']"
          :key="m"
          :class="{ active: activeModule === m }"
          @click="activeModule = m"
        >
          {{ m === "ALL" ? "全部" : m }} <small>{{ counts[m] || 0 }}</small>
        </button>
      </div>
      <div class="filter-right">
        <input v-model="query" placeholder="搜索任务 ID / 路径…" />
        <select v-model="activeState" class="state-filter">
          <option value="ALL">全部状态</option>
          <option value="running">运行中</option>
          <option value="queued">排队中</option>
          <option value="done">已完成</option>
          <option value="failed">失败 / 停止</option>
        </select>
      </div>
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>模块</th>
            <th>状态</th>
            <th>任务 ID</th>
            <th>国家</th>
            <th>产出</th>
            <th>数据路径</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="t in paged" :key="t.job" :class="{ selected: selectedJob === t.job }" @click="selectTask(t)">
            <td><span class="mod" :class="t.module.toLowerCase()">{{ t.module }}</span></td>
            <td><span class="state" :class="t.state">{{ stateLabel(t.state) }}</span></td>
            <td class="mono">{{ t.job }}</td>
            <td>{{ t.country || "—" }}</td>
            <td class="num">{{ t.n ?? 0 }}</td>
            <td class="path" :title="t.source || ''">{{ t.source || "—" }}</td>
            <td>
              <router-link v-if="t.module === 'TSR'" class="link-btn" :to="`/results/${encodeURIComponent(t.job)}`" @click.stop>结果</router-link>
              <button class="link-btn" @click.stop="openLegacy(t)">旧版查看</button>
            </td>
          </tr>
          <tr v-if="!filtered.length">
            <td colspan="7" class="empty">{{ store.loading ? "加载中…" : "暂无任务" }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="pager">
      <button @click="page = Math.max(1, page - 1)" :disabled="page <= 1">上一页</button>
      <span>第 {{ page }} / {{ pageCount }} 页 · 共 {{ filtered.length }} 条</span>
      <button @click="page = Math.min(pageCount, page + 1)" :disabled="page >= pageCount">下一页</button>
    </div>
    <section v-if="selectedJob" class="detail">
      <div class="detail-head">
        <strong>{{ selectedJob }}</strong>
        <div>
          <button class="link-btn" @click="store.fetchDetail(selectedJob, true)">刷新详情</button>
          <button class="link-btn" style="margin-left: 12px" @click="selectedJob = ''">关闭</button>
        </div>
      </div>
      <div v-if="store.detailLoading" class="muted">加载详情…</div>
      <div v-else-if="selectedDetail" class="detail-grid">
        <div><span>版本</span><b>{{ selectedDetail.version || selectedDetail.renderer || "未记录" }}</b></div>
        <div><span>数据集</span><b>{{ selectedDetail.dataset || "—" }}</b></div>
        <div><span>国家</span><b>{{ selectedDetail.country || "—" }}</b></div>
        <div><span>图片数</span><b>{{ selectedDetail.n ?? "—" }}</b></div>
        <div><span>意图配额</span><b>{{ selectedDetail.targets_planned ?? "—" }}</b></div>
        <div><span>实际产出</span><b>{{ selectedDetail.targets_actual ?? "—" }}</b></div>
        <div><span>配额缺口</span><b :class="{ warn: selectedDetail.quota_gap }">{{ selectedDetail.quota_gap ?? "—" }}</b></div>
        <div><span>自动质检</span><b>{{ pct(selectedDetail.auto_qc_rate) }}</b></div>
        <div><span>训练资格</span><b>{{ selectedDetail.training_eligible ? "通过" : "未通过" }}</b></div>
        <div><span>任务状态</span><b>{{ stateCn(selectedDetail.statuses?.run) }}</b></div>
        <div><span>配额状态</span><b>{{ stateCn(selectedDetail.statuses?.quota) }}</b></div>
        <div><span>质量状态</span><b>{{ stateCn(selectedDetail.statuses?.quality) }}</b></div>
        <div><span>标注状态</span><b>{{ stateCn(selectedDetail.statuses?.annotation) }}</b></div>
        <div><span>交付状态</span><b>{{ stateCn(selectedDetail.statuses?.delivery) }}</b></div>
        <div class="wide"><span>数据路径</span><b>{{ selectedDetail.source_root || selectedDetail.source_path || "—" }}</b></div>
        <div v-if="selectedDetail.quota_shortfall && Object.keys(selectedDetail.quota_shortfall).length" class="wide">
          <span>缺额明细</span><b>{{ Object.entries(selectedDetail.quota_shortfall).map(([k,v]) => `${k}: ${v}`).join(" · ") }}</b>
          <router-link class="link-btn" :to="`/workbench?parent=${encodeURIComponent(selectedJob)}`">仅补齐缺额</router-link>
        </div>
        <div v-if="selectedDetail.parent_job_id" class="wide">
          <span>父任务</span>
          <router-link class="link-btn" to="/tasks">{{ selectedDetail.parent_job_id }}</router-link>
        </div>
        <div v-if="selectedDetail.dir" class="wide">
          <span>结果查看</span>
          <router-link class="link-btn" :to="`/results/${encodeURIComponent(selectedJob)}`">在 V2 对比查看器中打开</router-link>
          <router-link class="link-btn" style="margin-left: 12px" :to="`/quality/${encodeURIComponent(selectedJob)}`">查看质量报告</router-link>
        </div>
      </div>
    </section>
  </div>
</template>
