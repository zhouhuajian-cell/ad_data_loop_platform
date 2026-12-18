<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useUiStore } from "../stores/ui";
import SvgIcon from "../components/SvgIcon.vue";
import ClipFlow from "./ClipFlow.vue";

const route = useRoute();
const router = useRouter();
const ui = useUiStore();

const tab = ref<"real" | "sim" | "datasets" | "clips">("real");
const loading = ref(false);
const error = ref("");

// Real data state (Mining + Clip 9-dim)
const miningTotalFrames = ref(0);
const miningProjectCount = ref(0);
const cleanPoolsCount = ref(0);
const cleanPoolsFrames = ref(0);

const CLIP_DIMS = [
  { key: "time", label: "时段 / 光照" },
  { key: "weather", label: "天气" },
  { key: "scene", label: "道路场景" },
  { key: "traffic_sign", label: "交通标志" },
  { key: "objects", label: "交通参与者" },
  { key: "road_shape", label: "道路形态" },
  { key: "road_surface", label: "路面状况" },
  { key: "junction", label: "路口形态" },
  { key: "events", label: "交通事件" },
] as const;

const clipProjects = ref<any[]>([]);
const clipProject = ref("");
const clipTotal = ref(0);
const clipDimMap = ref<Record<string, { val: string; n: number }[]>>({});
const clipLoading = ref(false);

// Simulation data state (TSR classes, quota, country, OBJ classes)
const simCountry = ref("");
const simStats = ref<any>(null);
const simLoading = ref(false);
const assets = ref<any>(null);
const datasets = ref<any[]>([]);

// Dataset table filters & export (aligned with TaskCenterView)
const query = ref("");
const country = ref("");
const quality = ref("");
const moduleFilter = ref("ALL");
const selectedJobs = ref<Record<string, boolean>>({});
const exportPath = ref("/mnt/Data_Platform/delivery");
const exporting = ref(false);

const palette = ["#3b82f6", "#10b981", "#f59e0b", "#a855f7", "#ec4899", "#06b6d4", "#f97316", "#84cc16"];

function makeConicDonut(items: { name: string; count: number }[]) {
  const total = items.reduce((s, x) => s + x.count, 0) || 1;
  let acc = 0;
  const parts = items.map((x, i) => {
    const from = acc;
    acc += (x.count / total) * 100;
    return `${palette[i % palette.length]} ${from.toFixed(2)}% ${acc.toFixed(2)}%`;
  });
  return {
    total,
    bg: items.length ? `conic-gradient(${parts.join(",")})` : "rgba(255,255,255,0.06)",
    legend: items.slice(0, 5).map((x, i) => ({
      ...x,
      pct: Math.round((x.count / total) * 100),
      color: palette[i % palette.length],
    })),
  };
}

function cleanFacets(list: { val: string; n: number }[], limit = 6) {
  const arr = (list || [])
    .filter((x) => x.val && !/^[a-z_]+$/i.test(x.val) && x.val !== "无标识")
    .slice(0, limit);
  const max = Math.max(1, ...arr.map((x) => x.n));
  return arr.map((x) => ({ name: x.val, count: x.n, pct: Math.round((x.n / max) * 100) }));
}

const realClipProjects = computed(() => {
  const list = clipProjects.value || [];
  const filtered = list.filter((p: any) => !/^E2E_SI_/i.test(String(p.project || "")));
  return filtered.length ? filtered : list;
});

const clip9Cards = computed(() =>
  CLIP_DIMS.map((d) => {
    const bars = cleanFacets(clipDimMap.value[d.key] || [], 6);
    const donut = makeConicDonut(bars.map((x) => ({ name: x.name, count: x.count })));
    return { ...d, bars, donut };
  }),
);

// Simulation computed charts
const simQuotaRate = computed(() => {
  const p = Number(simStats.value?.targets_planned || 0);
  const a = Number(simStats.value?.targets_actual || 0);
  if (!p) return "—";
  return `${Math.min(100, (a / p) * 100).toFixed(1)}%`;
});

const simTsrCatDonut = computed(() =>
  makeConicDonut((simStats.value?.tsr_categories || []).map((x: any) => ({ name: x.name, count: Number(x.count || 0) }))),
);

const simCountryDonut = computed(() =>
  makeConicDonut(
    (simStats.value?.countries || [])
      .slice(0, 6)
      .map((x: any) => ({ name: x.name, count: Number(x.targets || x.frames || 0) })),
  ),
);

const objClassDonut = computed(() => {
  const c = assets.value?.obj?.classes || {};
  const list = Object.entries(c)
    .map(([name, count]) => ({ name, count: Number(count || 0) }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 6);
  return makeConicDonut(list);
});

const simTsrClasses = computed(() => {
  const list: { name: string; count: number }[] = (simStats.value?.tsr_classes || []).slice(0, 24);
  const max = Math.max(1, ...list.map((x) => x.count));
  return list.map((x) => ({ ...x, pct: Math.round((x.count / max) * 100) }));
});

// Dataset table filters
const datasetsFiltered = computed(() =>
  datasets.value.filter((d: any) => {
    const mod = String(d.module || "TSR").toUpperCase();
    if (moduleFilter.value !== "ALL" && mod !== moduleFilter.value) return false;
    if (country.value && d.country !== country.value) return false;
    if (quality.value && (d.quality_status || "unchecked") !== quality.value) return false;
    const q = query.value.trim().toLowerCase();
    if (q && !`${d.job} ${d.dataset || ""} ${d.country || ""}`.toLowerCase().includes(q)) return false;
    return true;
  }),
);
const selectedJobList = computed(() => datasetsFiltered.value.filter((d: any) => selectedJobs.value[d.job]));
const allFilteredSelected = computed(
  () => datasetsFiltered.value.length > 0 && datasetsFiltered.value.every((d: any) => selectedJobs.value[d.job]),
);
const countries = computed(() => [...new Set(datasets.value.map((d: any) => d.country).filter(Boolean))]);

function fmtCompact(n: number) {
  if (!n) return "0";
  if (n >= 10000) return `${(n / 10000).toFixed(1)}w`;
  return n.toLocaleString();
}

function fmtTime(v: any) {
  if (!v) return "—";
  const n = Number(v);
  if (Number.isFinite(n) && n > 1e9) {
    const d = new Date(n < 1e11 ? n * 1000 : n);
    return `${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")} ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
  }
  return String(v);
}

function qualityLabel(s?: string) {
  return ({ passed: "质检通过", pending_review: "待复核", failed: "未通过", unchecked: "未检查" } as Record<string, string>)[s || "unchecked"] || s || "未检查";
}

function qualityClass(s?: string) {
  if (s === "passed") return "done";
  if (s === "failed") return "failed";
  if (s === "pending_review") return "running";
  return "queued";
}

function annLabel(s?: string) {
  return ({ complete: "XML 完整", partial: "部分匹配", prelabel_only: "仅预标注", unknown: "未知" } as Record<string, string>)[s || "unknown"] || s || "未知";
}

function toggleAllFiltered(checked: boolean) {
  const next = { ...selectedJobs.value };
  for (const d of datasetsFiltered.value) {
    if (checked) next[d.job] = true;
    else delete next[d.job];
  }
  selectedJobs.value = next;
}

async function exportDatasets(list: any[]) {
  if (!list.length) return ui.toast("请先勾选要导出的数据集", "warn");
  const target = exportPath.value.trim();
  if (!target) return ui.toast("请填写导出目标目录", "warn");
  exporting.value = true;
  try {
    const mods = [...new Set(list.map((d: any) => String(d.module || "TSR").toLowerCase()))];
    const jobs = list.map((d: any) => d.job);
    const r = await fetch("/api/delivery/export", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ modules: mods, path: target, jobs }),
    });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || "导出失败");
    ui.toast(`导出完成：${d.succeeded ?? jobs.length}/${d.total ?? jobs.length} → ${d.win || d.path || target}`, "success");
  } catch (e: any) {
    ui.toast(String(e?.message || e || "导出失败"), "error");
  } finally {
    exporting.value = false;
  }
}

async function loadClipDims() {
  clipLoading.value = true;
  try {
    const p = clipProject.value ? `&project=${encodeURIComponent(clipProject.value)}` : "";
    const responses = await Promise.all(
      CLIP_DIMS.map((d) => fetch(`/api/clip-flow?dim=${d.key}${p}`).then((r) => r.json())),
    );
    const first = responses[0] || {};
    clipProjects.value = first.projects || clipProjects.value;
    if (!clipProject.value) clipProject.value = first.project || clipProjects.value[0]?.project || "";
    clipTotal.value = Number(first.total || 0);
    const next: Record<string, { val: string; n: number }[]> = {};
    CLIP_DIMS.forEach((d, idx) => {
      next[d.key] = responses[idx]?.facets || [];
    });
    clipDimMap.value = next;
  } finally {
    clipLoading.value = false;
  }
}

async function loadSimStats() {
  simLoading.value = true;
  try {
    const q = simCountry.value ? `?country=${encodeURIComponent(simCountry.value)}` : "";
    const r = await fetch(`/api/warehouse/sim_stats${q}`);
    if (r.ok) simStats.value = await r.json();
  } finally {
    simLoading.value = false;
  }
}

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const [dr, ar, mr, pr] = await Promise.all([
      fetch("/api/delivery/datasets"),
      fetch("/api/assets/distribution"),
      fetch("/api/mining/projects"),
      fetch("/api/mining/pools"),
    ]);
    const [dd, ad, md, pd] = await Promise.all([dr.json(), ar.json(), mr.json(), pr.json()]);
    datasets.value = dd.datasets || [];
    assets.value = ad;
    miningTotalFrames.value = Number(md.total_assets || 0);
    miningProjectCount.value = (md.projects || []).length;
    const pools = pd.pools || [];
    cleanPoolsCount.value = pools.length;
    cleanPoolsFrames.value = pools.reduce((s: number, p: any) => s + Number(p.frame_count || 0), 0);
    await Promise.all([loadClipDims(), loadSimStats()]);
  } catch (e: any) {
    error.value = e?.message || String(e);
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  const qt = String(route.query.tab || "");
  if (qt === "sim" || qt === "datasets" || qt === "clips" || qt === "real") tab.value = qt;
  load();
});
</script>

<template>
  <div class="page">
    <!-- 统一顶栏：真实与仿真彻底分开，已移除 Tar 交付包 -->
    <div class="page-head">
      <div style="display:flex;align-items:center;gap:14px;flex-wrap:wrap">
        <h1>数据仓库</h1>
        <div class="tabs">
          <button type="button" :class="{ active: tab === 'real' }" @click="tab = 'real'">
            真实数据分布
          </button>
          <button type="button" :class="{ active: tab === 'sim' }" @click="tab = 'sim'">
            仿真数据分布
          </button>
          <button type="button" :class="{ active: tab === 'datasets' }" @click="tab = 'datasets'">
            数据集管理 <small>{{ datasets.length }}</small>
          </button>
          <button type="button" :class="{ active: tab === 'clips' }" @click="tab = 'clips'">
            Clip 分布与判定
          </button>
        </div>
      </div>
      <div class="head-actions">
        <button type="button" class="btn secondary" :disabled="loading" @click="load">
          <SvgIcon name="refresh" :size="14" />
          <span>{{ loading ? "同步中…" : "刷新" }}</span>
        </button>
      </div>
    </div>

    <div v-if="error" class="alert-box danger">
      <SvgIcon name="alert" :size="15" />
      <span>{{ error }}</span>
    </div>

    <!-- ==================== TAB 1: 真实数据分布（Clip 9 维环形饼图） ==================== -->
    <template v-if="tab === 'real'">
      <div class="wh-kpi-grid" style="grid-template-columns:repeat(4,minmax(0,1fr))">
        <div class="wh-kpi blue">
          <span class="wh-kpi-lbl">原始采集总量</span>
          <strong class="wh-kpi-val">{{ fmtCompact(miningTotalFrames) }}</strong>
          <span class="wh-kpi-sub">{{ miningProjectCount }} 个区域项目</span>
        </div>
        <div class="wh-kpi cyan">
          <span class="wh-kpi-lbl">当前项目 Clip</span>
          <strong class="wh-kpi-val">{{ clipTotal.toLocaleString() }}</strong>
          <span class="wh-kpi-sub">{{ clipProject || "—" }}</span>
        </div>
        <div class="wh-kpi emerald">
          <span class="wh-kpi-lbl">清洗池交付</span>
          <strong class="wh-kpi-val">{{ cleanPoolsFrames.toLocaleString() }}</strong>
          <span class="wh-kpi-sub">{{ cleanPoolsCount }} 个清洗池</span>
        </div>
        <div class="wh-kpi purple">
          <span class="wh-kpi-lbl">已接入 Clip 项目</span>
          <strong class="wh-kpi-val">{{ clipProjects.length }}</strong>
          <span class="wh-kpi-sub">9 维全量标签汇总</span>
        </div>
      </div>

      <!-- 规整的项目筛选条 -->
      <div class="wh-proj-strip">
        <span class="wh-strip-lbl">项目 / 区域</span>
        <div class="wh-pill-group">
          <button
            v-for="p in realClipProjects"
            :key="p.project"
            type="button"
            class="wh-pill-btn"
            :class="{ active: clipProject === p.project }"
            @click="clipProject = p.project; loadClipDims()"
          >
            {{ p.project }}
          </button>
        </div>
        <span class="muted mono" style="margin-left:auto;font-size:12px">
          {{ clipLoading ? "同步中…" : `${clipTotal.toLocaleString()} 段` }}
        </span>
      </div>

      <!-- 3x3 Clip 9 维环形饼图 -->
      <div class="wh-charts-grid">
        <section v-for="card in clip9Cards" :key="card.key" class="panel wh-card">
          <div class="wh-sec-head">
            <strong>{{ card.label }}</strong>
            <span class="muted mono">{{ card.bars.length ? card.bars.reduce((s, x) => s + x.count, 0).toLocaleString() : "0" }}</span>
          </div>
          <div v-if="card.bars.length" class="wh-donut-body">
            <div class="wh-conic-lg" :style="{ background: card.donut.bg }">
              <div class="wh-conic-hole">
                <b>{{ card.donut.legend[0]?.pct ?? 0 }}%</b>
                <span>{{ card.donut.legend[0]?.name || "—" }}</span>
              </div>
            </div>
            <div class="wh-leg-col">
              <div v-for="x in card.donut.legend" :key="x.name" class="wh-leg-row">
                <i :style="{ background: x.color }"></i>
                <span :title="x.name">{{ x.name }}</span>
                <b>{{ x.count.toLocaleString() }} <small>{{ x.pct }}%</small></b>
              </div>
            </div>
          </div>
          <div v-else class="muted" style="padding:28px;text-align:center;font-size:12px">暂无标签</div>
        </section>
      </div>
    </template>

    <!-- ==================== TAB 2: 仿真数据分布（TSR 具体标牌种类 + 配额 + 国家） ==================== -->
    <template v-else-if="tab === 'sim'">
      <div class="wh-kpi-grid" style="grid-template-columns:repeat(4,minmax(0,1fr))">
        <div class="wh-kpi blue">
          <span class="wh-kpi-lbl">仿真数据集</span>
          <strong class="wh-kpi-val">{{ (simStats?.total_jobs || 0).toLocaleString() }}</strong>
          <span class="wh-kpi-sub">{{ simCountry || "全部国家" }}</span>
        </div>
        <div class="wh-kpi cyan">
          <span class="wh-kpi-lbl">仿真总帧数</span>
          <strong class="wh-kpi-val">{{ (simStats?.total_frames || 0).toLocaleString() }}</strong>
          <span class="wh-kpi-sub">TSR / OBJ / GND</span>
        </div>
        <div class="wh-kpi emerald">
          <span class="wh-kpi-lbl">仿真目标总数</span>
          <strong class="wh-kpi-val">{{ (simStats?.total_targets || 0).toLocaleString() }}</strong>
          <span class="wh-kpi-sub">{{ (simStats?.tsr_classes || []).length }} 种 TSR 标牌</span>
        </div>
        <div class="wh-kpi amber">
          <span class="wh-kpi-lbl">配额达成率</span>
          <strong class="wh-kpi-val">{{ simQuotaRate }}</strong>
          <span class="wh-kpi-sub">
            实产 {{ (simStats?.targets_actual || 0).toLocaleString() }} / 计划 {{ (simStats?.targets_planned || 0).toLocaleString() }}
          </span>
        </div>
      </div>

      <!-- 按国家筛选条 -->
      <div class="wh-proj-strip">
        <span class="wh-strip-lbl">国家筛选</span>
        <div class="wh-pill-group">
          <button type="button" class="wh-pill-btn" :class="{ active: simCountry === '' }" @click="simCountry = ''; loadSimStats()">
            全部国家
          </button>
          <button
            v-for="c in (simStats?.countries || []).slice(0, 12)"
            :key="c.name"
            type="button"
            class="wh-pill-btn"
            :class="{ active: simCountry === c.name }"
            @click="simCountry = c.name; loadSimStats()"
          >
            {{ c.name }} <small>{{ c.jobs }}</small>
          </button>
        </div>
        <span class="muted mono" style="margin-left:auto;font-size:12px">
          {{ simLoading ? "汇总中…" : `${(simStats?.countries || []).length} 国` }}
        </span>
      </div>

      <!-- 3 张仿真核心环形饼图 -->
      <div class="wh-charts-grid">
        <section class="panel wh-card">
          <div class="wh-sec-head">
            <strong>TSR 标牌大类分布</strong>
            <span class="muted mono">{{ simTsrCatDonut.total.toLocaleString() }}</span>
          </div>
          <div v-if="simTsrCatDonut.legend.length" class="wh-donut-body">
            <div class="wh-conic-lg" :style="{ background: simTsrCatDonut.bg }">
              <div class="wh-conic-hole">
                <b>{{ simTsrCatDonut.legend[0]?.pct ?? 0 }}%</b>
                <span>{{ simTsrCatDonut.legend[0]?.name || "—" }}</span>
              </div>
            </div>
            <div class="wh-leg-col">
              <div v-for="x in simTsrCatDonut.legend" :key="x.name" class="wh-leg-row">
                <i :style="{ background: x.color }"></i>
                <span>{{ x.name }}</span>
                <b>{{ x.count.toLocaleString() }} <small>{{ x.pct }}%</small></b>
              </div>
            </div>
          </div>
          <div v-else class="muted" style="padding:28px;text-align:center;font-size:12px">暂无配额记录</div>
        </section>

        <section class="panel wh-card">
          <div class="wh-sec-head">
            <strong>仿真国家产出分布</strong>
            <span class="muted mono">{{ (simStats?.countries || []).length }} 国</span>
          </div>
          <div v-if="simCountryDonut.legend.length" class="wh-donut-body">
            <div class="wh-conic-lg" :style="{ background: simCountryDonut.bg }">
              <div class="wh-conic-hole">
                <b>{{ simCountryDonut.legend[0]?.pct ?? 0 }}%</b>
                <span>{{ simCountryDonut.legend[0]?.name || "—" }}</span>
              </div>
            </div>
            <div class="wh-leg-col">
              <div v-for="x in simCountryDonut.legend" :key="x.name" class="wh-leg-row">
                <i :style="{ background: x.color }"></i>
                <span>{{ x.name }}</span>
                <b>{{ x.count.toLocaleString() }} <small>{{ x.pct }}%</small></b>
              </div>
            </div>
          </div>
        </section>

        <section class="panel wh-card">
          <div class="wh-sec-head">
            <strong>OBJ 障碍物资产类别</strong>
            <span class="muted mono">{{ assets?.obj?.total || 0 }} 个</span>
          </div>
          <div v-if="objClassDonut.legend.length" class="wh-donut-body">
            <div class="wh-conic-lg" :style="{ background: objClassDonut.bg }">
              <div class="wh-conic-hole">
                <b>{{ objClassDonut.legend[0]?.pct ?? 0 }}%</b>
                <span>{{ objClassDonut.legend[0]?.name || "—" }}</span>
              </div>
            </div>
            <div class="wh-leg-col">
              <div v-for="x in objClassDonut.legend" :key="x.name" class="wh-leg-row">
                <i :style="{ background: x.color }"></i>
                <span>{{ x.name }}</span>
                <b>{{ x.count.toLocaleString() }} <small>{{ x.pct }}%</small></b>
              </div>
            </div>
          </div>
        </section>
      </div>

      <!-- TSR 具体标牌种类与配额产出明细 -->
      <section class="panel wh-card">
        <div class="wh-sec-head">
          <strong>TSR 具体标牌种类配额产出（Top 24）</strong>
          <span class="muted mono">共 {{ (simStats?.tsr_classes || []).length }} 种标牌</span>
        </div>
        <div v-if="simTsrClasses.length" class="wh-cls-grid">
          <div v-for="c in simTsrClasses" :key="c.name" class="wh-cls-item">
            <div class="wh-cls-top">
              <span class="mono" :title="c.name">{{ c.name }}</span>
              <b>{{ c.count.toLocaleString() }}</b>
            </div>
            <div class="wh-hbar-track"><i :style="{ width: c.pct + '%' }" /></div>
          </div>
        </div>
        <div v-else class="muted" style="padding:28px;text-align:center;font-size:12px">当前筛选下暂无 TSR 种类配额记录</div>
      </section>
    </template>

    <!-- ==================== TAB 3: 数据集管理（与任务中心 100% 统一） ==================== -->
    <template v-else-if="tab === 'datasets'">
      <div class="filter-bar">
        <div class="seg-tabs">
          <button type="button" :class="{ active: moduleFilter === 'ALL' }" @click="moduleFilter = 'ALL'">
            全部 <small>{{ datasets.length }}</small>
          </button>
          <button type="button" :class="{ active: moduleFilter === 'TSR' }" @click="moduleFilter = 'TSR'">TSR</button>
          <button type="button" :class="{ active: moduleFilter === 'OBJ' }" @click="moduleFilter = 'OBJ'">OBJ</button>
          <button type="button" :class="{ active: moduleFilter === 'GND' }" @click="moduleFilter = 'GND'">GND</button>
        </div>

        <div class="filter-right">
          <select v-model="country">
            <option value="">国家：全部</option>
            <option v-for="c in countries" :key="c" :value="c">{{ c }}</option>
          </select>
          <select v-model="quality">
            <option value="">质量：全部</option>
            <option value="passed">质检通过</option>
            <option value="pending_review">待复核</option>
            <option value="failed">未通过</option>
            <option value="unchecked">未检查</option>
          </select>
          <div class="search-box">
            <SvgIcon name="search" :size="14" />
            <input v-model="query" placeholder="搜索数据集 / 任务 ID / 国家…" />
          </div>
        </div>
      </div>

      <div class="wh-export-bar">
        <span class="muted" style="font-size:12px">
          已筛选 <b style="color:var(--text)">{{ datasetsFiltered.length }}</b> 个数据集
          <template v-if="selectedJobList.length"> · 已勾选 <b style="color:#60a5fa">{{ selectedJobList.length }}</b> 个</template>
        </span>
        <div style="display:flex;gap:8px;align-items:center">
          <input
            v-model="exportPath"
            placeholder="导出目标目录（如 /mnt/Data_Platform/delivery）"
            style="height:30px;width:270px;font-size:12px"
          />
          <button
            type="button"
            class="btn sm"
            :disabled="exporting || !selectedJobList.length"
            @click="exportDatasets(selectedJobList)"
          >
            {{ exporting ? "导出中…" : `批量导出选中 (${selectedJobList.length})` }}
          </button>
        </div>
      </div>

      <div class="table-wrap">
        <table class="data-table">
          <colgroup>
            <col style="width: 36px" />
            <col style="width: 22%" />
            <col style="width: 7%" />
            <col style="width: 8%" />
            <col style="width: 7%" />
            <col style="width: 8%" />
            <col style="width: 10%" />
            <col style="width: 10%" />
            <col style="width: 10%" />
            <col style="width: 132px" />
          </colgroup>
          <thead>
            <tr>
              <th>
                <input
                  type="checkbox"
                  :checked="allFilteredSelected"
                  @change="toggleAllFiltered(($event.target as HTMLInputElement).checked)"
                />
              </th>
              <th>数据集 / 任务 ID</th>
              <th>模块</th>
              <th>国家</th>
              <th>版本</th>
              <th>帧数</th>
              <th>标注状态</th>
              <th>质量状态</th>
              <th>创建时间</th>
              <th class="col-sticky-right">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="d in datasetsFiltered" :key="d.job">
              <td><input type="checkbox" v-model="selectedJobs[d.job]" /></td>
              <td>
                <div class="task-title-cell">
                  <strong :title="d.dataset || d.job">{{ d.dataset || d.job }}</strong>
                  <div class="task-id-sub mono"><span :title="d.job">{{ d.job }}</span></div>
                </div>
              </td>
              <td>
                <span class="mod-badge" :class="String(d.module || 'tsr').toLowerCase()">
                  {{ String(d.module || "TSR").toUpperCase() }}
                </span>
              </td>
              <td>{{ d.country || "—" }}</td>
              <td class="mono muted">{{ d.version || "—" }}</td>
              <td class="mono">{{ Number(d.frames || 0).toLocaleString() }}</td>
              <td><span class="muted" style="font-size:12px">{{ annLabel(d.annotation_status) }}</span></td>
              <td>
                <span class="status-pill" :class="qualityClass(d.quality_status)">
                  <i class="status-dot"></i>
                  {{ qualityLabel(d.quality_status) }}
                </span>
              </td>
              <td class="mono muted" style="font-size:12px">{{ fmtTime(d.created) }}</td>
              <td class="col-sticky-right">
                <div style="display:flex;gap:6px;align-items:center">
                  <button type="button" class="btn sm secondary" @click="router.push(`/results/${encodeURIComponent(d.job)}`)">查看</button>
                  <button type="button" class="btn sm" :disabled="exporting" @click="exportDatasets([d])">导出</button>
                </div>
              </td>
            </tr>
            <tr v-if="!datasetsFiltered.length">
              <td colspan="10" class="muted" style="text-align:center;padding:36px">暂无匹配数据集</td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>

    <!-- ==================== TAB 4: Clip 分布与判定 ==================== -->
    <template v-else>
      <ClipFlow />
    </template>
  </div>
</template>

<style>
.wh-proj-strip {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  padding: 10px 14px;
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.025);
  border: 1px solid rgba(255, 255, 255, 0.06);
}
.wh-strip-lbl {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-muted);
  white-space: nowrap;
}
.wh-pill-group {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
.wh-pill-btn {
  height: 28px;
  padding: 0 12px;
  border-radius: 7px;
  border: 1px solid rgba(255, 255, 255, 0.1);
  background: rgba(255, 255, 255, 0.03);
  color: var(--text-muted);
  font-size: 12px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  transition: all 0.15s ease;
}
.wh-pill-btn:hover {
  border-color: rgba(59, 130, 246, 0.5);
  color: var(--text);
}
.wh-pill-btn.active {
  background: rgba(59, 130, 246, 0.18);
  border-color: #3b82f6;
  color: #fff;
  font-weight: 600;
}
.wh-pill-btn small {
  opacity: 0.75;
  font-size: 11px;
}
.wh-sec-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 14px;
}
.wh-sec-head strong {
  font-size: 13.5px;
  font-weight: 600;
}
.wh-card {
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
}
.wh-donut-body {
  display: flex;
  align-items: center;
  gap: 20px;
  padding: 4px 0;
}
.wh-conic-lg {
  width: 108px;
  height: 108px;
  border-radius: 50%;
  position: relative;
  flex: none;
  display: flex;
  align-items: center;
  justify-content: center;
}
.wh-conic-hole {
  width: 68px;
  height: 68px;
  border-radius: 50%;
  background: var(--bg-panel, #111827);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
}
.wh-conic-hole b {
  font-size: 15px;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}
.wh-conic-hole span {
  font-size: 10px;
  color: var(--text-muted);
  margin-top: 2px;
  max-width: 58px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.wh-leg-col {
  display: flex;
  flex-direction: column;
  gap: 7px;
  flex: 1;
  min-width: 0;
}
.wh-leg-row {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
}
.wh-leg-row i {
  width: 8px;
  height: 8px;
  border-radius: 2px;
  flex: none;
}
.wh-leg-row span {
  color: var(--text-muted);
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.wh-leg-row b {
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.wh-leg-row small {
  color: var(--text-muted);
  font-weight: 400;
}
.wh-cls-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px 16px;
}
.wh-cls-item {
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.wh-cls-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  font-size: 11.5px;
}
.wh-cls-top span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--text-muted);
}
.wh-cls-top b {
  font-variant-numeric: tabular-nums;
  color: var(--text);
}
.wh-hbar-track {
  height: 6px;
  border-radius: 99px;
  background: rgba(255, 255, 255, 0.06);
  overflow: hidden;
}
.wh-hbar-track i {
  display: block;
  height: 100%;
  border-radius: 99px;
  background: linear-gradient(90deg, #2563eb, #60a5fa);
}
.wh-export-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  padding: 10px 14px;
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.025);
  border: 1px solid rgba(255, 255, 255, 0.06);
}
@media (max-width: 1200px) {
  .wh-cls-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
