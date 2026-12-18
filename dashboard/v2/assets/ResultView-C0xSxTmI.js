import { d as defineComponent, u as useUiStore, w as watch, o as onMounted, a as onUnmounted, c as createElementBlock, b as createCommentVNode, e as createBaseVNode, g as createVNode, l as withCtx, n as normalizeClass, t as toDisplayString, J as createBlock, F as Fragment, i as createStaticVNode, D as unref, f as createTextVNode, A as normalizeStyle, p as withModifiers, r as renderList, h as withDirectives, v as vModelSelect, _ as _sfc_main$1, j as vModelText, K as withKeys, k as vModelCheckbox, s as computed, q as ref, C as resolveComponent, y as useRoute, z as openBlock, G as _sfc_main$2, L as buildDefaultTaskName, M as nextTick } from './index-ClGzpzpR.js';

const _hoisted_1 = {
    class: "page-head",
    style: { "margin-bottom": "12px" }
};
const _hoisted_2 = { style: { "display": "flex", "align-items": "center", "gap": "10px", "flex-wrap": "wrap" } };
const _hoisted_3 = { style: { "font-size": "18px" } };
const _hoisted_4 = { class: "mono muted" };
const _hoisted_5 = {
    key: 0,
    class: "badge neutral mono"
};
const _hoisted_6 = { class: "head-actions" };
const _hoisted_7 = ["disabled"];
const _hoisted_8 = {
    key: 0,
    class: "panel muted"
};
const _hoisted_9 = {
    key: 1,
    class: "alert-box danger"
};
const _hoisted_10 = { class: "viewer-bar" };
const _hoisted_11 = { class: "viewer-bar-group" };
const _hoisted_12 = { class: "tabs" };
const _hoisted_13 = {
    key: 0,
    class: "seg-mini"
};
const _hoisted_14 = { class: "viewer-bar-group" };
const _hoisted_15 = ["disabled", "title"];
const _hoisted_16 = ["title"];
const _hoisted_17 = {
    key: 3,
    type: "button",
    class: "chip-btn",
    disabled: "",
    title: "当前任务未生成独立深度图数据层",
    style: { "opacity": "0.4", "cursor": "not-allowed" }
};
const _hoisted_18 = {
    key: 4,
    type: "button",
    class: "chip-btn",
    disabled: "",
    title: "当前任务未生成 LiDAR 点云投影层",
    style: { "opacity": "0.4", "cursor": "not-allowed" }
};
const _hoisted_19 = {
    key: 0,
    class: "legend-strip"
};
const _hoisted_26 = {
    key: 0,
    class: "frame-card"
};
const _hoisted_27 = ["title"];
const _hoisted_28 = ["src"];
const _hoisted_29 = ["src"];
const _hoisted_30 = {
    key: 0,
    class: "frame-card"
};
const _hoisted_31 = ["title"];
const _hoisted_32 = { style: { "display": "flex", "align-items": "center", "gap": "6px", "flex-shrink": "0" } };
const _hoisted_33 = {
    key: 0,
    class: "badge danger"
};
const _hoisted_34 = ["src"];
const _hoisted_35 = {
    key: 1,
    class: "frame-card"
};
const _hoisted_36 = ["title"];
const _hoisted_37 = { style: { "display": "flex", "align-items": "center", "gap": "6px", "flex-shrink": "0" } };
const _hoisted_38 = { class: "badge info" };
const _hoisted_39 = ["src"];
const _hoisted_40 = ["viewBox"];
const _hoisted_41 = ["x1", "y1", "x2", "y2", "stroke"];
const _hoisted_42 = { class: "viewer-grid" };
const _hoisted_43 = {
    key: 0,
    class: "frame-card"
};
const _hoisted_44 = {
    class: "img-stage",
    style: { "padding": "8px" }
};
const _hoisted_51 = {
    key: 2,
    class: "panel",
    style: { "grid-column": "1 / -1", "display": "flex", "flex-direction": "column", "gap": "12px" }
};
const _hoisted_52 = { style: { "display": "flex", "align-items": "center", "gap": "10px", "flex-wrap": "wrap" } };
const _hoisted_53 = ["value"];
const _hoisted_54 = {
    class: "muted",
    style: { "font-size": "12px" }
};
const _hoisted_55 = { class: "viewer-grid diag-fit-grid" };
const _hoisted_56 = { class: "frame-card" };
const _hoisted_57 = { class: "fig-title mono" };
const _hoisted_58 = { class: "badge info" };
const _hoisted_59 = { class: "img-stage" };
const _hoisted_60 = ["src"];
const _hoisted_61 = { class: "frame-card" };
const _hoisted_62 = { class: "fig-title" };
const _hoisted_63 = {
    class: "img-stage",
    style: { "min-height": "220px" }
};
const _hoisted_64 = ["src", "alt"];
const _hoisted_65 = {
    key: 1,
    class: "muted",
    style: { "padding": "40px 16px" }
};
const _hoisted_66 = {
    key: 2,
    class: "muted",
    style: { "padding": "40px 16px" }
};
const _hoisted_67 = {
    key: 3,
    class: "panel",
    style: { "grid-column": "1 / -1", "display": "flex", "flex-direction": "column", "gap": "12px" }
};
const _hoisted_68 = {
    class: "viewer-grid diag-fit-grid",
    style: { "grid-template-columns": "repeat(3, minmax(0, 1fr))" }
};
const _hoisted_69 = { class: "frame-card" };
const _hoisted_70 = { class: "fig-title mono" };
const _hoisted_71 = { class: "img-stage" };
const _hoisted_72 = ["src"];
const _hoisted_73 = { class: "frame-card" };
const _hoisted_74 = { class: "fig-title" };
const _hoisted_75 = {
    class: "img-stage",
    style: { "min-height": "220px" }
};
const _hoisted_76 = ["src"];
const _hoisted_77 = {
    key: 1,
    class: "muted",
    style: { "padding": "40px 16px" }
};
const _hoisted_78 = { class: "frame-card" };
const _hoisted_79 = { class: "fig-title" };
const _hoisted_80 = {
    class: "img-stage",
    style: { "min-height": "220px" }
};
const _hoisted_81 = ["src"];
const _hoisted_82 = {
    key: 1,
    class: "muted",
    style: { "padding": "40px 16px" }
};
const _hoisted_91 = { class: "panel" };
const _hoisted_92 = { class: "kv-grid" };
const _hoisted_93 = { class: "kv-item" };
const _hoisted_94 = { class: "mono" };
const _hoisted_95 = { class: "kv-item" };
const _hoisted_96 = { class: "kv-item" };
const _hoisted_97 = { class: "mono" };
const _hoisted_98 = { class: "kv-item" };
const _hoisted_99 = { class: "kv-item" };
const _hoisted_100 = { class: "kv-item" };
const _hoisted_101 = { class: "mono" };
const _hoisted_102 = { class: "kv-item wide" };
const _hoisted_103 = { class: "mono" };
const _hoisted_104 = { class: "kv-item wide" };
const _hoisted_105 = { class: "mono" };
const _hoisted_106 = { class: "player-transport" };
const _hoisted_107 = ["disabled"];
const _hoisted_108 = {
    class: "mono",
    style: { "min-width": "78px", "text-align": "center" }
};
const _hoisted_109 = ["disabled"];
const _hoisted_110 = ["max", "value"];
const _hoisted_111 = { style: { "display": "flex", "align-items": "center", "gap": "4px" } };
const _hoisted_112 = ["max", "onKeydown"];
const _hoisted_113 = { style: { "display": "inline-flex", "align-items": "center", "gap": "4px", "font-size": "12px", "color": "var(--muted)" } };
const _hoisted_114 = { style: { "display": "inline-flex", "align-items": "center", "gap": "4px", "font-size": "12px", "color": "var(--warn)" } };
const _hoisted_115 = ["disabled"];
const _hoisted_116 = { style: { "display": "flex", "align-items": "center", "gap": "4px", "margin-left": "auto" } };
const _hoisted_117 = {
    class: "mono muted",
    style: { "min-width": "42px", "text-align": "center" }
};
const _hoisted_118 = ["title", "onClick"];
const _hoisted_119 = { class: "idx-tag mono" };
const THUMB_STEP = 96;
const DISPLAY_MAX = 1280;
const _sfc_main = defineComponent({
    __name: 'ResultView',
    setup(__props) {
        const route = useRoute();
        const ui = useUiStore();
        const job = computed(() => String(route.params.job || ""));
        const moduleType = ref("TSR");
        const dir = ref("");
        const detail = ref({});
        const allItems = ref([]);
        const availLayers = ref({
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
        const subTab = ref("compare");
        const viewMode = ref("side");
        const splitPos = ref(50);
        const onlyAnomaly = ref(false);
        const index = ref(0);
        const jumpInput = ref("1");
        const showBoxes = ref(true);
        const show3dBoxes = ref(true);
        const showDiffLayer = ref(false);
        const playing = ref(false);
        const loopPlay = ref(true);
        const fps = ref(6);
        let playTimer = null;
        const preloadRing = new Map();
        const zoom = ref(1);
        const panX = ref(0);
        const panY = ref(0);
        const dragging = ref(false);
        let dragLast = { x: 0, y: 0 };
        const viewerRoot = ref(null);
        const isFullscreen = ref(false);
        const diffCanvas = ref(null);
        const loading = ref(true);
        const error = ref("");
        const reviewStatus = ref("");
        const reviewIssues = ref([]);
        const reviewNote = ref("");
        const reviewSavedAt = ref(0);
        const reviewSaving = ref(false);
        const reviewCounts = ref({ approved: 0, issue: 0, pending: 0 });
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
        const diagLayer = ref("alpha");
        const diagImageError = ref(false);
        const diagLayerMeta = computed(() => DIAG_LAYERS.find((x) => x.key === diagLayer.value) || DIAG_LAYERS[0]);
        const diagLayerUrl = computed(() => {
            if (moduleType.value !== "OBJ" || !cur.value)
                return "";
            const stem = String(cur.value.stem || "");
            if (!stem)
                return "";
            const qs = new URLSearchParams({
                job: job.value,
                name: `${stem}_${diagLayer.value}.png`,
            });
            if (diagLayer.value !== "alpha")
                qs.set("sub", "obj_diagnostics");
            return `/api/render_job_image?${qs.toString()}`;
        });
        const gndDiagError = ref(false);
        const gndSimDiagError = ref(false);
        const gndDiagUrl = computed(() => {
            if (moduleType.value !== "GND" || !cur.value)
                return "";
            return `/api/gnd/diagnostics?job=${encodeURIComponent(job.value)}&stem=${encodeURIComponent(String(cur.value.stem || ""))}`;
        });
        const gndSimDiagUrl = computed(() => {
            if (moduleType.value !== "GND" || !cur.value)
                return "";
            return `/api/gnd/diagnostics?job=${encodeURIComponent(job.value)}&stem=${encodeURIComponent(String(cur.value.stem || ""))}&layer=sim_depth`;
        });
        const readableTitle = computed(() => buildDefaultTaskName({
            job: job.value,
            module: moduleType.value,
            country: detail.value.country,
            dataset: detail.value.dataset,
            pin_class: detail.value.pin_class,
        }));
        const zoomStyle = computed(() => ({
            transform: `translate(${panX.value}px, ${panY.value}px) scale(${zoom.value})`,
        }));
        const stripEl = ref(null);
        const stripScrollLeft = ref(0);
        const stripClientWidth = ref(1200);
        const virtualThumbs = computed(() => {
            const n = items.value.length;
            if (!n)
                return [];
            const start = Math.max(0, Math.floor(stripScrollLeft.value / THUMB_STEP) - 4);
            const count = Math.ceil(stripClientWidth.value / THUMB_STEP) + 10;
            const end = Math.min(n, start + count);
            const out = [];
            for (let i = start; i < end; i++) {
                out.push({ item: items.value[i], idx: i, left: 8 + i * THUMB_STEP });
            }
            return out;
        });
        function onStripScroll() {
            if (!stripEl.value)
                return;
            stripScrollLeft.value = stripEl.value.scrollLeft;
            stripClientWidth.value = stripEl.value.clientWidth || 1200;
        }
        function scrollThumbIntoView(i) {
            if (!stripEl.value)
                return;
            const targetLeft = 8 + i * THUMB_STEP;
            const vw = stripEl.value.clientWidth || 800;
            const curLeft = stripEl.value.scrollLeft;
            if (targetLeft < curLeft + 40 || targetLeft + THUMB_STEP > curLeft + vw - 40) {
                stripEl.value.scrollLeft = Math.max(0, targetLeft - vw / 2 + 48);
                stripScrollLeft.value = stripEl.value.scrollLeft;
            }
        }
        function origUrl(it) {
            if (it.orig_url)
                return it.orig_url;
            return `/api/tsr/src?dir=${encodeURIComponent(dir.value)}&stem=${encodeURIComponent(it.stem)}&max=1920`;
        }
        function simUrl(it) {
            if (it.sim_url)
                return it.sim_url;
            return `/api/tsr/result?dir=${encodeURIComponent(dir.value)}&file=${encodeURIComponent(it.composed)}&max=1920`;
        }
        function withMax(url, max) {
            if (!url)
                return url;
            if (/[?&]max=/.test(url))
                return url.replace(/([?&]max=)\d+/, `$1${max}`);
            return url + (url.includes("?") ? "&" : "?") + `max=${max}`;
        }
        function displayOrigUrl(it) {
            return withMax(origUrl(it), DISPLAY_MAX);
        }
        function displaySimUrl(it) {
            return withMax(simUrl(it), DISPLAY_MAX);
        }
        function thumbUrl(it) {
            if (it.thumb_url)
                return it.thumb_url;
            return `/api/tsr/result?dir=${encodeURIComponent(dir.value)}&file=${encodeURIComponent(it.composed)}&max=240`;
        }
        function shortStem(s) {
            if (!s)
                return "—";
            if (s.length <= 34)
                return s;
            return `${s.slice(0, 16)}…${s.slice(-14)}`;
        }
        function isAnomaly(it) {
            if (typeof it.anomaly === "boolean")
                return it.anomaly;
            const objs = it.objects || [];
            if (!objs.length)
                return moduleType.value === "TSR";
            return objs.some((o) => !Array.isArray(o.bbox || o.bbox2d) ||
                (moduleType.value === "TSR" && !Array.isArray(o.source_bbox)) ||
                (typeof o.mask_iou === "number" && o.mask_iou < 0.9));
        }
        function preloadNeighbors(centerIdx) {
            const offsets = playing.value ? [1, 2, 3, 4] : [1, 2];
            for (const offset of offsets) {
                const it = items.value[centerIdx + offset];
                if (!it)
                    continue;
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
                                if (old)
                                    old.src = "";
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
        function go(delta) {
            if (!items.value.length)
                return;
            let next = index.value + delta;
            if (next >= items.value.length) {
                if (loopPlay.value && playing.value)
                    next = 0;
                else {
                    next = items.value.length - 1;
                    stopPlay();
                }
            }
            if (next < 0)
                next = 0;
            index.value = next;
            jumpInput.value = String(next + 1);
            scrollThumbIntoView(next);
        }
        function jumpToFrame() {
            const n = Number(jumpInput.value);
            if (!Number.isFinite(n) || !items.value.length)
                return;
            index.value = Math.max(0, Math.min(items.value.length - 1, Math.round(n) - 1));
            jumpInput.value = String(index.value + 1);
            scrollThumbIntoView(index.value);
        }
        function jumpAnomaly(dirStep) {
            if (!items.value.length)
                return;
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
            }
            else {
                if (!items.value.length)
                    return;
                playing.value = true;
                preloadNeighbors(index.value);
                scheduleNextTick();
            }
        }
        function waitDecoded(url, timeoutMs = 450) {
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
                    if (done)
                        return;
                    done = true;
                    resolve();
                };
                const t = window.setTimeout(finish, timeoutMs);
                if (typeof img.decode === "function") {
                    img.decode().then(() => { window.clearTimeout(t); finish(); }).catch(() => { window.clearTimeout(t); finish(); });
                }
                else {
                    img.addEventListener("load", () => { window.clearTimeout(t); finish(); }, { once: true });
                    img.addEventListener("error", () => { window.clearTimeout(t); finish(); }, { once: true });
                }
            });
        }
        function scheduleNextTick() {
            if (!playing.value)
                return;
            const interval = Math.max(66, Math.round(1000 / (fps.value || 6)));
            const t0 = performance.now();
            const nextIdx = index.value + 1 >= items.value.length ? (loopPlay.value ? 0 : -1) : index.value + 1;
            const nextItem = nextIdx >= 0 ? items.value[nextIdx] : null;
            const ready = nextItem
                ? Promise.all(viewMode.value === "orig"
                    ? [waitDecoded(displayOrigUrl(nextItem))]
                    : viewMode.value === "sim"
                        ? [waitDecoded(displaySimUrl(nextItem))]
                        : [waitDecoded(displaySimUrl(nextItem)), waitDecoded(displayOrigUrl(nextItem))])
                : Promise.resolve();
            ready.then(() => {
                if (!playing.value)
                    return;
                const remain = Math.max(0, interval - (performance.now() - t0));
                playTimer = window.setTimeout(() => {
                    if (document.hidden || !playing.value) {
                        stopPlay();
                        return;
                    }
                    requestAnimationFrame(() => {
                        if (!playing.value)
                            return;
                        go(1);
                        scheduleNextTick();
                    });
                }, remain);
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
                if (playTimer)
                    window.clearTimeout(playTimer);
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
        function zoomBy(factor) {
            zoom.value = Math.max(1, Math.min(5, Number((zoom.value * factor).toFixed(2))));
            if (zoom.value === 1) {
                panX.value = 0;
                panY.value = 0;
            }
        }
        function onWheel(e) {
            zoomBy(e.deltaY < 0 ? 1.15 : 1 / 1.15);
        }
        function onStageDblClick(e) {
            if (zoom.value > 1) {
                resetView();
                return;
            }
            const el = e.currentTarget;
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
        function onPointerDown(e) {
            if (zoom.value <= 1)
                return;
            dragging.value = true;
            dragLast = { x: e.clientX, y: e.clientY };
            try {
                e.currentTarget.setPointerCapture(e.pointerId);
            }
            catch { }
        }
        function onPointerMove(e) {
            if (!dragging.value)
                return;
            panX.value += e.clientX - dragLast.x;
            panY.value += e.clientY - dragLast.y;
            dragLast = { x: e.clientX, y: e.clientY };
        }
        function onPointerUp() {
            dragging.value = false;
        }
        function onSplitDrag(e) {
            const box = e.currentTarget;
            if (e.buttons !== 1 && e.type !== "pointerdown")
                return;
            const rect = box.getBoundingClientRect();
            splitPos.value = Math.max(2, Math.min(98, Number((((e.clientX - rect.left) / rect.width) * 100).toFixed(1))));
        }
        function toggleFullscreen() {
            if (!viewerRoot.value)
                return;
            if (!document.fullscreenElement) {
                viewerRoot.value.requestFullscreen?.().catch(() => { });
            }
            else {
                document.exitFullscreen?.().catch(() => { });
            }
        }
        function onFullscreenChange() {
            isFullscreen.value = Boolean(document.fullscreenElement);
        }
        function bboxStyle(b, it) {
            if (!Array.isArray(b) || b.length !== 4)
                return { display: "none" };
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
            if ((!showDiffLayer.value && subTab.value !== "diag") || !cur.value)
                return;
            await nextTick();
            const cvs = diffCanvas.value;
            if (!cvs)
                return;
            const loadImg = (src) => new Promise((resolve, reject) => {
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
                if (!ctx)
                    return;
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
                        const diff = Math.abs(dB.data[i] - dA.data[i]) +
                            Math.abs(dB.data[i + 1] - dA.data[i + 1]) +
                            Math.abs(dB.data[i + 2] - dA.data[i + 2]);
                        if (diff > 45) {
                            out.data[i] = 168;
                            out.data[i + 1] = 85;
                            out.data[i + 2] = 247;
                            out.data[i + 3] = 235;
                        }
                        else {
                            out.data[i] = Math.round(dB.data[i] * 0.35);
                            out.data[i + 1] = Math.round(dB.data[i + 1] * 0.35);
                            out.data[i + 2] = Math.round(dB.data[i + 2] * 0.35);
                            out.data[i + 3] = 255;
                        }
                    }
                    ctx.putImageData(out, 0, 0);
                }
                offA.width = 0;
            }
            catch { }
        }
        async function loadReview(it) {
            if (!it)
                return;
            try {
                const r = await fetch(`/api/task_review?job=${encodeURIComponent(job.value)}&stem=${encodeURIComponent(it.stem)}`, { cache: "no-store" });
                if (!r.ok)
                    return;
                const d = await r.json();
                const rv = d.review || {};
                reviewStatus.value = rv.status || "";
                reviewIssues.value = rv.issues || [];
                reviewNote.value = rv.note || "";
                reviewSavedAt.value = 0;
            }
            catch { }
        }
        async function saveReview() {
            const it = cur.value;
            if (!it || !reviewStatus.value)
                return;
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
            }
            finally {
                reviewSaving.value = false;
            }
        }
        function setStatus(s) {
            reviewStatus.value = s;
            saveReview();
        }
        function onKey(e) {
            const tag = e.target?.tagName;
            if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT")
                return;
            if (e.key === "ArrowLeft") {
                e.preventDefault();
                go(-1);
            }
            else if (e.key === "ArrowRight") {
                e.preventDefault();
                go(1);
            }
            else if (e.key === " ") {
                e.preventDefault();
                togglePlay();
            }
            else if (e.key === "1") {
                setStatus("approved");
            }
            else if (e.key === "2") {
                setStatus("issue");
            }
            else if (e.key === "3") {
                setStatus("pending");
            }
            else if (e.key === "n" || e.key === "N") {
                jumpAnomaly(1);
            }
            else if (e.key === "b" || e.key === "B") {
                if (moduleType.value === "TSR")
                    showBoxes.value = !showBoxes.value;
            }
            else if (e.key === "f" || e.key === "F") {
                toggleFullscreen();
            }
        }
        async function load() {
            releaseResources();
            loading.value = true;
            error.value = "";
            try {
                const [detailRes, framesRes] = await Promise.all([
                    fetch(`/api/tsr/job_detail?job=${encodeURIComponent(job.value)}`, { cache: "no-store" }),
                    fetch(`/api/v2/task_frames?job=${encodeURIComponent(job.value)}&limit=3000`, { cache: "no-store" }),
                ]);
                if (detailRes.ok) {
                    detail.value = await detailRes.json();
                }
                if (framesRes.ok) {
                    const fd = await framesRes.json();
                    moduleType.value = (fd.module || detail.value.module || "TSR").toUpperCase();
                    showBoxes.value = moduleType.value === "TSR";
                    dir.value = fd.dir || detail.value.dir || "";
                    allItems.value = fd.items || [];
                    if (fd.layers)
                        availLayers.value = { ...availLayers.value, ...fd.layers };
                    if (fd.review_counts)
                        reviewCounts.value = fd.review_counts;
                    if (!detail.value.job && fd.meta)
                        detail.value = fd.meta;
                }
                else {
                    if (!detailRes.ok)
                        throw new Error("任务不存在或结果目录尚未生成");
                    dir.value = detail.value.dir || "";
                    moduleType.value = String(detail.value.module || (job.value.startsWith("obj") ? "OBJ" : job.value.startsWith("gnd") ? "GND" : "TSR")).toUpperCase();
                    showBoxes.value = moduleType.value === "TSR";
                    if (!dir.value)
                        throw new Error("该任务尚无仿真产出目录");
                    const gr = await fetch(`/api/tsr/gallery?dir=${encodeURIComponent(dir.value)}&limit=2000`, {
                        cache: "no-store",
                    });
                    if (!gr.ok)
                        throw new Error("结果帧列表不可读取");
                    const g = await gr.json();
                    allItems.value = (g.items || []).filter((x) => !!x.composed);
                }
                if (!allItems.value.length) {
                    throw new Error("该任务当前没有可显示的合成图像（可能仍在队列中或 0 产出）");
                }
                const wantTab = String(route.query.tab || "");
                if (["compare", "diag", "annotations", "config"].includes(wantTab)) {
                    subTab.value = wantTab;
                }
                const wantLayer = String(route.query.layer || "");
                if (wantLayer && DIAG_LAYERS.some((x) => x.key === wantLayer)) {
                    diagLayer.value = wantLayer;
                }
                const wantStem = String(route.query.stem || "");
                if (wantStem) {
                    const idx = allItems.value.findIndex((x) => x.stem === wantStem);
                    if (idx >= 0)
                        index.value = idx;
                }
                else {
                    index.value = 0;
                }
                jumpInput.value = String(index.value + 1);
                preloadNeighbors(index.value);
                nextTick(() => onStripScroll());
                if (String(route.query.play || "") === "1" && allItems.value.length > 1) {
                    window.setTimeout(() => {
                        if (!playing.value)
                            togglePlay();
                    }, 300);
                }
            }
            catch (e) {
                error.value = String(e.message || e);
            }
            finally {
                loading.value = false;
            }
        }
        watch(cur, (it) => {
            loadReview(it);
            preloadNeighbors(index.value);
            diagImageError.value = false;
            gndDiagError.value = false;
            gndSimDiagError.value = false;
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
            if (!it || exportingSnap.value)
                return;
            exportingSnap.value = true;
            try {
                const loadImg = (src) => new Promise((resolve, reject) => {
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
                if (!ctx)
                    throw new Error("Canvas 不可用");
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
            }
            catch (e) {
                ui.toast("导出对比图失败：" + String(e.message || e), "error");
            }
            finally {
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
        return (_ctx, _cache) => {
            const _component_router_link = resolveComponent("router-link");
            return (openBlock(), createElementBlock("div", {
                ref_key: "viewerRoot",
                ref: viewerRoot,
                class: normalizeClass(["page", { 'is-fullscreen': isFullscreen.value }]),
                style: { "background": "var(--bg)" }
            }, [
                createCommentVNode(" 顶部面包屑与操作区 (§7.1) "),
                createBaseVNode("div", _hoisted_1, [
                    createBaseVNode("div", _hoisted_2, [
                        createVNode(_component_router_link, {
                            class: "btn sm ghost",
                            to: "/tasks"
                        }, {
                            default: withCtx(() => [...(_cache[30] || (_cache[30] = [
                                    createTextVNode("← 返回任务", -1)
                                ]))]),
                            _: 1
                        }),
                        createBaseVNode("span", {
                            class: normalizeClass(["badge", moduleType.value.toLowerCase()])
                        }, toDisplayString(moduleType.value), 3),
                        createBaseVNode("h1", _hoisted_3, toDisplayString(readableTitle.value), 1),
                        createBaseVNode("span", _hoisted_4, toDisplayString(job.value), 1),
                        (detail.value.version || detail.value.renderer)
                            ? (openBlock(), createElementBlock("span", _hoisted_5, toDisplayString(detail.value.version || detail.value.renderer), 1))
                            : createCommentVNode("v-if", true)
                    ]),
                    createBaseVNode("div", _hoisted_6, [
                        (cur.value)
                            ? (openBlock(), createElementBlock("button", {
                                key: 0,
                                type: "button",
                                class: "btn sm ghost",
                                disabled: exportingSnap.value,
                                title: "将当前帧原图与仿真图拼接导出为 PNG 汇报图",
                                onClick: exportCompareSnapshot
                            }, toDisplayString(exportingSnap.value ? "合成中…" : "导出对比图"), 9, _hoisted_7))
                            : createCommentVNode("v-if", true),
                        createVNode(_component_router_link, {
                            class: "btn sm secondary",
                            to: `/quality/${encodeURIComponent(job.value)}`
                        }, {
                            default: withCtx(() => [...(_cache[31] || (_cache[31] = [
                                    createTextVNode(" 数据质量报告 ", -1)
                                ]))]),
                            _: 1
                        }, 8, ["to"]),
                        (moduleType.value === 'TSR')
                            ? (openBlock(), createBlock(_component_router_link, {
                                key: 1,
                                class: "btn sm",
                                to: `/delivery?job=${encodeURIComponent(job.value)}`
                            }, {
                                default: withCtx(() => [...(_cache[32] || (_cache[32] = [
                                        createTextVNode(" 交付预检与导出 ", -1)
                                    ]))]),
                                _: 1
                            }, 8, ["to"]))
                            : createCommentVNode("v-if", true)
                    ])
                ]),
                (loading.value)
                    ? (openBlock(), createElementBlock("div", _hoisted_8, "正在加载仿真帧与诊断标注…"))
                    : (error.value)
                        ? (openBlock(), createElementBlock("div", _hoisted_9, [
                            createVNode(_sfc_main$1, {
                                name: "alert",
                                size: 16
                            }),
                            createBaseVNode("span", null, toDisplayString(error.value), 1)
                        ]))
                        : (cur.value)
                            ? (openBlock(), createElementBlock(Fragment, { key: 2 }, [
                                createCommentVNode(" 二级能力切换栏 (§7.1: 原图对比 / 诊断分析 / 标注检查 / 任务配置) "),
                                createBaseVNode("div", _hoisted_10, [
                                    createBaseVNode("div", _hoisted_11, [
                                        createBaseVNode("div", _hoisted_12, [
                                            createBaseVNode("button", {
                                                type: "button",
                                                class: normalizeClass({ active: subTab.value === 'compare' }),
                                                onClick: _cache[0] || (_cache[0] = ($event) => (subTab.value = 'compare'))
                                            }, " 原图对比 ", 2),
                                            createBaseVNode("button", {
                                                type: "button",
                                                class: normalizeClass({ active: subTab.value === 'diag' }),
                                                onClick: _cache[1] || (_cache[1] = ($event) => (subTab.value = 'diag'))
                                            }, " 诊断分析 ", 2),
                                            createBaseVNode("button", {
                                                type: "button",
                                                class: normalizeClass({ active: subTab.value === 'config' }),
                                                onClick: _cache[2] || (_cache[2] = ($event) => (subTab.value = 'config'))
                                            }, " 任务配置 ", 2)
                                        ]),
                                        (subTab.value === 'compare')
                                            ? (openBlock(), createElementBlock("div", _hoisted_13, [
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: normalizeClass({ active: viewMode.value === 'side' }),
                                                    onClick: _cache[3] || (_cache[3] = ($event) => (viewMode.value = 'side'))
                                                }, " 左右对比 ", 2),
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: normalizeClass({ active: viewMode.value === 'split' }),
                                                    onClick: _cache[4] || (_cache[4] = ($event) => (viewMode.value = 'split'))
                                                }, " 滑动分割 ", 2),
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: normalizeClass({ active: viewMode.value === 'sim' }),
                                                    onClick: _cache[5] || (_cache[5] = ($event) => (viewMode.value = 'sim'))
                                                }, " 仅仿真图 ", 2),
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: normalizeClass({ active: viewMode.value === 'orig' }),
                                                    onClick: _cache[6] || (_cache[6] = ($event) => (viewMode.value = 'orig'))
                                                }, " 仅原图 ", 2)
                                            ]))
                                            : createCommentVNode("v-if", true)
                                    ]),
                                    createCommentVNode(" 诊断图层开关 (§7.2) "),
                                    createBaseVNode("div", _hoisted_14, [
                                        _cache[33] || (_cache[33] = createBaseVNode("span", { class: "muted" }, "诊断层：", -1)),
                                        (moduleType.value === 'TSR')
                                            ? (openBlock(), createElementBlock("button", {
                                                key: 0,
                                                type: "button",
                                                class: normalizeClass(["chip-btn", { active: showBoxes.value }]),
                                                onClick: _cache[7] || (_cache[7] = ($event) => (showBoxes.value = !showBoxes.value))
                                            }, " 2D BBox (B) ", 2))
                                            : createCommentVNode("v-if", true),
                                        (availLayers.value.bbox3d || moduleType.value === 'OBJ')
                                            ? (openBlock(), createElementBlock("button", {
                                                key: 1,
                                                type: "button",
                                                class: normalizeClass(["chip-btn", { active: show3dBoxes.value }]),
                                                disabled: !availLayers.value.bbox3d,
                                                title: availLayers.value.bbox3d ? '切换 3D 包围盒线框' : '当前任务未生成 3D 顶点数据',
                                                onClick: _cache[8] || (_cache[8] = ($event) => (show3dBoxes.value = !show3dBoxes.value))
                                            }, " 3D BBox ", 10, _hoisted_15))
                                            : createCommentVNode("v-if", true),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass(["chip-btn", { active: showDiffLayer.value }]),
                                            onClick: _cache[9] || (_cache[9] = ($event) => (showDiffLayer.value = !showDiffLayer.value))
                                        }, " 合成差异热力 ", 2),
                                        (moduleType.value !== 'OBJ')
                                            ? (openBlock(), createElementBlock("button", {
                                                key: 2,
                                                type: "button",
                                                class: "chip-btn",
                                                disabled: "",
                                                title: availLayers.value.mask ? 'Mask 数据已检测到，图层渲染将在后续接入' : '当前任务未生成 Mask 数据',
                                                style: { "opacity": "0.4", "cursor": "not-allowed" }
                                            }, " Mask (" + toDisplayString(availLayers.value.mask ? "待接入" : "未生成") + ") ", 9, _hoisted_16))
                                            : createCommentVNode("v-if", true),
                                        (moduleType.value !== 'OBJ')
                                            ? (openBlock(), createElementBlock("button", _hoisted_17, " 深度图 (未生成) "))
                                            : createCommentVNode("v-if", true),
                                        (moduleType.value !== 'OBJ')
                                            ? (openBlock(), createElementBlock("button", _hoisted_18, " 点云 (未生成) "))
                                            : createCommentVNode("v-if", true)
                                    ])
                                ]),
                                createCommentVNode(" 统一颜色标准图例 (§7.2) "),
                                (subTab.value === 'diag')
                                    ? (openBlock(), createElementBlock("div", _hoisted_19, [...(_cache[34] || (_cache[34] = [
                                            createStaticVNode("<strong>统一诊断图例：</strong><span class=\"legend-dot\"><i style=\"background:var(--diag-ego);\"></i> 自车 EGO</span><span class=\"legend-dot\"><i style=\"background:var(--diag-sim);\"></i> 仿真目标 SIM</span><span class=\"legend-dot\"><i style=\"background:var(--diag-real);\"></i> 实拍目标 REAL</span><span class=\"legend-dot\"><i style=\"background:var(--diag-drivable);\"></i> 可行驶区域</span><span class=\"legend-dot\"><i style=\"background:var(--diag-plan);\"></i> 规划轨迹</span><span class=\"legend-dot\"><i style=\"background:var(--diag-anomaly);\"></i> 碰撞与异常</span><span style=\"margin-left:auto;\" class=\"mono\"> 快捷键：Space 播放 · ←/→ 逐帧 · N 下一异常 </span>", 8)
                                        ]))]))
                                    : createCommentVNode("v-if", true),
                                createCommentVNode(" 异常帧人工复核栏 (§7.3 按模块区分问题标签) "),
                                createCommentVNode("v-if", true),
                                createCommentVNode(" ==================== TAB 1: 原图对比视图 ==================== "),
                                (subTab.value === 'compare')
                                    ? (openBlock(), createElementBlock(Fragment, { key: 2 }, [
                                        createCommentVNode(" 滑动分割对比模式 (Split Curtain) "),
                                        (viewMode.value === 'split')
                                            ? (openBlock(), createElementBlock("figure", _hoisted_26, [
                                                createBaseVNode("figcaption", null, [
                                                    createBaseVNode("div", {
                                                        class: "fig-title mono",
                                                        title: cur.value.stem
                                                    }, " 滑动分割对比（左：实拍原图 · 右：合成仿真图） · " + toDisplayString(shortStem(cur.value.stem)), 9, _hoisted_27),
                                                    createBaseVNode("button", {
                                                        type: "button",
                                                        class: "link-btn",
                                                        onClick: _cache[15] || (_cache[15] = ($event) => (unref(ui).copyText(cur.value.stem, '帧标识')))
                                                    }, [
                                                        createVNode(_sfc_main$1, {
                                                            name: "copy",
                                                            size: 12
                                                        }),
                                                        _cache[36] || (_cache[36] = createTextVNode(" 复制帧名 ", -1))
                                                    ])
                                                ]),
                                                createBaseVNode("div", {
                                                    class: "split-stage",
                                                    onPointerdown: onSplitDrag,
                                                    onPointermove: onSplitDrag
                                                }, [
                                                    createBaseVNode("img", {
                                                        src: displaySimUrl(cur.value),
                                                        alt: "仿真图",
                                                        draggable: "false",
                                                        style: { "display": "block", "width": "100%", "height": "auto", "max-height": "76vh", "object-fit": "contain" }
                                                    }, null, 8, _hoisted_28),
                                                    createBaseVNode("div", {
                                                        class: "split-overlay",
                                                        style: normalizeStyle({ clipPath: `inset(0 ${100 - splitPos.value}% 0 0)` })
                                                    }, [
                                                        createBaseVNode("img", {
                                                            src: displayOrigUrl(cur.value),
                                                            alt: "原图",
                                                            draggable: "false",
                                                            style: { "display": "block", "width": "100%", "height": "auto", "max-height": "76vh", "object-fit": "contain" }
                                                        }, null, 8, _hoisted_29)
                                                    ], 4),
                                                    createBaseVNode("div", {
                                                        class: "split-handle",
                                                        style: normalizeStyle({ left: splitPos.value + '%' })
                                                    }, [...(_cache[37] || (_cache[37] = [
                                                            createBaseVNode("div", { class: "split-knob" }, "⇆", -1)
                                                        ]))], 4)
                                                ], 32)
                                            ]))
                                            : (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                                                createCommentVNode(" 左右并排 / 单图模式（固定单行标题防上下错位！） "),
                                                createBaseVNode("div", {
                                                    class: normalizeClass(["viewer-grid play-fit-grid", { single: viewMode.value !== 'side' }])
                                                }, [
                                                    (viewMode.value !== 'sim')
                                                        ? (openBlock(), createElementBlock("figure", _hoisted_30, [
                                                            createBaseVNode("figcaption", null, [
                                                                createBaseVNode("span", {
                                                                    class: "fig-title mono",
                                                                    title: cur.value.stem
                                                                }, " 实拍原图 · " + toDisplayString(shortStem(cur.value.stem)), 9, _hoisted_31),
                                                                createBaseVNode("div", _hoisted_32, [
                                                                    (isAnomaly(cur.value))
                                                                        ? (openBlock(), createElementBlock("span", _hoisted_33, "异常候选"))
                                                                        : createCommentVNode("v-if", true),
                                                                    createBaseVNode("button", {
                                                                        type: "button",
                                                                        class: "icon-btn",
                                                                        style: { "width": "22px", "height": "22px" },
                                                                        title: "复制完整帧名",
                                                                        onClick: _cache[16] || (_cache[16] = ($event) => (unref(ui).copyText(cur.value.stem, '帧文件名')))
                                                                    }, [
                                                                        createVNode(_sfc_main$1, {
                                                                            name: "copy",
                                                                            size: 12
                                                                        })
                                                                    ])
                                                                ])
                                                            ]),
                                                            createBaseVNode("div", {
                                                                class: normalizeClass(["img-stage", { zoomed: zoom.value > 1, dragging: dragging.value }]),
                                                                onWheel: withModifiers(onWheel, ["prevent"]),
                                                                onDblclick: onStageDblClick
                                                            }, [
                                                                createBaseVNode("div", {
                                                                    class: "img-zoom",
                                                                    style: normalizeStyle(zoomStyle.value),
                                                                    onPointerdown: onPointerDown,
                                                                    onPointermove: onPointerMove,
                                                                    onPointerup: onPointerUp,
                                                                    onPointercancel: onPointerUp
                                                                }, [
                                                                    createBaseVNode("img", {
                                                                        src: displayOrigUrl(cur.value),
                                                                        alt: "原图",
                                                                        draggable: "false"
                                                                    }, null, 8, _hoisted_34),
                                                                    (showBoxes.value && moduleType.value === 'TSR')
                                                                        ? (openBlock(true), createElementBlock(Fragment, { key: 0 }, renderList(cur.value.objects || [], (o, i) => {
                                                                            return (openBlock(), createElementBlock("div", {
                                                                                key: 'ro' + i,
                                                                                class: "bbox real",
                                                                                style: normalizeStyle(bboxStyle(o.source_bbox || (o.source !== 'synthetic' ? o.bbox2d : null), cur.value))
                                                                            }, [
                                                                                createBaseVNode("span", null, "REAL · " + toDisplayString(o.orig_class || o.detected_as || o.source_class || o.class || "target"), 1)
                                                                            ], 4));
                                                                        }), 128))
                                                                        : createCommentVNode("v-if", true)
                                                                ], 36)
                                                            ], 34)
                                                        ]))
                                                        : createCommentVNode("v-if", true),
                                                    (viewMode.value !== 'orig')
                                                        ? (openBlock(), createElementBlock("figure", _hoisted_35, [
                                                            createBaseVNode("figcaption", null, [
                                                                createBaseVNode("span", {
                                                                    class: "fig-title mono",
                                                                    title: cur.value.composed || cur.value.stem
                                                                }, " 合成仿真图 · " + toDisplayString(shortStem(cur.value.composed || cur.value.stem)), 9, _hoisted_36),
                                                                createBaseVNode("div", _hoisted_37, [
                                                                    createBaseVNode("span", _hoisted_38, toDisplayString((cur.value.objects || []).length) + " 目标", 1)
                                                                ])
                                                            ]),
                                                            createBaseVNode("div", {
                                                                class: normalizeClass(["img-stage", { zoomed: zoom.value > 1, dragging: dragging.value }]),
                                                                onWheel: withModifiers(onWheel, ["prevent"]),
                                                                onDblclick: onStageDblClick
                                                            }, [
                                                                createBaseVNode("div", {
                                                                    class: "img-zoom",
                                                                    style: normalizeStyle(zoomStyle.value),
                                                                    onPointerdown: onPointerDown,
                                                                    onPointermove: onPointerMove,
                                                                    onPointerup: onPointerUp,
                                                                    onPointercancel: onPointerUp
                                                                }, [
                                                                    createBaseVNode("img", {
                                                                        src: displaySimUrl(cur.value),
                                                                        alt: "仿真图",
                                                                        draggable: "false"
                                                                    }, null, 8, _hoisted_39),
                                                                    (showDiffLayer.value)
                                                                        ? (openBlock(), createElementBlock("canvas", {
                                                                            key: 0,
                                                                            ref_key: "diffCanvas",
                                                                            ref: diffCanvas,
                                                                            style: { "position": "absolute", "inset": "0", "width": "100%", "height": "100%", "object-fit": "contain", "pointer-events": "none", "opacity": "0.85" }
                                                                        }, null, 512))
                                                                        : createCommentVNode("v-if", true),
                                                                    (showBoxes.value && moduleType.value === 'TSR')
                                                                        ? (openBlock(true), createElementBlock(Fragment, { key: 1 }, renderList(cur.value.objects || [], (o, i) => {
                                                                            return (openBlock(), createElementBlock("div", {
                                                                                key: 'so' + i,
                                                                                class: normalizeClass(["bbox", o.source === 'real' ? 'real' : 'sim']),
                                                                                style: normalizeStyle(bboxStyle(o.bbox || o.bbox2d_sim || o.bbox2d, cur.value))
                                                                            }, [
                                                                                createBaseVNode("span", null, [
                                                                                    createTextVNode(toDisplayString(o.class || o.cls || "sim") + " ", 1),
                                                                                    (typeof o.mask_iou === 'number')
                                                                                        ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                                                                            createTextVNode(" · IoU " + toDisplayString(o.mask_iou.toFixed(2)), 1)
                                                                                        ], 64))
                                                                                        : createCommentVNode("v-if", true)
                                                                                ])
                                                                            ], 6));
                                                                        }), 128))
                                                                        : createCommentVNode("v-if", true),
                                                                    createCommentVNode(" 3D BBox Wireframe Overlay for OBJ "),
                                                                    (show3dBoxes.value && availLayers.value.bbox3d)
                                                                        ? (openBlock(), createElementBlock("svg", {
                                                                            key: 2,
                                                                            viewBox: `0 0 ${cur.value.width || 1920} ${cur.value.height || 1080}`,
                                                                            style: { "position": "absolute", "inset": "0", "width": "100%", "height": "100%", "pointer-events": "none" }
                                                                        }, [
                                                                            (openBlock(true), createElementBlock(Fragment, null, renderList(cur.value.objects || [], (o, oi) => {
                                                                                return (openBlock(), createElementBlock(Fragment, {
                                                                                    key: 'c3d_' + oi
                                                                                }, [
                                                                                    (Array.isArray(o.corners) && o.corners.length === 8)
                                                                                        ? (openBlock(), createElementBlock(Fragment, { key: 0 }, renderList(edges3D, (ed, ei) => {
                                                                                            return createBaseVNode("line", {
                                                                                                key: ei,
                                                                                                x1: o.corners[ed[0]][0],
                                                                                                y1: o.corners[ed[0]][1],
                                                                                                x2: o.corners[ed[1]][0],
                                                                                                y2: o.corners[ed[1]][1],
                                                                                                stroke: o.source === 'synthetic' ? '#A855F7' : '#F59E0B',
                                                                                                "stroke-width": "3"
                                                                                            }, null, 8, _hoisted_41);
                                                                                        }), 64))
                                                                                        : createCommentVNode("v-if", true)
                                                                                ], 64));
                                                                            }), 128))
                                                                        ], 8, _hoisted_40))
                                                                        : createCommentVNode("v-if", true)
                                                                ], 36)
                                                            ], 34)
                                                        ]))
                                                        : createCommentVNode("v-if", true)
                                                ], 2)
                                            ], 2112))
                                    ], 64))
                                    : (subTab.value === 'diag')
                                        ? (openBlock(), createElementBlock(Fragment, { key: 3 }, [
                                            createCommentVNode(" ==================== TAB 2: 诊断分析视图 ==================== "),
                                            createBaseVNode("div", _hoisted_42, [
                                                (moduleType.value !== 'OBJ' && moduleType.value !== 'GND')
                                                    ? (openBlock(), createElementBlock("figure", _hoisted_43, [
                                                        _cache[38] || (_cache[38] = createBaseVNode("figcaption", null, [
                                                            createBaseVNode("span", null, "像素级合成差异与掩码激活区（紫色高亮为算法实际修改像素）")
                                                        ], -1)),
                                                        createBaseVNode("div", _hoisted_44, [
                                                            createBaseVNode("canvas", {
                                                                ref_key: "diffCanvas",
                                                                ref: diffCanvas,
                                                                style: { "width": "100%", "max-height": "72vh", "object-fit": "contain" }
                                                            }, null, 512)
                                                        ])
                                                    ]))
                                                    : createCommentVNode("v-if", true),
                                                createCommentVNode("v-if", true),
                                                (moduleType.value === 'OBJ')
                                                    ? (openBlock(), createElementBlock("section", _hoisted_51, [
                                                        createBaseVNode("div", _hoisted_52, [
                                                            _cache[45] || (_cache[45] = createBaseVNode("h2", { style: { "margin": "0" } }, "OBJ 诊断分析", -1)),
                                                            withDirectives(createBaseVNode("select", {
                                                                "onUpdate:modelValue": _cache[17] || (_cache[17] = ($event) => ((diagLayer).value = $event)),
                                                                class: "layer-select",
                                                                style: { "height": "32px", "font-size": "12px", "max-width": "280px" },
                                                                onChange: onDiagLayerChange
                                                            }, [
                                                                (openBlock(), createElementBlock(Fragment, null, renderList(DIAG_LAYERS, (L) => {
                                                                    return createBaseVNode("option", {
                                                                        key: L.key,
                                                                        value: L.key
                                                                    }, toDisplayString(L.label), 9, _hoisted_53);
                                                                }), 64))
                                                            ], 544), [
                                                                [vModelSelect, diagLayer.value]
                                                            ]),
                                                            createBaseVNode("span", _hoisted_54, toDisplayString(diagLayerMeta.value.hint), 1)
                                                        ]),
                                                        createBaseVNode("div", _hoisted_55, [
                                                            createBaseVNode("figure", _hoisted_56, [
                                                                createBaseVNode("figcaption", null, [
                                                                    createBaseVNode("span", _hoisted_57, "仿真图 · " + toDisplayString(shortStem(cur.value.composed || cur.value.stem)), 1),
                                                                    createBaseVNode("span", _hoisted_58, toDisplayString((cur.value.objects || []).length) + " 目标", 1)
                                                                ]),
                                                                createBaseVNode("div", _hoisted_59, [
                                                                    createBaseVNode("img", {
                                                                        src: displaySimUrl(cur.value),
                                                                        alt: "仿真图",
                                                                        draggable: "false",
                                                                        style: { "width": "100%", "max-height": "76vh", "object-fit": "contain" }
                                                                    }, null, 8, _hoisted_60)
                                                                ])
                                                            ]),
                                                            createBaseVNode("figure", _hoisted_61, [
                                                                createBaseVNode("figcaption", null, [
                                                                    createBaseVNode("span", _hoisted_62, toDisplayString(diagLayerMeta.value.label) + " · " + toDisplayString(shortStem(cur.value.composed || cur.value.stem)), 1)
                                                                ]),
                                                                createBaseVNode("div", _hoisted_63, [
                                                                    (diagLayerUrl.value && !diagImageError.value)
                                                                        ? (openBlock(), createElementBlock("img", {
                                                                            key: 0,
                                                                            src: diagLayerUrl.value,
                                                                            alt: diagLayerMeta.value.label,
                                                                            style: { "width": "100%", "max-height": "76vh", "object-fit": "contain" },
                                                                            onError: _cache[18] || (_cache[18] = ($event) => (diagImageError.value = true))
                                                                        }, null, 40, _hoisted_64))
                                                                        : (diagImageError.value)
                                                                            ? (openBlock(), createElementBlock("div", _hoisted_65, " 此帧没有保存该图层：" + toDisplayString(diagLayerMeta.value.label), 1))
                                                                            : (openBlock(), createElementBlock("div", _hoisted_66, "暂无可显示图层"))
                                                                ])
                                                            ])
                                                        ])
                                                    ]))
                                                    : createCommentVNode("v-if", true),
                                                (moduleType.value === 'GND')
                                                    ? (openBlock(), createElementBlock("section", _hoisted_67, [
                                                        _cache[46] || (_cache[46] = createBaseVNode("div", { style: { "display": "flex", "align-items": "center", "gap": "10px", "flex-wrap": "wrap" } }, [
                                                            createBaseVNode("h2", { style: { "margin": "0" } }, "GND 诊断分析"),
                                                            createBaseVNode("span", {
                                                                class: "muted",
                                                                style: { "font-size": "12px" }
                                                            }, "仿真深度 + 实拍 LiDAR 深度 · 按距离着色：<10m / 10–20m / 20–40m / 40–80m / ≥80m")
                                                        ], -1)),
                                                        createBaseVNode("div", _hoisted_68, [
                                                            createBaseVNode("figure", _hoisted_69, [
                                                                createBaseVNode("figcaption", null, [
                                                                    createBaseVNode("span", _hoisted_70, "仿真图 · " + toDisplayString(shortStem(cur.value.composed || cur.value.stem)), 1)
                                                                ]),
                                                                createBaseVNode("div", _hoisted_71, [
                                                                    createBaseVNode("img", {
                                                                        src: displaySimUrl(cur.value),
                                                                        alt: "仿真图",
                                                                        draggable: "false",
                                                                        style: { "width": "100%", "max-height": "76vh", "object-fit": "contain" }
                                                                    }, null, 8, _hoisted_72)
                                                                ])
                                                            ]),
                                                            createBaseVNode("figure", _hoisted_73, [
                                                                createBaseVNode("figcaption", null, [
                                                                    createBaseVNode("span", _hoisted_74, "仿真深度 · " + toDisplayString(shortStem(cur.value.composed || cur.value.stem)), 1)
                                                                ]),
                                                                createBaseVNode("div", _hoisted_75, [
                                                                    (gndSimDiagUrl.value && !gndSimDiagError.value)
                                                                        ? (openBlock(), createElementBlock("img", {
                                                                            key: 0,
                                                                            src: gndSimDiagUrl.value,
                                                                            alt: "仿真深度",
                                                                            style: { "width": "100%", "max-height": "76vh", "object-fit": "contain" },
                                                                            onError: _cache[19] || (_cache[19] = ($event) => (gndSimDiagError.value = true))
                                                                        }, null, 40, _hoisted_76))
                                                                        : (openBlock(), createElementBlock("div", _hoisted_77, "该帧无仿真深度（需掩码/地面位姿）"))
                                                                ])
                                                            ]),
                                                            createBaseVNode("figure", _hoisted_78, [
                                                                createBaseVNode("figcaption", null, [
                                                                    createBaseVNode("span", _hoisted_79, "实拍 LiDAR 深度 · " + toDisplayString(shortStem(cur.value.composed || cur.value.stem)), 1)
                                                                ]),
                                                                createBaseVNode("div", _hoisted_80, [
                                                                    (gndDiagUrl.value && !gndDiagError.value)
                                                                        ? (openBlock(), createElementBlock("img", {
                                                                            key: 0,
                                                                            src: gndDiagUrl.value,
                                                                            alt: "实拍 LiDAR 深度",
                                                                            style: { "width": "100%", "max-height": "76vh", "object-fit": "contain" },
                                                                            onError: _cache[20] || (_cache[20] = ($event) => (gndDiagError.value = true))
                                                                        }, null, 40, _hoisted_81))
                                                                        : (openBlock(), createElementBlock("div", _hoisted_82, "该帧 LiDAR 深度不可用（需源片段含标定与同帧 LiDAR）"))
                                                                ])
                                                            ])
                                                        ])
                                                    ]))
                                                    : createCommentVNode("v-if", true)
                                            ])
                                        ], 2112))
                                        : (openBlock(), createElementBlock(Fragment, { key: 5 }, [
                                                createCommentVNode(" ==================== TAB 4: 任务配置快照 ==================== "),
                                                createBaseVNode("section", _hoisted_91, [
                                                    _cache[57] || (_cache[57] = createBaseVNode("h2", null, "任务版本与配置快照", -1)),
                                                    createBaseVNode("div", _hoisted_92, [
                                                        createBaseVNode("div", _hoisted_93, [
                                                            _cache[49] || (_cache[49] = createBaseVNode("span", null, "任务 ID", -1)),
                                                            createBaseVNode("b", _hoisted_94, toDisplayString(job.value), 1)
                                                        ]),
                                                        createBaseVNode("div", _hoisted_95, [
                                                            _cache[50] || (_cache[50] = createBaseVNode("span", null, "所属模块", -1)),
                                                            createBaseVNode("b", null, toDisplayString(moduleType.value), 1)
                                                        ]),
                                                        createBaseVNode("div", _hoisted_96, [
                                                            _cache[51] || (_cache[51] = createBaseVNode("span", null, "算法/渲染器版本", -1)),
                                                            createBaseVNode("b", _hoisted_97, toDisplayString(detail.value.version || detail.value.renderer || "—"), 1)
                                                        ]),
                                                        createBaseVNode("div", _hoisted_98, [
                                                            _cache[52] || (_cache[52] = createBaseVNode("span", null, "数据集模板", -1)),
                                                            createBaseVNode("b", null, toDisplayString(detail.value.dataset || "—"), 1)
                                                        ]),
                                                        createBaseVNode("div", _hoisted_99, [
                                                            _cache[53] || (_cache[53] = createBaseVNode("span", null, "国家/地区", -1)),
                                                            createBaseVNode("b", null, toDisplayString(detail.value.country || "—"), 1)
                                                        ]),
                                                        createBaseVNode("div", _hoisted_100, [
                                                            _cache[54] || (_cache[54] = createBaseVNode("span", null, "自动质检通过率", -1)),
                                                            createBaseVNode("b", _hoisted_101, toDisplayString(detail.value.auto_qc_rate != null ? `${(detail.value.auto_qc_rate * 100).toFixed(1)}%` : "—"), 1)
                                                        ]),
                                                        createBaseVNode("div", _hoisted_102, [
                                                            _cache[55] || (_cache[55] = createBaseVNode("span", null, "产出目录", -1)),
                                                            createBaseVNode("b", _hoisted_103, toDisplayString(dir.value), 1)
                                                        ]),
                                                        createBaseVNode("div", _hoisted_104, [
                                                            _cache[56] || (_cache[56] = createBaseVNode("span", null, "源数据路径", -1)),
                                                            createBaseVNode("b", _hoisted_105, toDisplayString(detail.value.source_root || detail.value.source_path || "—"), 1)
                                                        ])
                                                    ])
                                                ])
                                            ], 2112)),
                                createCommentVNode(" 统一播放器传输控制条 (§7.1: 播放/循环/倍速fps/进度滑块/跳帧/缩放/全屏) "),
                                createBaseVNode("div", _hoisted_106, [
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm secondary",
                                        onClick: togglePlay
                                    }, [
                                        createVNode(_sfc_main$1, {
                                            name: playing.value ? 'pause' : 'play',
                                            size: 13
                                        }, null, 8, ["name"]),
                                        createBaseVNode("span", null, toDisplayString(playing.value ? "暂停" : "连续播放"), 1)
                                    ]),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm ghost",
                                        disabled: index.value <= 0,
                                        onClick: _cache[21] || (_cache[21] = ($event) => (go(-1)))
                                    }, "◀", 8, _hoisted_107),
                                    createBaseVNode("span", _hoisted_108, toDisplayString(index.value + 1) + " / " + toDisplayString(total.value), 1),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm ghost",
                                        disabled: index.value >= total.value - 1,
                                        onClick: _cache[22] || (_cache[22] = ($event) => (go(1)))
                                    }, "▶", 8, _hoisted_109),
                                    createBaseVNode("input", {
                                        type: "range",
                                        class: "scrubber",
                                        min: "0",
                                        max: Math.max(0, total.value - 1),
                                        value: index.value,
                                        onInput: _cache[23] || (_cache[23] = ($event) => { index.value = Number($event.target.value); jumpInput.value = String(index.value + 1); scrollThumbIntoView(index.value); })
                                    }, null, 40, _hoisted_110),
                                    createBaseVNode("div", _hoisted_111, [
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[24] || (_cache[24] = ($event) => ((jumpInput).value = $event)),
                                            type: "number",
                                            min: "1",
                                            max: total.value,
                                            style: { "width": "64px", "height": "28px", "padding": "0 6px", "text-align": "center" },
                                            class: "mono",
                                            onKeydown: withKeys(withModifiers(jumpToFrame, ["prevent"]), ["enter"])
                                        }, null, 40, _hoisted_112), [
                                            [vModelText, jumpInput.value]
                                        ]),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: "btn sm ghost",
                                            onClick: jumpToFrame
                                        }, "跳帧")
                                    ]),
                                    withDirectives(createBaseVNode("select", {
                                        "onUpdate:modelValue": _cache[25] || (_cache[25] = ($event) => ((fps).value = $event)),
                                        style: { "height": "30px", "padding": "0 8px", "font-size": "12px" },
                                        title: "连续播放帧率"
                                    }, [...(_cache[58] || (_cache[58] = [
                                            createBaseVNode("option", { value: 2 }, "2 fps", -1),
                                            createBaseVNode("option", { value: 6 }, "6 fps", -1),
                                            createBaseVNode("option", { value: 10 }, "10 fps", -1),
                                            createBaseVNode("option", { value: 15 }, "15 fps", -1)
                                        ]))], 512), [
                                        [
                                            vModelSelect,
                                            fps.value,
                                            void 0,
                                            { number: true }
                                        ]
                                    ]),
                                    createBaseVNode("label", _hoisted_113, [
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[26] || (_cache[26] = ($event) => ((loopPlay).value = $event)),
                                            type: "checkbox"
                                        }, null, 512), [
                                            [vModelCheckbox, loopPlay.value]
                                        ]),
                                        _cache[59] || (_cache[59] = createTextVNode(" 循环 ", -1))
                                    ]),
                                    createBaseVNode("label", _hoisted_114, [
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[27] || (_cache[27] = ($event) => ((onlyAnomaly).value = $event)),
                                            type: "checkbox",
                                            disabled: !anomalyTotal.value
                                        }, null, 8, _hoisted_115), [
                                            [vModelCheckbox, onlyAnomaly.value]
                                        ]),
                                        createTextVNode(" 只看异常 (" + toDisplayString(anomalyTotal.value) + ") ", 1)
                                    ]),
                                    createBaseVNode("div", _hoisted_116, [
                                        _cache[60] || (_cache[60] = createBaseVNode("span", {
                                            class: "muted",
                                            style: { "font-size": "11px" }
                                        }, "双击图像放大/复位，放大后拖动平移", -1)),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: "btn sm ghost",
                                            onClick: _cache[28] || (_cache[28] = ($event) => (zoomBy(1 / 1.25)))
                                        }, "−"),
                                        createBaseVNode("span", _hoisted_117, toDisplayString(Math.round(zoom.value * 100)) + "%", 1),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: "btn sm ghost",
                                            onClick: _cache[29] || (_cache[29] = ($event) => (zoomBy(1.25)))
                                        }, "+"),
                                        (zoom.value > 1)
                                            ? (openBlock(), createElementBlock("button", {
                                                key: 0,
                                                type: "button",
                                                class: "btn sm ghost",
                                                onClick: resetView
                                            }, "复位"))
                                            : createCommentVNode("v-if", true),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: "btn sm ghost",
                                            title: "全屏查看 (F)",
                                            onClick: toggleFullscreen
                                        }, [
                                            createVNode(_sfc_main$1, {
                                                name: "fullscreen",
                                                size: 14
                                            }),
                                            createTextVNode(" " + toDisplayString(isFullscreen.value ? "退出全屏" : "全屏"), 1)
                                        ])
                                    ])
                                ]),
                                createCommentVNode(" 虚拟化低清缩略图胶片条（仅挂载可视窗口 ~26 个节点 + max=240 缩略图！） "),
                                createBaseVNode("div", {
                                    ref_key: "stripEl",
                                    ref: stripEl,
                                    class: "filmstrip-viewport",
                                    onScrollPassive: onStripScroll
                                }, [
                                    createBaseVNode("div", {
                                        class: "filmstrip-spacer",
                                        style: normalizeStyle({ width: Math.max(100, items.value.length * THUMB_STEP + 16) + 'px' })
                                    }, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(virtualThumbs.value, (vt) => {
                                            return (openBlock(), createElementBlock("button", {
                                                key: vt.item.stem,
                                                type: "button",
                                                class: normalizeClass(["film-thumb", { active: vt.idx === index.value, anomaly: isAnomaly(vt.item) }]),
                                                style: normalizeStyle({ left: vt.left + 'px' }),
                                                title: `#${vt.idx + 1} · ${vt.item.stem}`,
                                                onClick: ($event) => { index.value = vt.idx; jumpInput.value = String(vt.idx + 1); }
                                            }, [
                                                createVNode(_sfc_main$2, {
                                                    src: thumbUrl(vt.item),
                                                    label: String(vt.idx + 1),
                                                    fit: "cover"
                                                }, null, 8, ["src", "label"]),
                                                createBaseVNode("span", _hoisted_119, toDisplayString(vt.idx + 1), 1)
                                            ], 14, _hoisted_118));
                                        }), 128))
                                    ], 4)
                                ], 544)
                            ], 64))
                            : createCommentVNode("v-if", true)
            ], 2));
        };
    }
});

export { _sfc_main as default };
