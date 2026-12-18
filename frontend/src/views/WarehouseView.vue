<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useUiStore } from "../stores/ui";
import SvgIcon from "../components/SvgIcon.vue";
import ClipFlow from "./ClipFlow.vue";

const route = useRoute();
const router = useRouter();
const ui = useUiStore();

const tab = ref<"dashboard" | "datasets" | "clips" | "tar">("dashboard");
const loading = ref(false);
const error = ref("");

// Core warehouse data (100% real aggregated sources, zero sampling)
const datasets = ref<any[]>([]);
const records = ref<any[]>([]);
const assets = ref<any>(null);
const miningTotalFrames = ref(0);
const miningProjectCount = ref(0);
const cleanPoolsCount = ref(0);
const cleanPoolsFrames = ref(0);

// Real Clip 9-dimension aggregated tag distributions by project/country
const CLIP_DIMS = [
  { key: "time", label: "时段 / 光照", color: "linear-gradient(90deg,#f59e0b,#fbbf24)" },
  { key: "weather", label: "天气", color: "linear-gradient(90deg,#3b82f6,#60a5fa)" },
  { key: "scene", label: "道路场景", color: "linear-gradient(90deg,#06b6d4,#38bdf8)" },
  { key: "traffic_sign", label: "交通标志", color: "linear-gradient(90deg,#10b981,#34d399)" },
  { key: "objects", label: "交通参与者", color: "linear-gradient(90deg,#a855f7,#c084fc)" },
  { key: "road_shape", label: "道路形态", color: "linear-gradient(90deg,#6366f1,#818cf8)" },
  { key: "road_surface", label: "路面状况", color: "linear-gradient(90deg,#ec4899,#f472b6)" },
  { key: "junction", label: "路口形态", color: "linear-gradient(90deg,#14b8a6,#2dd4bf)" },
  { key: "events", label: "交通事件", color: "linear-gradient(90deg,#f97316,#fb923c)" },
] as const;

const clipProjects = ref<any[]>([]);
const clipProject = ref("");
const clipTotal = ref(0);
const clipDimMap = ref<Record<string, { val: string; n: number }[]>>({});
const clipLoading = ref(false);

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

const clip9Cards = computed(() =>
  CLIP_DIMS.map((d) => {
    const raw = clipDimMap.value[d.key] || [];
    const bars = cleanFacets(raw, 6);
    const donut = makeConicDonut(bars.map((x) => ({ name: x.name, count: x.count })));
    return { ...d, bars, donut };
  }),
);

const tsrCountryDonut = computed(() => makeConicDonut(tsrTopCountries.value.slice(0, 6)));
const objClassDonut = computed(() => makeConicDonut(objTopClasses.value.slice(0, 6)));

// 5. TSR Shape Donut (real aggregated from assets.tsr.shapes)
const tsrShapeDonut = computed(() => {
  const shapes = assets.value?.tsr?.shapes || {};
  const items = Object.entries(shapes)
    .map(([name, count]) => ({ name, count: Number(count || 0) }))
    .filter((x) => x.count > 0)
    .sort((a, b) => b.count - a.count);
  return makeConicDonut(items);
});

// 6. TSR Country Top-8 Bars (real aggregated from assets.tsr.countries)
const tsrCountryCount = computed(() => Object.keys(assets.value?.tsr?.countries || {}).length);
const tsrTopCountries = computed(() => {
  const c = assets.value?.tsr?.countries || {};
  const list = Object.entries(c)
    .map(([name, count]) => ({ name, count: Number(count || 0) }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 8);
  const max = Math.max(1, ...list.map((x) => x.count));
  return list.map((x) => ({ ...x, pct: Math.round((x.count / max) * 100) }));
});

// 7. OBJ Class Top-8 Bars (real aggregated from assets.obj.classes)
const objTopClasses = computed(() => {
  const c = assets.value?.obj?.classes || {};
  const list = Object.entries(c)
    .map(([name, count]) => ({ name, count: Number(count || 0) }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 8);
  const max = Math.max(1, ...list.map((x) => x.count));
  return list.map((x) => ({ ...x, pct: Math.round((x.count / max) * 100) }));
});

// Dataset aggregations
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
const totalDatasetFrames = computed(() => datasets.value.reduce((s: number, d: any) => s + Number(d.frames || 0), 0));
const totalDatasetTargets = computed(() => datasets.value.reduce((s: number, d: any) => s + Number(d.targets || 0), 0));
const distTarType = computed(() => countBy(records.value, (r: any) => r.mode || r.type || r.module || "其他"));
const distTarCountry = computed(() => countBy(records.value, (r: any) => r.country || countryOf(r.job) || "未知"));
const distTarState = computed(() => countBy(records.value, (r: any) => r.status || "done"));

function fmtCompact(n: number) {
  if (!n) return "0";
  if (n >= 10000) return `${(n / 10000).toFixed(1)}w`;
  return n.toLocaleString();
}

function countBy(list: any[], fn: (x: any) => string) {
  const m: Record<string, number> = {};
  for (const x of list) {
    const k = String(fn(x) || "未知");
    m[k] = (m[k] || 0) + 1;
  }
  return Object.entries(m)
    .sort((a, b) => b[1] - a[1])
    .map(([name, count]) => ({ name, count }));
}

function countryOf(job: string) {
  return datasets.value.find((d: any) => d.job === job)?.country || "";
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

function fmtSize(n: any) {
  const v = Number(n || 0);
  if (!v) return "—";
  if (v < 1024) return `${v} B`;
  if (v < 1048576) return `${(v / 1024).toFixed(1)} KB`;
  return `${(v / 1048576).toFixed(1)} MB`;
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
    const er = await fetch("/api/delivery/export_records");
    if (er.ok) records.value = (await er.json()).records || [];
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

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const [dr, er, ar, mr, pr] = await Promise.all([
      fetch("/api/delivery/datasets"),
      fetch("/api/delivery/export_records"),
      fetch("/api/assets/distribution"),
      fetch("/api/mining/projects"),
      fetch("/api/mining/pools"),
    ]);
    const [dd, ed, ad, md, pd] = await Promise.all([
      dr.json(),
      er.json(),
      ar.json(),
      mr.json(),
      pr.json(),
    ]);
    datasets.value = dd.datasets || [];
    records.value = ed.records || [];
    assets.value = ad;
    miningTotalFrames.value = Number(md.total_assets || 0);
    miningProjectCount.value = (md.projects || []).length;
    const pools = pd.pools || [];
    cleanPoolsCount.value = pools.length;
    cleanPoolsFrames.value = pools.reduce((s: number, p: any) => s + Number(p.frame_count || 0), 0);
    await loadClipDims();
  } catch (e: any) {
    error.value = e?.message || String(e);
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  const qt = String(route.query.tab || "");
  if (qt === "datasets" || qt === "clips" || qt === "tar" || qt === "dashboard") tab.value = qt;
  load();
});
</script>

<template>
  <div class="page">
    <!-- 统一高级顶栏 -->
    <div class="page-head">
      <div style="display:flex;align-items:center;gap:14px;flex-wrap:wrap">
        <h1>数据仓库</h1>
        <div class="tabs">
          <button type="button" :class="{ active: tab === 'dashboard' }" @click="tab = 'dashboard'">
            总览仪表盘
          </button>
          <button type="button" :class="{ active: tab === 'datasets' }" @click="tab = 'datasets'">
            数据集管理 <small>{{ datasets.length }}</small>
          </button>
          <button type="button" :class="{ active: tab === 'clips' }" @click="tab = 'clips'">
            Clip 分布与判定
          </button>
          <button type="button" :class="{ active: tab === 'tar' }" @click="tab = 'tar'">
            Tar 交付包 <small>{{ records.length }}</small>
          </button>
        </div>
      </div>
      <div class="head-actions">
        <select
          v-if="tab === 'dashboard' && clipProjects.length"
          v-model="clipProject"
          style="height:32px;font-size:12px"
          @change="loadClipDims"
        >
          <option v-for="p in clipProjects" :key="p.project" :value="p.project">
            Clip 项目：{{ p.project }}
          </option>
        </select>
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

    <!-- ==================== TAB 1: 总览仪表盘（全量真实数据可视化） ==================== -->
    <template v-if="tab === 'dashboard'">
      <!-- 5-KPI 核心指标 -->
      <div class="wh-kpi-grid">
        <div class="wh-kpi blue">
          <span class="wh-kpi-lbl">原始采集库</span>
          <strong class="wh-kpi-val">{{ fmtCompact(miningTotalFrames) }}</strong>
          <span class="wh-kpi-sub">{{ miningProjectCount }} 项目</span>
        </div>
        <div class="wh-kpi cyan">
          <span class="wh-kpi-lbl">Clip 全量库</span>
          <strong class="wh-kpi-val">{{ clipTotal.toLocaleString() }}</strong>
          <span class="wh-kpi-sub">{{ clipProject || "—" }} · {{ clipProjects.length }} 项目</span>
        </div>
        <div class="wh-kpi emerald">
          <span class="wh-kpi-lbl">TSR 标牌库</span>
          <strong class="wh-kpi-val">{{ Number(assets?.tsr?.total || 0).toLocaleString() }}</strong>
          <span class="wh-kpi-sub">{{ tsrCountryCount }} 国家 · OBJ {{ assets?.obj?.total || 0 }} · GND {{ assets?.gnd?.total || 0 }}</span>
        </div>
        <div class="wh-kpi purple">
          <span class="wh-kpi-lbl">仿真数据集</span>
          <strong class="wh-kpi-val">{{ datasets.length }}</strong>
          <span class="wh-kpi-sub">{{ totalDatasetFrames.toLocaleString() }} 帧 · {{ totalDatasetTargets.toLocaleString() }} 目标</span>
        </div>
        <div class="wh-kpi amber">
          <span class="wh-kpi-lbl">清洗池 & Tar</span>
          <strong class="wh-kpi-val">{{ cleanPoolsFrames.toLocaleString() }}</strong>
          <span class="wh-kpi-sub">{{ cleanPoolsCount }} 池 · {{ records.length }} Tar 包</span>
        </div>
      </div>

      <!-- 按项目 / 国家切换 9 维真实分布 -->
      <div class="wh-proj-strip">
        <span class="muted" style="font-size:12px;font-weight:600">Clip 9 维真实分布 · 项目 / 国家：</span>
        <div class="seg-tabs">
          <button
            v-for="p in clipProjects"
            :key="p.project"
            type="button"
            :class="{ active: clipProject === p.project }"
            @click="clipProject = p.project; loadClipDims()"
          >
            {{ p.project }}
          </button>
        </div>
        <span class="muted mono" style="margin-left:auto;font-size:12px">
          {{ clipLoading ? "汇总中…" : `${clipTotal.toLocaleString()} 段 Clip` }}
        </span>
      </div>

      <!-- 3x3 Clip 9 维环形饼图矩阵 -->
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

      <!-- 资产库全量饼图：TSR 形状 / TSR 国家 / OBJ 类别 -->
      <div class="wh-charts-grid">
        <section class="panel wh-card">
          <div class="wh-sec-head">
            <strong>TSR 标牌形状饼图</strong>
            <span class="muted mono">{{ Number(assets?.tsr?.total || 0).toLocaleString() }}</span>
          </div>
          <div class="wh-donut-body">
            <div class="wh-conic-lg" :style="{ background: tsrShapeDonut.bg }">
              <div class="wh-conic-hole">
                <b>{{ tsrShapeDonut.legend[0]?.pct ?? 0 }}%</b>
                <span>{{ tsrShapeDonut.legend[0]?.name || "—" }}</span>
              </div>
            </div>
            <div class="wh-leg-col">
              <div v-for="x in tsrShapeDonut.legend" :key="x.name" class="wh-leg-row">
                <i :style="{ background: x.color }"></i>
                <span>{{ x.name }}</span>
                <b>{{ x.count.toLocaleString() }} <small>{{ x.pct }}%</small></b>
              </div>
            </div>
          </div>
        </section>

        <section class="panel wh-card">
          <div class="wh-sec-head">
            <strong>TSR 国家分布饼图</strong>
            <span class="muted">{{ tsrCountryCount }} 国</span>
          </div>
          <div class="wh-donut-body">
            <div class="wh-conic-lg" :style="{ background: tsrCountryDonut.bg }">
              <div class="wh-conic-hole">
                <b>{{ tsrCountryDonut.legend[0]?.pct ?? 0 }}%</b>
                <span>{{ tsrCountryDonut.legend[0]?.name || "—" }}</span>
              </div>
            </div>
            <div class="wh-leg-col">
              <div v-for="x in tsrCountryDonut.legend" :key="x.name" class="wh-leg-row">
                <i :style="{ background: x.color }"></i>
                <span>{{ x.name }}</span>
                <b>{{ x.count.toLocaleString() }} <small>{{ x.pct }}%</small></b>
              </div>
            </div>
          </div>
        </section>

        <section class="panel wh-card">
          <div class="wh-sec-head">
            <strong>OBJ 障碍物类别饼图</strong>
            <span class="muted mono">{{ assets?.obj?.total || 0 }} 个</span>
          </div>
          <div class="wh-donut-body">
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
    </template>

    <!-- ==================== TAB 2: 数据集管理（与任务中心 100% 统一） ==================== -->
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

    <!-- ==================== TAB 3: Clip 分布与判定 ==================== -->
    <template v-else-if="tab === 'clips'">
      <ClipFlow />
    </template>

    <!-- ==================== TAB 4: Tar 交付包 ==================== -->
    <template v-else>
      <div class="wh-charts-grid">
        <section class="panel wh-card">
          <div class="wh-sec-head"><strong>按导出类型</strong><span class="muted">{{ records.length }} 包</span></div>
          <div v-for="x in distTarType" :key="x.name" class="wh-hbar">
            <label>{{ x.name }}</label>
            <div class="wh-hbar-track"><i :style="{ width: (x.count / Math.max(1, records.length)) * 100 + '%' }" /></div>
            <b>{{ x.count }}</b>
          </div>
        </section>
        <section class="panel wh-card">
          <div class="wh-sec-head"><strong>按国家 / 区域</strong></div>
          <div v-for="x in distTarCountry" :key="x.name" class="wh-hbar">
            <label>{{ x.name }}</label>
            <div class="wh-hbar-track"><i :style="{ width: (x.count / Math.max(1, records.length)) * 100 + '%' }" /></div>
            <b>{{ x.count }}</b>
          </div>
        </section>
        <section class="panel wh-card">
          <div class="wh-sec-head"><strong>按交付状态</strong></div>
          <div v-for="x in distTarState" :key="x.name" class="wh-hbar">
            <label>{{ x.name }}</label>
            <div class="wh-hbar-track"><i :style="{ width: (x.count / Math.max(1, records.length)) * 100 + '%' }" /></div>
            <b>{{ x.count }}</b>
          </div>
        </section>
      </div>

      <div class="table-wrap">
        <table class="data-table">
          <colgroup>
            <col style="width: 22%" />
            <col style="width: 8%" />
            <col style="width: 10%" />
            <col style="width: 38%" />
            <col style="width: 10%" />
            <col style="width: 12%" />
          </colgroup>
          <thead>
            <tr>
              <th>任务 ID</th>
              <th>模块</th>
              <th>导出模式</th>
              <th>交付文件路径</th>
              <th>大小</th>
              <th>导出时间</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(r, i) in records" :key="i">
              <td class="mono">{{ r.job || "—" }}</td>
              <td>
                <span class="mod-badge" :class="String(r.module || r.type || 'tsr').toLowerCase()">
                  {{ String(r.module || r.type || "TSR").toUpperCase() }}
                </span>
              </td>
              <td>{{ r.mode || "—" }}</td>
              <td class="mono muted" style="font-size:11.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" :title="r.tar || r.path || r.out">
                {{ r.tar || r.path || r.out || "—" }}
              </td>
              <td class="mono">{{ fmtSize(r.size || r.bytes) }}</td>
              <td class="mono muted" style="font-size:12px">{{ fmtTime(r.created || r.at) }}</td>
            </tr>
            <tr v-if="!records.length">
              <td colspan="6" class="muted" style="text-align:center;padding:36px">暂无导出记录</td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </div>
</template>

<style scoped>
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
.wh-hbar {
  display: grid;
  grid-template-columns: 96px minmax(0, 1fr) 52px;
  gap: 10px;
  align-items: center;
  margin: 6px 0;
  font-size: 12px;
}
.wh-hbar label {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--text-muted);
}
.wh-hbar-track {
  height: 7px;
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
.wh-hbar b {
  text-align: right;
  font-variant-numeric: tabular-nums;
}
.wh-obj-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px 20px;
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
  .wh-obj-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
