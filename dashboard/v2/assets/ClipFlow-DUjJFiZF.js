import { d as defineComponent, a as useRoute, r as ref, u as useRouter, w as watch, k as onMounted, l as onUnmounted, C as resolveComponent, o as openBlock, c as createElementBlock, b as createBaseVNode, q as withDirectives, v as vModelSelect, F as Fragment, p as renderList, t as toDisplayString, s as vModelText, n as normalizeClass, y as vModelCheckbox, D as createTextVNode, f as createCommentVNode, B as withModifiers, H as withKeys, E as normalizeStyle, g as createBlock, z as withCtx, I as vShow, i as computed, T as nextTick } from './index-BZ90nTIs.js';

const _hoisted_1 = { class: "panel clip-search-panel" };
const _hoisted_2 = { class: "bar clip-search-top" };
const _hoisted_3 = ["value"];
const _hoisted_4 = {
    key: 0,
    style: { "display": "grid", "gap": "8px" }
};
const _hoisted_5 = { class: "bar" };
const _hoisted_6 = {
    class: "muted",
    style: { "display": "inline-flex", "align-items": "center", "gap": "4px" }
};
const _hoisted_7 = {
    class: "muted",
    style: { "display": "inline-flex", "align-items": "center", "gap": "4px" },
    title: "每 N 帧取 1 帧；1 = 全收/default 0.5s sampling"
};
const _hoisted_8 = ["disabled"];
const _hoisted_9 = {
    key: 0,
    class: "bar",
    style: { "margin-top": "-2px" }
};
const _hoisted_10 = { class: "muted" };
const _hoisted_11 = { class: "muted" };
const _hoisted_12 = { class: "muted" };
const _hoisted_13 = ["title"];
const _hoisted_14 = {
    key: 1,
    class: "bar",
    style: { "margin-top": "10px" }
};
const _hoisted_15 = {
    class: "muted",
    style: { "display": "inline-flex", "align-items": "center", "gap": "4px" },
    title: "每 N 帧取 1 帧；1 = 全帧"
};
const _hoisted_16 = ["disabled"];
const _hoisted_17 = {
    class: "clip-filter-section",
    "aria-label": "标签筛选"
};
const _hoisted_18 = { class: "clip-filter-heading" };
const _hoisted_19 = ["aria-expanded"];
const _hoisted_20 = { "aria-hidden": "true" };
const _hoisted_21 = { class: "clip-filter-grid" };
const _hoisted_22 = { class: "filter-label" };
const _hoisted_23 = ["aria-expanded", "onClick"];
const _hoisted_24 = { key: 0 };
const _hoisted_25 = {
    key: 0,
    class: "filter-menu"
};
const _hoisted_26 = { class: "filter-menu-head" };
const _hoisted_27 = ["placeholder"];
const _hoisted_28 = ["onClick"];
const _hoisted_29 = ["onClick"];
const _hoisted_30 = { class: "filter-tick" };
const _hoisted_31 = {
    key: 0,
    class: "filter-empty muted"
};
const _hoisted_32 = {
    key: 0,
    class: "clip-selected"
};
const _hoisted_33 = { class: "muted" };
const _hoisted_34 = ["onClick"];
const _hoisted_35 = { class: "clip-advanced" };
const _hoisted_36 = ["value"];
const _hoisted_37 = ["value"];
const _hoisted_38 = ["value"];
const _hoisted_39 = ["value"];
const _hoisted_40 = {
    key: 0,
    class: "muted"
};
const _hoisted_41 = {
    key: 0,
    role: "alert"
};
const _hoisted_42 = { class: "bar" };
const _hoisted_43 = {
    key: 0,
    class: "muted"
};
const _hoisted_44 = ["disabled"];
const _hoisted_45 = ["disabled"];
const _hoisted_46 = ["disabled"];
const _hoisted_47 = ["disabled"];
const _hoisted_48 = {
    key: 6,
    class: "muted"
};
const _hoisted_49 = {
    key: 7,
    class: "muted"
};
const _hoisted_50 = ["disabled"];
const _hoisted_51 = ["disabled"];
const _hoisted_52 = {
    key: 1,
    class: "panel"
};
const _hoisted_53 = { class: "cards" };
const _hoisted_54 = ["onClick"];
const _hoisted_55 = { class: "bar" };
const _hoisted_56 = ["aria-label", "checked", "onChange"];
const _hoisted_57 = { class: "muted" };
const _hoisted_58 = ["title"];
const _hoisted_59 = ["src"];
const _hoisted_60 = ["title"];
const _hoisted_61 = { class: "muted" };
const _hoisted_62 = {
    key: 0,
    style: { "color": "var(--warning,#e9ac55)" }
};
const _hoisted_63 = {
    key: 1,
    style: { "color": "var(--warning,#e9ac55)" }
};
const _hoisted_64 = {
    class: "panel review",
    role: "dialog",
    "aria-label": "片段复核"
};
const _hoisted_65 = { class: "bar" };
const _hoisted_66 = ["title"];
const _hoisted_67 = ["disabled"];
const _hoisted_68 = ["disabled"];
const _hoisted_69 = { class: "clip-review-nav prev" };
const _hoisted_70 = ["disabled"];
const _hoisted_71 = {
    key: 0,
    class: "muted clip-review-position"
};
const _hoisted_72 = ["disabled"];
const _hoisted_73 = {
    key: 0,
    class: "preview-status"
};
const _hoisted_74 = ["viewBox"];
const _hoisted_75 = ["points", "fill", "stroke", "stroke-width"];
const _hoisted_76 = ["x", "y", "width", "height", "stroke-dasharray", "stroke", "stroke-width"];
const _hoisted_77 = ["x", "y", "width", "height", "fill"];
const _hoisted_78 = ["x", "y", "font-size"];
const _hoisted_79 = { class: "bar" };
const _hoisted_80 = ["disabled"];
const _hoisted_81 = { style: { "display": "inline-flex", "align-items": "center", "gap": "5px", "font-size": "12px", "cursor": "pointer" } };
const _hoisted_82 = {
    key: 0,
    style: { "display": "inline-flex", "align-items": "center", "gap": "5px", "font-size": "12px", "cursor": "pointer" }
};
const _hoisted_83 = ["max"];
const _hoisted_84 = {
    key: 0,
    class: "bar",
    style: { "font-size": "12px", "margin-top": "4px" }
};
const _hoisted_85 = {
    key: 0,
    class: "muted"
};
const _hoisted_86 = {
    key: 1,
    role: "alert"
};
const _hoisted_87 = { class: "bar" };
const _hoisted_88 = ["disabled", "onClick"];
const _hoisted_89 = {
    key: 2,
    class: "panel"
};
const _hoisted_90 = ["title"];
const _hoisted_91 = {
    key: 0,
    class: "muted"
};
const _hoisted_92 = {
    key: 1,
    class: "muted"
};
const _hoisted_93 = ["disabled", "onClick"];
const _hoisted_94 = { class: "bar" };
const _hoisted_95 = ["disabled"];
const _hoisted_96 = ["disabled"];
const _hoisted_97 = {
    key: 3,
    class: "facets"
};
const _sfc_main = defineComponent({
    __name: 'ClipFlow',
    emits: ["pool", "project"],
    setup(__props, { emit: __emit }) {
        const emit = __emit;
        const labels = { PENDING: "待判定", REVIEW: "待复核", APPROVED: "人工通过", AUTO_PASS: "自动通过", REJECTED: "已驳回", failed: "判定失败", running: "判定中", queued: "排队中", qc_passed: "质检通过", rendered: "已渲染", no_output: "未产出", unverified: "待核验", done: "已完成", verify_dimension: "维度复核" };
        const dims = { time: "时段", weather: "天气", scene: "场景", objects: "交通参与者", static_obstacles: "静态障碍物", events: "事件", traffic_sign: "交通标志", road_shape: "道路形态", road_surface: "路面", junction: "路口" };
        const route = useRoute();
        const quality = ref(String(route.query.quality || ""));
        const qualityNames = { verified: "已验证", weak: "弱证据", none: "无", confident: "校准高置信", pending: "待确认", conflict: "互斥冲突", unknown: "未知" };
        const router = useRouter();
        const job = ref(String(route.query.job || ""));
        const project = ref(String(route.query.project || "")), dim = ref(String(route.query.dim || "time")), status = ref(""), q = ref("");
        const tagFilters = ref(route.query.val && dims[String(route.query.dim)] ? [{ dim: String(route.query.dim), val: String(route.query.val) }] : []);
        const dimensionOptions = ref({});
        const openFilter = ref("");
        const filterSearch = ref("");
        const tagFilterOpen = ref(false);
        let distributionRequest;
        let distributionProject = "";
        let distributionAt = 0;
        async function loadDimensions(p, force = false) {
            if (!p || (!force && distributionProject === p && Date.now() - distributionAt < 30000))
                return;
            distributionRequest?.abort();
            const request = distributionRequest = new AbortController();
            if (distributionProject !== p)
                dimensionOptions.value = {};
            distributionProject = p;
            distributionAt = Date.now();
            try {
                const result = await (await fetch("/api/clip-flow?" + new URLSearchParams({ all_dims: "1", scope: scope.value, project: p }), { signal: request.signal })).json();
                if (result.ok && !request.signal.aborted)
                    dimensionOptions.value = result.dimensions || {};
            }
            catch {
                if (!request.signal.aborted)
                    distributionAt = 0;
            }
        }
        function selectedTags(key) { return tagFilters.value.filter(f => f.dim === key).map(f => f.val); }
        function filterValues(key) { const keyword = filterSearch.value.trim().toLowerCase(); return (dimensionOptions.value[key] || []).filter(x => !keyword || x.val.toLowerCase().includes(keyword)); }
        function showFilter(key) { openFilter.value = openFilter.value === key ? "" : key; filterSearch.value = ""; if (openFilter.value)
            void loadDimensions(project.value); }
        function closeFilter() { openFilter.value = ""; filterSearch.value = ""; }
        function clearDimension(key) { tagFilters.value = tagFilters.value.filter(f => f.dim !== key); selected.value = {}; load(); }
        function cardTags(x) { const tags = x.accepted_tags || x.tags; return [...new Set([...(tags.time || []), ...(tags.weather || []), ...tagFilters.value.flatMap(f => tags[f.dim] || []), ...(tags[dim.value] || [])])].join(" · "); }
        const scope = ref(["accepted", "verified", "review"].includes(String(route.query.scope)) ? String(route.query.scope) : "accepted"), verifyDim = ref("scene"), verifyValues = ref(""), verifyFrames = ref(""), verifyNote = ref("");
        const page = ref(1), data = ref(null), selected = ref({});
        const detail = ref(null), frame = ref(0), note = ref(""), error = ref(""), busy = ref(false), loading = ref(false);
        const switchingClip = ref(false);
        const clipIndex = computed(() => (data.value?.items || []).findIndex((item) => item.id === detail.value?.id));
        const pageSize = computed(() => Number(data.value?.page_size) || 15);
        const clipPosition = computed(() => clipIndex.value < 0 ? 0 : (page.value - 1) * pageSize.value + clipIndex.value + 1);
        const canPreviousClip = computed(() => clipPosition.value > 1);
        const canNextClip = computed(() => clipPosition.value > 0 && clipPosition.value < (data.value?.total || 0));
        function dimensionValue(k) {
            const ev = detail.value?.evidence;
            const confirmed = ev?.confirmed?.[k] || [];
            const weak = ev?.weak_tags?.[k] || [];
            const labels = [...new Set([...confirmed, ...weak])];
            if (labels.length)
                return labels.join(" · ");
            if (ev?.manual?.[k])
                return "无（已人工核验）";
            if (!ev?.context && ["weather", "scene", "road_shape", "road_surface", "junction"].includes(k))
                return "待判定";
            return (ev?.pending?.[k]?.length || Object.keys(ev?.weak_tags?.[k] || {}).length) ? "待确认" : "无";
        }
        function dimensionCandidates(k) {
            const q = detail.value?.evidence?.quality?.[k];
            return (q?.pending || []).join(" · ");
        }
        const playing = ref(false), playSpeed = ref(6), buffering = ref(false), bufferDone = ref(0);
        const showBoxes = ref(true), showProjections = ref(false), clipBoxes = ref({});
        const displayedFrame = ref(-1), previewError = ref(""), previewAspect = ref(16 / 9);
        const playerCanvas = ref(null);
        const currentFrameMeta = computed(() => clipBoxes.value[String(displayedFrame.value)] || { width: 0, height: 0, boxes: [] });
        const frameGeometryMatches = computed(() => {
            const meta = currentFrameMeta.value;
            return meta.width > 0 && meta.height > 0 && Math.abs(meta.width / meta.height / previewAspect.value - 1) < .02;
        });
        const currentFrameBoxes = computed(() => frameGeometryMatches.value
            ? (currentFrameMeta.value.boxes || []).filter((b) => b.source !== "xml_annotation" || showProjections.value)
            : []);
        const currentFrameSummary = computed(() => {
            const m = {};
            for (const b of currentFrameBoxes.value) {
                const k = String(b.label || "obj") + (b.source === "vision_candidate" ? "（候选）" : "");
                m[k] = (m[k] || 0) + 1;
            }
            return Object.entries(m).sort((a, b) => b[1] - a[1]);
        });
        function boxColor(lbl) {
            const l = String(lbl || "").toLowerCase();
            if (l.includes("sign") || l.includes("tsr") || l.includes("标"))
                return "#f59e0b";
            if (l.includes("light") || l.includes("灯"))
                return "#ef4444";
            if (l.includes("person") || l.includes("ped") || l.includes("人"))
                return "#ec4899";
            if (l.includes("car") || l.includes("truck") || l.includes("bus") || l.includes("车"))
                return "#38bdf8";
            return "#22c55e";
        }
        const SOURCE_BADGES = {
            GT: { label: "GT", title: "GT：有标注数据（XML 等）", style: "background:#166534;color:#dcfce7" },
            Lidar: { label: "Lidar", title: "Lidar：有雷达点云，无标注数据", style: "background:#0e7490;color:#e0f2fe" },
            Image: { label: "Image", title: "Image：纯图片数据", style: "background:#475569;color:#e2e8f0" },
        };
        function sourceBadge(kind) {
            return SOURCE_BADGES[kind || ""] || SOURCE_BADGES.Image;
        }
        let playTimer = 0;
        let playToken = 0;
        let previewSession = 0;
        let previewController;
        let prefetching = false;
        const previewCache = new Map();
        const pendingFrames = new Set();
        const ids = computed(() => Object.keys(selected.value));
        const ready = computed(() => ids.value.length > 0 && Object.values(selected.value).every(x => x.simulation_eligible));
        const productionModule = computed(() => String(route.query.production || "").toUpperCase());
        const sensorSelection = computed(() => ["OBJ", "GND"].includes(productionModule.value));
        const sensorReady = computed(() => ids.value.length === 1 && ready.value && Boolean(Object.values(selected.value)[0]?.native_sensor) && (productionModule.value !== "OBJ" || Boolean(Object.values(selected.value)[0]?.has_annotations)));
        let controller, record;
        let timer = 0, debounce = 0;
        const pageCursors = {};
        let cursorFilters = "";
        function image(id, i = -1, play = false) { return "/api/clip-flow/frame?" + new URLSearchParams({ id, frame: String(i), ...(play ? { play: "1" } : {}) }); }
        async function load(n = 1) {
            controller?.abort();
            const current = controller = new AbortController();
            void loadIntake();
            loading.value = true;
            window.clearTimeout(timer);
            try {
                const query = new URLSearchParams({ quality: quality.value, scope: scope.value, job: job.value, project: project.value, dim: dim.value, tag_filters: JSON.stringify(tagFilters.value.map(f => [f.dim, f.val])), status: status.value, q: q.value.trim(), page: String(n) });
                const filters = JSON.stringify([quality.value, scope.value, job.value, project.value, dim.value, tagFilters.value, status.value, q.value.trim()]);
                if (filters !== cursorFilters) {
                    for (const key of Object.keys(pageCursors))
                        delete pageCursors[Number(key)];
                    cursorFilters = filters;
                }
                if (pageCursors[n])
                    query.set("after", pageCursors[n]);
                const r = await fetch("/api/clip-flow?" + query, { signal: current.signal });
                const x = await r.json();
                if (current.signal.aborted)
                    return;
                if (!x.ok)
                    throw new Error(x.error);
                data.value = x;
                project.value = x.project;
                emit("project", x.project);
                page.value = x.page;
                error.value = "";
                void loadDimensions(x.project);
                if (x.items?.length)
                    pageCursors[x.page + 1] = x.items[x.items.length - 1].id;
                if (!document.hidden && (x.syncing || x.jobs.running || x.jobs.queued || intakeJobs.value.some(j => ["queued", "running"].includes(j.state))))
                    timer = window.setTimeout(() => load(page.value), 10000);
            }
            catch (e) {
                if (!current.signal.aborted)
                    error.value = e.message;
            }
            finally {
                if (!current.signal.aborted)
                    loading.value = false;
            }
        }
        const intakeOpen = ref(route.query.intake === "1"), intakePath = ref(""), intakeProject = ref(""), intakeStep = ref(10), intakeJobs = ref([]);
        const intakeEvent = ref(true), intakeSampleEvery = ref(10), intakeWindowSeconds = ref(15), intakeStrideSeconds = ref(7.5);
        const registerOpen = ref(false), nativePath = ref(""), nativeModule = ref("gnd"), nativeProject = ref("原始多传感器片段"), nativeStep = ref(1);
        const lidarOpen = ref(false);
        function toggleEntry(kind) {
            if (kind === "gt") {
                registerOpen.value = !registerOpen.value;
                intakeOpen.value = false;
                lidarOpen.value = false;
            }
            else {
                intakeOpen.value = !intakeOpen.value;
                registerOpen.value = false;
                lidarOpen.value = false;
            }
        }
        async function loadIntake() {
            try {
                const d = await (await fetch("/api/clip-flow/intake")).json();
                if (d.ok)
                    intakeJobs.value = d.jobs;
            }
            catch { }
        }
        async function submitFull() {
            if (!intakePath.value.trim() || !intakeProject.value.trim() || busy.value)
                return;
            busy.value = true;
            try {
                const d = await (await fetch("/api/clip-flow/register_full", { method: "POST", headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ path: intakePath.value.trim(), project: intakeProject.value.trim(), step: Math.max(1, Math.min(100, Number(intakeStep.value) || 1)), event_window: intakeEvent.value, sample_every: Math.max(1, Number(intakeSampleEvery.value) || 10), window_seconds: Number(intakeWindowSeconds.value) || 15, stride_seconds: Number(intakeStrideSeconds.value) || 7.5 }) })).json();
                if (!d.ok)
                    throw new Error(d.error);
                project.value = d.project;
                tagFilters.value = [];
                status.value = "";
                q.value = "";
                selected.value = {};
                intakePath.value = "";
                if (d.frames) {
                    intakeOpen.value = false;
                    await load();
                    await inspect({ id: d.id, n: d.frames, tags: {}, name: "全量数据片段" });
                }
                else {
                    await loadIntake();
                    await load();
                }
            }
            catch (e) {
                error.value = e.message;
            }
            finally {
                busy.value = false;
            }
        }
        async function registerSensor() {
            if (!nativePath.value.trim() || busy.value)
                return;
            busy.value = true;
            try {
                const r = await fetch("/api/clip-flow/register_sensor", { method: "POST", headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ path: nativePath.value.trim(), module: nativeModule.value, project: nativeProject.value.trim(), step: Math.max(1, Math.min(100, Number(nativeStep.value) || 1)) }) });
                const d = await r.json();
                if (!d.ok)
                    throw new Error(d.error);
                registerOpen.value = false;
                project.value = d.project;
                tagFilters.value = [];
                status.value = "";
                q.value = "";
                selected.value = {};
                await load();
                await inspect({ id: d.id, n: d.frames, tags: {}, name: "原始片段" });
            }
            catch (e) {
                error.value = e.message;
            }
            finally {
                busy.value = false;
            }
        }
        async function sensor(module, id = detail.value?.id) {
            if (!id || busy.value)
                return;
            busy.value = true;
            try {
                const result = await (await fetch("/api/clip-flow/sensor?" + new URLSearchParams({ id, module }))).json();
                if (!result.ok)
                    throw new Error(result.error);
                const region = project.value.split(/[_-]/)[0].toUpperCase();
                router.push({ path: "/workbench", query: { module, source: result.path, clip_uid: id, ...(/^[A-Z]{2}$/.test(region) ? { country: region } : {}) } });
            }
            catch (e) {
                error.value = e.message;
                close();
            }
            finally {
                busy.value = false;
            }
        }
        function search() { window.clearTimeout(debounce); debounce = window.setTimeout(() => load(), 300); }
        function reset() { job.value = ""; quality.value = ""; selected.value = {}; tagFilters.value = []; status.value = ""; q.value = ""; closeFilter(); load(); }
        function hasTag(d, v) { return tagFilters.value.some(f => f.dim === d && f.val === v); }
        function toggleTag(d, v) {
            const i = tagFilters.value.findIndex(f => f.dim === d && f.val === v);
            if (!quality.value)
                dim.value = d;
            if (i >= 0)
                tagFilters.value.splice(i, 1);
            else
                tagFilters.value.push({ dim: d, val: v });
            selected.value = {};
            load();
        }
        function removeTag(i) { tagFilters.value.splice(i, 1); selected.value = {}; load(); }
        function clearTagFilters() { tagFilters.value = []; selected.value = {}; closeFilter(); load(); }
        function pick(x) {
            if (selected.value[x.id])
                delete selected.value[x.id];
            else if (sensorSelection.value)
                selected.value = { [x.id]: x };
            else if (ids.value.length < 100)
                selected.value[x.id] = x;
            else
                error.value = "每批最多 100 段";
        }
        async function inspect(x, initial = 0) {
            if (detail.value?.id !== x.id) {
                verifyValues.value = "";
                verifyFrames.value = "";
                verifyNote.value = "";
            }
            stopPlay();
            resetPreview();
            record?.abort();
            const current = record = new AbortController();
            note.value = "";
            frame.value = initial;
            detail.value = { ...x };
            clipBoxes.value = {};
            await nextTick();
            void showFrame(initial);
            try {
                const [d, b] = await Promise.all([
                    fetch("/api/clip-flow?id=" + x.id, { signal: current.signal }).then(r => r.json()),
                    fetch("/api/clip-flow/boxes?id=" + x.id, { signal: current.signal }).then(r => r.json()).catch(() => ({ ok: false, frames: {} })),
                ]);
                if (!d.ok)
                    throw new Error(d.error);
                if (!current.signal.aborted) {
                    detail.value = { ...x, ...d };
                    if (b?.ok && b.frames) {
                        clipBoxes.value = b.frames;
                    }
                }
            }
            catch (e) {
                if (!current.signal.aborted) {
                    error.value = e.message;
                    detail.value = null;
                }
            }
        }
        async function switchClip(direction) {
            if (busy.value || loading.value || switchingClip.value || !detail.value)
                return;
            if (direction < 0 ? !canPreviousClip.value : !canNextClip.value)
                return;
            const previousId = detail.value.id;
            const resume = playing.value;
            switchingClip.value = true;
            try {
                let target = data.value.items[clipIndex.value + direction];
                if (!target) {
                    const targetPage = page.value + direction;
                    await load(targetPage);
                    if (page.value !== targetPage || detail.value?.id !== previousId)
                        return;
                    const items = data.value?.items || [];
                    target = direction > 0 ? items[0] : items[items.length - 1];
                }
                if (!target || detail.value?.id !== previousId)
                    return;
                await inspect(target);
                if (resume && detail.value?.id === target.id)
                    togglePlay();
            }
            finally {
                switchingClip.value = false;
            }
        }
        function stopPlay() {
            playToken++;
            playing.value = false;
            buffering.value = false;
            if (playTimer) {
                window.clearTimeout(playTimer);
                playTimer = 0;
            }
        }
        function resetPreview() {
            previewSession++;
            previewController?.abort();
            previewController = new AbortController();
            previewCache.clear();
            pendingFrames.clear();
            prefetching = false;
            displayedFrame.value = -1;
            if (playerCanvas.value) {
                const canvas = playerCanvas.value;
                canvas.width = 720;
                canvas.height = 405;
            }
            previewAspect.value = 16 / 9;
            previewError.value = "";
            bufferDone.value = 0;
        }
        function drawFrame(index) {
            const im = previewCache.get(index), canvas = playerCanvas.value;
            if (!im || !canvas)
                return false;
            if (canvas.width !== im.naturalWidth || canvas.height !== im.naturalHeight) {
                canvas.width = im.naturalWidth;
                canvas.height = im.naturalHeight;
            }
            const ctx = canvas.getContext("2d", { alpha: false });
            if (!ctx)
                return false;
            ctx.drawImage(im, 0, 0);
            previewAspect.value = canvas.width / canvas.height;
            displayedFrame.value = index;
            previewError.value = "";
            previewCache.delete(index);
            previewCache.set(index, im);
            return true;
        }
        async function decodeFrame(index, blob, session) {
            const url = URL.createObjectURL(blob);
            try {
                const im = new Image();
                im.src = url;
                await im.decode();
                if (session !== previewSession)
                    return;
                previewCache.set(index, im);
                while (previewCache.size > 32) {
                    const oldest = previewCache.keys().next().value;
                    if (oldest === undefined)
                        break;
                    if (oldest === displayedFrame.value) {
                        const current = previewCache.get(oldest);
                        previewCache.delete(oldest);
                        previewCache.set(oldest, current);
                    }
                    else
                        previewCache.delete(oldest);
                }
                bufferDone.value = previewCache.size;
                if (index === frame.value)
                    drawFrame(index);
            }
            finally {
                URL.revokeObjectURL(url);
            }
        }
        async function fetchSingle(index) {
            if (!detail.value || pendingFrames.has(index) || previewCache.has(index))
                return;
            const session = previewSession, signal = previewController?.signal;
            pendingFrames.add(index);
            try {
                const res = await fetch(image(detail.value.id, index, true), { signal });
                if (!res.ok)
                    throw new Error("源帧读取失败");
                await decodeFrame(index, await res.blob(), session);
            }
            catch {
                if (session === previewSession && (index === frame.value || playing.value)) {
                    stopPlay();
                    previewError.value = `第 ${index + 1} 帧读取失败，可切换帧重试`;
                }
            }
            finally {
                if (session === previewSession)
                    pendingFrames.delete(index);
            }
        }
        async function prefetch() {
            if (!detail.value || prefetching)
                return;
            const n = Math.max(1, Number(detail.value.n) || 1), session = previewSession;
            const indices = [];
            for (let offset = 1; offset < Math.min(n, 13) && indices.length < 6; offset++) {
                const index = (frame.value + offset) % n;
                if (!previewCache.has(index) && !pendingFrames.has(index))
                    indices.push(index);
            }
            if (!indices.length)
                return;
            prefetching = true;
            for (const index of indices)
                pendingFrames.add(index);
            try {
                const params = new URLSearchParams({ id: detail.value.id, frames: indices.join(",") });
                const res = await fetch("/api/clip-flow/frames?" + params, { signal: previewController?.signal });
                if (!res.ok)
                    throw new Error("批量预览失败");
                const bytes = await res.arrayBuffer(), view = new DataView(bytes);
                const decodes = [];
                let offset = 0;
                for (const index of indices) {
                    if (offset + 4 > bytes.byteLength)
                        throw new Error("预览包不完整");
                    const size = view.getUint32(offset);
                    offset += 4;
                    if (offset + size > bytes.byteLength)
                        throw new Error("预览包不完整");
                    if (size)
                        decodes.push(decodeFrame(index, new Blob([bytes.slice(offset, offset + size)], { type: "image/jpeg" }), session).catch(() => { }));
                    offset += size;
                }
                await Promise.all(decodes);
            }
            catch {
            }
            finally {
                if (session === previewSession) {
                    for (const index of indices)
                        pendingFrames.delete(index);
                    prefetching = false;
                }
            }
        }
        async function showFrame(index) {
            if (!detail.value)
                return;
            if (!drawFrame(index)) {
                previewError.value = "";
                await fetchSingle(index);
            }
            if (detail.value)
                void prefetch();
        }
        watch(frame, index => { void showFrame(index); });
        function togglePlay() {
            if (!detail.value)
                return;
            if (playing.value || buffering.value) {
                stopPlay();
                return;
            }
            const n = Math.max(1, Number(detail.value.n) || 1);
            if (n <= 1)
                return;
            if (frame.value >= n - 1)
                frame.value = 0;
            const token = ++playToken;
            playing.value = true;
            buffering.value = !drawFrame(frame.value);
            void showFrame(frame.value);
            const tick = () => {
                if (token !== playToken || !detail.value)
                    return;
                const following = displayedFrame.value !== frame.value ? frame.value : (frame.value + 1) % n;
                if (drawFrame(following)) {
                    frame.value = following;
                    buffering.value = false;
                    void prefetch();
                }
                else {
                    buffering.value = true;
                    void fetchSingle(following);
                }
                playTimer = window.setTimeout(tick, buffering.value ? 60 : Math.round(1000 / playSpeed.value));
            };
            playTimer = window.setTimeout(tick, Math.round(1000 / playSpeed.value));
        }
        async function verifyDimension() {
            if (!detail.value)
                return;
            busy.value = true;
            try {
                const x = await (await fetch("/api/clip-flow", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action: "verify_dimension", ids: [detail.value.id], dim: verifyDim.value, values: verifyValues.value.split("、").map(v => v.trim()).filter(Boolean), frames: verifyFrames.value.split(/[,，]/).map(v => Number(v.trim()) - 1), note: verifyNote.value }) })).json();
                if (!x.ok)
                    throw new Error(x.error);
                await inspect(detail.value);
                await load(page.value);
                verifyNote.value = "";
            }
            catch (e) {
                error.value = e.message;
            }
            finally {
                busy.value = false;
            }
        }
        function close() { stopPlay(); resetPreview(); record?.abort(); detail.value = null; }
        async function act(action, keys) {
            if (busy.value)
                return;
            busy.value = true;
            try {
                const d = await (await fetch("/api/clip-flow", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action, ids: keys, note: note.value }) })).json();
                if (!d.ok)
                    throw new Error(d.error);
                close();
                selected.value = {};
                await load(page.value);
            }
            catch (e) {
                error.value = e.message;
                close();
            }
            finally {
                busy.value = false;
            }
        }
        function isTypingTarget(el) {
            const node = el;
            if (!node)
                return false;
            return node.tagName === "INPUT" || node.tagName === "TEXTAREA" || node.tagName === "SELECT" || !!node.isContentEditable;
        }
        function keydown(e) {
            if (e.key === "Escape") {
                close();
                return;
            }
            if (!detail.value || isTypingTarget(e.target))
                return;
            const n = Math.max(1, Number(detail.value.n) || 1);
            if (e.code === "Space" || e.key === " ") {
                e.preventDefault();
                if (n <= 1)
                    return;
                if (buffering.value)
                    stopPlay();
                else
                    void togglePlay();
            }
            else if (e.key === "PageUp" || e.key === "PageDown") {
                e.preventDefault();
                void switchClip(e.key === "PageUp" ? -1 : 1);
            }
            else if (e.key === "ArrowLeft") {
                e.preventDefault();
                stopPlay();
                frame.value = Math.max(0, frame.value - 1);
            }
            else if (e.key === "ArrowRight") {
                e.preventDefault();
                stopPlay();
                frame.value = Math.min(n - 1, frame.value + 1);
            }
        }
        function onVisibilityChange() {
            if (document.hidden) {
                window.clearTimeout(timer);
                stopPlay();
            }
            else
                void load(page.value);
        }
        onMounted(async () => {
            window.addEventListener("keydown", keydown);
            document.addEventListener("visibilitychange", onVisibilityChange);
            await load();
            if (route.query.id) {
                const uid = String(route.query.id);
                const index = Math.max(0, Number(route.query.frame) || 0);
                await inspect({ id: uid, n: index + 1, name: "来源片段", tags: {} }, index);
            }
        });
        onUnmounted(() => { distributionRequest?.abort(); stopPlay(); resetPreview(); document.removeEventListener("visibilitychange", onVisibilityChange); window.removeEventListener("keydown", keydown); controller?.abort(); record?.abort(); window.clearTimeout(timer); window.clearTimeout(debounce); });
        return (_ctx, _cache) => {
            const _component_router_link = resolveComponent("router-link");
            return (openBlock(), createElementBlock("div", {
                class: "flow",
                onClick: closeFilter
            }, [
                createBaseVNode("div", _hoisted_1, [
                    createBaseVNode("div", _hoisted_2, [
                        withDirectives(createBaseVNode("select", {
                            "onUpdate:modelValue": _cache[0] || (_cache[0] = ($event) => ((project).value = $event)),
                            "aria-label": "项目",
                            onChange: reset
                        }, [
                            (openBlock(true), createElementBlock(Fragment, null, renderList(data.value?.projects, (p) => {
                                return (openBlock(), createElementBlock("option", {
                                    key: p.project,
                                    value: p.project
                                }, toDisplayString(p.project), 9, _hoisted_3));
                            }), 128))
                        ], 544), [
                            [vModelSelect, project.value]
                        ]),
                        withDirectives(createBaseVNode("input", {
                            "onUpdate:modelValue": _cache[1] || (_cache[1] = ($event) => ((q).value = $event)),
                            class: "clip-search-input",
                            onFocus: closeFilter,
                            placeholder: "搜索 Clip ID、包名或视频路径",
                            onInput: search
                        }, null, 544), [
                            [vModelText, q.value]
                        ]),
                        createBaseVNode("button", {
                            class: normalizeClass(["btn secondary", { chosen: registerOpen.value }]),
                            title: "有标注的 XML / 标定源数据",
                            onClick: _cache[2] || (_cache[2] = ($event) => (toggleEntry('gt')))
                        }, "新增真值数据", 2),
                        createBaseVNode("button", {
                            class: normalizeClass(["btn secondary", { chosen: intakeOpen.value }]),
                            title: "图片 / 视频 / Lidar 无标注源数据",
                            onClick: _cache[3] || (_cache[3] = ($event) => (toggleEntry('full')))
                        }, "新增全量数据", 2)
                    ]),
                    (intakeOpen.value)
                        ? (openBlock(), createElementBlock("div", _hoisted_4, [
                            createBaseVNode("div", _hoisted_5, [
                                _cache[54] || (_cache[54] = createBaseVNode("strong", null, "新增全量数据", -1)),
                                _cache[55] || (_cache[55] = createBaseVNode("span", { class: "muted" }, "图片/视频或 Lidar 片段，自动识别", -1)),
                                createBaseVNode("label", _hoisted_6, [
                                    withDirectives(createBaseVNode("input", {
                                        type: "checkbox",
                                        "onUpdate:modelValue": _cache[4] || (_cache[4] = ($event) => ((intakeEvent).value = $event))
                                    }, null, 512), [
                                        [vModelCheckbox, intakeEvent.value]
                                    ]),
                                    _cache[51] || (_cache[51] = createTextVNode(" 事件窗口", -1))
                                ]),
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[5] || (_cache[5] = ($event) => ((intakePath).value = $event)),
                                    style: { "flex": "1" },
                                    placeholder: "图片/视频目录，或含相机帧与 Lidar/雷达目录的片段目录"
                                }, null, 512), [
                                    [vModelText, intakePath.value]
                                ]),
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[6] || (_cache[6] = ($event) => ((intakeProject).value = $event)),
                                    placeholder: "项目名称"
                                }, null, 512), [
                                    [vModelText, intakeProject.value]
                                ]),
                                createBaseVNode("label", _hoisted_7, [
                                    (!intakeEvent.value)
                                        ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                            _cache[52] || (_cache[52] = createTextVNode("抽帧 ", -1)),
                                            withDirectives(createBaseVNode("input", {
                                                "onUpdate:modelValue": _cache[7] || (_cache[7] = ($event) => ((intakeStep).value = $event)),
                                                type: "number",
                                                min: "1",
                                                max: "100",
                                                style: { "width": "64px" }
                                            }, null, 512), [
                                                [
                                                    vModelText,
                                                    intakeStep.value,
                                                    void 0,
                                                    { number: true }
                                                ]
                                            ]),
                                            _cache[53] || (_cache[53] = createTextVNode(" 帧取 1", -1))
                                        ], 64))
                                        : (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                                            createTextVNode("事件窗口")
                                        ], 64))
                                ]),
                                createBaseVNode("button", {
                                    class: "btn",
                                    disabled: busy.value || !intakePath.value || !intakeProject.value,
                                    onClick: submitFull
                                }, "入库", 8, _hoisted_8),
                                createBaseVNode("button", {
                                    class: "btn secondary",
                                    onClick: loadIntake
                                }, "刷新任务")
                            ]),
                            (intakeEvent.value)
                                ? (openBlock(), createElementBlock("div", _hoisted_9, [
                                    createBaseVNode("label", _hoisted_10, [
                                        _cache[56] || (_cache[56] = createTextVNode("每 ", -1)),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[8] || (_cache[8] = ($event) => ((intakeSampleEvery).value = $event)),
                                            type: "number",
                                            min: "1",
                                            max: "100",
                                            style: { "width": "56px" }
                                        }, null, 512), [
                                            [
                                                vModelText,
                                                intakeSampleEvery.value,
                                                void 0,
                                                { number: true }
                                            ]
                                        ]),
                                        _cache[57] || (_cache[57] = createTextVNode(" 帧取 1", -1))
                                    ]),
                                    createBaseVNode("label", _hoisted_11, [
                                        _cache[58] || (_cache[58] = createTextVNode("窗口 ", -1)),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[9] || (_cache[9] = ($event) => ((intakeWindowSeconds).value = $event)),
                                            type: "number",
                                            min: "1",
                                            step: "0.5",
                                            style: { "width": "64px" }
                                        }, null, 512), [
                                            [
                                                vModelText,
                                                intakeWindowSeconds.value,
                                                void 0,
                                                { number: true }
                                            ]
                                        ]),
                                        _cache[59] || (_cache[59] = createTextVNode(" 秒", -1))
                                    ]),
                                    createBaseVNode("label", _hoisted_12, [
                                        _cache[60] || (_cache[60] = createTextVNode("步长 ", -1)),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[10] || (_cache[10] = ($event) => ((intakeStrideSeconds).value = $event)),
                                            type: "number",
                                            min: "0.2",
                                            step: "0.5",
                                            style: { "width": "64px" }
                                        }, null, 512), [
                                            [
                                                vModelText,
                                                intakeStrideSeconds.value,
                                                void 0,
                                                { number: true }
                                            ]
                                        ]),
                                        _cache[61] || (_cache[61] = createTextVNode(" 秒", -1))
                                    ]),
                                    _cache[62] || (_cache[62] = createBaseVNode("small", { class: "muted" }, "事件窗口：10抽1 + 15秒窗口 + 7.5秒步长 = 50%重叠", -1))
                                ]))
                                : createCommentVNode("v-if", true),
                            (openBlock(true), createElementBlock(Fragment, null, renderList(intakeJobs.value, (j) => {
                                return (openBlock(), createElementBlock("div", {
                                    key: j.id,
                                    class: "bar"
                                }, [
                                    createBaseVNode("strong", null, toDisplayString(j.project), 1),
                                    createBaseVNode("span", null, toDisplayString(labels[j.state] || j.state), 1),
                                    createBaseVNode("small", null, toDisplayString(j.files || 0) + " 个源文件 · " + toDisplayString(j.frames || 0) + " 帧", 1),
                                    createBaseVNode("small", {
                                        title: j.current
                                    }, toDisplayString(j.error), 9, _hoisted_13)
                                ]));
                            }), 128))
                        ]))
                        : createCommentVNode("v-if", true),
                    (registerOpen.value)
                        ? (openBlock(), createElementBlock("div", _hoisted_14, [
                            _cache[66] || (_cache[66] = createBaseVNode("strong", null, "新增真值数据", -1)),
                            withDirectives(createBaseVNode("input", {
                                "onUpdate:modelValue": _cache[11] || (_cache[11] = ($event) => ((nativePath).value = $event)),
                                placeholder: "原始片段完整目录",
                                style: { "flex": "1" }
                            }, null, 512), [
                                [vModelText, nativePath.value]
                            ]),
                            withDirectives(createBaseVNode("input", {
                                "onUpdate:modelValue": _cache[12] || (_cache[12] = ($event) => ((nativeProject).value = $event)),
                                placeholder: "项目名称"
                            }, null, 512), [
                                [vModelText, nativeProject.value]
                            ]),
                            withDirectives(createBaseVNode("select", {
                                "onUpdate:modelValue": _cache[13] || (_cache[13] = ($event) => ((nativeModule).value = $event))
                            }, [...(_cache[63] || (_cache[63] = [
                                    createBaseVNode("option", { value: "gnd" }, "GND", -1),
                                    createBaseVNode("option", { value: "obj" }, "OBJ", -1)
                                ]))], 512), [
                                [vModelSelect, nativeModule.value]
                            ]),
                            createBaseVNode("label", _hoisted_15, [
                                _cache[64] || (_cache[64] = createTextVNode("抽帧 ", -1)),
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[14] || (_cache[14] = ($event) => ((nativeStep).value = $event)),
                                    type: "number",
                                    min: "1",
                                    max: "100",
                                    style: { "width": "64px" }
                                }, null, 512), [
                                    [
                                        vModelText,
                                        nativeStep.value,
                                        void 0,
                                        { number: true }
                                    ]
                                ]),
                                _cache[65] || (_cache[65] = createTextVNode(" 帧取 1（1=全帧）", -1))
                            ]),
                            createBaseVNode("button", {
                                class: "btn",
                                disabled: busy.value || !nativePath.value.trim(),
                                onClick: registerSensor
                            }, "校验并登记", 8, _hoisted_16)
                        ]))
                        : createCommentVNode("v-if", true),
                    createBaseVNode("section", _hoisted_17, [
                        createBaseVNode("div", _hoisted_18, [
                            createBaseVNode("button", {
                                class: "btn secondary",
                                "aria-expanded": tagFilterOpen.value,
                                onClick: _cache[15] || (_cache[15] = withModifiers(($event) => (tagFilterOpen.value = !tagFilterOpen.value), ["stop"]))
                            }, [
                                createTextVNode(toDisplayString(tagFilterOpen.value ? '收起' : '展开') + " ", 1),
                                createBaseVNode("span", _hoisted_20, toDisplayString(tagFilterOpen.value ? '▴' : '▾'), 1)
                            ], 8, _hoisted_19),
                            _cache[67] || (_cache[67] = createBaseVNode("strong", null, "标签筛选", -1)),
                            _cache[68] || (_cache[68] = createBaseVNode("small", { class: "muted" }, "跨维度同时满足 · 同维度任选其一", -1))
                        ]),
                        (tagFilterOpen.value)
                            ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                createBaseVNode("div", _hoisted_21, [
                                    (openBlock(), createElementBlock(Fragment, null, renderList(dims, (label, key) => {
                                        return createBaseVNode("div", {
                                            key: key,
                                            class: "filter-control",
                                            onClick: _cache[17] || (_cache[17] = withModifiers(() => { }, ["stop"])),
                                            onKeydown: withKeys(closeFilter, ["esc"])
                                        }, [
                                            createBaseVNode("span", _hoisted_22, toDisplayString(label), 1),
                                            createBaseVNode("button", {
                                                class: normalizeClass(["filter-select", { active: selectedTags(key).length, open: openFilter.value === key }]),
                                                "aria-expanded": openFilter.value === key,
                                                onClick: ($event) => (showFilter(key))
                                            }, [
                                                createBaseVNode("span", null, toDisplayString(selectedTags(key).join('、') || '全部'), 1),
                                                (selectedTags(key).length > 1)
                                                    ? (openBlock(), createElementBlock("small", _hoisted_24, toDisplayString(selectedTags(key).length), 1))
                                                    : createCommentVNode("v-if", true),
                                                _cache[69] || (_cache[69] = createBaseVNode("span", { class: "filter-chevron" }, "▾", -1))
                                            ], 10, _hoisted_23),
                                            (openFilter.value === key)
                                                ? (openBlock(), createElementBlock("div", _hoisted_25, [
                                                    createBaseVNode("div", _hoisted_26, [
                                                        withDirectives(createBaseVNode("input", {
                                                            "onUpdate:modelValue": _cache[16] || (_cache[16] = ($event) => ((filterSearch).value = $event)),
                                                            placeholder: '搜索' + label + '标签'
                                                        }, null, 8, _hoisted_27), [
                                                            [vModelText, filterSearch.value]
                                                        ]),
                                                        createBaseVNode("button", {
                                                            class: "filter-clear",
                                                            onClick: ($event) => (clearDimension(key))
                                                        }, "清除", 8, _hoisted_28)
                                                    ]),
                                                    (openBlock(true), createElementBlock(Fragment, null, renderList(filterValues(key), (f) => {
                                                        return (openBlock(), createElementBlock("button", {
                                                            key: f.val,
                                                            class: normalizeClass(["filter-option", { active: hasTag(key, f.val) }]),
                                                            onClick: ($event) => (toggleTag(key, f.val))
                                                        }, [
                                                            createBaseVNode("span", _hoisted_30, toDisplayString(hasTag(key, f.val) ? '✓' : ''), 1),
                                                            createBaseVNode("span", null, toDisplayString(f.val), 1),
                                                            createBaseVNode("small", null, toDisplayString(f.n.toLocaleString()), 1)
                                                        ], 10, _hoisted_29));
                                                    }), 128)),
                                                    (!filterValues(key).length)
                                                        ? (openBlock(), createElementBlock("small", _hoisted_31, "暂无匹配标签"))
                                                        : createCommentVNode("v-if", true)
                                                ]))
                                                : createCommentVNode("v-if", true)
                                        ], 32);
                                    }), 64))
                                ]),
                                (tagFilters.value.length)
                                    ? (openBlock(), createElementBlock("div", _hoisted_32, [
                                        createBaseVNode("span", _hoisted_33, "已选 " + toDisplayString(tagFilters.value.length) + " 项", 1),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(tagFilters.value, (f, i) => {
                                            return (openBlock(), createElementBlock("button", {
                                                key: f.dim + '|' + f.val,
                                                class: "filter-chip",
                                                onClick: withModifiers(($event) => (removeTag(i)), ["stop"])
                                            }, [
                                                createTextVNode(toDisplayString(dims[f.dim]) + " · " + toDisplayString(f.val) + " ", 1),
                                                _cache[70] || (_cache[70] = createBaseVNode("span", { "aria-label": "移除" }, "×", -1))
                                            ], 8, _hoisted_34));
                                        }), 128)),
                                        createBaseVNode("button", {
                                            class: "filter-clear",
                                            onClick: withModifiers(clearTagFilters, ["stop"])
                                        }, "清除全部")
                                    ]))
                                    : createCommentVNode("v-if", true),
                                createBaseVNode("div", _hoisted_35, [
                                    createBaseVNode("label", null, [
                                        _cache[72] || (_cache[72] = createTextVNode("标签来源", -1)),
                                        withDirectives(createBaseVNode("select", {
                                            "onUpdate:modelValue": _cache[18] || (_cache[18] = ($event) => ((scope).value = $event)),
                                            onChange: _cache[19] || (_cache[19] = ($event) => { selected.value = {}; loadDimensions(project.value, true); load(); })
                                        }, [...(_cache[71] || (_cache[71] = [
                                                createBaseVNode("option", { value: "accepted" }, "正式标签（含弱证据）", -1),
                                                createBaseVNode("option", { value: "verified" }, "仅已验证", -1),
                                                createBaseVNode("option", { value: "review" }, "含模型候选", -1)
                                            ]))], 544), [
                                            [vModelSelect, scope.value]
                                        ])
                                    ]),
                                    createBaseVNode("label", null, [
                                        _cache[74] || (_cache[74] = createTextVNode("审核状态", -1)),
                                        withDirectives(createBaseVNode("select", {
                                            "onUpdate:modelValue": _cache[20] || (_cache[20] = ($event) => ((status).value = $event)),
                                            onChange: _cache[21] || (_cache[21] = ($event) => (load()))
                                        }, [
                                            _cache[73] || (_cache[73] = createBaseVNode("option", { value: "" }, "全部", -1)),
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(data.value?.statuses, (count, key) => {
                                                return (openBlock(), createElementBlock("option", {
                                                    key: key,
                                                    value: key
                                                }, toDisplayString(labels[key] || key) + " · " + toDisplayString(count), 9, _hoisted_36));
                                            }), 128))
                                        ], 544), [
                                            [vModelSelect, status.value]
                                        ])
                                    ]),
                                    createBaseVNode("label", null, [
                                        _cache[76] || (_cache[76] = createTextVNode("判定任务", -1)),
                                        withDirectives(createBaseVNode("select", {
                                            "onUpdate:modelValue": _cache[22] || (_cache[22] = ($event) => ((job).value = $event)),
                                            onChange: _cache[23] || (_cache[23] = ($event) => (load()))
                                        }, [
                                            _cache[75] || (_cache[75] = createBaseVNode("option", { value: "" }, "全部", -1)),
                                            (openBlock(), createElementBlock(Fragment, null, renderList(['queued', 'running', 'failed', 'done'], (state) => {
                                                return createBaseVNode("option", {
                                                    key: state,
                                                    value: state
                                                }, toDisplayString(labels[state] || '已判定') + " " + toDisplayString(data.value?.jobs?.[state] || 0), 9, _hoisted_37);
                                            }), 64))
                                        ], 544), [
                                            [vModelSelect, job.value]
                                        ])
                                    ]),
                                    createBaseVNode("label", null, [
                                        _cache[77] || (_cache[77] = createTextVNode("质量维度", -1)),
                                        withDirectives(createBaseVNode("select", {
                                            "onUpdate:modelValue": _cache[24] || (_cache[24] = ($event) => ((dim).value = $event)),
                                            onChange: _cache[25] || (_cache[25] = ($event) => (load()))
                                        }, [
                                            (openBlock(), createElementBlock(Fragment, null, renderList(dims, (label, key) => {
                                                return createBaseVNode("option", {
                                                    key: key,
                                                    value: key
                                                }, toDisplayString(label), 9, _hoisted_38);
                                            }), 64))
                                        ], 544), [
                                            [vModelSelect, dim.value]
                                        ])
                                    ]),
                                    createBaseVNode("label", null, [
                                        _cache[79] || (_cache[79] = createTextVNode("标签质量", -1)),
                                        withDirectives(createBaseVNode("select", {
                                            "onUpdate:modelValue": _cache[26] || (_cache[26] = ($event) => ((quality).value = $event)),
                                            onChange: _cache[27] || (_cache[27] = ($event) => (load()))
                                        }, [
                                            _cache[78] || (_cache[78] = createBaseVNode("option", { value: "" }, "全部", -1)),
                                            (openBlock(), createElementBlock(Fragment, null, renderList(qualityNames, (name, key) => {
                                                return createBaseVNode("option", {
                                                    key: key,
                                                    value: key
                                                }, toDisplayString(name) + " " + toDisplayString(data.value?.quality?.[key] || 0), 9, _hoisted_39);
                                            }), 64))
                                        ], 544), [
                                            [vModelSelect, quality.value]
                                        ])
                                    ]),
                                    (data.value)
                                        ? (openBlock(), createElementBlock("small", _hoisted_40, "扫描完成 " + toDisplayString(data.value.evidence_status?.detection?.done || 0) + " · 排队 " + toDisplayString(data.value.evidence_status?.detection?.queued || 0) + " · 失败 " + toDisplayString(data.value.evidence_status?.detection?.failed || 0), 1))
                                        : createCommentVNode("v-if", true)
                                ])
                            ], 64))
                            : createCommentVNode("v-if", true)
                    ])
                ]),
                (error.value || data.value?.sync_error)
                    ? (openBlock(), createElementBlock("div", _hoisted_41, [
                        createTextVNode(toDisplayString(error.value || '索引更新失败，仍使用上次快照') + " ", 1),
                        createBaseVNode("button", {
                            class: "btn secondary",
                            onClick: _cache[28] || (_cache[28] = ($event) => (load(page.value)))
                        }, "刷新")
                    ]))
                    : createCommentVNode("v-if", true),
                createBaseVNode("div", _hoisted_42, [
                    createBaseVNode("strong", null, toDisplayString(loading.value ? '加载中…' : (data.value?.total || 0).toLocaleString() + ' 段'), 1),
                    (productionModule.value)
                        ? (openBlock(), createElementBlock("span", _hoisted_43, toDisplayString(productionModule.value) + " 生产选段 · " + toDisplayString(sensorSelection.value ? '选择一段已判定且具备所需标定的数据' : '勾选已判定片段后建立清洗池'), 1))
                        : createCommentVNode("v-if", true),
                    (!sensorSelection.value)
                        ? (openBlock(), createElementBlock("button", {
                            key: 1,
                            class: "btn secondary",
                            onClick: _cache[29] || (_cache[29] = ($event) => (data.value.items.forEach((x) => { if (!selected.value[x.id])
                                pick(x); }))),
                            disabled: !data.value || loading.value
                        }, "选本页", 8, _hoisted_44))
                        : createCommentVNode("v-if", true),
                    (ids.value.length)
                        ? (openBlock(), createElementBlock("button", {
                            key: 2,
                            class: "btn secondary",
                            onClick: _cache[30] || (_cache[30] = ($event) => (selected.value = {}))
                        }, "清空已选 " + toDisplayString(ids.value.length), 1))
                        : createCommentVNode("v-if", true),
                    (ids.value.length)
                        ? (openBlock(), createElementBlock("button", {
                            key: 3,
                            class: "btn secondary",
                            disabled: busy.value || !ids.value.length,
                            onClick: _cache[31] || (_cache[31] = ($event) => (act('judge', ids.value)))
                        }, "逐帧核验", 8, _hoisted_45))
                        : createCommentVNode("v-if", true),
                    (ids.value.length && sensorSelection.value)
                        ? (openBlock(), createElementBlock("button", {
                            key: 4,
                            class: "btn",
                            disabled: !sensorReady.value || busy.value,
                            onClick: _cache[32] || (_cache[32] = ($event) => (sensor(productionModule.value.toLowerCase(), ids.value[0])))
                        }, "送入 " + toDisplayString(productionModule.value) + " 仿真", 9, _hoisted_46))
                        : (ids.value.length)
                            ? (openBlock(), createElementBlock("button", {
                                key: 5,
                                class: "btn",
                                disabled: !ready.value,
                                title: "证据判定完成且未驳回的片段可建池，入池后按仿真模块质检",
                                onClick: _cache[33] || (_cache[33] = ($event) => (emit('pool', project.value, ids.value)))
                            }, "按选段建池", 8, _hoisted_47))
                            : createCommentVNode("v-if", true),
                    (ids.value.length && !ready.value)
                        ? (openBlock(), createElementBlock("span", _hoisted_48, "需完成证据判定，已驳回片段不可送入生产"))
                        : (ids.value.length && sensorSelection.value && !sensorReady.value)
                            ? (openBlock(), createElementBlock("span", _hoisted_49, toDisplayString(productionModule.value === 'OBJ' ? 'OBJ 需完整标定标注与点云片段' : 'GND 需多传感器原始片段'), 1))
                            : createCommentVNode("v-if", true),
                    createBaseVNode("button", {
                        class: "btn secondary prev",
                        disabled: page.value <= 1 || loading.value,
                        onClick: _cache[34] || (_cache[34] = ($event) => (load(page.value - 1)))
                    }, "上一页", 8, _hoisted_50),
                    createBaseVNode("span", null, toDisplayString(page.value) + " / " + toDisplayString(Math.max(1, Math.ceil((data.value?.total || 0) / pageSize.value))), 1),
                    createBaseVNode("button", {
                        class: "btn secondary",
                        disabled: !data.value || page.value * pageSize.value >= data.value.total || loading.value,
                        onClick: _cache[35] || (_cache[35] = ($event) => (load(page.value + 1)))
                    }, "下一页", 8, _hoisted_51)
                ]),
                (data.value && !data.value.total && !loading.value)
                    ? (openBlock(), createElementBlock("div", _hoisted_52, [
                        _cache[80] || (_cache[80] = createTextVNode("当前条件没有匹配片段 ", -1)),
                        createBaseVNode("button", {
                            class: "btn secondary",
                            onClick: reset
                        }, "清除筛选")
                    ]))
                    : createCommentVNode("v-if", true),
                createBaseVNode("div", _hoisted_53, [
                    (openBlock(true), createElementBlock(Fragment, null, renderList(data.value?.items, (x) => {
                        return (openBlock(), createElementBlock("article", {
                            key: x.id,
                            class: normalizeClass(["panel", { chosen: selected.value[x.id] }]),
                            style: { "cursor": "pointer" },
                            onClick: ($event) => (inspect(x))
                        }, [
                            createBaseVNode("div", _hoisted_55, [
                                createBaseVNode("input", {
                                    type: "checkbox",
                                    "aria-label": x.name,
                                    checked: !!selected.value[x.id],
                                    onClick: _cache[36] || (_cache[36] = withModifiers(() => { }, ["stop"])),
                                    onChange: ($event) => (pick(x))
                                }, null, 40, _hoisted_56),
                                createBaseVNode("span", null, [
                                    createTextVNode(toDisplayString(labels[x.state] || labels[x.status] || x.status), 1),
                                    (quality.value)
                                        ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                            createTextVNode(" · " + toDisplayString(dims[dim.value]) + " " + toDisplayString(qualityNames[x.quality] || "未知"), 1)
                                        ], 64))
                                        : createCommentVNode("v-if", true)
                                ]),
                                createBaseVNode("small", _hoisted_57, toDisplayString(x.n) + " 帧", 1),
                                (x.data_kind)
                                    ? (openBlock(), createElementBlock("span", {
                                        key: 0,
                                        title: sourceBadge(x.data_kind).title,
                                        style: normalizeStyle('font-size:11px;line-height:16px;padding:1px 7px;border-radius:4px;' + sourceBadge(x.data_kind).style)
                                    }, toDisplayString(sourceBadge(x.data_kind).label), 13, _hoisted_58))
                                    : createCommentVNode("v-if", true)
                            ]),
                            createBaseVNode("img", {
                                loading: "lazy",
                                decoding: "async",
                                src: image(x.id),
                                alt: "预览不可用"
                            }, null, 8, _hoisted_59),
                            createBaseVNode("div", {
                                title: x.video
                            }, toDisplayString(x.name), 9, _hoisted_60),
                            createBaseVNode("small", _hoisted_61, toDisplayString(cardTags(x) || '无标签'), 1),
                            (x.weak_tags?.[dim.value]?.length)
                                ? (openBlock(), createElementBlock("small", _hoisted_62, "弱证据 · " + toDisplayString(x.weak_tags[dim.value].join('、')), 1))
                                : createCommentVNode("v-if", true),
                            (x.pending_tags?.[dim.value]?.length)
                                ? (openBlock(), createElementBlock("small", _hoisted_63, "待确认 · " + toDisplayString(x.pending_tags[dim.value].join('、')), 1))
                                : createCommentVNode("v-if", true),
                            (x.sim?.length)
                                ? (openBlock(), createBlock(_component_router_link, {
                                    key: 2,
                                    class: "btn secondary",
                                    to: { path: '/results/' + x.sim[0].job },
                                    onClick: _cache[37] || (_cache[37] = withModifiers(() => { }, ["stop"]))
                                }, {
                                    default: withCtx(() => [
                                        createTextVNode("仿真结果 · " + toDisplayString(labels[x.sim[0].status] || x.sim[0].status), 1)
                                    ]),
                                    _: 2
                                }, 1032, ["to"]))
                                : createCommentVNode("v-if", true)
                        ], 10, _hoisted_54));
                    }), 128))
                ]),
                (detail.value)
                    ? (openBlock(), createElementBlock("div", {
                        key: 2,
                        class: "shade",
                        onClick: withModifiers(close, ["self"])
                    }, [
                        createBaseVNode("section", _hoisted_64, [
                            createBaseVNode("div", _hoisted_65, [
                                createBaseVNode("strong", null, toDisplayString(detail.value.name), 1),
                                (detail.value.data_kind)
                                    ? (openBlock(), createElementBlock("span", {
                                        key: 0,
                                        title: sourceBadge(detail.value.data_kind).title,
                                        style: normalizeStyle('font-size:11px;line-height:16px;padding:1px 7px;border-radius:4px;' + sourceBadge(detail.value.data_kind).style)
                                    }, toDisplayString(sourceBadge(detail.value.data_kind).label), 13, _hoisted_66))
                                    : createCommentVNode("v-if", true),
                                (detail.value.native_sensor && detail.value.simulation_eligible)
                                    ? (openBlock(), createElementBlock("button", {
                                        key: 1,
                                        class: "btn secondary",
                                        disabled: busy.value,
                                        onClick: _cache[38] || (_cache[38] = ($event) => (sensor('obj')))
                                    }, "OBJ 仿真", 8, _hoisted_67))
                                    : createCommentVNode("v-if", true),
                                (detail.value.native_sensor && detail.value.simulation_eligible)
                                    ? (openBlock(), createElementBlock("button", {
                                        key: 2,
                                        class: "btn secondary",
                                        disabled: busy.value,
                                        onClick: _cache[39] || (_cache[39] = ($event) => (sensor('gnd')))
                                    }, "GND 仿真", 8, _hoisted_68))
                                    : createCommentVNode("v-if", true),
                                createBaseVNode("div", _hoisted_69, [
                                    createBaseVNode("button", {
                                        class: "btn secondary",
                                        disabled: !canPreviousClip.value || switchingClip.value || loading.value || busy.value,
                                        onClick: _cache[40] || (_cache[40] = ($event) => (switchClip(-1))),
                                        title: "上一段 Clip (Page Up)"
                                    }, "‹ 上一段", 8, _hoisted_70),
                                    (clipPosition.value)
                                        ? (openBlock(), createElementBlock("span", _hoisted_71, toDisplayString(clipPosition.value.toLocaleString()) + " / " + toDisplayString(data.value.total.toLocaleString()) + " 段", 1))
                                        : createCommentVNode("v-if", true),
                                    createBaseVNode("button", {
                                        class: "btn secondary",
                                        disabled: !canNextClip.value || switchingClip.value || loading.value || busy.value,
                                        onClick: _cache[41] || (_cache[41] = ($event) => (switchClip(1))),
                                        title: "下一段 Clip (Page Down)"
                                    }, "下一段 ›", 8, _hoisted_72),
                                    createBaseVNode("button", {
                                        class: "btn secondary",
                                        onClick: close
                                    }, "关闭")
                                ])
                            ]),
                            createBaseVNode("small", null, toDisplayString(detail.value.source_mapping?.resolved_video || detail.value.video) + " · " + toDisplayString(detail.value.start || detail.value.end ? `${detail.value.start} – ${detail.value.end} 秒` : '时间未记录'), 1),
                            createBaseVNode("div", {
                                class: "player-stage",
                                style: normalizeStyle({ width: `min(100%, calc((100vh - 270px) * ${previewAspect.value}))` })
                            }, [
                                createBaseVNode("canvas", {
                                    ref_key: "playerCanvas",
                                    ref: playerCanvas,
                                    class: "player-canvas",
                                    width: "720",
                                    height: "405",
                                    "aria-label": "当前 Clip 源帧"
                                }, null, 512),
                                (displayedFrame.value < 0 || previewError.value)
                                    ? (openBlock(), createElementBlock("div", _hoisted_73, toDisplayString(previewError.value || "正在读取源帧…"), 1))
                                    : createCommentVNode("v-if", true),
                                (showBoxes.value && currentFrameMeta.value.width && currentFrameMeta.value.height && currentFrameBoxes.value.length)
                                    ? (openBlock(), createElementBlock("svg", {
                                        key: 1,
                                        class: "box-overlay",
                                        viewBox: `0 0 ${currentFrameMeta.value.width} ${currentFrameMeta.value.height}`,
                                        preserveAspectRatio: "none"
                                    }, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(currentFrameBoxes.value, (b, bi) => {
                                            return (openBlock(), createElementBlock("g", { key: bi }, [
                                                (b.polygon?.length)
                                                    ? (openBlock(), createElementBlock("polygon", {
                                                        key: 0,
                                                        points: b.polygon.map((p) => p.join(',')).join(' '),
                                                        fill: boxColor(b.label),
                                                        "fill-opacity": "0.08",
                                                        stroke: boxColor(b.label),
                                                        "stroke-width": Math.max(2, Math.round(currentFrameMeta.value.width / 520))
                                                    }, null, 8, _hoisted_75))
                                                    : (openBlock(), createElementBlock("rect", {
                                                        key: 1,
                                                        x: b.box[0],
                                                        y: b.box[1],
                                                        width: Math.max(2, b.box[2] - b.box[0]),
                                                        height: Math.max(2, b.box[3] - b.box[1]),
                                                        fill: "none",
                                                        "stroke-dasharray": b.source === 'xml_annotation' || b.source === 'vision_candidate' ? '8 5' : undefined,
                                                        stroke: boxColor(b.label),
                                                        "stroke-width": Math.max(2, Math.round(currentFrameMeta.value.width / 520))
                                                    }, null, 8, _hoisted_76)),
                                                createBaseVNode("rect", {
                                                    x: b.box[0],
                                                    y: Math.max(0, b.box[1] - Math.round(currentFrameMeta.value.width / 58)),
                                                    width: Math.max(60, (String(b.label).length + (b.source === 'vision_candidate' ? 9 : 5)) * Math.round(currentFrameMeta.value.width / 115)),
                                                    height: Math.round(currentFrameMeta.value.width / 58),
                                                    fill: boxColor(b.label),
                                                    "fill-opacity": "0.88"
                                                }, null, 8, _hoisted_77),
                                                createBaseVNode("text", {
                                                    x: b.box[0] + 4,
                                                    y: Math.max(Math.round(currentFrameMeta.value.width / 72), b.box[1] - 4),
                                                    fill: "#0b1220",
                                                    "font-size": Math.max(12, Math.round(currentFrameMeta.value.width / 80)),
                                                    "font-weight": "700"
                                                }, toDisplayString(b.label) + toDisplayString(b.source === 'vision_candidate' ? '·候选' : b.source === 'vision_panel_fusion' ? '·融合' : '') + " " + toDisplayString(b.source === 'semantic_mask' ? '·分割' : b.confidence == null ? '·图像证据' : Math.round(b.confidence * 100) + '%'), 9, _hoisted_78)
                                            ]));
                                        }), 128))
                                    ], 8, _hoisted_74))
                                    : createCommentVNode("v-if", true)
                            ], 4),
                            createBaseVNode("div", _hoisted_79, [
                                createBaseVNode("button", {
                                    class: "btn",
                                    disabled: (detail.value.n || 1) <= 1,
                                    onClick: togglePlay
                                }, toDisplayString(buffering.value ? `缓冲中 ${bufferDone.value} 帧` : playing.value ? "暂停" : "播放"), 9, _hoisted_80),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[42] || (_cache[42] = ($event) => ((playSpeed).value = $event)),
                                    "aria-label": "播放帧率"
                                }, [...(_cache[81] || (_cache[81] = [
                                        createBaseVNode("option", { value: 2 }, "2 fps", -1),
                                        createBaseVNode("option", { value: 6 }, "6 fps", -1),
                                        createBaseVNode("option", { value: 10 }, "10 fps", -1)
                                    ]))], 512), [
                                    [
                                        vModelSelect,
                                        playSpeed.value,
                                        void 0,
                                        { number: true }
                                    ]
                                ]),
                                createBaseVNode("label", _hoisted_81, [
                                    withDirectives(createBaseVNode("input", {
                                        type: "checkbox",
                                        "onUpdate:modelValue": _cache[43] || (_cache[43] = ($event) => ((showBoxes).value = $event))
                                    }, null, 512), [
                                        [vModelCheckbox, showBoxes.value]
                                    ]),
                                    createTextVNode(" 检测框 (" + toDisplayString(currentFrameBoxes.value.length) + ") ", 1)
                                ]),
                                (detail.value.has_annotations)
                                    ? (openBlock(), createElementBlock("label", _hoisted_82, [
                                        withDirectives(createBaseVNode("input", {
                                            type: "checkbox",
                                            "onUpdate:modelValue": _cache[44] || (_cache[44] = ($event) => ((showProjections).value = $event))
                                        }, null, 512), [
                                            [vModelCheckbox, showProjections.value]
                                        ]),
                                        _cache[82] || (_cache[82] = createTextVNode(" 雷达标注投影框 ", -1))
                                    ]))
                                    : createCommentVNode("v-if", true),
                                withDirectives(createBaseVNode("input", {
                                    type: "range",
                                    min: "0",
                                    max: Math.max(0, detail.value.n - 1),
                                    "onUpdate:modelValue": _cache[45] || (_cache[45] = ($event) => ((frame).value = $event)),
                                    style: { "flex": "1" },
                                    onInput: stopPlay
                                }, null, 40, _hoisted_83), [
                                    [
                                        vModelText,
                                        frame.value,
                                        void 0,
                                        {
                                            lazy: true,
                                            number: true
                                        }
                                    ]
                                ]),
                                createTextVNode(" " + toDisplayString(displayedFrame.value < 0 ? "…" : displayedFrame.value + 1) + " / " + toDisplayString(detail.value.n), 1)
                            ]),
                            _cache[87] || (_cache[87] = createBaseVNode("div", {
                                class: "bar",
                                style: { "font-size": "11px", "margin-top": "-2px" }
                            }, [
                                createBaseVNode("span", { class: "muted" }, "快捷键：空格 播放/暂停 · ← / → 上一帧 / 下一帧 · Page Up / Down 上一段 / 下一段")
                            ], -1)),
                            (showBoxes.value)
                                ? (openBlock(), createElementBlock("div", _hoisted_84, [
                                    _cache[83] || (_cache[83] = createBaseVNode("span", { class: "muted" }, "当前帧检出：", -1)),
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(currentFrameSummary.value, ([lbl, cnt]) => {
                                        return (openBlock(), createElementBlock("span", {
                                            key: lbl,
                                            style: normalizeStyle({ background: 'rgba(255,255,255,0.06)', borderLeft: `3px solid ${boxColor(lbl)}`, padding: '2px 7px', borderRadius: '4px' })
                                        }, toDisplayString(lbl) + " ×" + toDisplayString(cnt), 5));
                                    }), 128)),
                                    (!currentFrameSummary.value.length)
                                        ? (openBlock(), createElementBlock("span", _hoisted_85, toDisplayString(currentFrameMeta.value.boxes?.length && !frameGeometryMatches.value ? "当前帧坐标尺寸不一致，已隐藏检测框" : "当前帧无图像检测框"), 1))
                                        : createCommentVNode("v-if", true)
                                ]))
                                : createCommentVNode("v-if", true),
                            (detail.value.error || error.value)
                                ? (openBlock(), createElementBlock("p", _hoisted_86, toDisplayString(error.value || detail.value.error), 1))
                                : createCommentVNode("v-if", true),
                            createBaseVNode("div", _hoisted_87, [
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[46] || (_cache[46] = ($event) => ((note).value = $event)),
                                    placeholder: "复核意见（可选）",
                                    maxlength: "500"
                                }, null, 512), [
                                    [vModelText, note.value]
                                ]),
                                (openBlock(), createElementBlock(Fragment, null, renderList(['APPROVED', 'REJECTED', 'REVIEW', 'judge'], (a) => {
                                    return createBaseVNode("button", {
                                        key: a,
                                        disabled: busy.value,
                                        class: "btn secondary",
                                        onClick: ($event) => (act(a, [detail.value.id]))
                                    }, toDisplayString(labels[a] || '逐帧核验'), 9, _hoisted_88);
                                }), 64))
                            ]),
                            (detail.value.evidence)
                                ? (openBlock(), createElementBlock("div", _hoisted_89, [
                                    _cache[85] || (_cache[85] = createBaseVNode("strong", null, "十维证据核验", -1)),
                                    (openBlock(), createElementBlock(Fragment, null, renderList(dims, (label, k) => {
                                        return createBaseVNode("div", {
                                            key: k,
                                            class: "bar",
                                            style: { "padding": "6px 0" }
                                        }, [
                                            createBaseVNode("strong", null, toDisplayString(label) + " · " + toDisplayString(qualityNames[detail.value.evidence.quality?.[k]?.state] || "未知"), 1),
                                            createBaseVNode("span", {
                                                title: dimensionValue(k) === '无' ? '未发现可用标签' : undefined
                                            }, toDisplayString(dimensionValue(k)), 9, _hoisted_90),
                                            (dimensionCandidates(k))
                                                ? (openBlock(), createElementBlock("span", _hoisted_91, "待确认 · " + toDisplayString(dimensionCandidates(k)), 1))
                                                : createCommentVNode("v-if", true),
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(detail.value.evidence.context?.ten_checks?.[k]?.review, (why, name) => {
                                                return (openBlock(), createElementBlock("span", {
                                                    key: name,
                                                    class: "muted"
                                                }, "建议复核 " + toDisplayString(name) + " · " + toDisplayString(why), 1));
                                            }), 128)),
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(detail.value.evidence.context?.weak_evidence?.[k], (proof, name) => {
                                                return withDirectives((openBlock(), createElementBlock("span", {
                                                    key: name,
                                                    style: { "color": "var(--warning,#e9ac55)" }
                                                }, "弱证据 · " + toDisplayString(name) + "（" + toDisplayString(proof.length) + " 项）", 1)), [
                                                    [vShow, (detail.value.evidence.weak_tags?.[k] || []).includes(name)]
                                                ]);
                                            }), 128)),
                                            (k === 'static_obstacles' && !detail.value.evidence.context?.static_obstacle_observations)
                                                ? (openBlock(), createElementBlock("span", _hoisted_92, "暂无静态障碍物专项检测记录"))
                                                : createCommentVNode("v-if", true),
                                            createBaseVNode("button", {
                                                class: "btn secondary",
                                                disabled: displayedFrame.value < 0,
                                                onClick: ($event) => { verifyDim.value = k; verifyValues.value = (detail.value.evidence.confirmed[k] || []).join('、'); verifyFrames.value = String(displayedFrame.value + 1); }
                                            }, "复核", 8, _hoisted_93)
                                        ]);
                                    }), 64)),
                                    createBaseVNode("div", _hoisted_94, [
                                        createBaseVNode("strong", null, toDisplayString(dims[verifyDim.value]), 1),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[47] || (_cache[47] = ($event) => ((verifyValues).value = $event)),
                                            placeholder: "标签（用顿号分隔）"
                                        }, null, 512), [
                                            [vModelText, verifyValues.value]
                                        ]),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[48] || (_cache[48] = ($event) => ((verifyFrames).value = $event)),
                                            placeholder: "证据帧号（逗号分隔）"
                                        }, null, 512), [
                                            [vModelText, verifyFrames.value]
                                        ]),
                                        createBaseVNode("button", {
                                            class: "btn secondary",
                                            disabled: displayedFrame.value < 0,
                                            onClick: _cache[49] || (_cache[49] = ($event) => (verifyFrames.value = [...new Set([...verifyFrames.value.split(/[,，]/).filter(Boolean), String(displayedFrame.value + 1)])].join(',')))
                                        }, "引用当前帧", 8, _hoisted_95),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[50] || (_cache[50] = ($event) => ((verifyNote).value = $event)),
                                            placeholder: "复核理由"
                                        }, null, 512), [
                                            [vModelText, verifyNote.value]
                                        ]),
                                        createBaseVNode("button", {
                                            class: "btn",
                                            disabled: busy.value || !verifyNote.value.trim() || !verifyFrames.value,
                                            onClick: verifyDimension
                                        }, "保存复核", 8, _hoisted_96)
                                    ]),
                                    createBaseVNode("details", null, [
                                        _cache[84] || (_cache[84] = createBaseVNode("summary", null, "逐帧检测、轨迹及复核证据", -1)),
                                        createBaseVNode("pre", null, toDisplayString(JSON.stringify({ policy: detail.value.evidence.policy, object_policy: detail.value.evidence.object_policy, models: detail.value.evidence.models, source_hash: detail.value.evidence.source_hash, source_lineage: detail.value.evidence.source_lineage, source_mapping: detail.value.source_mapping, proof: detail.value.evidence.proof, manual: detail.value.evidence.manual, context: detail.value.evidence.context }, null, 2)), 1)
                                    ])
                                ]))
                                : (openBlock(), createElementBlock("div", _hoisted_97, [...(_cache[86] || (_cache[86] = [
                                        createBaseVNode("span", null, "待逐帧核验", -1)
                                    ]))])),
                            (openBlock(true), createElementBlock(Fragment, null, renderList(detail.value.history, (h) => {
                                return (openBlock(), createElementBlock("p", {
                                    key: h.at
                                }, toDisplayString(new Date(h.at * 1000).toLocaleString()) + " · " + toDisplayString(labels[h.action]) + " · " + toDisplayString(h.note), 1));
                            }), 128))
                        ])
                    ]))
                    : createCommentVNode("v-if", true)
            ]));
        };
    }
});

export { _sfc_main as default };
