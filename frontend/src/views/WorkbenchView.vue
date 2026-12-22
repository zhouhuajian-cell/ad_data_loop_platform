<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useUiStore } from "../stores/ui";
import { readableObjGroup, useAssetsStore, type ObjAssetItem } from "../stores/assets";
import { useTasksStore } from "../stores/tasks";
import DataSourceCard from "../components/DataSourceCard.vue";
import SafeThumb from "../components/SafeThumb.vue";
import SlideDrawer from "../components/SlideDrawer.vue";
import SvgIcon from "../components/SvgIcon.vue";

const route = useRoute();
const router = useRouter();
const ui = useUiStore();
const assetsStore = useAssetsStore();
const tasksStore = useTasksStore();

const moduleName = computed({
  get: () => ui.activeModule,
  set: (v: "tsr" | "obj" | "gnd") => ui.setActiveModule(v),
});

const workMode = ref<"quick" | "pro">("quick");
const taskCustomName = ref("");
const path = ref("");
const country = ref("FI");
const checkResult = ref<any | null>(null);

// Submission & live polling
const submitting = ref(false);
const submitError = ref("");
const activeJob = ref("");
const activeJobKind = ref<"tsr_walk" | "tsr_quota" | "clip">("tsr_walk");
const progress = ref<any>({});
let pollTimer: number | null = null;

// ===================== TSR STATE (§3) =====================
const tsrMode = ref<"auto" | "pin" | "quota">("auto");
const selectedPinClass = ref("");
const pinSearch = ref("");
const selectedTemplate = ref("");
const quotaRows = ref<any[]>([]);
const quotaSearch = ref("");
const parentJob = ref("");
const parentFillMode = ref<"shortfall_only" | "swap_bg">("shortfall_only");
const parentOriginalPath = ref("");
const showAddSignDrawer = ref(false);
const addSignSearch = ref("");
const showQuotaJsonModal = ref(false);
const quotaImportText = ref("");
const savingTemplate = ref(false);
const newTemplateName = ref("");

// TSR Advanced params (§3.3)
const showAdvanced = ref(false);
const tsrLimit = ref(500);
const tsrConf = ref(0.25);
const tsrMinSign = ref(16);
const LS_TSR_PRESET = "psim_v2_tsr_param_preset";

const SHAPE_CN: Record<string, string> = {
  circle: "圆形",
  rect_or_square: "方/矩形",
  rect: "矩形",
  square: "方形",
  triangle: "三角形",
  triangle_up: "正三角",
  octagon: "八角形",
  diamond: "菱形",
  hexagon: "六角形",
};

const classOptions = computed(() => {
  const cc = country.value.trim().toUpperCase();
  const row = assetsStore.tsrCountries.find((c) => c.country === cc);
  const all = row ? row.classes || [] : [];
  const q = pinSearch.value.trim().toLowerCase();
  return q ? all.filter((c) => c.toLowerCase().includes(q)) : all;
});
const pinClassVisible = computed(() => classOptions.value.slice(0, 160));
const objPickerAssets = computed(() => assetsStore.objFlatAssets.slice(0, 180));
function objAssetThumb(a: any) {
  const cls = a.class || a.category || "car";
  const key = String(a.uid || "").startsWith("OBS/") ? a.uid : `CANON/${cls}`;
  return `/api/assets/image?module=obj&kind=canon3d&key=${encodeURIComponent(key)}&file=${encodeURIComponent(String(a.uid || "") + ".glb")}`;
}

const addableSigns = computed(() => {
  const existing = new Set(quotaRows.value.map((r) => r.class));
  const cc = country.value.trim().toUpperCase();
  const row = assetsStore.tsrCountries.find((c) => c.country === cc);
  const all = row ? row.classes || [] : [];
  const q = addSignSearch.value.trim().toLowerCase();
  return all
    .filter((c) => !existing.has(c) && (!q || c.toLowerCase().includes(q)))
    .slice(0, 80);
});

const filteredQuotaRows = computed(() => {
  const q = quotaSearch.value.trim().toLowerCase();
  if (!q) return quotaRows.value;
  return quotaRows.value.filter(
    (r) => String(r.class).toLowerCase().includes(q) || String(r.label_zh || "").toLowerCase().includes(q)
  );
});

const quotaTotal = computed(() =>
  quotaRows.value.reduce((sum, r) => sum + Math.max(0, Number(r.quota) || 0), 0)
);

const selectedTemplateInfo = computed(
  () => assetsStore.quotaTemplates.find((t) => t.id === selectedTemplate.value) || null
);

const requestedFamilies = computed(() => {
  const out: Record<string, number> = {};
  for (const r of quotaRows.value) {
    const f = r.shape_family || r.shape || "circle";
    out[f] = (out[f] || 0) + Math.max(0, Number(r.quota) || 0);
  }
  return out;
});

const capacityItems = computed(() => {
  const cap = selectedTemplateInfo.value?.capacity || {};
  const keys = new Set([...Object.keys(cap).filter((k) => k !== "images_total"), ...Object.keys(requestedFamilies.value)]);
  return Array.from(keys).map((k) => {
    const avail = Number(cap[k] || 0);
    const need = Number(requestedFamilies.value[k] || 0);
    return {
      key: k,
      label: SHAPE_CN[k] || k,
      avail,
      need,
      over: avail > 0 && need > avail,
      pct: avail > 0 ? Math.min(100, Math.round((need / avail) * 100)) : 0,
    };
  });
});

function applyTemplate(id: string) {
  const t = assetsStore.quotaTemplates.find((x) => x.id === id);
  if (t) {
    quotaRows.value = t.classes.map((c: any) => ({ ...c }));
    if (t.country) country.value = t.country;
  }
}

function addSignToQuota(cls: string) {
  const cc = country.value.trim().toUpperCase() || "FI";
  quotaRows.value.unshift({
    class: cls,
    label_zh: cls,
    shape: "circle",
    shape_family: "circle",
    material: `${cc}/${cls}.png`,
    quota: 20,
  });
  ui.toast(`已添加标牌 ${cls}`, "success");
}

function removeQuotaRow(cls: string) {
  quotaRows.value = quotaRows.value.filter((r) => r.class !== cls);
}

function setAllQuota(v: number) {
  quotaRows.value.forEach((r) => {
    r.quota = v;
  });
}

function exportQuotaJson() {
  const obj = {
    dataset_id: selectedTemplate.value || `${country.value}_CUSTOM`,
    country: country.value.trim().toUpperCase(),
    classes: quotaRows.value.map((r) => ({
      class: r.class,
      label_zh: r.label_zh || r.class,
      material: r.material || `${country.value}/${r.class}.png`,
      shape: r.shape || "circle",
      shape_family: r.shape_family || r.shape || "circle",
      quota: Math.max(0, Number(r.quota) || 0),
    })),
  };
  const blob = new Blob([JSON.stringify(obj, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `${obj.dataset_id}_quota.json`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function importQuotaJson() {
  try {
    const d = JSON.parse(quotaImportText.value);
    const list = Array.isArray(d) ? d : d.classes;
    if (!Array.isArray(list)) throw new Error("JSON 需包含 classes 数组");
    quotaRows.value = list.map((c: any) => ({
      class: c.class,
      label_zh: c.label_zh || c.class,
      shape: c.shape || "circle",
      shape_family: c.shape_family || c.shape || "circle",
      material: c.material || `${country.value}/${c.class}.png`,
      quota: Math.max(0, Number(c.quota) || 0),
    }));
    if (d.country) country.value = String(d.country).toUpperCase();
    showQuotaJsonModal.value = false;
    quotaImportText.value = "";
    ui.toast(`成功导入 ${quotaRows.value.length} 类配额`, "success");
  } catch (e) {
    ui.toast("JSON 解析失败：" + String((e as Error).message || e), "error");
  }
}

async function saveQuotaAsTemplate() {
  const name = newTemplateName.value.trim();
  if (!name) {
    ui.toast("请输入要保存的配额模板名称", "warn");
    return;
  }
  savingTemplate.value = true;
  try {
    const r = await fetch("/api/tsr/quota_templates", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name,
        country: country.value.trim().toUpperCase(),
        base_template_id: selectedTemplate.value,
        classes: quotaRows.value,
      }),
    });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || "保存模板失败");
    await assetsStore.ensureQuotaTemplates(true);
    selectedTemplate.value = d.id;
    newTemplateName.value = "";
    ui.toast(`配额模板「${name}」已保存`, "success");
  } catch (e) {
    ui.toast(String((e as Error).message || e), "error");
  } finally {
    savingTemplate.value = false;
  }
}

function resetTsrParams() {
  tsrLimit.value = 500;
  tsrConf.value = 0.25;
  tsrMinSign.value = 16;
  ui.toast("已恢复 TSR 推荐默认参数", "info");
}

function saveTsrPreset() {
  localStorage.setItem(
    LS_TSR_PRESET,
    JSON.stringify({ limit: tsrLimit.value, conf: tsrConf.value, minSign: tsrMinSign.value })
  );
  ui.toast("已保存自定义高级参数模板", "success");
}

// ===================== OBJ STATE (§4) =====================
interface ObjTargetPlacement {
  id: string;
  uid: string;
  name: string;
  category: string;
  motionGroup: "dynamic" | "static";
  fixedPose: boolean;
  wheelCount: number;
  poseCycle: boolean;
  lwh: [number, number, number];
  x: number;
  y: number;
  yaw: number;
  speedKmh: number;
  speedMode: "relative" | "absolute";
  routeRef: "road" | "world";
  route?: number[][];
  visible: boolean;
  locked: boolean;
}

const objAssetMode = ref<"random" | "select">("random");
const objRandomCount = ref(2);
const objSelectedUid = ref("");
const objTrajectory = ref("follow_road");
const objOpacity = ref(1.5);

// OBJ Pro 3-Pane Scene Editor
const objTargets = ref<ObjTargetPlacement[]>([]);
const activeTargetId = ref("");
const bevTool = ref<"move" | "rotate">("move");
const showBev3dBox = ref(true);
const showBevPlan = ref(true);
const bevZoom = ref(1);
const preflightChecking = ref(false);
const preflightMsg = ref("");
const preflightOk = ref<boolean | null>(null);
const objScene = ref<any>(null);
const objSceneLoading = ref(false);
const objSceneError = ref("");
const objPreview = ref<any>(null);
const objPreviewFrameScene = ref<any>(null);
const objPreviewFrame = ref(0);
const objPreviewLoading = ref(false);
const objPreviewError = ref("");
const objPreviewPlaying = ref(false);
let objPreviewTimer: number | null = null;
const objSuggestions = ref<any[]>([]);
const objSuggesting = ref(false);
const objSuggestMsg = ref("");
const objBevHost = ref<HTMLElement | null>(null);
const objBev3d = ref(true);
let objBevEditor: any = null;
let objBevSyncing = false;
let objBevMounting = false;
const objRenderPreviewUrl = ref("");
const objRenderPreviewPending = ref(false);
const objRenderPreviewLoading = ref(false);
const objRenderPreviewError = ref("");
const objRenderPreviewFirst = ref("");
let draggingBevId = "";
const OBJ_BOX_EDGES = [
  [0, 1], [1, 2], [2, 3], [3, 0],
  [4, 5], [5, 6], [6, 7], [7, 4],
  [0, 4], [1, 5], [2, 6], [3, 7],
];

const activeObjTarget = computed(
  () => objTargets.value.find((t) => t.id === activeTargetId.value) || null
);

function createTargetFromAsset(asset: ObjAssetItem, idxOffset = 0): ObjTargetPlacement {
  const isStatic = asset.motion_group === "static";
  const isFixedPed = Boolean(asset.fixed_pose) && (asset.class === "pedestrian" || String(asset.uid).includes("ped"));
  return {
    id: `tgt_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
    uid: asset.uid,
    name: asset.display_name || readableObjGroup(`CANON/${asset.class || "car"}`),
    category: asset.class || "car",
    motionGroup: isStatic ? "static" : "dynamic",
    fixedPose: Boolean(asset.fixed_pose),
    wheelCount: asset.wheel_count || 0,
    poseCycle: Boolean(asset.pose_cycle),
    lwh: asset.lwh || [4.6, 1.9, 1.5],
    x: Math.min(80, 18 + idxOffset * 10),
    y: idxOffset % 2 === 0 ? 0 : idxOffset % 4 === 1 ? -3.5 : 3.5,
    yaw: 0,
    speedKmh: isStatic || isFixedPed ? 0 : 20,
    speedMode: isStatic ? "absolute" : "relative",
    routeRef: isStatic ? "world" : "road",
    visible: true,
    locked: false,
  };
}

function addObjTarget(preferredUid?: string) {
  if (objTargets.value.length >= 6) {
    ui.toast("单场景最多摆放 6 个仿真目标", "warn");
    return;
  }
  const pool = assetsStore.objFlatAssets;
  if (!pool.length) {
    ui.toast("正在加载 OBJ 3D 素材库，请稍候", "info");
    return;
  }
  const picked =
    (preferredUid && pool.find((a) => a.uid === preferredUid)) ||
    pool[objTargets.value.length % pool.length];
  const t = createTargetFromAsset(picked, objTargets.value.length);
  objTargets.value.push(t);
  activeTargetId.value = t.id;
}

function duplicateObjTarget(t: ObjTargetPlacement) {
  if (objTargets.value.length >= 6) {
    ui.toast("最多支持 6 个场景目标", "warn");
    return;
  }
  const copy: ObjTargetPlacement = {
    ...t,
    id: `tgt_${Date.now()}_cp`,
    x: Math.min(180, Number((t.x + 6).toFixed(1))),
    y: Math.max(-20, Math.min(20, Number((t.y + 1.8).toFixed(1)))),
  };
  objTargets.value.push(copy);
  activeTargetId.value = copy.id;
}

function removeObjTarget(id: string) {
  objTargets.value = objTargets.value.filter((t) => t.id !== id);
  if (activeTargetId.value === id) {
    activeTargetId.value = objTargets.value[0]?.id || "";
  }
}

function changeTargetAsset(t: ObjTargetPlacement, newUid: string) {
  const a = assetsStore.objFlatAssets.find((x) => x.uid === newUid);
  if (!a) return;
  t.uid = a.uid;
  t.name = a.display_name || a.uid;
  t.category = a.class || "car";
  t.motionGroup = a.motion_group === "static" ? "static" : "dynamic";
  t.fixedPose = Boolean(a.fixed_pose);
  t.wheelCount = a.wheel_count || 0;
  t.poseCycle = Boolean(a.pose_cycle);
  t.lwh = a.lwh || [4.5, 1.9, 1.5];
  // Enforce motion capability constraint (§4.3)
  if (t.motionGroup === "static") {
    t.speedKmh = 0;
    t.speedMode = "absolute";
    t.routeRef = "world";
  }
}

// Local AABB collision check + server preflight
const bevCollisions = computed(() => {
  const bad = new Set<string>();
  const vis = objTargets.value.filter((t) => t.visible);
  for (let i = 0; i < vis.length; i++) {
    for (let j = i + 1; j < vis.length; j++) {
      const a = vis[i];
      const b = vis[j];
      const dx = Math.abs(a.x - b.x);
      const dy = Math.abs(a.y - b.y);
      if (dx < (a.lwh[0] + b.lwh[0]) * 0.55 && dy < (a.lwh[1] + b.lwh[1]) * 0.55) {
        bad.add(a.id);
        bad.add(b.id);
      }
    }
  }
  return bad;
});

function bevToSvg(x: number, y: number) {
  // Ego at bottom center (200, 310); forward +X goes up, +Y left/right
  const scale = 3.2 * bevZoom.value;
  return {
    cx: 200 + y * scale * 2.2,
    cy: 310 - x * scale,
  };
}

function onBevPointerDown(ev: PointerEvent, t: ObjTargetPlacement) {
  activeTargetId.value = t.id;
  if (t.locked) return;
  draggingBevId = t.id;
  (ev.currentTarget as Element)?.setPointerCapture?.(ev.pointerId);
}

function onBevSvgMove(ev: PointerEvent) {
  if (!draggingBevId) return;
  const t = objTargets.value.find((x) => x.id === draggingBevId);
  if (!t || t.locked) return;
  const svg = ev.currentTarget as SVGSVGElement;
  const rect = svg.getBoundingClientRect();
  const sx = ((ev.clientX - rect.left) / rect.width) * 400;
  const sy = ((ev.clientY - rect.top) / rect.height) * 340;
  if (bevTool.value === "rotate") {
    const pos = bevToSvg(t.x, t.y);
    const rad = Math.atan2(sx - pos.cx, pos.cy - sy);
    t.yaw = Math.round((rad * 180) / Math.PI);
  } else {
    const scale = 3.2 * bevZoom.value;
    t.x = Math.max(3, Math.min(150, Number(((310 - sy) / scale).toFixed(1))));
    t.y = Math.max(-22, Math.min(22, Number(((sx - 200) / (scale * 2.2)).toFixed(1))));
  }
}

function onBevSvgUp() {
  draggingBevId = "";
}

async function loadObjScene() {
  const p = path.value.trim();
  if (!p) {
    objSceneError.value = "请先填写 OBJ 实拍片段路径";
    return;
  }
  objSceneLoading.value = true;
  objSceneError.value = "";
  try {
    const r = await fetch("/api/taskclip/scene", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path: p }),
    });
    const d = await r.json();
    if (!r.ok || d.ok === false) throw new Error(d.error || "场景读取失败");
    if (p !== path.value.trim()) return;
    objScene.value = d;
  } catch (e) {
    objScene.value = null;
    objSceneError.value = String((e as Error).message || e);
  } finally {
    objSceneLoading.value = false;
  }
}

function stopObjPreviewPlay() {
  objPreviewPlaying.value = false;
  if (objPreviewTimer) {
    window.clearTimeout(objPreviewTimer);
    objPreviewTimer = null;
  }
}

async function loadObjPreviewFrame(idx: number) {
  const pv = objPreview.value;
  if (!pv) return;
  const stems = pv.stems || [];
  if (!stems.length) return;
  const clamped = Math.max(0, Math.min(stems.length - 1, idx));
  objPreviewLoading.value = true;
  objPreviewError.value = "";
  try {
    const r = await fetch("/api/taskclip/scene", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path: pv.reference_clip || pv.path || path.value.trim(), index: clamped }),
    });
    const d = await r.json();
    if (!r.ok || d.ok === false) throw new Error(d.error || "预览帧读取失败");
    objPreviewFrame.value = clamped;
    objPreviewFrameScene.value = d;
  } catch (e) {
    objPreviewError.value = String((e as Error).message || e);
  } finally {
    objPreviewLoading.value = false;
  }
}

function scheduleObjPreviewTick() {
  if (!objPreviewPlaying.value) return;
  objPreviewTimer = window.setTimeout(async () => {
    if (!objPreviewPlaying.value || !objPreview.value) return;
    const n = (objPreview.value.stems || []).length;
    if (!n) return;
    const next = objPreviewFrame.value + 1 >= n ? 0 : objPreviewFrame.value + 1;
    await loadObjPreviewFrame(next);
    scheduleObjPreviewTick();
  }, 200) as unknown as number;
}

function toggleObjPreviewPlay() {
  if (objPreviewPlaying.value) stopObjPreviewPlay();
  else {
    objPreviewPlaying.value = true;
    scheduleObjPreviewTick();
  }
}

function onObjPreviewSeek(ev: Event) {
  stopObjPreviewPlay();
  loadObjPreviewFrame(Number((ev.target as HTMLInputElement).value));
}

async function previewObjTimeline() {
  objRenderPreviewUrl.value = "";
  objRenderPreviewPending.value = false;
  objRenderPreviewLoading.value = false;
  objRenderPreviewError.value = "";
  if (!path.value.trim()) {
    ui.toast("请先填写并检查实拍片段路径", "warn");
    return;
  }
  if (!objTargets.value.length) {
    ui.toast("请至少添加 1 个场景目标", "warn");
    return;
  }
  stopObjPreviewPlay();
  objPreviewLoading.value = true;
  objPreviewError.value = "";
  try {
    const placements = objTargets.value
      .filter((t) => t.visible)
      .map((t) => ({
        uid: t.uid, x: t.x, y: t.y, yaw: t.yaw,
        speed: t.motionGroup === "static" ? 0 : Number((t.speedKmh / 3.6).toFixed(2)),
        speed_mode: t.motionGroup === "static" ? "absolute" : t.speedMode,
        route_reference: t.motionGroup === "static" ? "world" : t.routeRef,
      }));
    const r = await fetch("/api/taskclip/timeline", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path: path.value.trim(), placements }),
    });
    const d = await r.json();
    if (!r.ok || d.ok === false) throw new Error(d.error || "整段预览计算失败");
    objPreview.value = d;
    (d.resolved_placements || []).forEach((p: any, i: number) => {
      const t = objTargets.value.filter((x) => x.visible)[i];
      if (!t) return;
      if (Array.isArray(p.route) && p.route.length) t.route = p.route;
      if (t.routeRef === "road" && p.yaw != null) t.yaw = Number(p.yaw);
    });
    objPreviewFrameScene.value = null;
    objPreviewFrame.value = 0;
    await loadObjPreviewFrame(0);
  } catch (e) {
    objPreview.value = null;
    objPreviewError.value = String((e as Error).message || e);
    ui.toast(objPreviewError.value, "error");
  } finally {
    objPreviewLoading.value = false;
  }
}

function objPlacementsForApi() {
  return objTargets.value.filter((t) => t.visible).map((t) => ({
    uid: t.uid, x: t.x, y: t.y, yaw: t.yaw,
    speed: t.motionGroup === "static" ? 0 : Number((t.speedKmh / 3.6).toFixed(2)),
    speed_mode: t.motionGroup === "static" ? "absolute" : t.speedMode,
    route_reference: t.motionGroup === "static" ? "world" : t.routeRef,
    route: t.route?.length ? t.route : undefined,
  }));
}

async function recommendObjRoutes() {
  if (!path.value.trim()) {
    ui.toast("请先填写并检查实拍片段路径", "warn");
    return;
  }
  objSuggesting.value = true;
  objSuggestMsg.value = "";
  objSuggestions.value = [];
  try {
    const r = await fetch("/api/taskclip/recommend", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path: path.value.trim(), placements: objPlacementsForApi() }),
    });
    const d = await r.json();
    if (!r.ok || d.ok === false) throw new Error(d.error || "推荐路线失败");
    objSuggestions.value = d.suggestions || [];
    objSuggestMsg.value = objSuggestions.value.length ? "选择一条建议应用并重新预览" : (d.message || "当前路线不需要修正");
  } catch (e) {
    objSuggestMsg.value = String((e as Error).message || e);
  } finally {
    objSuggesting.value = false;
  }
}

function applyObjSuggestion(s: any) {
  const list = s.placements || [];
  list.forEach((p: any, i: number) => {
    const t = objTargets.value.filter((x) => x.visible)[i];
    if (!t) return;
    if (p.x != null) t.x = Number(p.x);
    if (p.y != null) t.y = Number(p.y);
    if (p.yaw != null) t.yaw = Number(p.yaw);
    if (p.speed_mode) t.speedMode = p.speed_mode;
    if (p.speed != null && t.motionGroup !== "static") t.speedKmh = Math.round(Number(p.speed) * 3.6);
    if (p.route_reference) t.routeRef = p.route_reference === "world" ? "world" : "road";
    if (Array.isArray(p.route)) t.route = p.route;
  });
  objSuggestMsg.value = "已应用路线建议，正在重新计算整段预览…";
  previewObjTimeline();
}

async function roadAlignObj() {
  const t = activeObjTarget.value;
  if (!t) {
    ui.toast("请先选择一个场景目标", "warn");
    return;
  }
  try {
    const r = await fetch("/api/taskclip/road-route", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path: path.value.trim(), placements: [objPlacementsForApi()[objTargets.value.filter((x) => x.visible).indexOf(t)]] }),
    });
    const d = await r.json();
    if (!r.ok || d.ok === false) throw new Error(d.error || "沿路对齐失败");
    const p = (d.placements || [])[0];
    if (p) {
      if (p.x != null) t.x = Number(p.x);
      if (p.y != null) t.y = Number(p.y);
      if (p.yaw != null) t.yaw = Number(p.yaw);
      if (Array.isArray(p.route)) t.route = p.route;
      t.routeRef = "road";
      objSuggestMsg.value = d.message || "已按道路方向对齐";
      previewObjTimeline();
    }
  } catch (e) {
    objSuggestMsg.value = String((e as Error).message || e);
  }
}

function bevRoutePoints(route: any): string {
  if (!Array.isArray(route)) return "";
  return route.map((p: any) => {
    const pos = bevToSvg(Number(p[0]), Number(p[1]));
    return `${pos.cx.toFixed(1)},${pos.cy.toFixed(1)}`;
  }).join(" ");
}

function toObjBevItem(t: ObjTargetPlacement) {
  return {
    ...t,
    class: t.category,
    display_name: t.name,
    motion_group: t.motionGroup,
    fixed_pose: t.fixedPose,
    wheel_count: t.wheelCount,
    pose_cycle: t.poseCycle,
    speed: t.motionGroup === "static" ? 0 : Number((t.speedKmh / 3.6).toFixed(2)),
    speed_mode: t.speedMode,
    route_reference: t.routeRef,
    route: t.route,
  };
}

function syncObjBev3d() {
  if (!objBevEditor) return;
  try {
    objBevSyncing = true;
    const selected = objTargets.value.findIndex((x) => x.id === activeTargetId.value);
    objBevEditor.sync(objTargets.value.map(toObjBevItem), selected);
  } catch (_) {} finally {
    objBevSyncing = false;
  }
}

async function mountObjBev3d() {
  if (objBevEditor || objBevMounting || !objBevHost.value) return;
  objBevMounting = true;
  try {
    if (!(window as any).ObjBevEditor) {
      await import(/* @vite-ignore */ "/static/obj_bev3d.js?fusion=v2");
    }
    const Cls = (window as any).ObjBevEditor;
    if (!Cls || !objBevHost.value) return;
    objBevEditor = new Cls(
      objBevHost.value,
      (_i: number, p: any) => {
        const t = objTargets.value[_i];
        if (!t) return;
        if (p.x != null) t.x = Number(p.x);
        if (p.y != null) t.y = Number(p.y);
        if (p.yaw != null) t.yaw = Number(p.yaw);
        if (p.route_reference) t.routeRef = p.route_reference === "world" ? "world" : "road";
        if (Array.isArray(p.route)) t.route = p.route;
        if (p.speed_mode) t.speedMode = p.speed_mode;
        if (p.speed != null && t.motionGroup !== "static") t.speedKmh = Math.round(Number(p.speed) * 3.6);
        if (!objBevSyncing) nextTick(() => syncObjBev3d());
      },
      (_i: number) => {
        const t = objTargets.value[_i];
        if (t) activeTargetId.value = t.id;
      }
    );
    syncObjBev3d();
    window.setTimeout(() => syncObjBev3d(), 700);
    window.setTimeout(() => syncObjBev3d(), 1800);
  } catch (e) {
    ui.toast("3D GLB BEV 加载失败：" + String((e as Error).message || e), "error");
  } finally {
    objBevMounting = false;
  }
}

function seekObjPreviewEvent(ev: any) {
  stopObjPreviewPlay();
  loadObjPreviewFrame(Number(ev?.frame ?? 0));
}

const cameraScene = computed(() => objPreviewFrameScene.value || objScene.value);

function onDataChecked(ev: any) {
  checkResult.value = ev;
  if (moduleName.value === "obj") loadObjScene();
}

const objCameraProjection = computed(() => {
  const scene = cameraScene.value;
  const pr = scene?.projection;
  if (!scene || !Array.isArray(pr) || pr.length < 3) return [];
  return objTargets.value.filter((t) => t.visible).map((t) => {
    const [L, W, H] = t.lwh || [4.6, 1.9, 1.5];
    const ca = Math.cos((t.yaw * Math.PI) / 180);
    const sa = Math.sin((t.yaw * Math.PI) / 180);
    const pts: Array<{ x: number; y: number } | null> = [];
    for (const z of [0, H]) {
      for (const [sx, sy] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
        const lx = (sx * L) / 2, ly = (sy * W) / 2;
        const X = t.x + lx * ca - ly * sa;
        const Y = t.y + lx * sa + ly * ca;
        const Z = z + 0.02;
        const u = pr[0][0] * X + pr[0][1] * Y + pr[0][2] * Z + pr[0][3];
        const v = pr[1][0] * X + pr[1][1] * Y + pr[1][2] * Z + pr[1][3];
        const w = pr[2][0] * X + pr[2][1] * Y + pr[2][2] * Z + pr[2][3];
        pts.push(w > 0 && Number.isFinite(u / w) && Number.isFinite(v / w) ? { x: u / w, y: v / w } : null);
      }
    }
    return { id: t.id, name: t.name, points: pts, active: activeTargetId.value === t.id, collision: bevCollisions.value.has(t.id) };
  });
});

async function runObjPreflight() {
  if (!path.value.trim()) {
    ui.toast("请先填写并检查实拍片段路径", "warn");
    return;
  }
  if (!objTargets.value.length) {
    ui.toast("请至少添加 1 个场景目标", "warn");
    return;
  }
  preflightChecking.value = true;
  preflightMsg.value = "";
  preflightOk.value = null;
  try {
    const placements = objTargets.value
      .filter((t) => t.visible)
      .map((t) => ({
        uid: t.uid,
        x: t.x,
        y: t.y,
        yaw: t.yaw,
        speed: t.motionGroup === "static" ? 0 : Number((t.speedKmh / 3.6).toFixed(2)),
        speed_mode: t.motionGroup === "static" ? "absolute" : t.speedMode,
        route_reference: t.motionGroup === "static" ? "world" : t.routeRef,
      }));
    const r = await fetch("/api/taskclip/preflight", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path: path.value.trim(), placements }),
    });
    const d = await r.json();
    if (!r.ok || d.ok === false) throw new Error(d.error || "预检未通过");
    preflightOk.value = true;
    preflightMsg.value = "三维接地、自车轨迹与点云碰撞预检全部通过";
    ui.toast("OBJ 场景预检通过", "success");
  } catch (e) {
    preflightOk.value = false;
    preflightMsg.value = String((e as Error).message || e);
  } finally {
    preflightChecking.value = false;
  }
}

// Keyboard shortcuts for OBJ editor (§4.4 — disabled in inputs/modals)
function onWorkbenchKey(ev: KeyboardEvent) {
  if (moduleName.value !== "obj" || workMode.value !== "pro") return;
  const tag = (ev.target as HTMLElement)?.tagName;
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || showAddSignDrawer.value) return;
  if (ev.key === "g" || ev.key === "G") bevTool.value = "move";
  else if (ev.key === "r" || ev.key === "R") bevTool.value = "rotate";
  else if (ev.key === "b" || ev.key === "B") showBev3dBox.value = !showBev3dBox.value;
  else if ((ev.ctrlKey || ev.metaKey) && (ev.key === "d" || ev.key === "D")) {
    ev.preventDefault();
    if (activeObjTarget.value) duplicateObjTarget(activeObjTarget.value);
  } else if (ev.key === "Escape") {
    draggingBevId = "";
    bevTool.value = "move";
  }
}

// ===================== GND STATE (§5) =====================
const gndMarkingMode = ref<"replace" | "add">("replace");
const gndMaterial = ref("lane_dashed_white");
const layoutKind = ref("");
const layoutOptions = {paired:"同一边界双线",corridor:"车道两侧边界",gore:"导流区",fork:"大角度分叉",merge:"汇入",transition:"虚实变化",tricolor:"三色线",longitudinal:"纵向减速标线",double_yellow:"双黄线",zebra:"斑马线",stop:"停止线",solid:"单实线",dash:"单虚线"};
const layoutParams = ref({pattern:"dash_solid",side:"right",angle:26,start:18,offset:-1.6,width:0.16,length:25,order:"solid_to_dash",color:"white",spacing:0.16,dash:2,gap:2,wear:0.12});
const bandOrder = ref("blue,yellow,green");
const gndLanes = ref(3);
const showGndAdv = ref(false);
const gndDash = ref(0);
const gndStop = ref(0);

const gndCheckItems = [
  { name: "1. 原标线擦除残留检测", mode: "产后人工复核" },
  { name: "2. 自车引擎盖静态掩码遮挡保护", mode: "自动启用" },
  { name: "3. 真实车辆与行人动态遮挡", mode: "产后人工复核" },
  { name: "4. 标线透视与实测道路方向对齐", mode: "自动启用" },
  { name: "5. 可行驶区域重合情况核查", mode: "自动启用" },
  { name: "6. 标线 Mask 与实际输出一致性", mode: "自动门禁" },
  { name: "7. 序列帧间世界系位置稳定性", mode: "KISS-ICP 保障" },
];

// ===================== READINESS CHECKLIST (§2.1) =====================
const readinessSteps = computed(() => {
  const hasPath = Boolean(path.value.trim());
  const checked = Boolean(checkResult.value);
  const step1 = {
    title: "① 数据来源",
    ok: hasPath,
    status: checked ? "✓ 已检查通过" : hasPath ? "已填写（建议点击检查）" : "待填写路径",
    reason: !hasPath ? "请选择或粘贴服务器挂载数据目录" : "",
  };

  if (moduleName.value === "tsr") {
    const stratName =
      tsrMode.value === "auto" ? "自动匹配" : tsrMode.value === "pin" ? "指定标牌" : "按类配额";
    const assetOk =
      tsrMode.value === "auto" ||
      (tsrMode.value === "pin" && Boolean(selectedPinClass.value)) ||
      (tsrMode.value === "quota" && quotaTotal.value > 0);
    return [
      step1,
      { title: "② 仿真策略", ok: true, status: `✓ ${stratName}`, reason: "" },
      {
        title: "③ 素材与配额",
        ok: assetOk,
        status:
          tsrMode.value === "auto"
            ? `✓ ${country.value} 同形状自动匹配`
            : tsrMode.value === "pin"
            ? selectedPinClass.value || "未选择"
            : `✓ 已配 ${quotaTotal.value} 个目标`,
        reason: !assetOk
          ? tsrMode.value === "pin"
            ? "请选择要替换的目标标牌"
            : "配额目标总量需大于 0"
          : "",
      },
      {
        title: "④ 高级参数",
        ok: true,
        status: tsrMode.value === "quota" ? "严格配额流水线" : `conf ${tsrConf.value} · ≥${tsrMinSign.value}px`,
        reason: "",
      },
    ];
  }

  if (moduleName.value === "obj") {
    const isPro = workMode.value === "pro";
    const hasTgt = isPro
      ? objTargets.value.filter((t) => t.visible).length > 0
      : objAssetMode.value === "random" || Boolean(objSelectedUid.value);
    const collide = isPro && bevCollisions.value.size > 0;
    return [
      step1,
      {
        title: "② 仿真模式",
        ok: true,
        status: isPro ? "✓ 精细场景摆放" : `✓ 快速仿真 (${objTrajectory.value})`,
        reason: "",
      },
      {
        title: "③ 3D 目标与运动约束",
        ok: hasTgt && !collide,
        status: isPro ? `${objTargets.value.length} 个场景目标` : objAssetMode.value === "random" ? `自动精选 ${objRandomCount.value} 个` : objSelectedUid.value || "待选",
        reason: !hasTgt ? "请至少选择或添加 1 个 3D 目标" : collide ? "BEV 中存在目标包围盒重叠，请调整位置" : "",
      },
      {
        title: "④ 渲染管线",
        ok: true,
        status: `光线合成 · 强度 ${objOpacity.value}`,
        reason: "",
      },
    ];
  }

  // GND
  return [
    step1,
    {
      title: "② 标线处理方式",
      ok: true,
      status: gndMarkingMode.value === "replace" ? "✓ 擦除原标线并重绘" : "✓ 保留原标线并叠加",
      reason: "",
    },
    {
      title: "③ 标线素材与车道",
      ok: Boolean(gndMaterial.value),
      status: layoutKind.value ? layoutOptions[layoutKind.value as keyof typeof layoutOptions] + " · 验证预览" : `${gndMaterial.value} · ${gndLanes.value} 车道`,
      reason: "",
    },
    {
      title: "④ 专属遮挡保护",
      ok: true,
      status: "引擎盖保护 + KISS-ICP 世界系",
      reason: "",
    },
  ];
});

const canSubmit = computed(() => readinessSteps.value.every((s) => s.ok) && !submitting.value);

// ===================== POLLING & SUBMISSION =====================
async function pollProgress() {
  if (!activeJob.value) return;
  try {
    const url =
      activeJobKind.value === "tsr_quota"
        ? `/api/tsr/quota_progress?job=${encodeURIComponent(activeJob.value)}`
        : activeJobKind.value === "tsr_walk"
        ? `/api/tsr/walk_progress?job=${encodeURIComponent(activeJob.value)}`
        : `/api/taskclip/status?job=${encodeURIComponent(activeJob.value)}`;
    const r = await fetch(url, { cache: "no-store" });
    if (r.ok) {
      progress.value = await r.json();
      const phase = String(progress.value.phase || progress.value.state || "");
      if (["done", "failed", "stopped", "cancelled"].includes(phase)) {
        if (pollTimer) window.clearTimeout(pollTimer);
        pollTimer = null;
        submitting.value = false;
        if (objRenderPreviewPending.value) {
          objRenderPreviewPending.value = false;
          objRenderPreviewLoading.value = false;
          if (phase === "done" && objRenderPreviewFirst.value) {
            objRenderPreviewUrl.value =
              `/api/render_job_image?job=${encodeURIComponent(activeJob.value)}&name=${encodeURIComponent(objRenderPreviewFirst.value + "_obj.jpg")}&max=1920`;
            objRenderPreviewError.value = "";
          } else if (phase !== "done") {
            objRenderPreviewError.value = progress.value.error || "首帧正式渲染失败";
          }
        }
        tasksStore.fetchAll(true);
        return;
      }
    }
  } catch {}
  pollTimer = window.setTimeout(pollProgress, 2500) as unknown as number;
}

function progressPct(): number {
  const p = progress.value || {};
  const phase = p.phase || p.state || "";
  if (phase === "done") return 100;
  if (phase === "failed") return 100;
  if (phase === "staging") return 88;
  if (phase === "xml") return 75;
  if (phase === "auditing") return 55;
  if (Number(p.total || p.frames) > 0) {
    return Math.max(5, Math.min(99, Math.round((Number(p.done || 0) / Number(p.total || p.frames)) * 100)));
  }
  if (phase === "running") return 28;
  if (phase === "queued") return 8;
  return 0;
}

async function submitSimulation(previewFirstFrame = false) {
  if (submitting.value) return;
  submitError.value = "";

  if (!path.value.trim() && !(moduleName.value === "tsr" && tsrMode.value === "quota" && parentFillMode.value === "shortfall_only")) {
    submitError.value = "请先填写数据来源路径";
    return;
  }

  submitting.value = true;
  activeJob.value = "";
  progress.value = {};

  try {
    let res: Response;
    if (moduleName.value === "tsr") {
      const poolId = String(route.query.pool_id || "");
      if (poolId && String(route.query.source || "").trim() !== path.value.trim()) {
        throw new Error("清洗池路径已改变，请重新从清洗池进入，避免误扫整个目录");
      }
      if (poolId && tsrMode.value === "quota" && !quotaRows.value.some(x => Number(x.quota)>0)) {
        throw new Error("请先设置正整数配额");
      }
      if (tsrMode.value === "quota" && !poolId) {
        res = await fetch("/api/tsr/quota_start", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            template_id: selectedTemplate.value,
            quotas: Object.fromEntries(quotaRows.value.map((x) => [x.class, Math.max(0, Number(x.quota) || 0)])),
            parent_job: parentJob.value || undefined,
          }),
        });
        activeJobKind.value = "tsr_quota";
      } else {
        res = await fetch("/api/tsr/walk", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            root: path.value.trim(),
            pool_id: poolId || undefined,
            quotas: tsrMode.value === "quota" ? Object.fromEntries(quotaRows.value.filter(x => Number(x.quota) > 0).map(x => [x.class, Number(x.quota)])) : undefined,
            country: country.value.trim().toUpperCase(),
            limit: tsrMode.value === "quota" ? 0 : Number(tsrLimit.value) || 500,
            conf: Number(tsrConf.value) || 0.25,
            min_sign: Number(tsrMinSign.value) || 16,
            vary_class: true,
            pin_class: tsrMode.value === "pin" ? selectedPinClass.value : "",
            pin_material: tsrMode.value === "pin" ? `${selectedPinClass.value}.png` : "",
          }),
        });
        activeJobKind.value = "tsr_walk";
      }
    } else if (moduleName.value === "obj") {
      const payload: Record<string, any> = {
        module: "obj",
        clip_uid: String(route.query.clip_uid || "") || undefined,
        path: path.value.trim(),
        country: country.value.trim().toUpperCase() || "CN",
        opacity_strength: Number(objOpacity.value) || 1.5,
        preview_first_frame: previewFirstFrame,
      };
      if (previewFirstFrame) {
        payload.require_lidar_motion = true;
        payload.trajectory = "follow_road";
      }
      if (workMode.value === "pro") {
        const vis = objTargets.value.filter((t) => t.visible);
        if (!vis.length) throw new Error("请至少保留 1 个可见的场景目标");
        payload.placements = vis.map((t) => ({
          uid: t.uid,
          x: t.x,
          y: t.y,
          yaw: t.yaw,
          speed: t.motionGroup === "static" ? 0 : Number((t.speedKmh / 3.6).toFixed(2)),
          speed_mode: t.motionGroup === "static" ? "absolute" : t.speedMode,
          route_reference: t.motionGroup === "static" ? "world" : t.routeRef,
        }));
      } else {
        payload.asset_mode = objAssetMode.value === "random" ? "random" : "manual";
        payload.count = objRandomCount.value;
        if (objAssetMode.value === "select" && objSelectedUid.value) {
          payload.asset_ids = [objSelectedUid.value];
        }
        payload.trajectory = previewFirstFrame && objTrajectory.value === "random" ? "follow_road" : objTrajectory.value;
      }
      const sensorPool = !previewFirstFrame && String(route.query.sensor_pool_id || "");
      if(sensorPool) {
        if(path.value.trim()!==String(route.query.source||"").trim())throw new Error("生产池路径已改变，请重新载入");
        payload.sensor_pool_id=sensorPool;
      }
      res = await fetch(sensorPool?"/api/taskclip/batch-start":"/api/taskclip/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      activeJobKind.value = "clip";
    } else {
      // GND
      const sensorPool=String(route.query.sensor_pool_id||"");
      if(sensorPool&&path.value.trim()!==String(route.query.source||"").trim())throw new Error("生产池路径已改变，请重新载入");
      res = await fetch(sensorPool?"/api/taskclip/batch-start":"/api/taskclip/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          module: "gnd",
          sensor_pool_id: sensorPool || undefined,
          clip_uid: String(route.query.clip_uid || "") || undefined,
          path: path.value.trim(),
          country: country.value.trim().toUpperCase() || "CN",
          marking_mode: gndMarkingMode.value,
          mat: layoutKind.value ? 'lane_solid_white' : gndMaterial.value,
          layout: layoutKind.value ? {kind:layoutKind.value,...layoutParams.value,bands:bandOrder.value.split(',')} : undefined,
          mining_reference: layoutKind.value && route.query.referenceJob ? {job:route.query.referenceJob,frame:route.query.referenceFrame} : undefined,
          lanes: Number(gndLanes.value) || 3,
          dash: Number(gndDash.value) || 0,
          stop: Number(gndStop.value) || 0,
        }),
      });
      activeJobKind.value = "clip";
    }

    const d = await res.json();
    if (!res.ok || d.ok === false || d.error) {
      throw new Error(d.error || `提交失败 (HTTP ${res.status})`);
    }
    const jid = d.job || d.tag || d.id || "";
    if (!jid) throw new Error("任务已提交但未返回任务 ID");
    activeJob.value = jid;
    if(route.query.sensor_pool_id&&!previewFirstFrame){
      ui.toast(`批量仿真已提交 · ${d.clips?.length||0} 段`,"success");
      submitting.value=false;
      tasksStore.fetchAll(true);
      router.push("/tasks");
      return;
    }
    if (previewFirstFrame && moduleName.value === "obj") {
      objRenderPreviewPending.value = true;
      objRenderPreviewLoading.value = true;
      objRenderPreviewError.value = "";
      objRenderPreviewUrl.value = "";
      objRenderPreviewFirst.value = String(d.first || "");
    }
    if (taskCustomName.value.trim()) {
      tasksStore.updateTaskMeta(jid, { name: taskCustomName.value.trim() }).catch(() => {});
    }
    ui.toast(`仿真任务已提交：${jid}`, "success");
    tasksStore.fetchAll(true);
    pollProgress();
  } catch (e) {
    if (objRenderPreviewPending.value) {
      objRenderPreviewPending.value = false;
      objRenderPreviewLoading.value = false;
      objRenderPreviewError.value = String((e as Error).message || e);
    }
    submitError.value = String((e as Error).message || e);
    submitting.value = false;
  }
}

watch(moduleName, async (mod) => {
  submitError.value = "";
  if (mod === "obj") {
    await assetsStore.ensureObjAssets();
    if (!objSelectedUid.value && assetsStore.objFlatAssets.length) {
      objSelectedUid.value = assetsStore.objFlatAssets[0].uid;
    }
    if (!objTargets.value.length && assetsStore.objFlatAssets.length) {
      addObjTarget();
    }
  } else if (mod === "gnd") {
    await assetsStore.ensureGndAssets();
  }
});

watch(objTargets, () => syncObjBev3d(), { deep: true });
watch(
  [moduleName, workMode],
  async ([mod, mode]) => {
    if (mod === "obj" && mode === "pro") {
      await nextTick();
      await mountObjBev3d();
      syncObjBev3d();
    }
  },
  { immediate: true, flush: "post" }
);
watch(objBevHost, (el) => {
  if (el) {
    nextTick(() => mountObjBev3d().then(() => syncObjBev3d()));
  }
});

onMounted(async () => {
  window.addEventListener("keydown", onWorkbenchKey);
  await nextTick();
  mountObjBev3d();
  // Restore saved TSR preset if any
  try {
    const raw = localStorage.getItem(LS_TSR_PRESET);
    if (raw) {
      const p = JSON.parse(raw);
      if (p.limit) tsrLimit.value = p.limit;
      if (p.conf) tsrConf.value = p.conf;
      if (p.minSign) tsrMinSign.value = p.minSign;
    }
  } catch {}

  // Query param deep-links from Asset Library / Task Center / Quality Report
  const qMod = String(route.query.module || "").toLowerCase();
  const preset=String(route.query.layout||"");
  if (qMod==="gnd" && Object.prototype.hasOwnProperty.call(layoutOptions,preset)){
    layoutKind.value=preset;
    layoutParams.value.side=route.query.side==="left"?"left":"right";
    const pattern=String(route.query.pattern||"")
    if(["dash_solid","solid_dash","solid_solid","dash_dash"].includes(pattern))layoutParams.value.pattern=pattern
    layoutParams.value.color=route.query.color==="yellow"?"yellow":"white"
    layoutParams.value.order=route.query.order==="dash_to_solid"?"dash_to_solid":"solid_to_dash"
    if (["longitudinal","zebra","stop","corridor","gore"].includes(preset)) layoutParams.value.offset=0;
    path.value="";
    ui.toast("已载入标线类型，请选择有标定和点云的背景片段","success");
  }
  if (qMod === "tsr" || qMod === "obj" || qMod === "gnd") {
    ui.setActiveModule(qMod);
  }
  if (route.query.country) {
    country.value = String(route.query.country).toUpperCase();
  }
  if (route.query.path || route.query.source) {
    path.value = String(route.query.path || route.query.source);
  }
  if (route.query.country) {
    country.value = String(route.query.country).toUpperCase();
  }
  if (route.query.pool_id) {
    ui.toast(`已从数据清洗中心载入零拷贝清洗池：${String(route.query.pool_id)}`, "success");
    setTimeout(() => {
      if (route.query.country) country.value = String(route.query.country).toUpperCase();
    }, 50);
  }

  await Promise.all([assetsStore.ensureTsrLibrary(), assetsStore.ensureQuotaTemplates()]);
  if (assetsStore.quotaTemplates.length && !selectedTemplate.value) {
    selectedTemplate.value = assetsStore.quotaTemplates[0].id;
    applyTemplate(selectedTemplate.value);
  }

  if (route.query.pin) {
    ui.setActiveModule("tsr");
    tsrMode.value = "pin";
    selectedPinClass.value = String(route.query.pin);
  }
  if (route.query.uid) {
    ui.setActiveModule("obj");
    await assetsStore.ensureObjAssets();
    objAssetMode.value = "select";
    objSelectedUid.value = String(route.query.uid);
    objTargets.value = [];
    addObjTarget(String(route.query.uid));
  }
  if (route.query.mat) {
    ui.setActiveModule("gnd");
    await assetsStore.ensureGndAssets();
    gndMaterial.value = String(route.query.mat);
  }

  if (moduleName.value === "obj") {
    await assetsStore.ensureObjAssets();
    if (!objSelectedUid.value && assetsStore.objFlatAssets.length) {
      objSelectedUid.value = assetsStore.objFlatAssets[0].uid;
    }
    if (!objTargets.value.length && assetsStore.objFlatAssets.length) {
      addObjTarget();
    }
  } else if (moduleName.value === "gnd") {
    await assetsStore.ensureGndAssets();
  }

  // Parent shortfall completion or task config copy
  const pid = String(route.query.parent || route.query.copy_job || "");
  if (pid) {
    const isParent = Boolean(route.query.parent);
    if (isParent) parentJob.value = pid;
    const pd = await tasksStore.fetchDetail(pid);
    if (pd) {
      if (pd.source_root || pd.source_path) {
        path.value = String(pd.source_root || pd.source_path);
        parentOriginalPath.value = path.value;
      }
      if (pd.country) country.value = pd.country;
      if (isParent) {
        ui.setActiveModule("tsr");
        const t = assetsStore.quotaTemplates.find((x) => x.id === pd.dataset);
        if (t) {
          selectedTemplate.value = t.id;
          applyTemplate(t.id);
        }
        const shortfall = pd.quota_shortfall || {};
        quotaRows.value.forEach((r) => {
          r.quota = Number(shortfall[r.class] || 0);
        });
        tsrMode.value = "quota";
        taskCustomName.value = `${pid} 缺额补齐`;
      }
    }
  }
});

onUnmounted(() => {
  window.removeEventListener("keydown", onWorkbenchKey);
  if (pollTimer) window.clearTimeout(pollTimer);
});
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div class="head-actions"><h1>仿真工作台</h1>
        <div class="tabs">
          <button @click="router.push({path:'/workbench/prepare',query:{module:moduleName}})">准备数据</button>
          <button class="active">新建仿真</button>
        </div>
      </div>
      <div class="head-actions">
        <div class="tabs">
          <button type="button" :class="{ active: workMode === 'quick' }" @click="workMode = 'quick'">
            快速仿真
          </button>
          <button type="button" :class="{ active: workMode === 'pro' }" @click="workMode = 'pro'">
            精细编辑
          </button>
        </div>
        <router-link class="btn ghost" to="/tasks">任务中心</router-link>
      </div>
    </div>

    <!-- 模块切换栏 (§1.2 中文名称 + 英文缩写) -->
    <div class="module-bar">
      <div class="tabs">
        <button type="button" :class="{ active: moduleName === 'tsr' }" @click="moduleName = 'tsr'">
          交通标牌 TSR
        </button>
        <button type="button" :class="{ active: moduleName === 'obj' }" @click="moduleName = 'obj'">
          目标障碍物 OBJ
        </button>
        <button type="button" :class="{ active: moduleName === 'gnd' }" @click="moduleName = 'gnd'">
          道路标线 GND
        </button>
      </div>

      <div style="display: flex; align-items: center; gap: 8px">
        <input
          v-model="taskCustomName"
          placeholder="任务名称（选填）"
          style="width: 220px"
        />
      </div>
    </div>

    <!-- 父任务缺额补齐横幅 (§3.2) -->
    <div v-if="parentJob" class="alert-box warn" style="justify-content: space-between; flex-wrap: wrap">
      <div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap">
        <SvgIcon name="alert" :size="16" />
        <span>
          正在为父任务 <b class="mono">{{ parentJob }}</b> 创建关联补齐子任务（独立产出目录，不覆盖原结果）
        </span>
      </div>
      <div class="seg-mini">
        <button
          type="button"
          :class="{ active: parentFillMode === 'shortfall_only' }"
          @click="parentFillMode = 'shortfall_only'; if (parentOriginalPath) path = parentOriginalPath"
        >
          仅补齐缺额
        </button>
        <button
          type="button"
          :class="{ active: parentFillMode === 'swap_bg' }"
          @click="parentFillMode = 'swap_bg'; path = ''"
        >
          更换底图继续生成
        </button>
        <button type="button" @click="parentJob = ''">退出补齐</button>
      </div>
    </div>

    <div class="wb-layout" :class="{ 'pro-wide': moduleName === 'obj' && workMode === 'pro' }">
      <!-- 左侧主配置工作区 -->
      <div class="wb-main">
        <!-- ① 统一数据来源组件 (§2.2) -->
        <DataSourceCard
          v-model="path"
          v-model:country="country"
          :module="moduleName"
          @checked="onDataChecked"
        />
        <div v-if="route.query.sensor_pool_id" class="alert-box info">
          已载入 {{route.query.sensor_clip_count}} 段完整 Clip · 以下配置应用于整个生产池，逐段独立执行。
        </div>

        <!-- ==================== TSR 配置区 (§3) ==================== -->
        <template v-if="moduleName === 'tsr'">
          <section class="panel">
            <div class="panel-head-row">
              <h2>② 仿真策略与素材配置</h2>
              <span class="muted">算法版本 TSR v{{ ui.versions.tsr }} · 自动启用形状匹配与质检</span>
            </div>

            <div class="strategy-cards">
              <button
                type="button"
                class="strategy-card"
                :class="{ active: tsrMode === 'auto' }"
                @click="tsrMode = 'auto'"
              >
                <strong>● 自动匹配</strong>
                <span>按原图检测标牌几何外形，自动匹配 {{ country || "目标国" }} 同形状素材</span>
              </button>
              <button
                type="button"
                class="strategy-card"
                :class="{ active: tsrMode === 'pin' }"
                @click="tsrMode = 'pin'"
              >
                <strong>● 指定标牌</strong>
                <span>仅使用选定的单一标牌素材进行定向替换验证或专项增广</span>
              </button>
              <button
                type="button"
                class="strategy-card"
                :class="{ active: tsrMode === 'quota' }"
                @click="tsrMode = 'quota'"
              >
                <strong>● 按类配额</strong>
                <span>可视化设定多类别目标产量，自动执行审计、XML 融合与缺额核算</span>
              </button>
            </div>

            <!-- 指定标牌 -->
            <div v-if="tsrMode === 'pin'" style="margin-top: 14px; padding-top: 14px; border-top: 1px solid var(--border-subtle)">
              <div style="display: flex; gap: 12px; align-items: end; flex-wrap: wrap">
                <div>
                  <label class="field-label">筛选标牌关键字</label>
                  <input v-model="pinSearch" placeholder="输入限速 / stop / warning 过滤…" style="width: 100%" />
                </div>
                <div class="quota-thumb-box" style="width: 96px; height: 60px">
                  <SafeThumb
                    v-if="selectedPinClass"
                    :src="`/api/tsr/library/thumb?country=${encodeURIComponent(country)}&class=${encodeURIComponent(selectedPinClass)}`"
                    :label="selectedPinClass"
                  />
                  <div v-else class="safe-thumb-fallback">未选择</div>
                </div>
                <div class="muted" style="font-size: 12px; padding-bottom: 6px">
                  {{ country }} 共 {{ classOptions.length }} 类
                  <template v-if="classOptions.length > pinClassVisible.length">，当前显示前 {{ pinClassVisible.length }} 类（可输入关键字缩小范围）</template>
                  <template v-if="selectedPinClass"> · 已选 <b class="mono">{{ selectedPinClass }}</b></template>
                </div>
              </div>
              <div class="asset-picker-grid" style="margin-top: 10px">
                <button
                  v-for="c in pinClassVisible"
                  :key="c"
                  type="button"
                  class="asset-pick-card"
                  :class="{ active: selectedPinClass === c }"
                  :title="c"
                  @click="selectedPinClass = c"
                >
                  <div class="asset-pick-thumb">
                    <SafeThumb
                      :src="`/api/tsr/library/thumb?country=${encodeURIComponent(country)}&class=${encodeURIComponent(c)}`"
                      :label="c"
                    />
                  </div>
                  <span class="truncate">{{ c }}</span>
                </button>
                <div v-if="!pinClassVisible.length" class="muted" style="padding: 12px">没有匹配的标牌素材</div>
              </div>
            </div>

            <!-- 按类配额可视化表 (§3.2) -->
            <div v-if="tsrMode === 'quota'" style="margin-top: 14px; padding-top: 14px; border-top: 1px solid var(--border-subtle)">
              <div style="display: flex; gap: 10px; flex-wrap: wrap; align-items: end">
                <div style="flex: 1; min-width: 220px">
                  <label class="field-label">配额模板（内置 FI 20×50 及自定义保存模板）</label>
                  <select v-model="selectedTemplate" style="width: 100%" @change="applyTemplate(selectedTemplate)">
                    <option v-for="t in assetsStore.quotaTemplates" :key="t.id" :value="t.id">
                      {{ t.name }} · {{ t.total }} 个目标 {{ t.custom ? "(自定义)" : "" }}
                    </option>
                  </select>
                </div>
                <div style="display: flex; gap: 6px">
                  <input v-model="newTemplateName" placeholder="另存为新模板名称…" style="width: 168px" />
                  <button type="button" class="btn secondary" :disabled="savingTemplate" @click="saveQuotaAsTemplate">
                    保存模板
                  </button>
                </div>
              </div>

              <div class="quota-toolbar">
                <div style="display: flex; gap: 6px; align-items: center; flex-wrap: wrap">
                  <button type="button" class="btn sm secondary" @click="showAddSignDrawer = true">
                    <SvgIcon name="plus" :size="13" /> 添加标牌
                  </button>
                  <button type="button" class="btn sm ghost" @click="setAllQuota(50)">全部设为 50</button>
                  <button type="button" class="btn sm ghost" @click="setAllQuota(0)">清空数量</button>
                  <input
                    v-model="quotaSearch"
                    placeholder="搜索配额表内类别…"
                    style="height: 30px; width: 170px; font-size: 12px"
                  />
                </div>
                <div style="display: flex; gap: 8px; align-items: center">
                  <span class="muted">
                    已选 <b>{{ quotaRows.filter((r) => Number(r.quota) > 0).length }}</b> / {{ quotaRows.length }} 类 ·
                    目标总量 <b class="mono" style="color: var(--text)">{{ quotaTotal.toLocaleString() }}</b>
                  </span>
                  <button type="button" class="link-btn" @click="showQuotaJsonModal = !showQuotaJsonModal">导入 JSON</button>
                  <button type="button" class="link-btn" @click="exportQuotaJson">导出 JSON</button>
                </div>
              </div>

              <div v-if="showQuotaJsonModal" class="panel" style="margin-bottom: 10px; background: var(--input)">
                <label class="field-label">粘贴配额 JSON（支持 `{"classes":[{"class":"...","quota":50}]}`）</label>
                <textarea v-model="quotaImportText" rows="4" class="mono" style="width: 100%; font-size: 12px" />
                <div style="display: flex; justify-content: flex-end; gap: 8px; margin-top: 8px">
                  <button type="button" class="btn sm ghost" @click="showQuotaJsonModal = false">取消</button>
                  <button type="button" class="btn sm" @click="importQuotaJson">解析并应用</button>
                </div>
              </div>

              <div class="quota-table-wrap">
                <table class="quota-table">
                  <thead>
                    <tr>
                      <th style="width: 58px">素材</th>
                      <th>标牌名称 / 类别 ID</th>
                      <th style="width: 96px">几何形状</th>
                      <th style="width: 110px">目标数量</th>
                      <th style="width: 48px"></th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="r in filteredQuotaRows" :key="r.class">
                      <td>
                        <div class="quota-thumb-box">
                          <SafeThumb
                            :src="`/api/tsr/library/thumb?country=${encodeURIComponent(country)}&class=${encodeURIComponent(r.class)}`"
                            :label="r.class"
                          />
                        </div>
                      </td>
                      <td>
                        <div style="font-weight: 500">{{ r.label_zh || r.class }}</div>
                        <div class="mono muted" style="font-size: 11px">{{ r.class }}</div>
                      </td>
                      <td>
                        <span class="badge neutral">{{ SHAPE_CN[r.shape] || r.shape || "圆形" }}</span>
                      </td>
                      <td>
                        <input v-model.number="r.quota" type="number" min="0" class="quota-num-input" />
                      </td>
                      <td>
                        <button type="button" class="icon-btn" title="移除此类别" @click="removeQuotaRow(r.class)">
                          <SvgIcon name="close" :size="13" />
                        </button>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <!-- 各形状底图槽位容量 vs 需求核算 -->
              <div v-if="capacityItems.length" class="capacity-bars">
                <div v-for="ci in capacityItems" :key="ci.key" class="cap-item" :class="{ over: ci.over }">
                  <div class="cap-top">
                    <span>{{ ci.label }}</span>
                    <span class="mono">
                      需求 <b>{{ ci.need }}</b> / 可用 {{ ci.avail || "—" }}
                    </span>
                  </div>
                  <div class="progress-track" :class="ci.over ? 'failed' : 'done'">
                    <i :style="{ width: ci.pct + '%' }" />
                  </div>
                </div>
              </div>
            </div>
          </section>

          <!-- ③ TSR 高级技术参数收纳 (§3.3) -->
          <section class="panel">
            <div class="panel-head-row" style="margin-bottom: 0">
              <button
                type="button"
                class="link-btn"
                style="font-size: 14px; font-weight: 600; color: var(--text)"
                @click="showAdvanced = !showAdvanced || workMode === 'pro'"
              >
                <span>③ 高级技术参数 {{ showAdvanced || workMode === "pro" ? "▾" : "▸" }}</span>
                <span class="muted" style="font-weight: 400; margin-left: 8px">
                  日常生产保持默认即可（当前 conf={{ tsrConf }}，最小尺寸={{ tsrMinSign }}px）
                </span>
              </button>
              <div v-if="showAdvanced || workMode === 'pro'" style="display: flex; gap: 8px">
                <button type="button" class="link-btn" @click="saveTsrPreset">保存为默认</button>
                <button type="button" class="link-btn" @click="resetTsrParams">恢复推荐值</button>
              </div>
            </div>

            <div
              v-if="showAdvanced || workMode === 'pro'"
              style="display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin-top: 12px"
            >
              <div>
                <label class="field-label">
                  生成数量上限
                  <span v-if="tsrMode === 'quota'" class="warn-text">（按类配额模式下自动汇总禁用）</span>
                </label>
                <input
                  v-model.number="tsrLimit"
                  type="number"
                  min="1"
                  max="20000"
                  :disabled="tsrMode === 'quota'"
                  style="width: 100%"
                />
              </div>
              <div>
                <label class="field-label">YOLO 检测置信度阈值 (0.05 ~ 0.95)</label>
                <input
                  v-model.number="tsrConf"
                  type="number"
                  step="0.05"
                  min="0.05"
                  max="0.95"
                  :disabled="tsrMode === 'quota'"
                  style="width: 100%"
                />
              </div>
              <div>
                <label class="field-label">最小可替换标牌短边 (12 ~ 500 px)</label>
                <input
                  v-model.number="tsrMinSign"
                  type="number"
                  min="12"
                  max="500"
                  :disabled="tsrMode === 'quota'"
                  style="width: 100%"
                />
              </div>
            </div>
          </section>
        </template>

        <!-- ==================== OBJ 配置与三维场景工作区 (§4) ==================== -->
        <template v-else-if="moduleName === 'obj'">
          <!-- 快速仿真模式 -->
          <section v-if="workMode === 'quick'" class="panel">
            <div class="panel-head-row">
              <h2>② OBJ 目标快速仿真配置</h2>
              <button type="button" class="link-btn" @click="workMode = 'pro'">
                切换到 BEV 精细场景编辑器 →
              </button>
            </div>

            <div class="strategy-cards" style="grid-template-columns: 1fr 1fr">
              <button
                type="button"
                class="strategy-card"
                :class="{ active: objAssetMode === 'random' }"
                @click="objAssetMode = 'random'"
              >
                <strong>● 自动精选多目标组合</strong>
                <span>优先从已校正/生产可用的规范化 3D 素材池自动抽样合成</span>
              </button>
              <button
                type="button"
                class="strategy-card"
                :class="{ active: objAssetMode === 'select' }"
                @click="objAssetMode = 'select'"
              >
                <strong>● 指定单一 3D 素材</strong>
                <span>选择特定车辆、行人或静态锥桶模型验证该片段渲染融合效果</span>
              </button>
            </div>

            <div style="display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin-top: 14px">
              <div v-if="objAssetMode === 'random'">
                <label class="field-label">单片段合成目标数 (1 ~ 3)</label>
                <select v-model.number="objRandomCount" style="width: 100%">
                  <option :value="1">1 个目标</option>
                  <option :value="2">2 个目标</option>
                  <option :value="3">3 个目标</option>
                </select>
              </div>
              <div v-else>
                <label class="field-label">选择 3D 素材（自动识别动/静态约束）</label>
                <select v-model="objSelectedUid" style="width: 100%">
                  <option v-for="a in assetsStore.objFlatAssets" :key="a.uid" :value="a.uid">
                    {{ a.display_name || a.uid }} ({{ a.motion_group === "static" ? "静态固定" : a.class }})
                  </option>
                </select>
                <div class="asset-picker-grid obj-picker" style="margin-top: 8px">
                  <button
                    v-for="a in objPickerAssets"
                    :key="a.uid"
                    type="button"
                    class="asset-pick-card"
                    :class="{ active: objSelectedUid === a.uid }"
                    :title="a.display_name || a.uid"
                    @click="objSelectedUid = a.uid"
                  >
                    <div class="asset-pick-thumb">
                      <SafeThumb :src="objAssetThumb(a)" :label="a.display_name || a.uid" />
                    </div>
                    <span class="truncate">{{ a.display_name || a.uid }}</span>
                    <small class="muted">{{ a.motion_group === "static" ? "静态固定" : a.class }}</small>
                  </button>
                </div>
              </div>

              <div>
                <label class="field-label">轨迹生成策略</label>
                <select v-model="objTrajectory" style="width: 100%">
                  <option value="follow_road">沿自车实测道路直行（推荐）</option>
                  <option value="random">随机多轨迹组合</option>
                  <option value="straight">固定直线推进</option>
                  <option value="turn">路口左转</option>
                  <option value="right">路口右转</option>
                  <option value="cross_lr">行人/非机动车左向右横穿</option>
                </select>
              </div>

              <div>
                <label class="field-label">光照融合不透明度强度 (0.5 ~ 2.0)</label>
                <input v-model.number="objOpacity" type="number" step="0.1" min="0.5" max="2.0" style="width: 100%" />
              </div>
            </div>
          </section>

          <!-- OBJ 精细编辑：三栏专业工作区 (§4.1 ~ §4.4) -->
          <section v-else class="panel">
            <div class="panel-head-row">
              <h2>② OBJ 场景精细工作区（目标管理 · 米制 BEV · 运动能力约束）</h2>
              <div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap">
                <div class="seg-mini">
                  <button
                    type="button"
                    :class="{ active: ui.objLayout === 'split' }"
                    @click="ui.setObjLayout('split')"
                  >
                    相机+BEV双栏
                  </button>
                  <button
                    type="button"
                    :class="{ active: ui.objLayout === 'bev_full' }"
                    @click="ui.setObjLayout('bev_full')"
                  >
                    BEV大视图
                  </button>
                </div>
                <a class="btn sm ghost" href="/obj" target="_blank" title="打开完整 GLB 网格级三维编辑器">
                  3D 网格视窗 <SvgIcon name="external" :size="12" />
                </a>
              </div>
            </div>

            <!-- 简化分组工具栏 (§4.4) -->
            <div class="viewer-bar" style="margin-bottom: 12px">
              <div class="viewer-bar-group">
                <span class="muted">编辑：</span>
                <button
                  type="button"
                  class="btn sm"
                  :class="bevTool === 'move' ? 'secondary' : 'ghost'"
                  @click="bevTool = 'move'"
                >
                  移动 (G)
                </button>
                <button
                  type="button"
                  class="btn sm"
                  :class="bevTool === 'rotate' ? 'secondary' : 'ghost'"
                  @click="bevTool = 'rotate'"
                >
                  朝向旋转 (R)
                </button>
                <button
                  type="button"
                  class="btn sm ghost"
                  :disabled="!activeObjTarget"
                  @click="activeObjTarget && duplicateObjTarget(activeObjTarget)"
                >
                  复制 (Ctrl+D)
                </button>
              </div>
              <div class="viewer-bar-group">
                <span class="muted">显示：</span>
                <button
                  type="button"
                  class="chip-btn"
                  :class="{ active: showBev3dBox }"
                  @click="showBev3dBox = !showBev3dBox"
                >
                  3D 包围盒 (B)
                </button>
                <button
                  type="button"
                  class="chip-btn"
                  :class="{ active: showBevPlan }"
                  @click="showBevPlan = !showBevPlan"
                >
                  规划轨迹线
                </button>
              </div>
              <div class="viewer-bar-group">
                <button type="button" class="btn sm secondary" :disabled="preflightChecking" @click="runObjPreflight">
                  {{ preflightChecking ? "点云预检中…" : "碰撞与接地预检" }}
                </button>
              </div>
            </div>

            <div v-if="preflightMsg" class="alert-box" :class="preflightOk ? 'info' : 'danger'">
              <SvgIcon :name="preflightOk ? 'check' : 'alert'" :size="15" />
              <span>{{ preflightMsg }}</span>
            </div>

            <div class="obj-studio-grid">
              <!-- 左栏：场景目标管理器 (§4.2) -->
              <div class="panel" style="background: var(--panel-subtle); padding: 12px">
                <div class="panel-head-row">
                  <strong style="font-size: 13px">场景目标 ({{ objTargets.length }}/6)</strong>
                  <button type="button" class="btn sm secondary" @click="addObjTarget()">
                    <SvgIcon name="plus" :size="13" /> 添加
                  </button>
                </div>

                <div class="obj-target-list">
                  <div
                    v-for="(t, i) in objTargets"
                    :key="t.id"
                    class="obj-target-item"
                    :class="{ active: activeTargetId === t.id }"
                    @click="activeTargetId = t.id"
                  >
                    <div style="min-width: 0; flex: 1">
                      <div style="display: flex; align-items: center; gap: 6px">
                        <span class="mono muted">{{ String(i + 1).padStart(2, "0") }}</span>
                        <strong class="truncate" style="font-size: 12.5px">{{ t.name }}</strong>
                      </div>
                      <div class="muted" style="font-size: 11px; margin-top: 2px">
                        {{ t.motionGroup === "static" ? "静态 · 世界坐标固定" : `动态 · ${t.speedKmh} km/h` }}
                        · X={{ t.x }}m
                      </div>
                    </div>
                    <div style="display: flex; gap: 2px">
                      <button
                        type="button"
                        class="icon-btn"
                        :title="t.visible ? '隐藏目标' : '显示目标'"
                        @click.stop="t.visible = !t.visible"
                      >
                        <SvgIcon :name="t.visible ? 'eye' : 'eye-off'" :size="13" />
                      </button>
                      <button
                        type="button"
                        class="icon-btn"
                        title="删除目标"
                        @click.stop="removeObjTarget(t.id)"
                      >
                        <SvgIcon name="trash" :size="13" />
                      </button>
                    </div>
                  </div>
                </div>
              </div>

              <!-- 中栏：前视相机投影示意 + 米制 BEV 俯视图 -->
              <div class="bev-stage-grid" :class="ui.objLayout">
                <div v-if="ui.objLayout === 'split'" class="bev-canvas-box">
                  <figure class="frame-card" style="border: 0; flex: 1; background: transparent">
                    <figcaption>
                      <span>实拍相机画面 · 目标投影预览</span>
                      <div style="display: flex; align-items: center; gap: 6px">
                        <button type="button" class="chip-btn" :disabled="objPreviewLoading" @click="previewObjTimeline">
                          {{ objPreviewLoading ? "计算中…" : "预览全轨迹" }}
                        </button>
                        <button type="button" class="chip-btn" :disabled="objSuggesting" @click="recommendObjRoutes">
                          {{ objSuggesting ? "分析中…" : "推荐路线" }}
                        </button>
                        <button type="button" class="chip-btn" :disabled="!activeObjTarget" @click="roadAlignObj">
                          沿路对齐
                        </button>
                        <button
                          type="button"
                          class="chip-btn"
                          :disabled="submitting || !canSubmit"
                          title="提交 1 帧正式渲染，将真实 3D 素材合成到实拍画面并显示在此"
                          @click="submitSimulation(true)"
                        >
                          {{ submitting ? "渲染中…" : "渲染正式首帧" }}
                        </button>
                        <button
                          v-if="objRenderPreviewUrl || objRenderPreviewPending || objRenderPreviewLoading || objRenderPreviewError"
                          type="button"
                          class="chip-btn"
                          @click="objRenderPreviewUrl = ''; objRenderPreviewPending = false; objRenderPreviewLoading = false; objRenderPreviewError = ''"
                        >
                          返回线框预览
                        </button>
                        <template v-if="objPreview && (objPreview.stems || []).length">
                          <button type="button" class="chip-btn" @click="toggleObjPreviewPlay">
                            {{ objPreviewPlaying ? "暂停" : "播放" }}
                          </button>
                          <input
                            type="range"
                            min="0"
                            :max="Math.max(0, (objPreview.stems || []).length - 1)"
                            :value="objPreviewFrame"
                            style="width: 110px"
                            @input="onObjPreviewSeek"
                          />
                          <span class="mono">{{ objPreviewFrame + 1 }}/{{ (objPreview.stems || []).length }}</span>
                        </template>
                        <span class="mono">{{ cameraScene?.camera?.name || checkResult?.camera || "cam_front" }}</span>
                      </div>
                    </figcaption>
                    <div class="obj-camera-preview">
                      <img
                        v-if="objRenderPreviewUrl"
                        :src="objRenderPreviewUrl"
                        alt="正式效果首帧预览"
                        draggable="false"
                      />
                      <img
                        v-else-if="cameraScene?.image"
                        :src="cameraScene.image"
                        alt="实拍首帧"
                        draggable="false"
                      />
                      <svg
                        v-if="cameraScene?.image && !objRenderPreviewUrl"
                        :viewBox="`0 0 ${cameraScene.width || 1280} ${cameraScene.height || 720}`"
                        preserveAspectRatio="xMidYMid meet"
                      >
                        <g
                          v-for="p in objCameraProjection"
                          :key="'proj_' + p.id"
                          @click="activeTargetId = p.id"
                          style="cursor: pointer"
                        >
                          <template v-for="(ed, ei) in OBJ_BOX_EDGES" :key="ei">
                            <line
                              v-if="p.points[ed[0]] && p.points[ed[1]]"
                              :x1="p.points[ed[0]].x"
                              :y1="p.points[ed[0]].y"
                              :x2="p.points[ed[1]].x"
                              :y2="p.points[ed[1]].y"
                              :stroke="p.collision ? '#F06067' : p.active ? '#48AFFF' : '#A855F7'"
                              :stroke-width="p.active ? 2.4 : 1.6"
                              stroke-linecap="round"
                            />
                          </template>
                        </g>
                      </svg>
                      <div v-if="objRenderPreviewPending || objRenderPreviewLoading" class="obj-camera-empty">
                        3D 素材正式渲染中，完成后在此显示合成首帧…
                      </div>
                      <div v-else-if="objRenderPreviewError" class="obj-camera-empty">{{ objRenderPreviewError }}</div>
                      <div v-else-if="objSceneLoading" class="obj-camera-empty">加载实拍场景中…</div>
                      <div v-else-if="objSceneError" class="obj-camera-empty">{{ objSceneError }}</div>
                      <div v-else-if="objPreviewError" class="obj-camera-empty">{{ objPreviewError }}</div>
                      <div v-else-if="!cameraScene?.image" class="obj-camera-empty">
                        在①数据来源点击「检查数据」后，显示实拍首帧与目标投影
                      </div>
                    </div>
                    <div v-if="objPreview" class="muted" style="font-size: 11px; padding: 6px 10px; color: var(--warn)">
                      全轨迹：{{ (objPreview.stems || []).length }} 帧 · 事件 {{ (objPreview.events || []).length }}
                      <template v-if="objPreview.blocked"> · 存在碰撞，请调整后再提交</template>
                    </div>
                    <div v-if="objSuggestMsg || objSuggestions.length" class="obj-suggest-box">
                      <div class="muted" style="font-size: 11px">{{ objSuggestMsg }}</div>
                      <div v-for="(s, si) in objSuggestions" :key="si" class="obj-suggest-row">
                        <span>{{ s.title || "建议" }}：{{ s.message || "" }}</span>
                        <button type="button" class="chip-btn" @click="applyObjSuggestion(s)">应用并预览</button>
                      </div>
                    </div>
                    <div v-if="objPreview && (objPreview.events || []).length" class="obj-suggest-box">
                      <span class="muted" style="font-size: 11px">事件定位：</span>
                      <button
                        v-for="(ev, ei) in (objPreview.events || []).slice(0, 40)"
                        :key="ei"
                        type="button"
                        class="chip-btn"
                        style="margin: 2px"
                        @click="seekObjPreviewEvent(ev)"
                      >
                        第{{ Number(ev.frame ?? 0) + 1 }}帧
                      </button>
                    </div>
                  </figure>
                </div>

                <!-- 交互式米制 BEV 俯视图 -->
                <div class="bev-canvas-box">
                  <figure class="frame-card" style="border: 0; flex: 1; background: transparent">
                    <figcaption>
                      <span>BEV 俯视图（拖拽目标调整世界坐标）</span>
                      <div style="display: flex; gap: 4px; align-items: center">
                        <button type="button" class="chip-btn" @click="bevZoom = Math.max(0.5, Number((bevZoom - 0.25).toFixed(2)))">−</button>
                        <span class="mono">{{ Math.round(bevZoom * 100) }}%</span>
                        <button type="button" class="chip-btn" @click="bevZoom = Math.min(2, Number((bevZoom + 0.25).toFixed(2)))">+</button>
                      </div>
                    </figcaption>
                    <svg
                      v-if="false"
                      viewBox="0 0 400 340"
                      class="bev-svg"
                      @pointermove="onBevSvgMove"
                      @pointerup="onBevSvgUp"
                      @pointercancel="onBevSvgUp"
                    >
                      <!-- Metric range rings & lane grid -->
                      <rect width="400" height="340" fill="#070C12" />
                      <g stroke="#182330" stroke-width="1">
                        <line v-for="m in [20, 40, 60, 80]" :key="m" x1="20" :y1="bevToSvg(m, 0).cy" x2="380" :y2="bevToSvg(m, 0).cy" />
                        <line x1="168" y1="10" x2="168" y2="330" stroke-dasharray="4 4" />
                        <line x1="200" y1="10" x2="200" y2="330" />
                        <line x1="232" y1="10" x2="232" y2="330" stroke-dasharray="4 4" />
                      </g>
                      <g fill="#4D6078" font-size="9.5" font-family="monospace">
                        <text v-for="m in [20, 40, 60, 80]" :key="'t' + m" x="26" :y="bevToSvg(m, 0).cy - 3">{{ m }}m</text>
                      </g>
                      <g v-if="showBevPlan">
                        <polyline
                          v-for="(t, idx) in objTargets.filter((x) => x.visible && x.route && x.route.length > 1)"
                          :key="'route_' + t.id"
                          :points="bevRoutePoints(t.route)"
                          fill="none"
                          :stroke="bevCollisions.has(t.id) ? '#F06067' : '#EAB308'"
                          stroke-width="2"
                          stroke-dasharray="5 3"
                          opacity="0.85"
                        />
                      </g>

                      <!-- Ego Vehicle (Blue §7.2) -->
                      <g transform="translate(200, 310)">
                        <line v-if="showBevPlan" x1="0" y1="-10" x2="0" y2="-130" stroke="#3B82F6" stroke-width="2" stroke-dasharray="5 4" opacity="0.7" />
                        <rect x="-8" y="-14" width="16" height="28" rx="3" fill="rgba(59,130,246,0.3)" stroke="#3B82F6" stroke-width="2" />
                        <text x="0" y="24" fill="#60A5FA" font-size="9.5" text-anchor="middle">EGO 自车</text>
                      </g>

                      <!-- Simulated Targets (Purple / Red on collision) -->
                      <g
                        v-for="(t, idx) in objTargets.filter((x) => x.visible)"
                        :key="t.id"
                        :transform="`translate(${bevToSvg(t.x, t.y).cx}, ${bevToSvg(t.x, t.y).cy}) rotate(${t.yaw})`"
                        style="cursor: grab"
                        @pointerdown.stop="onBevPointerDown($event, t)"
                      >
                        <!-- Planned trajectory vector (Yellow §7.2) -->
                        <line
                          v-if="showBevPlan && t.motionGroup === 'dynamic' && t.speedKmh > 0"
                          x1="0"
                          y1="-10"
                          x2="0"
                          :y2="-Math.min(110, 22 + t.speedKmh * 1.2)"
                          stroke="#EAB308"
                          stroke-width="2"
                        />
                        <rect
                          v-if="showBev3dBox"
                          :x="-Math.max(7, t.lwh[1] * 4.2)"
                          :y="-Math.max(10, t.lwh[0] * 3.1)"
                          :width="Math.max(14, t.lwh[1] * 8.4)"
                          :height="Math.max(20, t.lwh[0] * 6.2)"
                          rx="2.5"
                          :fill="bevCollisions.has(t.id) ? 'rgba(240,96,103,0.35)' : activeTargetId === t.id ? 'rgba(168,85,247,0.4)' : 'rgba(168,85,247,0.22)'"
                          :stroke="bevCollisions.has(t.id) ? '#F06067' : activeTargetId === t.id ? '#fff' : '#A855F7'"
                          stroke-width="1.8"
                        />
                        <circle v-else r="6" fill="#A855F7" />
                        <polygon points="0,-15 -4,-8 4,-8" fill="#EAB308" />
                        <text
                          x="14"
                          y="4"
                          fill="#E6EDF5"
                          font-size="10"
                          font-family="monospace"
                          :transform="`rotate(${-t.yaw})`"
                        >
                          {{ String(idx + 1).padStart(2, "0") }} ({{ Math.hypot(t.x, t.y).toFixed(1) }}m)
                        </text>
                      </g>
                    </svg>
                    <div ref="objBevHost" data-placement-workspace class="obj-bev3d-host"></div>
                  </figure>
                </div>
              </div>

              <!-- 右栏：目标属性与运动能力约束面板 (§4.3) -->
              <div class="panel" style="background: var(--panel-subtle); padding: 12px">
                <strong style="font-size: 13px; display: block; margin-bottom: 10px">目标属性与运动约束</strong>
                <div v-if="!activeObjTarget" class="muted">请在左侧或 BEV 中选中目标</div>
                <div v-else style="display: flex; flex-direction: column; gap: 10px">
                  <div>
                    <label class="field-label">3D 素材模型</label>
                    <select
                      :value="activeObjTarget.uid"
                      style="width: 100%"
                      @change="changeTargetAsset(activeObjTarget, ($event.target as HTMLSelectElement).value)"
                    >
                      <option v-for="a in assetsStore.objFlatAssets" :key="a.uid" :value="a.uid">
                        {{ a.display_name || a.uid }}
                      </option>
                    </select>
                    <div class="obj-asset-preview">
                      <div class="asset-pick-thumb" style="width: 92px; height: 64px; flex: none">
                        <SafeThumb :src="objAssetThumb(activeObjTarget)" :label="activeObjTarget.name" />
                      </div>
                      <div style="min-width: 0">
                        <strong style="display: block; font-size: 12px" class="truncate">{{ activeObjTarget.name }}</strong>
                        <span class="muted" style="font-size: 11px">{{ activeObjTarget.category }} · {{ activeObjTarget.motionGroup === "static" ? "静态固定" : "动态目标" }}</span>
                      </div>
                    </div>
                    <div class="asset-picker-grid obj-picker" style="margin-top: 8px; max-height: 190px">
                      <button
                        v-for="a in objPickerAssets"
                        :key="'pro_' + a.uid"
                        type="button"
                        class="asset-pick-card"
                        :class="{ active: activeObjTarget.uid === a.uid }"
                        :title="a.display_name || a.uid"
                        @click="changeTargetAsset(activeObjTarget, a.uid)"
                      >
                        <div class="asset-pick-thumb">
                          <SafeThumb :src="objAssetThumb(a)" :label="a.display_name || a.uid" />
                        </div>
                        <span class="truncate">{{ a.display_name || a.uid }}</span>
                      </button>
                    </div>
                  </div>

                  <div class="asset-tags">
                    <span class="badge" :class="activeObjTarget.motionGroup === 'static' ? 'warn' : 'info'">
                      {{ activeObjTarget.motionGroup === "static" ? "静态障碍物" : "动态目标" }}
                    </span>
                    <span v-if="activeObjTarget.wheelCount" class="tag-pill verified">
                      轮转 {{ activeObjTarget.wheelCount }}轮
                    </span>
                    <span v-if="activeObjTarget.poseCycle" class="tag-pill verified">支持步态</span>
                    <span v-if="activeObjTarget.fixedPose" class="tag-pill">真人扫描固定姿态</span>
                  </div>

                  <div class="muted mono" style="font-size: 11.5px">
                    几何尺寸：{{ activeObjTarget.lwh.map((v) => Number(v).toFixed(2)).join(" × ") }} m
                  </div>

                  <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px">
                    <div>
                      <label class="field-label">纵向距离 X (m)</label>
                      <input v-model.number="activeObjTarget.x" type="number" min="2" max="200" step="0.5" style="width: 100%" />
                    </div>
                    <div>
                      <label class="field-label">横向偏移 Y (m)</label>
                      <input v-model.number="activeObjTarget.y" type="number" min="-25" max="25" step="0.5" style="width: 100%" />
                    </div>
                    <div>
                      <label class="field-label">航向角 Yaw (°)</label>
                      <input v-model.number="activeObjTarget.yaw" type="number" min="-180" max="180" style="width: 100%" />
                    </div>
                    <div>
                      <label class="field-label">
                        目标速度 (km/h)
                      </label>
                      <input
                        v-model.number="activeObjTarget.speedKmh"
                        type="number"
                        min="0"
                        max="140"
                        :disabled="activeObjTarget.motionGroup === 'static'"
                        style="width: 100%"
                      />
                    </div>
                  </div>

                  <!-- 运动能力约束提示 (§4.3) -->
                  <div v-if="activeObjTarget.motionGroup === 'static'" class="alert-box info" style="margin: 0; font-size: 11.5px">
                    静态障碍物已自动锁定在世界坐标系 (0 km/h)，自车驶过时产生真实相对透视运动。
                  </div>
                  <div
                    v-else-if="activeObjTarget.fixedPose && activeObjTarget.speedKmh > 0"
                    class="alert-box warn"
                    style="margin: 0; font-size: 11.5px"
                  >
                    当前素材为固定姿态扫描模型（无骨骼步态），移动时将产生刚体滑行，建议设为 0 km/h 或切换带步态素材。
                  </div>

                  <div v-if="activeObjTarget.motionGroup === 'dynamic'" style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px">
                    <div>
                      <label class="field-label">路线参考系</label>
                      <select v-model="activeObjTarget.routeRef" style="width: 100%">
                        <option value="road">沿道路曲率</option>
                        <option value="world">世界系直线</option>
                      </select>
                    </div>
                    <div>
                      <label class="field-label">速度基准</label>
                      <select v-model="activeObjTarget.speedMode" style="width: 100%">
                        <option value="relative">相对自车</option>
                        <option value="absolute">世界绝对速度</option>
                      </select>
                    </div>
                  </div>

                  <label style="display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--muted)">
                    <input v-model="activeObjTarget.locked" type="checkbox" /> 锁定该目标平面坐标防误拖
                  </label>
                </div>
              </div>
            </div>
          </section>
        </template>

        <!-- ==================== GND 标线仿真配置 (§5) ==================== -->
        <template v-else>
          <section class="panel">
            <div class="panel-head-row">
              <h2>② 标线处理方式与素材</h2>
              <span class="muted">算法版本 GND v{{ ui.versions.gnd }} · KISS-ICP 世界系路面贴合</span>
            </div>

            <div class="strategy-cards" style="grid-template-columns: 1fr 1fr; margin-bottom: 14px">
              <button
                type="button"
                class="strategy-card"
                :class="{ active: gndMarkingMode === 'replace' }"
                @click="gndMarkingMode = 'replace'"
              >
                <strong>● 擦除原标线并重绘</strong>
                <span>时序路面修复擦除原有旧标线后投影新标线，自动保护自车引擎盖区域</span>
              </button>
              <button
                type="button"
                class="strategy-card"
                :class="{ active: gndMarkingMode === 'add' }"
                @click="gndMarkingMode = 'add'"
              >
                <strong>● 保留原标线并叠加</strong>
                <span>在不擦除原路面的前提下叠加绘制指定标线材质</span>
              </button>
            </div>

            <label class="field-label">标线方案
              <select v-model="layoutKind" @change="layoutParams.offset=['longitudinal','zebra','stop','corridor','gore'].includes(layoutKind)?0:-1.6">
                <option value="">常规车道线</option>
                <option v-for="(title,key) in layoutOptions" :key="key" :value="key">{{title}}</option>
              </select>
            </label>
            <template v-if="layoutKind">
              <div class="layout-fields">
                <label>{{['fork','merge','transition'].includes(layoutKind)?'变化点':'起点'}}距首帧 (m)<input type="number" v-model.number="layoutParams.start" min="4" max="65" /></label>
                <label>横向偏移 (m，左正)<input type="number" step=".1" v-model.number="layoutParams.offset" min="-8" max="8"/></label>
                <template v-if="['fork','merge'].includes(layoutKind)">
                  <label>分支位置<select v-model="layoutParams.side"><option value="left">左侧</option><option value="right">右侧</option></select></label>
                  <label>夹角 (°)<input type="number" min="6" max="55" v-model.number="layoutParams.angle"/></label>
                </template>
                <label v-if="layoutKind==='transition'">沿行驶方向<select v-model="layoutParams.order"><option value="solid_to_dash">实转虚</option><option value="dash_to_solid">虚转实</option></select></label>
                <label v-if="layoutKind==='tricolor'">从左到右<select v-model="bandOrder"><option value="blue,yellow,green">蓝黄绿</option><option value="green,yellow,blue">绿黄蓝</option><option value="red,yellow,blue">红黄蓝</option></select></label>
                <label v-if="['paired','corridor'].includes(layoutKind)">行驶方向从左到右<select v-model="layoutParams.pattern"><option value="dash_solid">左虚右实</option><option value="solid_dash">左实右虚</option><option value="solid_solid">双实</option><option value="dash_dash">双虚</option></select></label>
                <label v-if="!['tricolor','double_yellow'].includes(layoutKind)">颜色<select v-model="layoutParams.color"><option value="white">白色</option><option value="yellow">黄色</option></select></label>
              </div>
              <details><summary>尺寸与磨损</summary><div class="layout-fields">
                <template v-if="!['zebra','stop'].includes(layoutKind)">
                  <label>线宽 (m)<input type="number" step=".01" v-model.number="layoutParams.width"/></label>
                  <label>延伸长度 (m)<input type="number" v-model.number="layoutParams.length"/></label>
                </template>
                <label v-if="['tricolor','double_yellow','paired'].includes(layoutKind)">线间距 (m)<input type="number" step=".01" v-model.number="layoutParams.spacing"/></label>
                <template v-if="['fork','merge','transition','dash','paired','corridor'].includes(layoutKind)">
                  <label>虚线段长 (m)<input type="number" step=".1" v-model.number="layoutParams.dash"/></label>
                  <label>间隔 (m)<input type="number" step=".1" v-model.number="layoutParams.gap"/></label>
                </template>
                <label>磨损程度<input type="range" min="0" max=".85" step=".01" v-model.number="layoutParams.wear"/></label>
              </div></details>
              <small>仅供验证，生成新增标线实例和拓扑，未合并原场景真值。</small>
            </template>
            <template v-else>
            <label class="field-label">标线素材（仅启用当前渲染引擎已验证通过的素材）</label>
            <div class="gnd-mat-grid">
              <button
                v-for="m in assetsStore.gndAssets"
                :key="m.key"
                type="button"
                class="gnd-mat-card"
                :class="{ active: gndMaterial === m.key }"
                :disabled="!m.supported_clip"
                @click="gndMaterial = m.key"
              >
                <div class="gnd-mat-thumb">
                  <SafeThumb :src="m.thumb" :label="m.label_zh" fit="cover" />
                </div>
                <div style="min-width: 0">
                  <strong style="font-size: 13px; display: block" class="truncate">{{ m.label_zh }}</strong>
                  <span class="muted">{{ m.supported_clip ? `${m.color} · ${m.pattern}` : "待后续引擎开放" }}</span>
                </div>
              </button>
            </div>

            <div style="display: grid; grid-template-columns: 180px 1fr; gap: 16px; margin-top: 14px; align-items: end">
              <div>
                <label class="field-label">车道数量 (1 ~ 5)</label>
                <select v-model.number="gndLanes" style="width: 100%">
                  <option v-for="n in [1, 2, 3, 4, 5]" :key="n" :value="n">{{ n }} 车道</option>
                </select>
              </div>
              <div>
                <button type="button" class="link-btn" @click="showGndAdv = !showGndAdv">
                  {{ showGndAdv ? "收起" : "展开" }}高级设置（虚线周期 / 停止线）
                </button>
              </div>
            </div>

            <div v-if="showGndAdv" style="display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 10px">
              <div>
                <label class="field-label">虚线间距微调 (0 为标准国标周期)</label>
                <input v-model.number="gndDash" type="number" min="0" max="50" style="width: 100%" />
              </div>
              <div>
                <label class="field-label">附加停止线 (0 关闭 / 1 开启)</label>
                <select v-model.number="gndStop" style="width: 100%">
                  <option :value="0">不绘制附加停止线</option>
                  <option :value="1">在路口末端绘制停止线</option>
                </select>
              </div>
            </div>
            </template>
          </section>

          <!-- GND 专属检查能力 (§5) -->
          <section class="panel">
            <h2>③ GND 专属几何与遮挡质检项</h2>
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 8px">
              <div
                v-for="chk in gndCheckItems"
                :key="chk.name"
                style="display: flex; align-items: center; justify-content: space-between; padding: 8px 10px; background: var(--input); border: 1px solid var(--border-subtle); border-radius: 6px; font-size: 12px"
              >
                <span>{{ chk.name }}</span>
                <span class="badge" :class="chk.mode.includes('人工') ? 'warn' : 'success'">{{ chk.mode }}</span>
              </div>
            </div>
          </section>
        </template>
      </div>

      <!-- 右侧常驻就绪检查与提交栏 (§2.1) -->
      <aside class="wb-rail">
        <section class="panel">
          <h2>任务提交</h2>

          <div v-if="submitError" class="alert-box danger">
            <SvgIcon name="alert" :size="15" />
            <span>{{ submitError }}</span>
          </div>

          <div style="display: flex; flex-direction: column; gap: 8px">
            <button
              type="button"
              class="btn"
              style="width: 100%; height: 40px; font-size: 14px"
              :disabled="!canSubmit"
              @click="submitSimulation(false)"
            >
              <SvgIcon name="play" :size="14" />
              <span>{{ submitting ? "运行中…" : "开始仿真" }}</span>
            </button>

            <button
              v-if="moduleName === 'obj'"
              type="button"
              class="btn secondary"
              style="width: 100%"
              :disabled="!canSubmit"
              @click="submitSimulation(true)"
            >
              首帧预览
            </button>
          </div>
        </section>

        <!-- 实时提交进度跟踪卡 -->
        <section v-if="activeJob" class="panel">
          <div class="panel-head-row" style="margin-bottom: 8px">
            <strong class="mono" style="font-size: 12.5px">{{ activeJob }}</strong>
            <span class="badge" :class="progress.phase || progress.state || 'running'">
              {{ progress.phase || progress.state || "已入队" }}
            </span>
          </div>
          <div class="progress-track" :class="progress.phase === 'failed' ? 'failed' : 'done'" style="margin-bottom: 8px">
            <i :style="{ width: progressPct() + '%' }" />
          </div>
          <div class="muted" style="margin-bottom: 10px">
            <template v-if="progress.step">{{ progress.step }} · </template>
            <template v-if="progress.total || progress.frames">
              进度 {{ progress.done || 0 }} / {{ progress.total || progress.frames }}
            </template>
            <template v-if="progress.error"> · <span style="color: var(--danger)">{{ progress.error }}</span></template>
          </div>
          <div style="display: flex; gap: 8px">
            <router-link class="btn sm secondary" :to="`/results/${encodeURIComponent(activeJob)}`">
              打开结果查看器
            </router-link>
            <router-link class="btn sm ghost" to="/tasks">任务中心</router-link>
          </div>
        </section>
      </aside>
    </div>

    <!-- 从素材库添加配额标牌抽屉 -->
    <SlideDrawer
      :open="showAddSignDrawer"
      :title="`从 ${country} 素材库添加标牌`"
      subtitle="点击标牌即可加入当前按类配额列表"
      width="480px"
      @close="showAddSignDrawer = false"
    >
      <input v-model="addSignSearch" placeholder="搜索标牌类别名（如 speed_limit / warning）…" style="width: 100%" />
      <div class="obj-target-list">
        <div
          v-for="cls in addableSigns"
          :key="cls"
          class="obj-target-item"
          @click="addSignToQuota(cls)"
        >
          <div style="display: flex; align-items: center; gap: 10px; min-width: 0">
            <div class="quota-thumb-box">
              <SafeThumb
                :src="`/api/tsr/library/thumb?country=${encodeURIComponent(country)}&class=${encodeURIComponent(cls)}`"
                :label="cls"
              />
            </div>
            <span class="mono truncate" style="font-size: 12.5px">{{ cls }}</span>
          </div>
          <span class="link-btn">+ 添加</span>
        </div>
      </div>
    </SlideDrawer>
  </div>
</template>
<style scoped>
.layout-fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:12px 0}
.layout-fields label{display:grid;gap:6px;font-size:13px}
.layout-fields input,.layout-fields select{min-width:0;width:100%}
</style>
