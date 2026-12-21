<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import SvgIcon from "../components/SvgIcon.vue";
import { defineAsyncComponent } from "vue";
import { snapshot, lastProject, rememberProject, dimsUrl, projects, pools } from "../warehouseCache";
const ClipFlow=defineAsyncComponent(()=>import("./ClipFlow.vue"));

const route = useRoute();
const router = useRouter();

const tab = ref<"real" | "sim" | "clips">("real");
const loading = ref(false);
const error = ref("");

// Real data state (Mining + Clip 9-dim)
const miningTotalFrames = ref(0);
const miningProjectCount = ref(0);
const cleanPoolsCount = ref(0);
const cleanPoolsFrames = ref(0);

const CLIP_DIMS = [
  { key: "time", label: "时段" },
  { key: "weather", label: "天气" },
  { key: "scene", label: "道路场景" },
  { key: "traffic_sign", label: "交通标志" },
  { key: "objects", label: "交通参与者" },
  { key: "static_obstacles", label: "静态障碍物" },
  { key: "road_shape", label: "道路形态" },
  { key: "road_surface", label: "路面状况" },
  { key: "junction", label: "路口形态" },
  { key: "events", label: "交通事件" },
] as const;

const clipProjects = ref<any[]>([]);
const clipProject = ref(String(route.query.project || lastProject));
const clipTotal = ref(0);
const clipDimMap = ref<Record<string, { val: string; n: number }[]>>({});
const clipCoverage = ref<Record<string, number>>({});
const clipQuality = ref<Record<string,Record<string,number>>>({});
const qualityNames={verified:"已验证",weak:"弱证据",none:"无",confident:"校准高置信",pending:"待确认",conflict:"冲突",unknown:"未知"};
const clipEvidence = ref<any>({});
const clipScope = ref("accepted");
let clipSeq=0, simSeq=0, loadSeq=0;
const dimsReady=ref(false), projectsReady=ref(false), poolsReady=ref(false);
let shownProject="";
const clipLoading = ref(false);

// Simulation data state (TSR classes, quota, country, OBJ classes)
const simCountry = ref("");
const simStats = ref<any>(null);
const simLoading = ref(false);
const palette = ["#3b82f6", "#10b981", "#f59e0b", "#a855f7", "#ec4899", "#06b6d4", "#f97316", "#84cc16"];

function makeConicDonut(items: { name: string; count: number }[]) {
  const total = items.reduce((s, x) => s + x.count, 0);
  let acc = 0;
  const parts = items.map((x, i) => {
    const from = acc;
    acc += (x.count / Math.max(1,total)) * 100;
    return `${palette[i % palette.length]} ${from.toFixed(2)}% ${acc.toFixed(2)}%`;
  });
  return {
    total,
    bg: items.length ? `conic-gradient(${parts.join(",")})` : "rgba(255,255,255,0.06)",
    legend: items.map((x, i) => ({
      ...x,
      pct: Math.round((x.count / Math.max(1,total)) * 100),
      color: palette[i % palette.length],
    })),
  };
}

// Each API n is count(DISTINCT clip id) for one label. Slice shares describe
// the label distribution; the ring center and legend always show Clip counts.
function realDistribution(list: { val: string; n: number }[]) {
  const items = (list || []).filter((x) => x.val && x.n > 0);
  const total = items.reduce((sum, x) => sum + x.n, 0);
  let offset = 0;
  const slices = items.map((x, i) => {
    const share = x.n / total * 100;
    const slice = { name: x.val, count: x.n, color: palette[i % palette.length], share, offset,
      pct: x.n / Math.max(1, clipTotal.value) * 100 };
    offset += share;
    return slice;
  });
  return { total, slices };
}

function facetPercent(pct: number) {
  return pct > 0 && pct < 0.01 ? "<0.01" : pct.toFixed(pct < 1 ? 2 : 1);
}

const realClipProjects = computed(() => {
  const list = clipProjects.value || [];
  const filtered = list.filter((p: any) => !/^E2E_SI_/i.test(String(p.project || "")));
  return filtered.length ? filtered : list;
});

const clipCards = computed(() =>
  CLIP_DIMS.map((d) => ({ ...d, ...realDistribution(clipDimMap.value[d.key] || []) })),
);

// Simulation computed charts
const simQuotaRate = computed(() => {
  const p = Number(simStats.value?.targets_planned || 0);
  const a = Number(simStats.value?.targets_actual || 0);
  if (!p) return "—";
  return `${Math.min(100, (a / p) * 100).toFixed(1)}%`;
});

const moduleCharts = computed(() => [
  {module:"TSR",title:"TSR 标牌产出",unit:"标牌实例", donut:makeConicDonut(simStats.value?.tsr_categories||[])},
  {module:"OBJ",title:"OBJ 合成目标",unit:"目标实例",donut:makeConicDonut(simStats.value?.obj_classes||[])},
  {module:"GND",title:"GND 标线产出",unit:"标线帧",donut:makeConicDonut(simStats.value?.gnd_classes||[])},
].map(x=>({...x,stats:(simStats.value?.modules||[]).find((m:any)=>m.name===x.module)||{frames:0,jobs:0,targets:0,synthetic_frames:0}})));
const simCountryDonut=computed(()=>makeConicDonut((simStats.value?.countries||[]).map((x:any)=>({name:x.name,count:x.frames}))));
const simTsrClasses=computed(()=>{
  const list=simStats.value?.tsr_classes||[];
  const max=Math.max(1,...list.map((x:any)=>x.count));
  return list.map((x:any)=>({...x,pct:Math.round(x.count/max*100)}));
});
const tsrDialog=ref<HTMLDialogElement|null>(null);
const tsrSearch=ref("");
const visibleTsrClasses=computed(()=>simTsrClasses.value.filter((x:any)=>x.name.toLowerCase().includes(tsrSearch.value.trim().toLowerCase())));
function openTsrDetails(){
  tsrSearch.value="";
  tsrDialog.value?.showModal();
}
const displayClass=(name:string)=>({car:"小车",truck:"卡车",pedestrian:"行人",motorcycle:"摩托车",bicycle:"自行车",
  van:"厢式车",suv:"SUV",pickup:"皮卡",forklift:"叉车",rider:"骑行者",lane_solid_white:"白色实线",
  lane_dashed_white:"白色虚线",lane_solid_yellow:"黄色实线",lane_dashed_yellow:"黄色虚线"} as Record<string,string>)[name]||name;
function fmtCompact(n:number){return n>=10000?(n/10000).toFixed(1)+"w":n.toLocaleString();}
function openSimTasks(module="ALL",country=simCountry.value,cls=""){
  tsrDialog.value?.close();
  router.push({path:"/tasks",query:{output:"1",module,...(country?{country}:{}),...(cls?{class:cls}:{})}});
}
async function loadClipDims(force=false) {
  const seq=++clipSeq;
  const project=clipProject.value;
  if(project!==shownProject)dimsReady.value=false;
  clipLoading.value=true;
  try {
    await snapshot(dimsUrl(project,clipScope.value), result=>{
      if(seq!==clipSeq)return;
      clipProjects.value=result.projects||[];
      clipProject.value=shownProject=result.project;
      rememberProject(result.project);
      clipTotal.value=result.total;
      clipDimMap.value=result.dimensions||{};
      clipCoverage.value=result.coverage||{};
      clipQuality.value=result.quality||{};
      clipEvidence.value=result.evidence_status||{};
      dimsReady.value=true;
    },force);
  } catch(e:any) {
    if(seq===clipSeq)error.value=e.message;
  } finally {
    if(seq===clipSeq)clipLoading.value=false;
  }
}

async function loadSimStats(force=false) {
  const seq=++simSeq;
  simLoading.value=true;
  try {
    const q=simCountry.value ? "?country="+encodeURIComponent(simCountry.value) : "";
    await snapshot("/api/warehouse/sim_stats"+q,data=>{
      if(seq===simSeq)simStats.value=data;
    },force);
  } catch(e:any) {
    if(seq===simSeq)error.value=e.message;
  } finally {
    if(seq===simSeq)simLoading.value=false;
  }
}

async function load(force=false) {
  const seq=++loadSeq;
  loading.value=true;
  error.value="";
  try {
    if(tab.value==="real"){
      const results=await Promise.allSettled([
        snapshot(projects,md=>{
          miningTotalFrames.value=Number(md.total_assets||0);
          miningProjectCount.value=(md.projects||[]).length;
          projectsReady.value=true;
        },force),
        snapshot(pools,pd=>{
          const done=(pd.pools||[]).filter((p:any)=>p.state==="done");
          cleanPoolsCount.value=done.length;
          cleanPoolsFrames.value=done.reduce((sum:number,p:any)=>sum+Number(p.frame_count||0),0);
          poolsReady.value=true;
        },force),
        loadClipDims(force)
      ]);
      for(const r of results)if(seq===loadSeq && r.status==="rejected")error.value=r.reason.message;
    } else if(tab.value==="sim")await loadSimStats(force);
  } finally {
    if(seq===loadSeq)loading.value=false;
  }
}

function sendSelection(project: string, ids: string[]) {
  sessionStorage.setItem("warehouse-clip-selection", JSON.stringify({project, ids}));
  router.push({path:"/cleaning", query:{selection:"warehouse"}});
}
function openFacet(dim: string, val: string) {
  router.push({path:"/warehouse", query:{tab:"clips",project:clipProject.value,dim,val,scope:clipScope.value}});
  tab.value = "clips";
}
watch(tab, () => void load());
watch(()=>route.query.tab,(value)=>{
  if(value==="datasets"){router.replace({path:"/tasks",query:{output:"1"}});return;}
  if(value==="real"||value==="clips"||value==="sim")tab.value=value;
});
onMounted(() => {
  const qt = String(route.query.tab || "");
  if(qt==="datasets"){router.replace({path:"/tasks",query:{output:"1"}});return;}
  if(qt==="sim"||qt==="clips"){tab.value=qt;return;}
  load();
});
onUnmounted(()=>{clipSeq++;simSeq++;loadSeq++;});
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
          <button type="button" :class="{ active: tab === 'clips' }" @click="tab = 'clips'">
            Clip 检索与判定
          </button>
          <button type="button" :class="{ active: tab === 'sim' }" @click="tab = 'sim'">
            仿真产出
          </button>
        </div>
      </div>
      <div class="head-actions">
        <button type="button" class="btn secondary" :disabled="loading" @click="load(true)">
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
          <span class="wh-kpi-lbl">全平台已索引原始帧</span>
          <strong class="wh-kpi-val">{{ projectsReady ? fmtCompact(miningTotalFrames) : "—" }}</strong>
          <span class="wh-kpi-sub">{{ projectsReady ? miningProjectCount : "—" }} 个区域项目</span>
        </div>
        <div class="wh-kpi cyan wh-kpi-link" role="button" tabindex="0" @click="router.push({path:'/warehouse',query:{tab:'clips',project:clipProject}})" @keydown.enter="router.push({path:'/warehouse',query:{tab:'clips',project:clipProject}})">
          <span class="wh-kpi-lbl">当前项目 Clip</span>
          <strong class="wh-kpi-val">{{ dimsReady ? clipTotal.toLocaleString() : "—" }}</strong>
          <span class="wh-kpi-sub">{{ clipProject || "—" }}</span>
        </div>
        <div class="wh-kpi emerald wh-kpi-link" role="button" tabindex="0" @click="router.push('/cleaning')" @keydown.enter="router.push('/cleaning')">
          <span class="wh-kpi-lbl">全平台已完成清洗帧</span>
          <strong class="wh-kpi-val">{{ poolsReady ? cleanPoolsFrames.toLocaleString() : "—" }}</strong>
          <span class="wh-kpi-sub">{{ poolsReady ? cleanPoolsCount : "—" }} 个清洗池</span>
        </div>
        <div class="wh-kpi purple">
          <span class="wh-kpi-lbl">已接入 Clip 项目</span>
          <strong class="wh-kpi-val">{{ dimsReady ? clipProjects.length : "—" }}</strong>
          <span class="wh-kpi-sub">十维数据分布</span>
        </div>
      </div>

      <!-- 简洁下拉筛选条 -->
      <div class="wh-proj-strip">
        <span class="wh-strip-lbl">项目 / 区域</span>
        <select
          v-model="clipProject"
          class="wh-select"
          @change="loadClipDims()"
        >
          <option v-for="p in realClipProjects" :key="p.project" :value="p.project">
            {{ p.project }}
          </option>
        </select>
        <span class="muted mono" style="margin-left:auto;font-size:12px">
          {{ clipLoading ? "同步中…" : !dimsReady ? "—" : `${clipTotal.toLocaleString()} 段 Clip · 检测 ${(clipEvidence.detection?.done||0).toLocaleString()} 段 · 上下文 ${(clipEvidence.context?.done||0).toLocaleString()} 段` }}
        </span>
      </div>

      <div v-if="!dimsReady" class="panel muted" style="padding:24px">{{ clipLoading ? "正在加载项目分布…" : "项目分布暂不可用" }}</div>
      <div v-else class="wh-charts-grid">
        <section v-for="card in clipCards" :key="card.key" class="panel wh-card">
          <div class="wh-sec-head">
            <strong>{{ card.label }}</strong>
            <span class="muted mono">有标签 {{ (clipCoverage[card.key]||0).toLocaleString() + "/" + clipTotal.toLocaleString() }}</span>
          </div>
          <div v-if="clipQuality[card.key]" style="display:flex;flex-wrap:wrap;gap:4px;padding:6px">
            <button v-for="(label,key) in qualityNames" v-show="clipQuality[card.key][key]>0" :key="key" class="btn sm secondary" @click="router.push({path:'/warehouse',query:{tab:'clips',project:clipProject,dim:card.key,quality:key,scope:clipScope}})">{{label}} {{clipQuality[card.key][key]}}</button>
          </div>
          <div v-if="card.slices.length" class="wh-real-chart">
            <div class="wh-real-ring">
              <svg viewBox="0 0 120 120" aria-label="标签 Clip 数分布">
                <circle v-for="slice in card.slices" :key="slice.name"
                  class="wh-real-slice" cx="60" cy="60" r="46" pathLength="100"
                  fill="none" stroke-width="24" :stroke="slice.color"
                  :stroke-dasharray="slice.share + ' ' + (100 - slice.share)"
                  :stroke-dashoffset="-slice.offset" transform="rotate(-90 60 60)"
                  role="button" :aria-label="slice.name + '，' + slice.count + ' 段 Clip'"
                  tabindex="0" @click="openFacet(card.key, slice.name)"
                  @keydown.enter.prevent="openFacet(card.key, slice.name)"
                  @keydown.space.prevent="openFacet(card.key, slice.name)">
                  <title>{{ slice.name }} · {{ slice.count.toLocaleString() }} 段 Clip · {{ facetPercent(slice.pct) }}%</title>
                </circle>
              </svg>
              <div class="wh-real-ring-label"><b>{{ (clipCoverage[card.key]||0).toLocaleString() }}</b><small>Clip数</small></div>
            </div>
            <div class="wh-real-legend">
              <button v-for="slice in card.slices" :key="slice.name" class="wh-real-legend-row"
                :title="slice.name + ' · ' + slice.count.toLocaleString() + ' 段 Clip'"
                @click="openFacet(card.key, slice.name)">
                <i :style="{ background: slice.color }"></i><span>{{ slice.name }}</span>
                <b>{{ slice.count.toLocaleString() }}</b><small>{{ facetPercent(slice.pct) }}%</small>
              </button>
            </div>
          </div>
          <div v-else class="muted" style="padding:28px;text-align:center;font-size:12px">暂无标签</div>
        </section>
      </div>
    </template>

    <template v-else-if="tab === 'sim'">
      <div class="wh-proj-strip">
        <span class="wh-strip-lbl">国家 / 区域</span>
        <select v-model="simCountry" class="wh-select" @change="loadSimStats()">
          <option value="">全部国家（{{ (simStats?.countries || []).length }}）</option>
          <option v-for="c in simStats?.countries||[]" :key="c.name" :value="c.name">{{c.name}} · {{c.frames.toLocaleString()}} 帧</option>
        </select>
        <span class="muted" style="margin-left:auto">{{simLoading?'汇总中…':'实际仿真产出 · 图像与标注配对'}}</span>
        <button class="btn secondary" @click="openSimTasks()">查看产出任务 →</button>
      </div>
      <div class="wh-kpi-grid" style="grid-template-columns:repeat(4,minmax(0,1fr))">
        <button class="wh-kpi blue wh-kpi-link" @click="openSimTasks()">
          <span class="wh-kpi-lbl">仿真数据集</span><strong class="wh-kpi-val">{{(simStats?.total_jobs||0).toLocaleString()}}</strong>
          <span class="wh-kpi-sub">{{simCountry||'全部国家'}}</span>
        </button>
        <button class="wh-kpi cyan wh-kpi-link" @click="openSimTasks()">
          <span class="wh-kpi-lbl">仿真总帧数</span><strong class="wh-kpi-val">{{(simStats?.total_frames||0).toLocaleString()}}</strong>
          <span class="wh-kpi-sub">实际输出帧</span>
        </button>
        <div class="wh-kpi emerald">
          <span class="wh-kpi-lbl">TSR / OBJ 合成实例</span><strong class="wh-kpi-val">{{(simStats?.total_targets||0).toLocaleString()}}</strong>
          <span class="wh-kpi-sub">逐帧合成标牌与障碍物</span>
        </div>
        <div class="wh-kpi amber">
          <span class="wh-kpi-lbl">TSR 配额达成率</span><strong class="wh-kpi-val">{{simQuotaRate}}</strong>
          <span class="wh-kpi-sub">实产 {{(simStats?.targets_actual||0).toLocaleString()}} / 计划 {{(simStats?.targets_planned||0).toLocaleString()}}</span>
        </div>
      </div>
      <div class="wh-charts-grid">
        <section v-for="card in moduleCharts" :key="card.module" class="panel wh-card">
          <div class="wh-sec-head">
            <strong>{{card.title}}</strong><button class="btn sm secondary" @click="openSimTasks(card.module)">任务 {{card.stats.jobs}} →</button>
          </div>
          <div class="sim-module-summary">
            <span><b>{{card.stats.frames.toLocaleString()}}</b> 输出帧</span>
            <span><b>{{card.donut.total.toLocaleString()}}</b> {{card.unit}}</span>
          </div>
          <div v-if="card.donut.legend.length" class="wh-donut-body">
            <button v-if="card.module==='TSR'" type="button" class="wh-conic-lg sim-ring-button" :style="{background:card.donut.bg}" title="查看 TSR 标牌细类分布" @click="openTsrDetails">
              <span class="wh-conic-hole"><b>{{card.donut.total.toLocaleString()}}</b><span>查看细类 ↗</span></span>
            </button>
            <div v-else class="wh-conic-lg" :style="{background:card.donut.bg}">
              <div class="wh-conic-hole"><b>{{card.donut.total.toLocaleString()}}</b><span>{{card.unit}}</span></div>
            </div>
            <div class="wh-leg-col sim-scroll">
              <button v-for="x in card.donut.legend" :key="x.name" class="wh-leg-row sim-legend-btn" @click="openSimTasks(card.module,simCountry,x.name)">
                <i :style="{background:x.color}"></i><span :title="x.name">{{displayClass(x.name)}}</span>
                <b>{{x.count.toLocaleString()}} <small>{{x.pct}}%</small></b>
              </button>
            </div>
          </div>
          <div v-else class="muted" style="padding:32px;text-align:center">暂无实际产出</div>
          <small v-if="card.module==='GND'" class="muted">{{(card.stats.frames-card.stats.synthetic_frames).toLocaleString()}} 帧无新增标线像素 / 未具备标线证据</small>
        </section>
        <section class="panel wh-card">
          <div class="wh-sec-head"><strong>全部国家 / 区域 · 仿真帧分布</strong></div>
          <div class="wh-donut-body">
            <div class="wh-conic-lg" :style="{background:simCountryDonut.bg}">
              <div class="wh-conic-hole"><b>{{simCountryDonut.total.toLocaleString()}}</b><span>帧</span></div>
            </div>
            <div class="wh-leg-col sim-scroll">
              <button v-for="x in simCountryDonut.legend" :key="x.name" class="wh-leg-row sim-legend-btn" @click="openSimTasks('ALL',x.name)">
                <i :style="{background:x.color}"></i><span>{{x.name}}</span><b>{{x.count.toLocaleString()}} <small>{{x.pct}}%</small></b>
              </button>
            </div>
          </div>
        </section>
      </div>
      <dialog ref="tsrDialog" class="panel tsr-detail-dialog" @click.self="tsrDialog?.close()">
        <div class="wh-sec-head"><strong>TSR 标牌细类实际产出 · {{simCountry||'全部国家'}}</strong><button class="btn secondary" @click="tsrDialog?.close()">关闭</button></div>
        <div class="tsr-detail-tools"><input v-model="tsrSearch" placeholder="搜索标牌类别" aria-label="搜索标牌类别" /><span class="muted">{{visibleTsrClasses.length}} / {{simTsrClasses.length}} 类</span></div>
          <div v-if="visibleTsrClasses.length" class="wh-cls-grid sim-classes">
            <button v-for="c in visibleTsrClasses" :key="c.name" class="wh-cls-item sim-legend-btn" @click="openSimTasks('TSR',simCountry,c.name)">
              <div class="wh-cls-top"><span class="mono" :title="c.name">{{c.name}}</span><b>{{c.count.toLocaleString()}}</b></div>
              <div class="wh-hbar-track"><i :style="{width:c.pct+'%'}"></i></div>
            </button>
          </div>
          <div v-else class="muted" style="padding:32px;text-align:center">暂无匹配类别</div>
      </dialog>
    </template>

    <!-- ==================== TAB 4: Clip 分布与判定 ==================== -->
    <template v-else>
      <ClipFlow :key="String(route.fullPath)" @pool="sendSelection" />
    </template>
  </div>
</template>

<style>
.wh-kpi-link{cursor:pointer;text-align:left;color:inherit;font:inherit}
.wh-kpi-link:hover,.sim-legend-btn:hover{border-color:var(--accent,#3b82f6);background-color:rgba(59,130,246,.08)}
.sim-module-summary{display:flex;gap:20px;padding:8px 0 12px;color:var(--muted,#94a3b8);font-size:12px}
.sim-module-summary b{font-size:22px;color:var(--text,#e8f0ff);margin-right:5px}
.sim-legend-btn{color:inherit;font:inherit;border:1px solid transparent;background:none;text-align:left;cursor:pointer;width:100%;padding:4px;border-radius:5px}
.sim-scroll{max-height:190px;overflow-y:auto}
.sim-ring-button{border:0;color:inherit;cursor:pointer;padding:0;font:inherit}.sim-ring-button:hover,.sim-ring-button:focus-visible{outline:2px solid #60a5fa;outline-offset:3px}
.tsr-detail-dialog{width:min(1000px,90vw);max-height:85vh;padding:20px;color:var(--text);background:var(--bg-panel,#111827);border:1px solid var(--border,#354356);border-radius:10px}.tsr-detail-dialog::backdrop{background:#050810b8}.tsr-detail-tools{display:flex;align-items:center;gap:12px;margin:12px 0}.tsr-detail-tools input{flex:1;min-width:0}.sim-classes{max-height:62vh;overflow-y:auto;grid-template-columns:repeat(3,minmax(0,1fr))}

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
.wh-select {
  height: 30px;
  min-width: 200px;
  padding: 0 10px;
  border-radius: 7px;
  border: 1px solid rgba(255, 255, 255, 0.12);
  background: rgba(15, 23, 42, 0.7);
  color: var(--text);
  font-size: 12.5px;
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
.wh-real-chart {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 0 4px;
}
.wh-real-ring {
  position: relative;
  width: clamp(90px, 10vw, 132px);
  flex: none;
  aspect-ratio: 1;
}
.wh-real-ring svg { display: block; width: 100%; height: 100%; overflow: visible; }
.wh-real-slice { cursor: pointer; pointer-events: visiblePainted; }
.wh-real-slice:hover, .wh-real-slice:focus-visible { filter: brightness(1.3); outline: none; }
.wh-real-ring-label {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  pointer-events: none;
}
.wh-real-ring-label b { font-size: 16px; font-variant-numeric: tabular-nums; }
.wh-real-ring-label small, .wh-real-note { font-size: 11px; color: var(--text-muted); }
.wh-real-legend { flex: 1; min-width: 0; max-height: 180px; overflow-y: auto; }
.wh-real-legend-row {
  display: grid;
  grid-template-columns: 8px minmax(0, 1fr) auto auto;
  gap: 7px;
  align-items: center;
  width: 100%;
  padding: 5px 4px;
  color: var(--text);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  text-align: left;
  border: 0;
  border-radius: 5px;
  background: transparent;
  cursor: pointer;
}
.wh-real-legend-row:hover, .wh-real-legend-row:focus-visible { background: rgba(59,130,246,.14); }
.wh-real-legend-row i { height: 8px; border-radius: 2px; }
.wh-real-legend-row span { overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.wh-real-legend-row small { min-width: 44px; text-align: right; color: var(--text-muted); }
@media (min-width: 1101px) and (max-width: 1500px) {
  .wh-real-chart { flex-direction: column; align-items: stretch; }
  .wh-real-ring { align-self: center; }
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
