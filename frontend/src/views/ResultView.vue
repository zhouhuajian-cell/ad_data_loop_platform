<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { useUiStore } from "../stores/ui";
import { buildDefaultTaskName } from "../stores/tasks";
import {signCaption, signArea, viewerScreen} from "../tsrLocations.js";
import "../tsrLocations.css";
import SafeThumb from "../components/SafeThumb.vue";
import SvgIcon from "../components/SvgIcon.vue";

const route = useRoute();
const ui = useUiStore();

const job = computed(() => String(route.params.job || ""));
const moduleType = ref<"TSR" | "OBJ" | "GND">("TSR");
const dir = ref("");
const detail = ref<any>({});
const allItems = ref<any[]>([]);
const availLayers = ref<Record<string, boolean>>({
  diff: true,
  bbox2d: true,
  bbox3d: false,
  mask: false,
  depth: false,
  bev: false,
  lidar: false,
  occlusion: false,
  xml: false,
});

const subTab = ref<"compare" | "diag" | "annotations" | "config">("compare");
const viewMode = ref<"side" | "split" | "sim" | "orig">("side");
const splitPos = ref(50);
const onlyAnomaly = ref(false);

const index = ref(0);
const jumpInput = ref("1");
const showBoxes = ref(true);
const show3dBoxes = ref(true);
const showPaint = ref(false);
const showDiffLayer = ref(false);

// Playback engine (§7.1 / §13.3)
const playing = ref(false);
const loopPlay = ref(true);
const fps = ref(6);
let playTimer: number | null = null;
const preloadRing = new Map<string, HTMLImageElement>();

// Zoom & Pan
const zoom = ref(1);
const panX = ref(0);
const panY = ref(0);
const dragging = ref(false);
let dragLast = { x: 0, y: 0 };
const viewerRoot = ref<HTMLElement | null>(null);
const isFullscreen = ref(false);

// Diff canvas
const diffCanvas = ref<HTMLCanvasElement | null>(null);

// Loading / Error
const loading = ref(true);
const error = ref("");

// Human Review (§7.3)
const reviewStatus = ref("");
const reviewIssues = ref<string[]>([]);
const reviewNote = ref("");
const reviewSavedAt = ref(0);
const reviewSaving = ref(false);
const reviewCounts = ref({ approved: 0, issue: 0, pending: 0 });

const MODULE_ISSUES: Record<"TSR" | "OBJ" | "GND", string[]> = {
  TSR: ["形状错误", "标牌漏边", "位置偏移", "双牌相互覆盖", "光照失真", "XML 错误"],
  OBJ: ["悬浮", "穿模", "阴影异常", "运动异常", "尺寸错误", "方向错误", "3D 框错误"],
  GND: ["标线漂移", "引擎盖覆盖", "原标线残影", "遮挡错误", "路面贴合异常"],
};

const activeIssueOptions = computed(() => MODULE_ISSUES[moduleType.value] || MODULE_ISSUES.TSR);

const items = computed(() => (onlyAnomaly.value ? allItems.value.filter(isAnomaly) : allItems.value));
const cur = computed(() => items.value[index.value] || null);
const total = computed(() => items.value.length);
const anomalyTotal = computed(() => allItems.value.filter(isAnomaly).length);

const DIAG_LAYERS = [
  { key: "alpha", label: "最终可见 Mask", hint: "白色表示仿真车体可见，灰色表示部分透明，黑色表示不可见。" },
  { key: "sim_depth", label: "Blender 车体深度", hint: "按离相机距离着色：<10m 橙 / 10–20m 黄 / 20–40m 绿 / 40–80m 青 / ≥80m 紫。" },
  { key: "real_depth", label: "实拍 LiDAR 深度", hint: "实拍点云投影与前景内局部补点生成的深度图。" },
  { key: "foreground", label: "实拍前景 Mask", hint: "白色表示参与深度比较的实拍前景区域。" },
  { key: "occlusion", label: "遮挡判定", hint: "绿=仿真车通过；红=被实拍前景遮挡；黄=实拍深度未知，审阅时保留。" },
  { key: "lidar_bev", label: "实拍 LiDAR 点云 · BEV", hint: "前方 60 米 · 左右各 15 米 · 按离地高度着色。" },
  { key: "lidar_image", label: "实拍 LiDAR 点云 · 相机投影", hint: "当前帧实拍点云投影至去畸变相机画面。" },
  { key: "occupancy", label: "实拍障碍物占用 · BEV", hint: "前方 60 米 · 0.5 米网格，红色为占用。" },
  { key: "drivable", label: "感知识别行驶区域 · BEV", hint: "绿色=有道路及地面证据；橙色=非机动车路面或路外区域；红色=障碍物占用。" },
];
const GND_LAYERS = [
  { key: "sim_depth", label: "仿真标线深度", hint: "按可见标线与地面平面估算相机深度。橙、黄、绿、青、紫分界为 10、20、40、80 米。" },
  { key: "real_depth", label: "实拍 LiDAR 深度", hint: "同帧激光点投影，黑色表示没有深度回波。" },
  { key: "alpha", label: "标线可见 Mask", hint: "白色为最终可见的仿真标线。" },
  { key: "foreground", label: "实拍前景 Mask", hint: "白色为高出参考地面 0.22 至 2.8 米的最近回波。" },
  { key: "occlusion", label: "遮挡复核", hint: "仅复核已绘制标线。红色为前景比标线近 0.35 米以上，绿色为未检测到遮挡，黄色为无回波。" },
  ...DIAG_LAYERS.filter(layer => ["lidar_bev", "lidar_image", "occupancy"].includes(layer.key)),
  { key: "drivable", label: "地面通行参考 · BEV", hint: "绿色为近地回波，红色为障碍物，灰色为证据不足。仅作几何参考，未区分道路与人行道。" },
];
const activeLayers = computed(() => moduleType.value === "GND" ? GND_LAYERS : DIAG_LAYERS);
const diagLayer = ref("alpha");
const diagImageError = ref(false);
const diagLayerMeta = computed(() => activeLayers.value.find((x) => x.key === diagLayer.value) || activeLayers.value[0]);
const diagLayerUrl = computed(() => {
  if (!cur.value) return "";
  const stem = String(cur.value.stem || "");
  if (moduleType.value === "GND" && stem) {
    return "/api/gnd/diagnostics?" + new URLSearchParams({ job: job.value, stem, layer: diagLayer.value });
  }
  if (moduleType.value !== "OBJ") return "";
  if (!stem) return "";
  const qs = new URLSearchParams({
    job: job.value,
    name: `${stem}_${diagLayer.value}.png`,
  });
  if (diagLayer.value !== "alpha") qs.set("sub", "obj_diagnostics");
  return `/api/render_job_image?${qs.toString()}`;
});
const readableTitle = computed(() =>
  buildDefaultTaskName({
    job: job.value,
    module: moduleType.value,
    country: detail.value.country,
    dataset: detail.value.dataset,
    pin_class: detail.value.pin_class,
  })
);

const zoomStyle = computed(() => ({
  transform: `translate(${panX.value}px, ${panY.value}px) scale(${zoom.value})`,
}));

// Virtualized Filmstrip (§13.3 — renders only ~26 visible thumbs instead of 777!)
const stripEl = ref<HTMLElement | null>(null);
const stripScrollLeft = ref(0);
const stripClientWidth = ref(1200);
const THUMB_STEP = 96; // 88px width + 8px gap

const virtualThumbs = computed(() => {
  const n = items.value.length;
  if (!n) return [];
  const start = Math.max(0, Math.floor(stripScrollLeft.value / THUMB_STEP) - 4);
  const count = Math.ceil(stripClientWidth.value / THUMB_STEP) + 10;
  const end = Math.min(n, start + count);
  const out: Array<{ item: any; idx: number; left: number }> = [];
  for (let i = start; i < end; i++) {
    out.push({ item: items.value[i], idx: i, left: 8 + i * THUMB_STEP });
  }
  return out;
});

function onStripScroll() {
  if (!stripEl.value) return;
  stripScrollLeft.value = stripEl.value.scrollLeft;
  stripClientWidth.value = stripEl.value.clientWidth || 1200;
}

function scrollThumbIntoView(i: number) {
  if (!stripEl.value) return;
  const targetLeft = 8 + i * THUMB_STEP;
  const vw = stripEl.value.clientWidth || 800;
  const curLeft = stripEl.value.scrollLeft;
  if (targetLeft < curLeft + 40 || targetLeft + THUMB_STEP > curLeft + vw - 40) {
    stripEl.value.scrollLeft = Math.max(0, targetLeft - vw / 2 + 48);
    stripScrollLeft.value = stripEl.value.scrollLeft;
  }
}

function origUrl(it: any): string {
  if (it.orig_url) return it.orig_url;
  return `/api/tsr/src?dir=${encodeURIComponent(dir.value)}&stem=${encodeURIComponent(it.stem)}&max=1920`;
}

function simUrl(it: any): string {
  if (it.sim_url) return it.sim_url;
  return `/api/tsr/result?dir=${encodeURIComponent(dir.value)}&file=${encodeURIComponent(it.composed)}&max=1920`;
}

const DISPLAY_MAX = 1280;
function withMax(url: string, max: number): string {
  if (!url) return url;
  if (/[?&]max=/.test(url)) return url.replace(/([?&]max=)\d+/, `$1${max}`);
  return url + (url.includes("?") ? "&" : "?") + `max=${max}`;
}
function displayOrigUrl(it: any): string {
  return withMax(origUrl(it), DISPLAY_MAX);
}
function displaySimUrl(it: any): string {
  return withMax(simUrl(it), DISPLAY_MAX);
}

function thumbUrl(it: any): string {
  if (it.thumb_url) return it.thumb_url;
  return `/api/tsr/result?dir=${encodeURIComponent(dir.value)}&file=${encodeURIComponent(it.composed)}&max=240`;
}

function shortStem(s?: string): string {
  if (!s) return "—";
  if (s.length <= 34) return s;
  return `${s.slice(0, 16)}…${s.slice(-14)}`;
}

function isAnomaly(it: any): boolean {
  if (typeof it.anomaly === "boolean") return it.anomaly;
  const objs = it.objects || [];
  if (!objs.length) return moduleType.value === "TSR";
  return objs.some(
    (o: any) =>
      !Array.isArray(o.bbox || o.bbox2d) ||
      (moduleType.value === "TSR" && !Array.isArray(o.source_bbox)) ||
      (typeof o.mask_iou === "number" && o.mask_iou < 0.9)
  );
}

function preloadNeighbors(centerIdx: number) {
  const offsets = playing.value ? [1, 2, 3, 4] : [1, 2];
  for (const offset of offsets) {
    const it = items.value[centerIdx + offset];
    if (!it) continue;
    for (const u of [displaySimUrl(it), displayOrigUrl(it)]) {
      if (!preloadRing.has(u)) {
        const img = new Image();
        img.decoding = "async";
        img.src = u;
        preloadRing.set(u, img);
        if (preloadRing.size > 30) {
          const firstKey = preloadRing.keys().next().value;
          if (firstKey) {
            const old = preloadRing.get(firstKey);
            if (old) old.src = "";
            preloadRing.delete(firstKey);
          }
        }
      }
    }
  }
}

function releaseResources() {
  stopPlay();
  for (const img of preloadRing.values()) {
    img.src = "";
  }
  preloadRing.clear();
  if (diffCanvas.value) {
    const ctx = diffCanvas.value.getContext("2d");
    ctx?.clearRect(0, 0, diffCanvas.value.width, diffCanvas.value.height);
    diffCanvas.value.width = 0;
    diffCanvas.value.height = 0;
  }
}

function go(delta: number) {
  if (!items.value.length) return;
  let next = index.value + delta;
  if (next >= items.value.length) {
    if (loopPlay.value && playing.value) next = 0;
    else {
      next = items.value.length - 1;
      stopPlay();
    }
  }
  if (next < 0) next = 0;
  index.value = next;
  jumpInput.value = String(next + 1);
  scrollThumbIntoView(next);
}

function jumpToFrame() {
  const n = Number(jumpInput.value);
  if (!Number.isFinite(n) || !items.value.length) return;
  index.value = Math.max(0, Math.min(items.value.length - 1, Math.round(n) - 1));
  jumpInput.value = String(index.value + 1);
  scrollThumbIntoView(index.value);
}

function jumpAnomaly(dirStep: number) {
  if (!items.value.length) return;
  let i = index.value;
  for (let step = 0; step < items.value.length; step++) {
    i = (i + dirStep + items.value.length) % items.value.length;
    if (isAnomaly(items.value[i])) {
      index.value = i;
      jumpInput.value = String(i + 1);
      scrollThumbIntoView(i);
      return;
    }
  }
}

function togglePlay() {
  if (playing.value) {
    stopPlay();
  } else {
    if (!items.value.length) return;
    playing.value = true;
    preloadNeighbors(index.value);
    scheduleNextTick();
  }
}

function waitDecoded(url: string, timeoutMs = 450): Promise<void> {
  return new Promise((resolve) => {
    let img = preloadRing.get(url);
    if (!img) {
      img = new Image();
      img.decoding = "async";
      img.src = url;
      preloadRing.set(url, img);
    }
    if (img.complete && img.naturalWidth > 0) {
      resolve();
      return;
    }
    let done = false;
    const finish = () => {
      if (done) return;
      done = true;
      resolve();
    };
    const t = window.setTimeout(finish, timeoutMs);
    if (typeof img.decode === "function") {
      img.decode().then(() => { window.clearTimeout(t); finish(); }).catch(() => { window.clearTimeout(t); finish(); });
    } else {
      img.addEventListener("load", () => { window.clearTimeout(t); finish(); }, { once: true });
      img.addEventListener("error", () => { window.clearTimeout(t); finish(); }, { once: true });
    }
  });
}

function scheduleNextTick() {
  if (!playing.value) return;
  const interval = Math.max(66, Math.round(1000 / (fps.value || 6)));
  const t0 = performance.now();
  const nextIdx = index.value + 1 >= items.value.length ? (loopPlay.value ? 0 : -1) : index.value + 1;
  const nextItem = nextIdx >= 0 ? items.value[nextIdx] : null;
  const ready = nextItem
    ? Promise.all(
        viewMode.value === "orig"
          ? [waitDecoded(displayOrigUrl(nextItem))]
          : viewMode.value === "sim"
          ? [waitDecoded(displaySimUrl(nextItem))]
          : [waitDecoded(displaySimUrl(nextItem)), waitDecoded(displayOrigUrl(nextItem))]
      )
    : Promise.resolve();

  ready.then(() => {
    if (!playing.value) return;
    const remain = Math.max(0, interval - (performance.now() - t0));
    playTimer = window.setTimeout(() => {
      if (document.hidden || !playing.value) {
        stopPlay();
        return;
      }
      requestAnimationFrame(() => {
        if (!playing.value) return;
        go(1);
        scheduleNextTick();
      });
    }, remain) as unknown as number;
  });
}

function stopPlay() {
  playing.value = false;
  if (playTimer) {
    window.clearTimeout(playTimer);
    playTimer = null;
  }
}

watch(fps, () => {
  if (playing.value) {
    if (playTimer) window.clearTimeout(playTimer);
    scheduleNextTick();
  }
});

watch(onlyAnomaly, () => {
  index.value = 0;
  jumpInput.value = "1";
});

function resetView() {
  zoom.value = 1;
  panX.value = 0;
  panY.value = 0;
}

function zoomBy(factor: number) {
  zoom.value = Math.max(1, Math.min(5, Number((zoom.value * factor).toFixed(2))));
  if (zoom.value === 1) {
    panX.value = 0;
    panY.value = 0;
  }
}

function onWheel(e: WheelEvent) {
  zoomBy(e.deltaY < 0 ? 1.15 : 1 / 1.15);
}

function onStageDblClick(e: MouseEvent) {
  if (zoom.value > 1) {
    resetView();
    return;
  }
  const el = e.currentTarget as HTMLElement | null;
  const rect = el?.getBoundingClientRect();
  const targetZoom = 2.5;
  zoom.value = targetZoom;
  if (rect && rect.width > 0 && rect.height > 0) {
    const fx = (e.clientX - rect.left) / rect.width - 0.5;
    const fy = (e.clientY - rect.top) / rect.height - 0.5;
    const maxX = (rect.width * (targetZoom - 1)) / 2;
    const maxY = (rect.height * (targetZoom - 1)) / 2;
    panX.value = Math.max(-maxX, Math.min(maxX, -fx * rect.width * (targetZoom - 1)));
    panY.value = Math.max(-maxY, Math.min(maxY, -fy * rect.height * (targetZoom - 1)));
  }
}

function onDiagLayerChange() {
  diagImageError.value = false;
  subTab.value = "diag";
}

function onPointerDown(e: PointerEvent) {
  if (zoom.value <= 1) return;
  dragging.value = true;
  dragLast = { x: e.clientX, y: e.clientY };
  try {
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
  } catch {}
}

function onPointerMove(e: PointerEvent) {
  if (!dragging.value) return;
  panX.value += e.clientX - dragLast.x;
  panY.value += e.clientY - dragLast.y;
  dragLast = { x: e.clientX, y: e.clientY };
}

function onPointerUp() {
  dragging.value = false;
}

function onSplitDrag(e: PointerEvent) {
  const box = e.currentTarget as HTMLElement;
  if (e.buttons !== 1 && e.type !== "pointerdown") return;
  const rect = box.getBoundingClientRect();
  splitPos.value = Math.max(2, Math.min(98, Number((((e.clientX - rect.left) / rect.width) * 100).toFixed(1))));
}

const fitEntire = ref(false);
const fullBoxes = ref(false);
const photoMode = computed(() => isFullscreen.value && moduleType.value === "TSR" && subTab.value === "compare");
const layoutMode = computed(() => photoMode.value ? "side" : viewMode.value);
function toggleFullscreen() {
  fullBoxes.value=false;
  void viewerScreen(viewerRoot.value,isFullscreen);
}

function onFullscreenChange() {
  isFullscreen.value = Boolean(document.fullscreenElement);
}

function bboxStyle(b: any, it: any) {
  if (!Array.isArray(b) || b.length !== 4) return { display: "none" };
  const w = Number(it.width) || 1920;
  const h = Number(it.height) || 1080;
  const [x1, y1, x2, y2] = b.map(Number);
  return {
    left: `${(x1 / w) * 100}%`,
    top: `${(y1 / h) * 100}%`,
    width: `${Math.max(0, ((x2 - x1) / w) * 100)}%`,
    height: `${Math.max(0, ((y2 - y1) / h) * 100)}%`,
  };
}

const edges3D = [
  [0, 1], [1, 2], [2, 3], [3, 0],
  [4, 5], [5, 6], [6, 7], [7, 4],
  [0, 4], [1, 5], [2, 6], [3, 7],
];

async function renderDiffOverlay() {
  if ((!showDiffLayer.value && subTab.value !== "diag") || !cur.value) return;
  await nextTick();
  const cvs = diffCanvas.value;
  if (!cvs) return;
  const loadImg = (src: string) =>
    new Promise<HTMLImageElement>((resolve, reject) => {
      const im = new Image();
      im.crossOrigin = "anonymous";
      im.onload = () => resolve(im);
      im.onerror = reject;
      im.src = src;
    });
  try {
    const [imA, imB] = await Promise.all([loadImg(origUrl(cur.value)), loadImg(simUrl(cur.value))]);
    const w = 480;
    const h = Math.max(200, Math.round((imB.naturalHeight / Math.max(1, imB.naturalWidth)) * w));
    cvs.width = w;
    cvs.height = h;
    const ctx = cvs.getContext("2d");
    if (!ctx) return;
    const offA = document.createElement("canvas");
    offA.width = w;
    offA.height = h;
    offA.getContext("2d")?.drawImage(imA, 0, 0, w, h);
    const dA = offA.getContext("2d")?.getImageData(0, 0, w, h);

    ctx.drawImage(imB, 0, 0, w, h);
    const dB = ctx.getImageData(0, 0, w, h);
    if (dA && dB) {
      const out = ctx.createImageData(w, h);
      for (let i = 0; i < dB.data.length; i += 4) {
        const diff =
          Math.abs(dB.data[i] - dA.data[i]) +
          Math.abs(dB.data[i + 1] - dA.data[i + 1]) +
          Math.abs(dB.data[i + 2] - dA.data[i + 2]);
        if (diff > 45) {
          out.data[i] = 168;
          out.data[i + 1] = 85;
          out.data[i + 2] = 247;
          out.data[i + 3] = 235;
        } else {
          out.data[i] = Math.round(dB.data[i] * 0.35);
          out.data[i + 1] = Math.round(dB.data[i + 1] * 0.35);
          out.data[i + 2] = Math.round(dB.data[i + 2] * 0.35);
          out.data[i + 3] = 255;
        }
      }
      ctx.putImageData(out, 0, 0);
    }
    offA.width = 0;
  } catch {}
}

async function loadReview(it: any) {
  if (!it) return;
  try {
    const r = await fetch(
      `/api/task_review?job=${encodeURIComponent(job.value)}&stem=${encodeURIComponent(it.stem)}`,
      { cache: "no-store" }
    );
    if (!r.ok) return;
    const d = await r.json();
    const rv = d.review || {};
    reviewStatus.value = rv.status || "";
    reviewIssues.value = rv.issues || [];
    reviewNote.value = rv.note || "";
    reviewSavedAt.value = 0;
  } catch {}
}

async function saveReview() {
  const it = cur.value;
  if (!it || !reviewStatus.value) return;
  reviewSaving.value = true;
  try {
    const r = await fetch("/api/task_review", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        job: job.value,
        stem: it.stem,
        status: reviewStatus.value,
        issues: reviewIssues.value,
        note: reviewNote.value,
      }),
    });
    if (r.ok) {
      reviewSavedAt.value = Date.now();
    }
  } finally {
    reviewSaving.value = false;
  }
}

function setStatus(s: string) {
  reviewStatus.value = s;
  saveReview();
}

function toggleIssue(issue: string) {
  const i = reviewIssues.value.indexOf(issue);
  if (i >= 0) reviewIssues.value.splice(i, 1);
  else reviewIssues.value.push(issue);
  if (!reviewStatus.value) reviewStatus.value = "issue";
  saveReview();
}

function onKey(e: KeyboardEvent) {
  if(photoMode.value && e.key.toLowerCase()==="b"){
    fullBoxes.value=!fullBoxes.value;
    return;
  }
  if(e.key==="Escape"&&!document.fullscreenElement)isFullscreen.value=false;
  const tag = (e.target as HTMLElement)?.tagName;
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
  if (e.key === "ArrowLeft") {
    e.preventDefault();
    go(-1);
  } else if (e.key === "ArrowRight") {
    e.preventDefault();
    go(1);
  } else if (e.key === " ") {
    e.preventDefault();
    togglePlay();
  } else if (e.key === "1") {
    setStatus("approved");
  } else if (e.key === "2") {
    setStatus("issue");
  } else if (e.key === "3") {
    setStatus("pending");
  } else if (e.key === "n" || e.key === "N") {
    jumpAnomaly(1);
  } else if (e.key === "b" || e.key === "B") {
    if (moduleType.value === "TSR") showBoxes.value = !showBoxes.value;
  } else if (e.key === "f" || e.key === "F") {
    toggleFullscreen();
  }
}

async function load() {
  releaseResources();
  loading.value = true;
  error.value = "";
  try {
    // 1) Try unified cross-module /api/v2/task_frames first, gracefully fallback to legacy /api/tsr/* if 404
    const [detailRes, framesRes] = await Promise.all([
      fetch(`/api/tsr/job_detail?job=${encodeURIComponent(job.value)}`, { cache: "no-store" }),
      fetch(`/api/v2/task_frames?job=${encodeURIComponent(job.value)}&limit=3000`, { cache: "no-store" }),
    ]);

    if (detailRes.ok) {
      detail.value = await detailRes.json();
    }

    if (framesRes.ok) {
      const fd = await framesRes.json();
      moduleType.value = (fd.module || detail.value.module || "TSR").toUpperCase() as "TSR" | "OBJ" | "GND";
      showBoxes.value = moduleType.value === "TSR";
      dir.value = fd.dir || detail.value.dir || "";
      allItems.value = fd.items || [];
      if (fd.layers) availLayers.value = { ...availLayers.value, ...fd.layers };
      if (fd.review_counts) reviewCounts.value = fd.review_counts;
      if (!detail.value.job && fd.meta) detail.value = fd.meta;
    } else {
      // Fallback for older un-restarted server.py
      if (!detailRes.ok) throw new Error("任务不存在或结果目录尚未生成");
      dir.value = detail.value.dir || "";
      moduleType.value = String(
        detail.value.module || (job.value.startsWith("obj") ? "OBJ" : job.value.startsWith("gnd") ? "GND" : "TSR")
      ).toUpperCase() as "TSR" | "OBJ" | "GND";
      showBoxes.value = moduleType.value === "TSR";
      if (!dir.value) throw new Error("该任务尚无仿真产出目录");
      const gr = await fetch(`/api/tsr/gallery?dir=${encodeURIComponent(dir.value)}&limit=2000`, {
        cache: "no-store",
      });
      if (!gr.ok) throw new Error("结果帧列表不可读取");
      const g = await gr.json();
      allItems.value = (g.items || []).filter((x: any) => !!x.composed);
    }

    if (!allItems.value.length) {
      throw new Error("该任务当前没有可显示的合成图像（可能仍在队列中或 0 产出）");
    }

    const wantTab = String(route.query.tab || "");
    if (["compare", "diag", "annotations", "config"].includes(wantTab)) {
      subTab.value = wantTab as "compare" | "diag" | "annotations" | "config";
    }
    const wantLayer = String(route.query.layer || "");
    diagLayer.value = activeLayers.value[0].key;
    if (wantLayer && activeLayers.value.some((x) => x.key === wantLayer)) {
      diagLayer.value = wantLayer;
    }

    const wantStem = String(route.query.stem || "");
    if (wantStem) {
      const idx = allItems.value.findIndex((x: any) => x.stem === wantStem);
      if (idx >= 0) index.value = idx;
    } else {
      index.value = 0;
    }
    jumpInput.value = String(index.value + 1);
    preloadNeighbors(index.value);
    nextTick(() => onStripScroll());
    if (String(route.query.play || "") === "1" && allItems.value.length > 1) {
      window.setTimeout(() => {
        if (!playing.value) togglePlay();
      }, 300);
    }
  } catch (e) {
    error.value = String((e as Error).message || e);
  } finally {
    loading.value = false;
  }
}

watch(cur, (it) => {
  loadReview(it);
  preloadNeighbors(index.value);
  diagImageError.value = false;

  if (showDiffLayer.value || subTab.value === "diag") {
    renderDiffOverlay();
  }
});

watch([showDiffLayer, subTab], () => {
  if (showDiffLayer.value || subTab.value === "diag") {
    renderDiffOverlay();
  }
});

const exportingSnap = ref(false);
async function exportCompareSnapshot() {
  const it = cur.value;
  if (!it || exportingSnap.value) return;
  exportingSnap.value = true;
  try {
    const loadImg = (src: string) =>
      new Promise<HTMLImageElement>((resolve, reject) => {
        const im = new Image();
        im.crossOrigin = "anonymous";
        im.onload = () => resolve(im);
        im.onerror = reject;
        im.src = src;
      });
    const [imOrig, imSim] = await Promise.all([loadImg(displayOrigUrl(it)), loadImg(displaySimUrl(it))]);
    const w = Math.min(1280, imSim.naturalWidth || 1280);
    const h = Math.round(((imSim.naturalHeight || 720) / Math.max(1, imSim.naturalWidth || 1280)) * w);
    const pad = 12;
    const headH = 38;
    const cvs = document.createElement("canvas");
    cvs.width = w * 2 + pad * 3;
    cvs.height = h + headH + pad * 2;
    const ctx = cvs.getContext("2d");
    if (!ctx) throw new Error("Canvas 不可用");
    ctx.fillStyle = "#0D1117";
    ctx.fillRect(0, 0, cvs.width, cvs.height);
    ctx.fillStyle = "#E6EDF5";
    ctx.font = "600 15px -apple-system, Segoe UI, Microsoft YaHei, sans-serif";
    ctx.fillText(`PerceptionSim 2.0 · ${moduleType.value} · ${job.value} · #${index.value + 1}/${total.value} (${it.stem})`, pad, 25);
    ctx.drawImage(imOrig, pad, headH + pad, w, h);
    ctx.drawImage(imSim, w + pad * 2, headH + pad, w, h);
    ctx.fillStyle = "rgba(13,17,23,0.78)";
    ctx.fillRect(pad + 10, headH + pad + 10, 78, 24);
    ctx.fillRect(w + pad * 2 + 10, headH + pad + 10, 78, 24);
    ctx.fillStyle = "#F59E0B";
    ctx.font = "600 12px sans-serif";
    ctx.fillText("实拍原图", pad + 22, headH + pad + 26);
    ctx.fillStyle = "#A855F7";
    ctx.fillText("合成仿真", w + pad * 2 + 22, headH + pad + 26);
    const url = cvs.toDataURL("image/png");
    const a = document.createElement("a");
    a.href = url;
    a.download = `${job.value}_${it.stem}_compare.png`;
    a.click();
    cvs.width = 0;
    ui.toast("对比图 PNG 已导出", "success");
  } catch (e) {
    ui.toast("导出对比图失败：" + String((e as Error).message || e), "error");
  } finally {
    exportingSnap.value = false;
  }
}

watch(job, () => load());

onMounted(() => {
  load();
  window.addEventListener("keydown", onKey);
  document.addEventListener("fullscreenchange", onFullscreenChange);
});

onUnmounted(() => {
  window.removeEventListener("keydown", onKey);
  document.removeEventListener("fullscreenchange", onFullscreenChange);
  releaseResources();
});
</script>

<template>
  <div ref="viewerRoot" class="page" :class="{ 'is-fullscreen': isFullscreen }" style="background: var(--bg)">
    <!-- 顶部面包屑与操作区 (§7.1) -->
    <div class="page-head" style="margin-bottom: 12px">
      <div style="display: flex; align-items: center; gap: 10px; flex-wrap: wrap">
        <router-link class="btn sm ghost" to="/tasks">← 返回任务</router-link>
        <span class="badge" :class="moduleType.toLowerCase()">{{ moduleType }}</span>
        <h1 style="font-size: 18px">{{ readableTitle }}</h1>
        <span class="mono muted">{{ job }}</span>
        <span v-if="detail.version || detail.renderer" class="badge neutral mono">
          {{ detail.version || detail.renderer }}
        </span>
      </div>

      <div class="head-actions">
        <button
          v-if="cur"
          type="button"
          class="btn sm ghost"
          :disabled="exportingSnap"
          title="将当前帧原图与仿真图拼接导出为 PNG 汇报图"
          @click="exportCompareSnapshot"
        >
          {{ exportingSnap ? "合成中…" : "导出对比图" }}
        </button>
        <router-link class="btn sm secondary" :to="`/quality/${encodeURIComponent(job)}`">
          数据质量报告
        </router-link>
        <router-link
          v-if="moduleType === 'TSR'"
          class="btn sm"
          :to="`/delivery?job=${encodeURIComponent(job)}`"
        >
          交付预检与导出
        </router-link>
      </div>
    </div>

    <div v-if="loading" class="panel muted">正在加载仿真帧与诊断标注…</div>
    <div v-else-if="error" class="alert-box danger">
      <SvgIcon name="alert" :size="16" />
      <span>{{ error }}</span>
    </div>

    <template v-else-if="cur">
      <!-- 二级能力切换栏 (§7.1: 原图对比 / 诊断分析 / 标注检查 / 任务配置) -->
      <div class="viewer-bar">
        <div class="viewer-bar-group">
          <div class="tabs">
            <button type="button" :class="{ active: subTab === 'compare' }" @click="subTab = 'compare'">
              原图对比
            </button>
            <button type="button" :class="{ active: subTab === 'diag' }" @click="subTab = 'diag'">
              诊断分析
            </button>
            <button type="button" :class="{ active: subTab === 'config' }" @click="subTab = 'config'">
              任务配置
            </button>
          </div>

          <div v-if="subTab === 'compare'" class="seg-mini">
            <button type="button" :class="{ active: viewMode === 'side' }" @click="viewMode = 'side'">
              左右对比
            </button>
            <button type="button" :class="{ active: viewMode === 'split' }" @click="viewMode = 'split'">
              滑动分割
            </button>
            <button type="button" :class="{ active: viewMode === 'sim' }" @click="viewMode = 'sim'">
              仅仿真图
            </button>
            <button type="button" :class="{ active: viewMode === 'orig' }" @click="viewMode = 'orig'">
              仅原图
            </button>
          </div>
        </div>

        <!-- 诊断图层开关 (§7.2) -->
        <div class="viewer-bar-group">
          <span class="muted">诊断层：</span>
          <button v-if="cur?.paint && subTab==='compare' && (viewMode==='side'||viewMode==='sim')" class="chip-btn" :class="{active:showPaint}" @click="showPaint=!showPaint">标线与连接点</button>
          <select v-if="moduleType === 'GND' && subTab !== 'diag'" class="layer-select" aria-label="打开地面诊断图层"
            value="" @change="diagLayer = ($event.target as HTMLSelectElement).value; onDiagLayerChange(); subTab = 'diag'">
            <option disabled value="">深度图与点云</option>
            <option v-for="layer in GND_LAYERS" :key="layer.key" :value="layer.key">{{ layer.label }}</option>
          </select>
          <button
            v-if="moduleType === 'TSR'"
            type="button"
            class="chip-btn"
            :class="{ active: showBoxes }"
            @click="showBoxes = !showBoxes"
          >
            2D BBox (B)
          </button>
          <button
            v-if="availLayers.bbox3d || moduleType === 'OBJ'"
            type="button"
            class="chip-btn"
            :class="{ active: show3dBoxes }"
            :disabled="!availLayers.bbox3d"
            :title="availLayers.bbox3d ? '切换 3D 包围盒线框' : '当前任务未生成 3D 顶点数据'"
            @click="show3dBoxes = !show3dBoxes"
          >
            3D BBox
          </button>
          <button
            type="button"
            class="chip-btn"
            :class="{ active: showDiffLayer }"
            @click="showDiffLayer = !showDiffLayer"
          >
            合成差异热力
          </button>
          <button
            v-if="moduleType === 'TSR'"
            type="button"
            class="chip-btn"
            disabled
            :title="availLayers.mask ? 'Mask 数据已检测到，图层渲染将在后续接入' : '当前任务未生成 Mask 数据'"
            style="opacity: 0.4; cursor: not-allowed"
          >
            Mask ({{ availLayers.mask ? "待接入" : "未生成" }})
          </button>
          <button
            v-if="moduleType === 'TSR'"
            type="button"
            class="chip-btn"
            disabled
            title="当前任务未生成独立深度图数据层"
            style="opacity: 0.4; cursor: not-allowed"
          >
            深度图 (未生成)
          </button>
          <button
            v-if="moduleType === 'TSR'"
            type="button"
            class="chip-btn"
            disabled
            title="当前任务未生成 LiDAR 点云投影层"
            style="opacity: 0.4; cursor: not-allowed"
          >
            点云 (未生成)
          </button>
        </div>
      </div>

      <!-- 统一颜色标准图例 (§7.2) -->
      <div v-if="subTab === 'diag'" class="legend-strip">
        <strong>统一诊断图例：</strong>
        <span class="legend-dot"><i style="background: var(--diag-ego)" /> 自车 EGO</span>
        <span class="legend-dot"><i style="background: var(--diag-sim)" /> 仿真目标 SIM</span>
        <span class="legend-dot"><i style="background: var(--diag-real)" /> 实拍目标 REAL</span>
        <span class="legend-dot"><i style="background: var(--diag-drivable)" /> 可行驶区域</span>
        <span class="legend-dot"><i style="background: var(--diag-plan)" /> 规划轨迹</span>
        <span class="legend-dot"><i style="background: var(--diag-anomaly)" /> 碰撞与异常</span>
        <span style="margin-left: auto" class="mono">
          快捷键：Space 播放 · ←/→ 逐帧 · N 下一异常
        </span>
      </div>

      <!-- 异常帧人工复核栏 (§7.3 按模块区分问题标签) -->
      <div v-if="false" class="review-bar">
        <span class="muted">人工复核：</span>
        <button
          type="button"
          class="review-btn ok"
          :class="{ active: reviewStatus === 'approved' }"
          @click="setStatus('approved')"
        >
          ✓ 通过 (1)
        </button>
        <button
          type="button"
          class="review-btn bad"
          :class="{ active: reviewStatus === 'issue' }"
          @click="setStatus('issue')"
        >
          ✕ 存在问题 (2)
        </button>
        <button
          type="button"
          class="review-btn wait"
          :class="{ active: reviewStatus === 'pending' }"
          @click="setStatus('pending')"
        >
          ● 待复核 (3)
        </button>

        <div v-if="reviewStatus === 'issue'" style="display: flex; gap: 6px; flex-wrap: wrap">
          <button
            v-for="iss in activeIssueOptions"
            :key="iss"
            type="button"
            class="chip-btn"
            :class="{ active: reviewIssues.includes(iss) }"
            @click="toggleIssue(iss)"
          >
            {{ iss }}
          </button>
        </div>

        <input
          v-model="reviewNote"
          placeholder="填写该帧异常说明或算法优化备注…"
          style="height: 30px; flex: 1; min-width: 180px; font-size: 12.5px"
          @blur="saveReview"
        />

        <button
          type="button"
          class="btn sm ghost"
          :disabled="!anomalyTotal"
          @click="jumpAnomaly(1)"
        >
          下一异常帧 ({{ anomalyTotal }})
        </button>

        <span v-if="reviewSaving" class="muted">保存中…</span>
        <span v-else-if="reviewSavedAt" style="color: var(--success); font-size: 11.5px">
          ✓ 已记录
        </span>
      </div>

      <!-- ==================== TAB 1: 原图对比视图 ==================== -->
      <template v-if="subTab === 'compare'">
        <!-- 滑动分割对比模式 (Split Curtain) -->
        <figure v-if="layoutMode === 'split'" class="frame-card">
          <figcaption>
            <div class="fig-title mono" :title="cur.stem">
              滑动分割对比（左：实拍原图 · 右：合成仿真图） · {{ shortStem(cur.stem) }}
            </div>
            <button type="button" class="link-btn" @click="ui.copyText(cur.stem, '帧标识')">
              <SvgIcon name="copy" :size="12" /> 复制帧名
            </button>
          </figcaption>

          <div
            class="split-stage"
            @pointerdown="onSplitDrag"
            @pointermove="onSplitDrag"
          >
            <img
              :src="displaySimUrl(cur)"
              alt="仿真图"
              draggable="false"
              style="display: block; width: 100%; height: auto; max-height: 76vh; object-fit: contain"
            />
            <div class="split-overlay" :style="{ clipPath: `inset(0 ${100 - splitPos}% 0 0)` }">
              <img
                :src="displayOrigUrl(cur)"
                alt="原图"
                draggable="false"
                style="display: block; width: 100%; height: auto; max-height: 76vh; object-fit: contain"
              />
            </div>
            <div class="split-handle" :style="{ left: splitPos + '%' }">
              <div class="split-knob">⇆</div>
            </div>
            <template v-if="(photoMode ? fullBoxes : showBoxes) && moduleType === 'TSR'">
              <div class="split-boxes" style="position: absolute; inset: 0; pointer-events: none">
                <div
                  v-for="(o, i) in cur.objects || []"
                  :key="'spl' + i"
                  class="bbox"
                  :class="o.source === 'real' ? 'real' : 'sim'"
                  :style="bboxStyle(o.bbox || o.bbox2d_sim || o.bbox2d, cur)"
                >
                  <span>{{ o.class || o.cls || "sim" }}</span>
                </div>
              </div>
            </template>
          </div>
        </figure>

        <!-- 左右并排 / 单图模式（固定单行标题防上下错位！） -->
        <div v-else class="viewer-grid play-fit-grid" :class="{ 'tsr-locations': moduleType === 'TSR', 'fit-entire':fitEntire, single: layoutMode !== 'side' }">
          <figure v-if="layoutMode !== 'sim'" class="frame-card">
            <figcaption>
              <span class="fig-title mono" :title="cur.stem">
                实拍原图 · {{ shortStem(cur.stem) }}
              </span>
              <div style="display: flex; align-items: center; gap: 6px; flex-shrink: 0">
                <span v-if="isAnomaly(cur)" class="badge danger">异常候选</span>
                <button type="button" class="icon-btn" style="width: 22px; height: 22px" title="复制完整帧名" @click="ui.copyText(cur.stem, '帧文件名')">
                  <SvgIcon name="copy" :size="12" />
                </button>
              </div>
            </figcaption>
            <div class="img-stage" :class="{ zoomed: zoom > 1, dragging }" @wheel.prevent="onWheel" @dblclick="onStageDblClick">
              <div
                class="img-zoom"
                :style="[zoomStyle, signArea(cur), { aspectRatio: `${cur.width || 1920} / ${cur.height || 1080}` }]"
                @pointerdown="onPointerDown"
                @pointermove="onPointerMove"
                @pointerup="onPointerUp"
                @pointercancel="onPointerUp"
              >
                <img :src="displayOrigUrl(cur)" alt="原图" draggable="false" />
                <template v-if="(photoMode ? fullBoxes : showBoxes) && moduleType === 'TSR'">
                  <div
                    v-for="(o, i) in cur.objects || []"
                    :key="'ro' + i"
                    class="bbox real" :data-caption="signCaption(cur,o,i,'原图').text" :class="{'tag-left':signCaption(cur,o,i,'原图').left}"
                    :style="bboxStyle(o.source_bbox || (o.source !== 'synthetic' ? o.bbox2d : null), cur)"
                  >
                    <span>REAL · {{ o.orig_class || o.detected_as || o.source_class || o.class || "target" }}</span>
                  </div>
                </template>
              </div>
            </div>
          </figure>

          <figure v-if="layoutMode !== 'orig'" class="frame-card">
            <figcaption>
              <span class="fig-title mono" :title="cur.composed || cur.stem">
                合成仿真图 · {{ shortStem(cur.composed || cur.stem) }}
              </span>
              <div style="display: flex; align-items: center; gap: 6px; flex-shrink: 0">
                <span class="badge info">{{ (cur.objects || []).length }} 目标</span>
              </div>
            </figcaption>
            <div class="img-stage" :class="{ zoomed: zoom > 1, dragging }" @wheel.prevent="onWheel" @dblclick="onStageDblClick">
              <div
                class="img-zoom"
                :style="[zoomStyle, signArea(cur), { aspectRatio: `${cur.width || 1920} / ${cur.height || 1080}` }]"
                @pointerdown="onPointerDown"
                @pointermove="onPointerMove"
                @pointerup="onPointerUp"
                @pointercancel="onPointerUp"
              >
                <img :src="displaySimUrl(cur)" alt="仿真图" draggable="false" />
                <canvas
                  v-if="showDiffLayer && !photoMode"
                  ref="diffCanvas"
                  style="position: absolute; inset: 0; width: 100%; height: 100%; object-fit: contain; pointer-events: none; opacity: 0.85"
                />
                <template v-if="(photoMode ? fullBoxes : showBoxes) && moduleType === 'TSR'">
                  <div
                    v-for="(o, i) in cur.objects || []"
                    :key="'so' + i"
                    class="bbox" :data-caption="signCaption(cur,o,i,'仿真').text"
                    :class="[o.source === 'real' ? 'real' : 'sim',{'tag-left':signCaption(cur,o,i,'仿真').left}]"
                    :style="bboxStyle(o.bbox || o.bbox2d_sim || o.bbox2d, cur)"
                  >
                    <span>
                      {{ o.class || o.cls || "sim" }}
                      <template v-if="typeof o.mask_iou === 'number'"> · IoU {{ o.mask_iou.toFixed(2) }}</template>
                    </span>
                  </div>
                </template>

                <svg v-if="showPaint && cur.paint" :viewBox="`0 0 ${cur.paint.width} ${cur.paint.height}`"
                     style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none">
                  <polyline v-for="(line,i) in cur.paint.lines" :key="i" :points="line.points.join(' ')" fill="none"
                    :stroke="`hsl(${line.id*107},90%,56%)`" stroke-width="4"/>
                  <circle v-for="(pt,j) in cur.paint.nodes" :key="'node'+j" :cx="pt[0]" :cy="pt[1]" r="10" fill="#ff9034" stroke="white" stroke-width="3"/>
                </svg>
                <!-- 3D BBox Wireframe Overlay for OBJ -->
                <svg
                  v-if="show3dBoxes && availLayers.bbox3d"
                  :viewBox="`0 0 ${cur.width || 1920} ${cur.height || 1080}`"
                  style="position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none"
                >
                  <template v-for="(o, oi) in cur.objects || []" :key="'c3d_' + oi">
                    <template v-if="Array.isArray(o.corners) && o.corners.length === 8">
                      <line
                        v-for="(ed, ei) in edges3D"
                        :key="ei"
                        :x1="o.corners[ed[0]][0]"
                        :y1="o.corners[ed[0]][1]"
                        :x2="o.corners[ed[1]][0]"
                        :y2="o.corners[ed[1]][1]"
                        :stroke="o.source === 'synthetic' ? '#A855F7' : '#F59E0B'"
                        stroke-width="3"
                      />
                    </template>
                  </template>
                </svg>
              </div>
            </div>
          </figure>
        </div>
      </template>

      <!-- ==================== TAB 2: 诊断分析视图 ==================== -->
      <div v-else-if="subTab === 'diag'" class="viewer-grid">
        <figure v-if="moduleType !== 'OBJ' && moduleType !== 'GND'" class="frame-card">
          <figcaption>
            <span>像素级合成差异与掩码激活区（紫色高亮为算法实际修改像素）</span>
          </figcaption>
          <div class="img-stage" style="padding: 8px">
            <canvas ref="diffCanvas" style="width: 100%; max-height: 72vh; object-fit: contain" />
          </div>
        </figure>

        <section v-if="false" class="panel" style="display: flex; flex-direction: column; gap: 12px">
          <h2>诊断图层可用性矩阵（{{ moduleType }}）</h2>
          <div class="kv-grid">
            <div class="kv-item">
              <span>原图与仿真像素差异</span>
              <span class="badge success">实时计算已启用</span>
            </div>
            <div class="kv-item">
              <span>2D 检测与合成框对照</span>
              <span class="badge" :class="availLayers.bbox2d ? 'success' : 'neutral'">
                {{ availLayers.bbox2d ? "已加载标注" : "当前模块按需" }}
              </span>
            </div>
            <div class="kv-item">
              <span>3D 空间八顶点投影</span>
              <span class="badge" :class="availLayers.bbox3d ? 'success' : 'neutral'">
                {{ availLayers.bbox3d ? "已加载 3D 顶点" : "当前任务未生成" }}
              </span>
            </div>
            <div class="kv-item">
              <span>预标注 / 原始 XML 对照</span>
              <span class="badge" :class="availLayers.xml ? 'success' : 'neutral'">
                {{ availLayers.xml ? "prelabels 已生成" : "当前任务未生成" }}
              </span>
            </div>
            <div class="kv-item">
              <span>独立深度图 / LiDAR 点云</span>
              <span class="badge neutral">当前任务未生成</span>
            </div>
            <div class="kv-item">
              <span>逐帧几何诊断状态</span>
              <span class="badge" :class="isAnomaly(cur) ? 'danger' : 'success'">
                {{ isAnomaly(cur) ? "检测到低覆盖或重叠告警" : "当前帧几何指标正常" }}
              </span>
            </div>
          </div>
        </section>
        <section v-if="moduleType === 'OBJ' || moduleType === 'GND'" class="panel" style="grid-column: 1 / -1; display: flex; flex-direction: column; gap: 12px">
          <div style="display: flex; align-items: center; gap: 10px; flex-wrap: wrap">
            <h2 style="margin: 0">{{ moduleType }} 诊断分析</h2>
            <select v-model="diagLayer" class="layer-select" style="height: 32px; font-size: 12px; max-width: 280px" @change="onDiagLayerChange">
              <option v-for="L in activeLayers" :key="L.key" :value="L.key">{{ L.label }}</option>
            </select>
            <span class="muted" style="font-size: 12px">{{ diagLayerMeta.hint }}</span>
          </div>
          <div class="viewer-grid diag-fit-grid">
            <figure class="frame-card">
              <figcaption>
                <span class="fig-title mono">仿真图 · {{ shortStem(cur.composed || cur.stem) }}</span>
                <span class="badge info">{{ (cur.objects || []).length }} 目标</span>
              </figcaption>
              <div class="img-stage">
                <img :src="displaySimUrl(cur)" alt="仿真图" draggable="false" style="width:100%;max-height:76vh;object-fit:contain" />
              </div>
            </figure>
            <figure class="frame-card">
              <figcaption>
                <span class="fig-title">{{ diagLayerMeta.label }} · {{ shortStem(cur.composed || cur.stem) }}</span>
              </figcaption>
              <div class="img-stage" style="min-height: 220px">
                <img
                  v-if="diagLayerUrl && !diagImageError" :key="diagLayerUrl"
                  :src="diagLayerUrl"
                  :alt="diagLayerMeta.label"
                  style="width:100%; max-height: 76vh; object-fit: contain"
                  @error="diagImageError = true"
                />
                <div v-else-if="diagImageError" class="muted" style="padding: 40px 16px">
                  当前帧无法加载图层：{{ diagLayerMeta.label }}
                </div>
                <div v-else class="muted" style="padding: 40px 16px">暂无可显示图层</div>
              </div>
            </figure>
          </div>
        </section>

      </div>

      <!-- ==================== TAB 3: 标注结构检查 ==================== -->
      <section v-else-if="false" class="panel">
        <h2>当前帧对象标注清单（{{ cur.stem }}）</h2>
        <table class="quota-table">
          <thead>
            <tr>
              <th>序号</th>
              <th>来源类型</th>
              <th>目标类别</th>
              <th>原图框 (source_bbox)</th>
              <th>仿真框 (bbox)</th>
              <th>覆盖率 / IoU</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(o, idx) in cur.objects || []" :key="idx">
              <td class="mono">#{{ Number(idx) + 1 }}</td>
              <td>
                <span class="badge" :class="o.source === 'real' ? 'warn' : 'info'">
                  {{ o.source === "real" ? "REAL 实拍保留" : "SIM 合成目标" }}
                </span>
              </td>
              <td class="mono">{{ o.class || o.cls || "—" }}</td>
              <td class="mono muted">{{ Array.isArray(o.source_bbox) ? o.source_bbox.map((v: number) => Math.round(v)).join(", ") : "—" }}</td>
              <td class="mono">{{ Array.isArray(o.bbox || o.bbox2d) ? (o.bbox || o.bbox2d).map((v: number) => Math.round(v)).join(", ") : "—" }}</td>
              <td class="mono">{{ typeof o.mask_iou === "number" ? `${(o.mask_iou * 100).toFixed(1)}%` : "—" }}</td>
            </tr>
            <tr v-if="!(cur.objects || []).length">
              <td colspan="6" class="empty">该帧无独立实例级 JSON 对象记录</td>
            </tr>
          </tbody>
        </table>
      </section>

      <!-- ==================== TAB 4: 任务配置快照 ==================== -->
      <section v-else class="panel">
        <h2>任务版本与配置快照</h2>
        <div class="kv-grid">
          <div class="kv-item"><span>任务 ID</span><b class="mono">{{ job }}</b></div>
          <div class="kv-item"><span>所属模块</span><b>{{ moduleType }}</b></div>
          <div class="kv-item"><span>算法/渲染器版本</span><b class="mono">{{ detail.version || detail.renderer || "—" }}</b></div>
          <div class="kv-item"><span>数据集模板</span><b>{{ detail.dataset || "—" }}</b></div>
          <div class="kv-item"><span>国家/地区</span><b>{{ detail.country || "—" }}</b></div>
          <div class="kv-item"><span>自动质检通过率</span><b class="mono">{{ detail.auto_qc_rate != null ? `${(detail.auto_qc_rate * 100).toFixed(1)}%` : "—" }}</b></div>
          <div class="kv-item wide"><span>产出目录</span><b class="mono">{{ dir }}</b></div>
          <div class="kv-item wide"><span>源数据路径</span><b class="mono">{{ detail.source_root || detail.source_path || "—" }}</b></div>
        </div>
      </section>

      <!-- 统一播放器传输控制条 (§7.1: 播放/循环/倍速fps/进度滑块/跳帧/缩放/全屏) -->
      <div class="player-transport">
        <button type="button" class="btn sm secondary" @click="togglePlay">
          <SvgIcon :name="playing ? 'pause' : 'play'" :size="13" />
          <span>{{ playing ? "暂停" : "连续播放" }}</span>
        </button>

        <button type="button" class="btn sm ghost" :disabled="index <= 0" @click="go(-1)">◀</button>
        <span class="mono" style="min-width: 78px; text-align: center">
          {{ index + 1 }} / {{ total }}
        </span>
        <button type="button" class="btn sm ghost" :disabled="index >= total - 1" @click="go(1)">▶</button>

        <input
          type="range"
          class="scrubber"
          min="0"
          :max="Math.max(0, total - 1)"
          :value="index"
          @input="index = Number(($event.target as HTMLInputElement).value); jumpInput = String(index + 1); scrollThumbIntoView(index)"
        />

        <div style="display: flex; align-items: center; gap: 4px">
          <input
            v-model="jumpInput"
            type="number"
            min="1"
            :max="total"
            style="width: 64px; height: 28px; padding: 0 6px; text-align: center"
            class="mono"
            @keydown.enter.prevent="jumpToFrame"
          />
          <button type="button" class="btn sm ghost" @click="jumpToFrame">跳帧</button>
        </div>

        <select v-model.number="fps" style="height: 30px; padding: 0 8px; font-size: 12px" title="连续播放帧率">
          <option :value="2">2 fps</option>
          <option :value="6">6 fps</option>
          <option :value="10">10 fps</option>
          <option :value="15">15 fps</option>
        </select>

        <label style="display: inline-flex; align-items: center; gap: 4px; font-size: 12px; color: var(--muted)">
          <input v-model="loopPlay" type="checkbox" /> 循环
        </label>

        <label style="display: inline-flex; align-items: center; gap: 4px; font-size: 12px; color: var(--warn)">
          <input v-model="onlyAnomaly" type="checkbox" :disabled="!anomalyTotal" />
          只看异常 ({{ anomalyTotal }})
        </label>

        <div style="display: flex; align-items: center; gap: 4px; margin-left: auto">
          <span class="muted" style="font-size: 11px">双击图像放大/复位，放大后拖动平移</span>
          <button type="button" class="btn sm ghost" @click="zoomBy(1 / 1.25)">−</button>
          <span class="mono muted" style="min-width: 42px; text-align: center">{{ Math.round(zoom * 100) }}%</span>
          <button type="button" class="btn sm ghost" @click="zoomBy(1.25)">+</button>
          <button v-if="zoom > 1" type="button" class="btn sm ghost" @click="resetView">复位</button>
          <button v-if="moduleType==='TSR' && viewMode==='side'" type="button" class="btn sm ghost" @click="fitEntire=!fitEntire">{{fitEntire?'铺满':'整图'}}</button>
          <button type="button" class="btn sm ghost" title="全屏查看 (F)" @click="toggleFullscreen">
            <SvgIcon name="fullscreen" :size="14" />
            {{ isFullscreen ? "退出全屏" : "全屏" }}
          </button>
        </div>
      </div>

      <!-- 虚拟化低清缩略图胶片条（仅挂载可视窗口 ~26 个节点 + max=240 缩略图！） -->
      <div ref="stripEl" class="filmstrip-viewport" @scroll.passive="onStripScroll">
        <div class="filmstrip-spacer" :style="{ width: Math.max(100, items.length * THUMB_STEP + 16) + 'px' }">
          <button
            v-for="vt in virtualThumbs"
            :key="vt.item.stem"
            type="button"
            class="film-thumb"
            :class="{ active: vt.idx === index, anomaly: isAnomaly(vt.item) }"
            :style="{ left: vt.left + 'px' }"
            :title="`#${vt.idx + 1} · ${vt.item.stem}`"
            @click="index = vt.idx; jumpInput = String(vt.idx + 1)"
          >
            <SafeThumb :src="thumbUrl(vt.item)" :label="String(vt.idx + 1)" fit="cover" />
            <span class="idx-tag mono">{{ vt.idx + 1 }}</span>
          </button>
        </div>
      </div>
    </template>
  </div>
</template>
