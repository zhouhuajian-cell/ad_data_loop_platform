import { d as defineComponent, s as ref, w as watch, o as onMounted, a as onUnmounted, A as openBlock, c as createElementBlock, e as createBaseVNode, h as withDirectives, v as vModelSelect, F as Fragment, r as renderList, t as toDisplayString, i as vModelText, n as normalizeClass, k as vModelCheckbox, C as createTextVNode, b as createCommentVNode, m as withModifiers, E as withKeys, D as normalizeStyle, p as createBlock, l as withCtx, G as vShow, z as useRoute, x as computed, H as nextTick, y as resolveComponent, q as useRouter, g as createVNode, f as unref, B as _sfc_main$2 } from './index-DIHid6Zc.js';

const _hoisted_1$1 = { class: "panel clip-search-panel" };
const _hoisted_2$1 = { class: "bar clip-search-top" };
const _hoisted_3$1 = ["value"];
const _hoisted_4$1 = {
    key: 0,
    style: { "display": "grid", "gap": "8px" }
};
const _hoisted_5$1 = { class: "bar" };
const _hoisted_6$1 = {
    class: "muted",
    style: { "display": "inline-flex", "align-items": "center", "gap": "4px" }
};
const _hoisted_7$1 = {
    class: "muted",
    style: { "display": "inline-flex", "align-items": "center", "gap": "4px" },
    title: "每 N 帧取 1 帧；1 = 全收/default 0.5s sampling"
};
const _hoisted_8$1 = ["disabled"];
const _hoisted_9$1 = {
    key: 0,
    class: "bar",
    style: { "margin-top": "-2px" }
};
const _hoisted_10$1 = { class: "muted" };
const _hoisted_11$1 = { class: "muted" };
const _hoisted_12$1 = { class: "muted" };
const _hoisted_13$1 = ["title"];
const _hoisted_14$1 = {
    key: 1,
    class: "bar",
    style: { "margin-top": "10px" }
};
const _hoisted_15$1 = {
    class: "muted",
    style: { "display": "inline-flex", "align-items": "center", "gap": "4px" },
    title: "每 N 帧取 1 帧；1 = 全帧"
};
const _hoisted_16$1 = ["disabled"];
const _hoisted_17$1 = {
    class: "clip-filter-section",
    "aria-label": "标签筛选"
};
const _hoisted_18$1 = { class: "clip-filter-heading" };
const _hoisted_19$1 = ["aria-expanded"];
const _hoisted_20$1 = { "aria-hidden": "true" };
const _hoisted_21$1 = { class: "clip-filter-grid" };
const _hoisted_22$1 = { class: "filter-label" };
const _hoisted_23$1 = ["aria-expanded", "onClick"];
const _hoisted_24$1 = { key: 0 };
const _hoisted_25$1 = {
    key: 0,
    class: "filter-menu"
};
const _hoisted_26$1 = { class: "filter-menu-head" };
const _hoisted_27$1 = ["placeholder"];
const _hoisted_28$1 = ["onClick"];
const _hoisted_29$1 = ["onClick"];
const _hoisted_30$1 = { class: "filter-tick" };
const _hoisted_31$1 = {
    key: 0,
    class: "filter-empty muted"
};
const _hoisted_32$1 = {
    key: 0,
    class: "clip-selected"
};
const _hoisted_33$1 = { class: "muted" };
const _hoisted_34$1 = ["onClick"];
const _hoisted_35$1 = { class: "clip-advanced" };
const _hoisted_36$1 = ["value"];
const _hoisted_37$1 = ["value"];
const _hoisted_38$1 = ["value"];
const _hoisted_39$1 = ["value"];
const _hoisted_40$1 = {
    key: 0,
    class: "muted"
};
const _hoisted_41$1 = {
    key: 0,
    role: "alert"
};
const _hoisted_42$1 = { class: "bar" };
const _hoisted_43$1 = {
    key: 0,
    class: "muted"
};
const _hoisted_44$1 = ["disabled"];
const _hoisted_45$1 = ["disabled"];
const _hoisted_46$1 = ["disabled"];
const _hoisted_47$1 = ["disabled"];
const _hoisted_48$1 = {
    key: 6,
    class: "muted"
};
const _hoisted_49$1 = {
    key: 7,
    class: "muted"
};
const _hoisted_50$1 = ["disabled"];
const _hoisted_51$1 = ["disabled"];
const _hoisted_52$1 = {
    key: 1,
    class: "panel"
};
const _hoisted_53$1 = { class: "cards" };
const _hoisted_54$1 = ["onClick"];
const _hoisted_55$1 = { class: "bar" };
const _hoisted_56$1 = ["aria-label", "checked", "onChange"];
const _hoisted_57$1 = { class: "muted" };
const _hoisted_58$1 = ["title"];
const _hoisted_59$1 = ["src"];
const _hoisted_60$1 = ["title"];
const _hoisted_61$1 = { class: "muted" };
const _hoisted_62$1 = {
    key: 0,
    style: { "color": "var(--warning,#e9ac55)" }
};
const _hoisted_63$1 = {
    key: 1,
    style: { "color": "var(--warning,#e9ac55)" }
};
const _hoisted_64$1 = {
    class: "panel review",
    role: "dialog",
    "aria-label": "片段复核"
};
const _hoisted_65$1 = { class: "bar" };
const _hoisted_66$1 = ["title"];
const _hoisted_67$1 = ["disabled"];
const _hoisted_68$1 = ["disabled"];
const _hoisted_69$1 = { class: "clip-review-nav prev" };
const _hoisted_70$1 = ["disabled"];
const _hoisted_71$1 = {
    key: 0,
    class: "muted clip-review-position"
};
const _hoisted_72$1 = ["disabled"];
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
const _sfc_main$1 = defineComponent({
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
                createBaseVNode("div", _hoisted_1$1, [
                    createBaseVNode("div", _hoisted_2$1, [
                        withDirectives(createBaseVNode("select", {
                            "onUpdate:modelValue": _cache[0] || (_cache[0] = ($event) => ((project).value = $event)),
                            "aria-label": "项目",
                            onChange: reset
                        }, [
                            (openBlock(true), createElementBlock(Fragment, null, renderList(data.value?.projects, (p) => {
                                return (openBlock(), createElementBlock("option", {
                                    key: p.project,
                                    value: p.project
                                }, toDisplayString(p.project), 9, _hoisted_3$1));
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
                        ? (openBlock(), createElementBlock("div", _hoisted_4$1, [
                            createBaseVNode("div", _hoisted_5$1, [
                                _cache[54] || (_cache[54] = createBaseVNode("strong", null, "新增全量数据", -1)),
                                _cache[55] || (_cache[55] = createBaseVNode("span", { class: "muted" }, "图片/视频或 Lidar 片段，自动识别", -1)),
                                createBaseVNode("label", _hoisted_6$1, [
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
                                createBaseVNode("label", _hoisted_7$1, [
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
                                }, "入库", 8, _hoisted_8$1),
                                createBaseVNode("button", {
                                    class: "btn secondary",
                                    onClick: loadIntake
                                }, "刷新任务")
                            ]),
                            (intakeEvent.value)
                                ? (openBlock(), createElementBlock("div", _hoisted_9$1, [
                                    createBaseVNode("label", _hoisted_10$1, [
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
                                    createBaseVNode("label", _hoisted_11$1, [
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
                                    createBaseVNode("label", _hoisted_12$1, [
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
                                    }, toDisplayString(j.error), 9, _hoisted_13$1)
                                ]));
                            }), 128))
                        ]))
                        : createCommentVNode("v-if", true),
                    (registerOpen.value)
                        ? (openBlock(), createElementBlock("div", _hoisted_14$1, [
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
                            createBaseVNode("label", _hoisted_15$1, [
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
                            }, "校验并登记", 8, _hoisted_16$1)
                        ]))
                        : createCommentVNode("v-if", true),
                    createBaseVNode("section", _hoisted_17$1, [
                        createBaseVNode("div", _hoisted_18$1, [
                            createBaseVNode("button", {
                                class: "btn secondary",
                                "aria-expanded": tagFilterOpen.value,
                                onClick: _cache[15] || (_cache[15] = withModifiers(($event) => (tagFilterOpen.value = !tagFilterOpen.value), ["stop"]))
                            }, [
                                createTextVNode(toDisplayString(tagFilterOpen.value ? '收起' : '展开') + " ", 1),
                                createBaseVNode("span", _hoisted_20$1, toDisplayString(tagFilterOpen.value ? '▴' : '▾'), 1)
                            ], 8, _hoisted_19$1),
                            _cache[67] || (_cache[67] = createBaseVNode("strong", null, "标签筛选", -1)),
                            _cache[68] || (_cache[68] = createBaseVNode("small", { class: "muted" }, "跨维度同时满足 · 同维度任选其一", -1))
                        ]),
                        (tagFilterOpen.value)
                            ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                createBaseVNode("div", _hoisted_21$1, [
                                    (openBlock(), createElementBlock(Fragment, null, renderList(dims, (label, key) => {
                                        return createBaseVNode("div", {
                                            key: key,
                                            class: "filter-control",
                                            onClick: _cache[17] || (_cache[17] = withModifiers(() => { }, ["stop"])),
                                            onKeydown: withKeys(closeFilter, ["esc"])
                                        }, [
                                            createBaseVNode("span", _hoisted_22$1, toDisplayString(label), 1),
                                            createBaseVNode("button", {
                                                class: normalizeClass(["filter-select", { active: selectedTags(key).length, open: openFilter.value === key }]),
                                                "aria-expanded": openFilter.value === key,
                                                onClick: ($event) => (showFilter(key))
                                            }, [
                                                createBaseVNode("span", null, toDisplayString(selectedTags(key).join('、') || '全部'), 1),
                                                (selectedTags(key).length > 1)
                                                    ? (openBlock(), createElementBlock("small", _hoisted_24$1, toDisplayString(selectedTags(key).length), 1))
                                                    : createCommentVNode("v-if", true),
                                                _cache[69] || (_cache[69] = createBaseVNode("span", { class: "filter-chevron" }, "▾", -1))
                                            ], 10, _hoisted_23$1),
                                            (openFilter.value === key)
                                                ? (openBlock(), createElementBlock("div", _hoisted_25$1, [
                                                    createBaseVNode("div", _hoisted_26$1, [
                                                        withDirectives(createBaseVNode("input", {
                                                            "onUpdate:modelValue": _cache[16] || (_cache[16] = ($event) => ((filterSearch).value = $event)),
                                                            placeholder: '搜索' + label + '标签'
                                                        }, null, 8, _hoisted_27$1), [
                                                            [vModelText, filterSearch.value]
                                                        ]),
                                                        createBaseVNode("button", {
                                                            class: "filter-clear",
                                                            onClick: ($event) => (clearDimension(key))
                                                        }, "清除", 8, _hoisted_28$1)
                                                    ]),
                                                    (openBlock(true), createElementBlock(Fragment, null, renderList(filterValues(key), (f) => {
                                                        return (openBlock(), createElementBlock("button", {
                                                            key: f.val,
                                                            class: normalizeClass(["filter-option", { active: hasTag(key, f.val) }]),
                                                            onClick: ($event) => (toggleTag(key, f.val))
                                                        }, [
                                                            createBaseVNode("span", _hoisted_30$1, toDisplayString(hasTag(key, f.val) ? '✓' : ''), 1),
                                                            createBaseVNode("span", null, toDisplayString(f.val), 1),
                                                            createBaseVNode("small", null, toDisplayString(f.n.toLocaleString()), 1)
                                                        ], 10, _hoisted_29$1));
                                                    }), 128)),
                                                    (!filterValues(key).length)
                                                        ? (openBlock(), createElementBlock("small", _hoisted_31$1, "暂无匹配标签"))
                                                        : createCommentVNode("v-if", true)
                                                ]))
                                                : createCommentVNode("v-if", true)
                                        ], 32);
                                    }), 64))
                                ]),
                                (tagFilters.value.length)
                                    ? (openBlock(), createElementBlock("div", _hoisted_32$1, [
                                        createBaseVNode("span", _hoisted_33$1, "已选 " + toDisplayString(tagFilters.value.length) + " 项", 1),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(tagFilters.value, (f, i) => {
                                            return (openBlock(), createElementBlock("button", {
                                                key: f.dim + '|' + f.val,
                                                class: "filter-chip",
                                                onClick: withModifiers(($event) => (removeTag(i)), ["stop"])
                                            }, [
                                                createTextVNode(toDisplayString(dims[f.dim]) + " · " + toDisplayString(f.val) + " ", 1),
                                                _cache[70] || (_cache[70] = createBaseVNode("span", { "aria-label": "移除" }, "×", -1))
                                            ], 8, _hoisted_34$1));
                                        }), 128)),
                                        createBaseVNode("button", {
                                            class: "filter-clear",
                                            onClick: withModifiers(clearTagFilters, ["stop"])
                                        }, "清除全部")
                                    ]))
                                    : createCommentVNode("v-if", true),
                                createBaseVNode("div", _hoisted_35$1, [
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
                                                }, toDisplayString(labels[key] || key) + " · " + toDisplayString(count), 9, _hoisted_36$1));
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
                                                }, toDisplayString(labels[state] || '已判定') + " " + toDisplayString(data.value?.jobs?.[state] || 0), 9, _hoisted_37$1);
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
                                                }, toDisplayString(label), 9, _hoisted_38$1);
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
                                                }, toDisplayString(name) + " " + toDisplayString(data.value?.quality?.[key] || 0), 9, _hoisted_39$1);
                                            }), 64))
                                        ], 544), [
                                            [vModelSelect, quality.value]
                                        ])
                                    ]),
                                    (data.value)
                                        ? (openBlock(), createElementBlock("small", _hoisted_40$1, "扫描完成 " + toDisplayString(data.value.evidence_status?.detection?.done || 0) + " · 排队 " + toDisplayString(data.value.evidence_status?.detection?.queued || 0) + " · 失败 " + toDisplayString(data.value.evidence_status?.detection?.failed || 0), 1))
                                        : createCommentVNode("v-if", true)
                                ])
                            ], 64))
                            : createCommentVNode("v-if", true)
                    ])
                ]),
                (error.value || data.value?.sync_error)
                    ? (openBlock(), createElementBlock("div", _hoisted_41$1, [
                        createTextVNode(toDisplayString(error.value || '索引更新失败，仍使用上次快照') + " ", 1),
                        createBaseVNode("button", {
                            class: "btn secondary",
                            onClick: _cache[28] || (_cache[28] = ($event) => (load(page.value)))
                        }, "刷新")
                    ]))
                    : createCommentVNode("v-if", true),
                createBaseVNode("div", _hoisted_42$1, [
                    createBaseVNode("strong", null, toDisplayString(loading.value ? '加载中…' : (data.value?.total || 0).toLocaleString() + ' 段'), 1),
                    (productionModule.value)
                        ? (openBlock(), createElementBlock("span", _hoisted_43$1, toDisplayString(productionModule.value) + " 生产选段 · " + toDisplayString(sensorSelection.value ? '选择一段已判定且具备所需标定的数据' : '勾选已判定片段后建立清洗池'), 1))
                        : createCommentVNode("v-if", true),
                    (!sensorSelection.value)
                        ? (openBlock(), createElementBlock("button", {
                            key: 1,
                            class: "btn secondary",
                            onClick: _cache[29] || (_cache[29] = ($event) => (data.value.items.forEach((x) => { if (!selected.value[x.id])
                                pick(x); }))),
                            disabled: !data.value || loading.value
                        }, "选本页", 8, _hoisted_44$1))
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
                        }, "逐帧核验", 8, _hoisted_45$1))
                        : createCommentVNode("v-if", true),
                    (ids.value.length && sensorSelection.value)
                        ? (openBlock(), createElementBlock("button", {
                            key: 4,
                            class: "btn",
                            disabled: !sensorReady.value || busy.value,
                            onClick: _cache[32] || (_cache[32] = ($event) => (sensor(productionModule.value.toLowerCase(), ids.value[0])))
                        }, "送入 " + toDisplayString(productionModule.value) + " 仿真", 9, _hoisted_46$1))
                        : (ids.value.length)
                            ? (openBlock(), createElementBlock("button", {
                                key: 5,
                                class: "btn",
                                disabled: !ready.value,
                                title: "证据判定完成且未驳回的片段可建池，入池后按仿真模块质检",
                                onClick: _cache[33] || (_cache[33] = ($event) => (emit('pool', project.value, ids.value)))
                            }, "按选段建池", 8, _hoisted_47$1))
                            : createCommentVNode("v-if", true),
                    (ids.value.length && !ready.value)
                        ? (openBlock(), createElementBlock("span", _hoisted_48$1, "需完成证据判定，已驳回片段不可送入生产"))
                        : (ids.value.length && sensorSelection.value && !sensorReady.value)
                            ? (openBlock(), createElementBlock("span", _hoisted_49$1, toDisplayString(productionModule.value === 'OBJ' ? 'OBJ 需完整标定标注与点云片段' : 'GND 需多传感器原始片段'), 1))
                            : createCommentVNode("v-if", true),
                    createBaseVNode("button", {
                        class: "btn secondary prev",
                        disabled: page.value <= 1 || loading.value,
                        onClick: _cache[34] || (_cache[34] = ($event) => (load(page.value - 1)))
                    }, "上一页", 8, _hoisted_50$1),
                    createBaseVNode("span", null, toDisplayString(page.value) + " / " + toDisplayString(Math.max(1, Math.ceil((data.value?.total || 0) / pageSize.value))), 1),
                    createBaseVNode("button", {
                        class: "btn secondary",
                        disabled: !data.value || page.value * pageSize.value >= data.value.total || loading.value,
                        onClick: _cache[35] || (_cache[35] = ($event) => (load(page.value + 1)))
                    }, "下一页", 8, _hoisted_51$1)
                ]),
                (data.value && !data.value.total && !loading.value)
                    ? (openBlock(), createElementBlock("div", _hoisted_52$1, [
                        _cache[80] || (_cache[80] = createTextVNode("当前条件没有匹配片段 ", -1)),
                        createBaseVNode("button", {
                            class: "btn secondary",
                            onClick: reset
                        }, "清除筛选")
                    ]))
                    : createCommentVNode("v-if", true),
                createBaseVNode("div", _hoisted_53$1, [
                    (openBlock(true), createElementBlock(Fragment, null, renderList(data.value?.items, (x) => {
                        return (openBlock(), createElementBlock("article", {
                            key: x.id,
                            class: normalizeClass(["panel", { chosen: selected.value[x.id] }]),
                            style: { "cursor": "pointer" },
                            onClick: ($event) => (inspect(x))
                        }, [
                            createBaseVNode("div", _hoisted_55$1, [
                                createBaseVNode("input", {
                                    type: "checkbox",
                                    "aria-label": x.name,
                                    checked: !!selected.value[x.id],
                                    onClick: _cache[36] || (_cache[36] = withModifiers(() => { }, ["stop"])),
                                    onChange: ($event) => (pick(x))
                                }, null, 40, _hoisted_56$1),
                                createBaseVNode("span", null, [
                                    createTextVNode(toDisplayString(labels[x.state] || labels[x.status] || x.status), 1),
                                    (quality.value)
                                        ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                            createTextVNode(" · " + toDisplayString(dims[dim.value]) + " " + toDisplayString(qualityNames[x.quality] || "未知"), 1)
                                        ], 64))
                                        : createCommentVNode("v-if", true)
                                ]),
                                createBaseVNode("small", _hoisted_57$1, toDisplayString(x.n) + " 帧", 1),
                                (x.data_kind)
                                    ? (openBlock(), createElementBlock("span", {
                                        key: 0,
                                        title: sourceBadge(x.data_kind).title,
                                        style: normalizeStyle('font-size:11px;line-height:16px;padding:1px 7px;border-radius:4px;' + sourceBadge(x.data_kind).style)
                                    }, toDisplayString(sourceBadge(x.data_kind).label), 13, _hoisted_58$1))
                                    : createCommentVNode("v-if", true)
                            ]),
                            createBaseVNode("img", {
                                loading: "lazy",
                                decoding: "async",
                                src: image(x.id),
                                alt: "预览不可用"
                            }, null, 8, _hoisted_59$1),
                            createBaseVNode("div", {
                                title: x.video
                            }, toDisplayString(x.name), 9, _hoisted_60$1),
                            createBaseVNode("small", _hoisted_61$1, toDisplayString(cardTags(x) || '无标签'), 1),
                            (x.weak_tags?.[dim.value]?.length)
                                ? (openBlock(), createElementBlock("small", _hoisted_62$1, "弱证据 · " + toDisplayString(x.weak_tags[dim.value].join('、')), 1))
                                : createCommentVNode("v-if", true),
                            (x.pending_tags?.[dim.value]?.length)
                                ? (openBlock(), createElementBlock("small", _hoisted_63$1, "待确认 · " + toDisplayString(x.pending_tags[dim.value].join('、')), 1))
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
                        ], 10, _hoisted_54$1));
                    }), 128))
                ]),
                (detail.value)
                    ? (openBlock(), createElementBlock("div", {
                        key: 2,
                        class: "shade",
                        onClick: withModifiers(close, ["self"])
                    }, [
                        createBaseVNode("section", _hoisted_64$1, [
                            createBaseVNode("div", _hoisted_65$1, [
                                createBaseVNode("strong", null, toDisplayString(detail.value.name), 1),
                                (detail.value.data_kind)
                                    ? (openBlock(), createElementBlock("span", {
                                        key: 0,
                                        title: sourceBadge(detail.value.data_kind).title,
                                        style: normalizeStyle('font-size:11px;line-height:16px;padding:1px 7px;border-radius:4px;' + sourceBadge(detail.value.data_kind).style)
                                    }, toDisplayString(sourceBadge(detail.value.data_kind).label), 13, _hoisted_66$1))
                                    : createCommentVNode("v-if", true),
                                (detail.value.native_sensor && detail.value.simulation_eligible)
                                    ? (openBlock(), createElementBlock("button", {
                                        key: 1,
                                        class: "btn secondary",
                                        disabled: busy.value,
                                        onClick: _cache[38] || (_cache[38] = ($event) => (sensor('obj')))
                                    }, "OBJ 仿真", 8, _hoisted_67$1))
                                    : createCommentVNode("v-if", true),
                                (detail.value.native_sensor && detail.value.simulation_eligible)
                                    ? (openBlock(), createElementBlock("button", {
                                        key: 2,
                                        class: "btn secondary",
                                        disabled: busy.value,
                                        onClick: _cache[39] || (_cache[39] = ($event) => (sensor('gnd')))
                                    }, "GND 仿真", 8, _hoisted_68$1))
                                    : createCommentVNode("v-if", true),
                                createBaseVNode("div", _hoisted_69$1, [
                                    createBaseVNode("button", {
                                        class: "btn secondary",
                                        disabled: !canPreviousClip.value || switchingClip.value || loading.value || busy.value,
                                        onClick: _cache[40] || (_cache[40] = ($event) => (switchClip(-1))),
                                        title: "上一段 Clip (Page Up)"
                                    }, "‹ 上一段", 8, _hoisted_70$1),
                                    (clipPosition.value)
                                        ? (openBlock(), createElementBlock("span", _hoisted_71$1, toDisplayString(clipPosition.value.toLocaleString()) + " / " + toDisplayString(data.value.total.toLocaleString()) + " 段", 1))
                                        : createCommentVNode("v-if", true),
                                    createBaseVNode("button", {
                                        class: "btn secondary",
                                        disabled: !canNextClip.value || switchingClip.value || loading.value || busy.value,
                                        onClick: _cache[41] || (_cache[41] = ($event) => (switchClip(1))),
                                        title: "下一段 Clip (Page Down)"
                                    }, "下一段 ›", 8, _hoisted_72$1),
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

const _hoisted_1 = { class: "page" };
const _hoisted_2 = { class: "page-head" };
const _hoisted_3 = { style: { "display": "flex", "align-items": "center", "gap": "14px", "flex-wrap": "wrap" } };
const _hoisted_4 = { class: "tabs" };
const _hoisted_5 = { class: "head-actions" };
const _hoisted_6 = ["disabled"];
const _hoisted_7 = {
    key: 0,
    class: "alert-box danger"
};
const _hoisted_8 = {
    class: "wh-kpi-grid",
    style: { "grid-template-columns": "repeat(4,minmax(0,1fr))" }
};
const _hoisted_9 = { class: "wh-kpi blue" };
const _hoisted_10 = { class: "wh-kpi-val" };
const _hoisted_11 = { class: "wh-kpi-sub" };
const _hoisted_12 = { class: "wh-kpi-val" };
const _hoisted_13 = { class: "wh-kpi-sub" };
const _hoisted_14 = { class: "wh-kpi-val" };
const _hoisted_15 = { class: "wh-kpi-sub" };
const _hoisted_16 = { class: "wh-kpi purple" };
const _hoisted_17 = { class: "wh-kpi-val" };
const _hoisted_18 = { class: "wh-proj-strip" };
const _hoisted_19 = ["value"];
const _hoisted_20 = {
    class: "muted mono",
    style: { "margin-left": "auto", "font-size": "12px" }
};
const _hoisted_21 = { class: "wh-charts-grid" };
const _hoisted_22 = { class: "wh-sec-head" };
const _hoisted_23 = { class: "muted mono" };
const _hoisted_24 = {
    key: 0,
    style: { "display": "flex", "flex-wrap": "wrap", "gap": "4px", "padding": "6px" }
};
const _hoisted_25 = ["onClick"];
const _hoisted_26 = {
    key: 1,
    class: "wh-real-chart"
};
const _hoisted_27 = { class: "wh-real-ring" };
const _hoisted_28 = {
    viewBox: "0 0 120 120",
    "aria-label": "标签 Clip 数分布"
};
const _hoisted_29 = ["stroke", "stroke-dasharray", "stroke-dashoffset", "aria-label", "onClick", "onKeydown"];
const _hoisted_30 = { class: "wh-real-ring-label" };
const _hoisted_31 = { class: "wh-real-legend" };
const _hoisted_32 = ["title", "onClick"];
const _hoisted_33 = {
    key: 2,
    class: "muted",
    style: { "padding": "28px", "text-align": "center", "font-size": "12px" }
};
const _hoisted_34 = { class: "wh-proj-strip" };
const _hoisted_35 = { value: "" };
const _hoisted_36 = ["value"];
const _hoisted_37 = {
    class: "muted",
    style: { "margin-left": "auto" }
};
const _hoisted_38 = {
    class: "wh-kpi-grid",
    style: { "grid-template-columns": "repeat(4,minmax(0,1fr))" }
};
const _hoisted_39 = { class: "wh-kpi-val" };
const _hoisted_40 = { class: "wh-kpi-sub" };
const _hoisted_41 = { class: "wh-kpi-val" };
const _hoisted_42 = { class: "wh-kpi emerald" };
const _hoisted_43 = { class: "wh-kpi-val" };
const _hoisted_44 = { class: "wh-kpi amber" };
const _hoisted_45 = { class: "wh-kpi-val" };
const _hoisted_46 = { class: "wh-kpi-sub" };
const _hoisted_47 = { class: "wh-charts-grid" };
const _hoisted_48 = { class: "wh-sec-head" };
const _hoisted_49 = ["onClick"];
const _hoisted_50 = { class: "sim-module-summary" };
const _hoisted_51 = {
    key: 0,
    class: "wh-donut-body"
};
const _hoisted_52 = { class: "wh-conic-hole" };
const _hoisted_53 = { class: "wh-conic-hole" };
const _hoisted_54 = { class: "wh-leg-col sim-scroll" };
const _hoisted_55 = ["onClick"];
const _hoisted_56 = ["title"];
const _hoisted_57 = {
    key: 1,
    class: "muted",
    style: { "padding": "32px", "text-align": "center" }
};
const _hoisted_58 = {
    key: 2,
    class: "muted"
};
const _hoisted_59 = { class: "panel wh-card" };
const _hoisted_60 = { class: "wh-donut-body" };
const _hoisted_61 = { class: "wh-conic-hole" };
const _hoisted_62 = { class: "wh-leg-col sim-scroll" };
const _hoisted_63 = ["onClick"];
const _hoisted_64 = { class: "wh-sec-head" };
const _hoisted_65 = { class: "tsr-detail-tools" };
const _hoisted_66 = { class: "muted" };
const _hoisted_67 = {
    key: 0,
    class: "wh-cls-grid sim-classes"
};
const _hoisted_68 = ["onClick"];
const _hoisted_69 = { class: "wh-cls-top" };
const _hoisted_70 = ["title"];
const _hoisted_71 = { class: "wh-hbar-track" };
const _hoisted_72 = {
    key: 1,
    class: "muted",
    style: { "padding": "32px", "text-align": "center" }
};
const _sfc_main = defineComponent({
    __name: 'WarehouseView',
    setup(__props) {
        const route = useRoute();
        const router = useRouter();
        const tab = ref("real");
        const loading = ref(false);
        const error = ref("");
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
        ];
        const clipProjects = ref([]);
        const clipProject = ref("");
        const clipTotal = ref(0);
        const clipDimMap = ref({});
        const clipCoverage = ref({});
        const clipQuality = ref({});
        const qualityNames = { verified: "已验证", weak: "弱证据", none: "无", confident: "校准高置信", pending: "待确认", conflict: "冲突", unknown: "未知" };
        const clipEvidence = ref({});
        const clipScope = ref("accepted");
        let clipRequest;
        const clipLoading = ref(false);
        const simCountry = ref("");
        const simStats = ref(null);
        const simLoading = ref(false);
        const palette = ["#3b82f6", "#10b981", "#f59e0b", "#a855f7", "#ec4899", "#06b6d4", "#f97316", "#84cc16"];
        function makeConicDonut(items) {
            const total = items.reduce((s, x) => s + x.count, 0);
            let acc = 0;
            const parts = items.map((x, i) => {
                const from = acc;
                acc += (x.count / Math.max(1, total)) * 100;
                return `${palette[i % palette.length]} ${from.toFixed(2)}% ${acc.toFixed(2)}%`;
            });
            return {
                total,
                bg: items.length ? `conic-gradient(${parts.join(",")})` : "rgba(255,255,255,0.06)",
                legend: items.map((x, i) => ({
                    ...x,
                    pct: Math.round((x.count / Math.max(1, total)) * 100),
                    color: palette[i % palette.length],
                })),
            };
        }
        function realDistribution(list) {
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
        function facetPercent(pct) {
            return pct > 0 && pct < 0.01 ? "<0.01" : pct.toFixed(pct < 1 ? 2 : 1);
        }
        const realClipProjects = computed(() => {
            const list = clipProjects.value || [];
            const filtered = list.filter((p) => !/^E2E_SI_/i.test(String(p.project || "")));
            return filtered.length ? filtered : list;
        });
        const clipCards = computed(() => CLIP_DIMS.map((d) => ({ ...d, ...realDistribution(clipDimMap.value[d.key] || []) })));
        const simQuotaRate = computed(() => {
            const p = Number(simStats.value?.targets_planned || 0);
            const a = Number(simStats.value?.targets_actual || 0);
            if (!p)
                return "—";
            return `${Math.min(100, (a / p) * 100).toFixed(1)}%`;
        });
        const moduleCharts = computed(() => [
            { module: "TSR", title: "TSR 标牌产出", unit: "标牌实例", donut: makeConicDonut(simStats.value?.tsr_categories || []) },
            { module: "OBJ", title: "OBJ 合成目标", unit: "目标实例", donut: makeConicDonut(simStats.value?.obj_classes || []) },
            { module: "GND", title: "GND 标线产出", unit: "标线帧", donut: makeConicDonut(simStats.value?.gnd_classes || []) },
        ].map(x => ({ ...x, stats: (simStats.value?.modules || []).find((m) => m.name === x.module) || { frames: 0, jobs: 0, targets: 0, synthetic_frames: 0 } })));
        const simCountryDonut = computed(() => makeConicDonut((simStats.value?.countries || []).map((x) => ({ name: x.name, count: x.frames }))));
        const simTsrClasses = computed(() => {
            const list = simStats.value?.tsr_classes || [];
            const max = Math.max(1, ...list.map((x) => x.count));
            return list.map((x) => ({ ...x, pct: Math.round(x.count / max * 100) }));
        });
        const tsrDialog = ref(null);
        const tsrSearch = ref("");
        const visibleTsrClasses = computed(() => simTsrClasses.value.filter((x) => x.name.toLowerCase().includes(tsrSearch.value.trim().toLowerCase())));
        function openTsrDetails() {
            tsrSearch.value = "";
            tsrDialog.value?.showModal();
        }
        const displayClass = (name) => ({ car: "小车", truck: "卡车", pedestrian: "行人", motorcycle: "摩托车", bicycle: "自行车",
            van: "厢式车", suv: "SUV", pickup: "皮卡", forklift: "叉车", rider: "骑行者", lane_solid_white: "白色实线",
            lane_dashed_white: "白色虚线", lane_solid_yellow: "黄色实线", lane_dashed_yellow: "黄色虚线" }[name] || name);
        function fmtCompact(n) { return n >= 10000 ? (n / 10000).toFixed(1) + "w" : n.toLocaleString(); }
        function openSimTasks(module = "ALL", country = simCountry.value, cls = "") {
            tsrDialog.value?.close();
            router.push({ path: "/tasks", query: { output: "1", module, ...(country ? { country } : {}), ...(cls ? { class: cls } : {}) } });
        }
        async function loadClipDims() {
            clipRequest?.abort();
            const request = clipRequest = new AbortController();
            clipLoading.value = true;
            try {
                const p = clipProject.value ? `&project=${encodeURIComponent(clipProject.value)}` : "";
                const response = await fetch(`/api/clip-flow?all_dims=1&scope=${clipScope.value}${p}`, { signal: request.signal });
                const result = await response.json();
                if (!response.ok || !result.ok)
                    throw new Error(result.error || "分布加载失败");
                clipProjects.value = result.projects || [];
                clipProject.value = result.project;
                clipTotal.value = result.total;
                if (request.signal.aborted)
                    return;
                clipDimMap.value = result.dimensions || {};
                clipCoverage.value = result.coverage || {};
                clipQuality.value = result.quality || {};
                clipEvidence.value = result.evidence_status || {};
            }
            catch (e) {
                if (!request.signal.aborted)
                    error.value = e.message;
            }
            finally {
                if (!request.signal.aborted)
                    clipLoading.value = false;
            }
        }
        async function loadSimStats() {
            simLoading.value = true;
            try {
                const q = simCountry.value ? `?country=${encodeURIComponent(simCountry.value)}` : "";
                const r = await fetch(`/api/warehouse/sim_stats${q}`);
                if (r.ok)
                    simStats.value = await r.json();
            }
            finally {
                simLoading.value = false;
            }
        }
        async function load() {
            loading.value = true;
            error.value = "";
            try {
                if (tab.value === "real") {
                    const [md, pd] = await Promise.all([
                        fetch("/api/mining/projects").then(r => r.json()),
                        fetch("/api/mining/pools").then(r => r.json()),
                        loadClipDims(),
                    ]);
                    miningTotalFrames.value = Number(md.total_assets || 0);
                    miningProjectCount.value = (md.projects || []).length;
                    const pools = (pd.pools || []).filter((p) => p.state === "done");
                    cleanPoolsCount.value = pools.length;
                    cleanPoolsFrames.value = pools.reduce((sum, p) => sum + Number(p.frame_count || 0), 0);
                }
                else if (tab.value === "sim") {
                    await loadSimStats();
                }
            }
            catch (e) {
                error.value = e?.message || String(e);
            }
            finally {
                loading.value = false;
            }
        }
        function sendSelection(project, ids) {
            sessionStorage.setItem("warehouse-clip-selection", JSON.stringify({ project, ids }));
            router.push({ path: "/cleaning", query: { selection: "warehouse" } });
        }
        function openFacet(dim, val) {
            router.push({ path: "/warehouse", query: { tab: "clips", project: clipProject.value, dim, val, scope: clipScope.value } });
            tab.value = "clips";
        }
        watch(tab, () => void load());
        watch(() => route.query.tab, (value) => {
            if (value === "datasets") {
                router.replace({ path: "/tasks", query: { output: "1" } });
                return;
            }
            if (value === "real" || value === "clips" || value === "sim")
                tab.value = value;
        });
        onMounted(() => {
            const qt = String(route.query.tab || "");
            if (qt === "datasets") {
                router.replace({ path: "/tasks", query: { output: "1" } });
                return;
            }
            if (qt === "sim" || qt === "clips" || qt === "real")
                tab.value = qt;
            load();
        });
        onUnmounted(() => clipRequest?.abort());
        return (_ctx, _cache) => {
            return (openBlock(), createElementBlock("div", _hoisted_1, [
                createCommentVNode(" 统一顶栏：真实与仿真彻底分开，已移除 Tar 交付包 "),
                createBaseVNode("div", _hoisted_2, [
                    createBaseVNode("div", _hoisted_3, [
                        _cache[15] || (_cache[15] = createBaseVNode("h1", null, "数据仓库", -1)),
                        createBaseVNode("div", _hoisted_4, [
                            createBaseVNode("button", {
                                type: "button",
                                class: normalizeClass({ active: tab.value === 'real' }),
                                onClick: _cache[0] || (_cache[0] = ($event) => (tab.value = 'real'))
                            }, " 真实数据分布 ", 2),
                            createBaseVNode("button", {
                                type: "button",
                                class: normalizeClass({ active: tab.value === 'clips' }),
                                onClick: _cache[1] || (_cache[1] = ($event) => (tab.value = 'clips'))
                            }, " Clip 检索与判定 ", 2),
                            createBaseVNode("button", {
                                type: "button",
                                class: normalizeClass({ active: tab.value === 'sim' }),
                                onClick: _cache[2] || (_cache[2] = ($event) => (tab.value = 'sim'))
                            }, " 仿真产出 ", 2)
                        ])
                    ]),
                    createBaseVNode("div", _hoisted_5, [
                        createBaseVNode("button", {
                            type: "button",
                            class: "btn secondary",
                            disabled: loading.value,
                            onClick: load
                        }, [
                            createVNode(_sfc_main$2, {
                                name: "refresh",
                                size: 14
                            }),
                            createBaseVNode("span", null, toDisplayString(loading.value ? "同步中…" : "刷新"), 1)
                        ], 8, _hoisted_6)
                    ])
                ]),
                (error.value)
                    ? (openBlock(), createElementBlock("div", _hoisted_7, [
                        createVNode(_sfc_main$2, {
                            name: "alert",
                            size: 15
                        }),
                        createBaseVNode("span", null, toDisplayString(error.value), 1)
                    ]))
                    : createCommentVNode("v-if", true),
                createCommentVNode(" ==================== TAB 1: 真实数据分布（Clip 9 维环形饼图） ==================== "),
                (tab.value === 'real')
                    ? (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                        createBaseVNode("div", _hoisted_8, [
                            createBaseVNode("div", _hoisted_9, [
                                _cache[16] || (_cache[16] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "全平台已索引原始帧", -1)),
                                createBaseVNode("strong", _hoisted_10, toDisplayString(fmtCompact(miningTotalFrames.value)), 1),
                                createBaseVNode("span", _hoisted_11, toDisplayString(miningProjectCount.value) + " 个区域项目", 1)
                            ]),
                            createBaseVNode("div", {
                                class: "wh-kpi cyan wh-kpi-link",
                                role: "button",
                                tabindex: "0",
                                onClick: _cache[3] || (_cache[3] = ($event) => (unref(router).push({ path: '/warehouse', query: { tab: 'clips', project: clipProject.value } }))),
                                onKeydown: _cache[4] || (_cache[4] = withKeys(($event) => (unref(router).push({ path: '/warehouse', query: { tab: 'clips', project: clipProject.value } })), ["enter"]))
                            }, [
                                _cache[17] || (_cache[17] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "当前项目 Clip", -1)),
                                createBaseVNode("strong", _hoisted_12, toDisplayString(clipTotal.value.toLocaleString()), 1),
                                createBaseVNode("span", _hoisted_13, toDisplayString(clipProject.value || "—"), 1)
                            ], 32),
                            createBaseVNode("div", {
                                class: "wh-kpi emerald wh-kpi-link",
                                role: "button",
                                tabindex: "0",
                                onClick: _cache[5] || (_cache[5] = ($event) => (unref(router).push('/cleaning'))),
                                onKeydown: _cache[6] || (_cache[6] = withKeys(($event) => (unref(router).push('/cleaning')), ["enter"]))
                            }, [
                                _cache[18] || (_cache[18] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "全平台已完成清洗帧", -1)),
                                createBaseVNode("strong", _hoisted_14, toDisplayString(cleanPoolsFrames.value.toLocaleString()), 1),
                                createBaseVNode("span", _hoisted_15, toDisplayString(cleanPoolsCount.value) + " 个清洗池", 1)
                            ], 32),
                            createBaseVNode("div", _hoisted_16, [
                                _cache[19] || (_cache[19] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "已接入 Clip 项目", -1)),
                                createBaseVNode("strong", _hoisted_17, toDisplayString(clipProjects.value.length), 1),
                                _cache[20] || (_cache[20] = createBaseVNode("span", { class: "wh-kpi-sub" }, "十维数据分布", -1))
                            ])
                        ]),
                        createCommentVNode(" 简洁下拉筛选条 "),
                        createBaseVNode("div", _hoisted_18, [
                            _cache[21] || (_cache[21] = createBaseVNode("span", { class: "wh-strip-lbl" }, "项目 / 区域", -1)),
                            withDirectives(createBaseVNode("select", {
                                "onUpdate:modelValue": _cache[7] || (_cache[7] = ($event) => ((clipProject).value = $event)),
                                class: "wh-select",
                                onChange: loadClipDims
                            }, [
                                (openBlock(true), createElementBlock(Fragment, null, renderList(realClipProjects.value, (p) => {
                                    return (openBlock(), createElementBlock("option", {
                                        key: p.project,
                                        value: p.project
                                    }, toDisplayString(p.project), 9, _hoisted_19));
                                }), 128))
                            ], 544), [
                                [vModelSelect, clipProject.value]
                            ]),
                            createBaseVNode("span", _hoisted_20, toDisplayString(clipLoading.value ? "同步中…" : `${clipTotal.value.toLocaleString()} 段 Clip · 检测 ${(clipEvidence.value.detection?.done || 0).toLocaleString()} 段 · 上下文 ${(clipEvidence.value.context?.done || 0).toLocaleString()} 段`), 1)
                        ]),
                        createBaseVNode("div", _hoisted_21, [
                            (openBlock(true), createElementBlock(Fragment, null, renderList(clipCards.value, (card) => {
                                return (openBlock(), createElementBlock("section", {
                                    key: card.key,
                                    class: "panel wh-card"
                                }, [
                                    createBaseVNode("div", _hoisted_22, [
                                        createBaseVNode("strong", null, toDisplayString(card.label), 1),
                                        createBaseVNode("span", _hoisted_23, "有标签 " + toDisplayString((clipCoverage.value[card.key] || 0).toLocaleString() + "/" + clipTotal.value.toLocaleString()), 1)
                                    ]),
                                    (clipQuality.value[card.key])
                                        ? (openBlock(), createElementBlock("div", _hoisted_24, [
                                            (openBlock(), createElementBlock(Fragment, null, renderList(qualityNames, (label, key) => {
                                                return withDirectives(createBaseVNode("button", {
                                                    key: key,
                                                    class: "btn sm secondary",
                                                    onClick: ($event) => (unref(router).push({ path: '/warehouse', query: { tab: 'clips', project: clipProject.value, dim: card.key, quality: key, scope: clipScope.value } }))
                                                }, toDisplayString(label) + " " + toDisplayString(clipQuality.value[card.key][key]), 9, _hoisted_25), [
                                                    [vShow, clipQuality.value[card.key][key] > 0]
                                                ]);
                                            }), 64))
                                        ]))
                                        : createCommentVNode("v-if", true),
                                    (card.slices.length)
                                        ? (openBlock(), createElementBlock("div", _hoisted_26, [
                                            createBaseVNode("div", _hoisted_27, [
                                                (openBlock(), createElementBlock("svg", _hoisted_28, [
                                                    (openBlock(true), createElementBlock(Fragment, null, renderList(card.slices, (slice) => {
                                                        return (openBlock(), createElementBlock("circle", {
                                                            key: slice.name,
                                                            class: "wh-real-slice",
                                                            cx: "60",
                                                            cy: "60",
                                                            r: "46",
                                                            pathLength: "100",
                                                            fill: "none",
                                                            "stroke-width": "24",
                                                            stroke: slice.color,
                                                            "stroke-dasharray": slice.share + ' ' + (100 - slice.share),
                                                            "stroke-dashoffset": -slice.offset,
                                                            transform: "rotate(-90 60 60)",
                                                            role: "button",
                                                            "aria-label": slice.name + '，' + slice.count + ' 段 Clip',
                                                            tabindex: "0",
                                                            onClick: ($event) => (openFacet(card.key, slice.name)),
                                                            onKeydown: [
                                                                withKeys(withModifiers(($event) => (openFacet(card.key, slice.name)), ["prevent"]), ["enter"]),
                                                                withKeys(withModifiers(($event) => (openFacet(card.key, slice.name)), ["prevent"]), ["space"])
                                                            ]
                                                        }, [
                                                            createBaseVNode("title", null, toDisplayString(slice.name) + " · " + toDisplayString(slice.count.toLocaleString()) + " 段 Clip · " + toDisplayString(facetPercent(slice.pct)) + "%", 1)
                                                        ], 40, _hoisted_29));
                                                    }), 128))
                                                ])),
                                                createBaseVNode("div", _hoisted_30, [
                                                    createBaseVNode("b", null, toDisplayString((clipCoverage.value[card.key] || 0).toLocaleString()), 1),
                                                    _cache[22] || (_cache[22] = createBaseVNode("small", null, "Clip数", -1))
                                                ])
                                            ]),
                                            createBaseVNode("div", _hoisted_31, [
                                                (openBlock(true), createElementBlock(Fragment, null, renderList(card.slices, (slice) => {
                                                    return (openBlock(), createElementBlock("button", {
                                                        key: slice.name,
                                                        class: "wh-real-legend-row",
                                                        title: slice.name + ' · ' + slice.count.toLocaleString() + ' 段 Clip',
                                                        onClick: ($event) => (openFacet(card.key, slice.name))
                                                    }, [
                                                        createBaseVNode("i", {
                                                            style: normalizeStyle({ background: slice.color })
                                                        }, null, 4),
                                                        createBaseVNode("span", null, toDisplayString(slice.name), 1),
                                                        createBaseVNode("b", null, toDisplayString(slice.count.toLocaleString()), 1),
                                                        createBaseVNode("small", null, toDisplayString(facetPercent(slice.pct)) + "%", 1)
                                                    ], 8, _hoisted_32));
                                                }), 128))
                                            ])
                                        ]))
                                        : (openBlock(), createElementBlock("div", _hoisted_33, "暂无标签"))
                                ]));
                            }), 128))
                        ])
                    ], 64))
                    : (tab.value === 'sim')
                        ? (openBlock(), createElementBlock(Fragment, { key: 2 }, [
                            createBaseVNode("div", _hoisted_34, [
                                _cache[23] || (_cache[23] = createBaseVNode("span", { class: "wh-strip-lbl" }, "国家 / 区域", -1)),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[8] || (_cache[8] = ($event) => ((simCountry).value = $event)),
                                    class: "wh-select",
                                    onChange: loadSimStats
                                }, [
                                    createBaseVNode("option", _hoisted_35, "全部国家（" + toDisplayString((simStats.value?.countries || []).length) + "）", 1),
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(simStats.value?.countries || [], (c) => {
                                        return (openBlock(), createElementBlock("option", {
                                            key: c.name,
                                            value: c.name
                                        }, toDisplayString(c.name) + " · " + toDisplayString(c.frames.toLocaleString()) + " 帧", 9, _hoisted_36));
                                    }), 128))
                                ], 544), [
                                    [vModelSelect, simCountry.value]
                                ]),
                                createBaseVNode("span", _hoisted_37, toDisplayString(simLoading.value ? '汇总中…' : '实际仿真产出 · 图像与标注配对'), 1),
                                createBaseVNode("button", {
                                    class: "btn secondary",
                                    onClick: _cache[9] || (_cache[9] = ($event) => (openSimTasks()))
                                }, "查看产出任务 →")
                            ]),
                            createBaseVNode("div", _hoisted_38, [
                                createBaseVNode("button", {
                                    class: "wh-kpi blue wh-kpi-link",
                                    onClick: _cache[10] || (_cache[10] = ($event) => (openSimTasks()))
                                }, [
                                    _cache[24] || (_cache[24] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "仿真数据集", -1)),
                                    createBaseVNode("strong", _hoisted_39, toDisplayString((simStats.value?.total_jobs || 0).toLocaleString()), 1),
                                    createBaseVNode("span", _hoisted_40, toDisplayString(simCountry.value || '全部国家'), 1)
                                ]),
                                createBaseVNode("button", {
                                    class: "wh-kpi cyan wh-kpi-link",
                                    onClick: _cache[11] || (_cache[11] = ($event) => (openSimTasks()))
                                }, [
                                    _cache[25] || (_cache[25] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "仿真总帧数", -1)),
                                    createBaseVNode("strong", _hoisted_41, toDisplayString((simStats.value?.total_frames || 0).toLocaleString()), 1),
                                    _cache[26] || (_cache[26] = createBaseVNode("span", { class: "wh-kpi-sub" }, "实际输出帧", -1))
                                ]),
                                createBaseVNode("div", _hoisted_42, [
                                    _cache[27] || (_cache[27] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "TSR / OBJ 合成实例", -1)),
                                    createBaseVNode("strong", _hoisted_43, toDisplayString((simStats.value?.total_targets || 0).toLocaleString()), 1),
                                    _cache[28] || (_cache[28] = createBaseVNode("span", { class: "wh-kpi-sub" }, "逐帧合成标牌与障碍物", -1))
                                ]),
                                createBaseVNode("div", _hoisted_44, [
                                    _cache[29] || (_cache[29] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "TSR 配额达成率", -1)),
                                    createBaseVNode("strong", _hoisted_45, toDisplayString(simQuotaRate.value), 1),
                                    createBaseVNode("span", _hoisted_46, "实产 " + toDisplayString((simStats.value?.targets_actual || 0).toLocaleString()) + " / 计划 " + toDisplayString((simStats.value?.targets_planned || 0).toLocaleString()), 1)
                                ])
                            ]),
                            createBaseVNode("div", _hoisted_47, [
                                (openBlock(true), createElementBlock(Fragment, null, renderList(moduleCharts.value, (card) => {
                                    return (openBlock(), createElementBlock("section", {
                                        key: card.module,
                                        class: "panel wh-card"
                                    }, [
                                        createBaseVNode("div", _hoisted_48, [
                                            createBaseVNode("strong", null, toDisplayString(card.title), 1),
                                            createBaseVNode("button", {
                                                class: "btn sm secondary",
                                                onClick: ($event) => (openSimTasks(card.module))
                                            }, "任务 " + toDisplayString(card.stats.jobs) + " →", 9, _hoisted_49)
                                        ]),
                                        createBaseVNode("div", _hoisted_50, [
                                            createBaseVNode("span", null, [
                                                createBaseVNode("b", null, toDisplayString(card.stats.frames.toLocaleString()), 1),
                                                _cache[30] || (_cache[30] = createTextVNode(" 输出帧", -1))
                                            ]),
                                            createBaseVNode("span", null, [
                                                createBaseVNode("b", null, toDisplayString(card.donut.total.toLocaleString()), 1),
                                                createTextVNode(" " + toDisplayString(card.unit), 1)
                                            ])
                                        ]),
                                        (card.donut.legend.length)
                                            ? (openBlock(), createElementBlock("div", _hoisted_51, [
                                                (card.module === 'TSR')
                                                    ? (openBlock(), createElementBlock("button", {
                                                        key: 0,
                                                        type: "button",
                                                        class: "wh-conic-lg sim-ring-button",
                                                        style: normalizeStyle({ background: card.donut.bg }),
                                                        title: "查看 TSR 标牌细类分布",
                                                        onClick: openTsrDetails
                                                    }, [
                                                        createBaseVNode("span", _hoisted_52, [
                                                            createBaseVNode("b", null, toDisplayString(card.donut.total.toLocaleString()), 1),
                                                            _cache[31] || (_cache[31] = createBaseVNode("span", null, "查看细类 ↗", -1))
                                                        ])
                                                    ], 4))
                                                    : (openBlock(), createElementBlock("div", {
                                                        key: 1,
                                                        class: "wh-conic-lg",
                                                        style: normalizeStyle({ background: card.donut.bg })
                                                    }, [
                                                        createBaseVNode("div", _hoisted_53, [
                                                            createBaseVNode("b", null, toDisplayString(card.donut.total.toLocaleString()), 1),
                                                            createBaseVNode("span", null, toDisplayString(card.unit), 1)
                                                        ])
                                                    ], 4)),
                                                createBaseVNode("div", _hoisted_54, [
                                                    (openBlock(true), createElementBlock(Fragment, null, renderList(card.donut.legend, (x) => {
                                                        return (openBlock(), createElementBlock("button", {
                                                            key: x.name,
                                                            class: "wh-leg-row sim-legend-btn",
                                                            onClick: ($event) => (openSimTasks(card.module, simCountry.value, x.name))
                                                        }, [
                                                            createBaseVNode("i", {
                                                                style: normalizeStyle({ background: x.color })
                                                            }, null, 4),
                                                            createBaseVNode("span", {
                                                                title: x.name
                                                            }, toDisplayString(displayClass(x.name)), 9, _hoisted_56),
                                                            createBaseVNode("b", null, [
                                                                createTextVNode(toDisplayString(x.count.toLocaleString()) + " ", 1),
                                                                createBaseVNode("small", null, toDisplayString(x.pct) + "%", 1)
                                                            ])
                                                        ], 8, _hoisted_55));
                                                    }), 128))
                                                ])
                                            ]))
                                            : (openBlock(), createElementBlock("div", _hoisted_57, "暂无实际产出")),
                                        (card.module === 'GND')
                                            ? (openBlock(), createElementBlock("small", _hoisted_58, toDisplayString((card.stats.frames - card.stats.synthetic_frames).toLocaleString()) + " 帧无新增标线像素 / 未具备标线证据", 1))
                                            : createCommentVNode("v-if", true)
                                    ]));
                                }), 128)),
                                createBaseVNode("section", _hoisted_59, [
                                    _cache[33] || (_cache[33] = createBaseVNode("div", { class: "wh-sec-head" }, [
                                        createBaseVNode("strong", null, "全部国家 / 区域 · 仿真帧分布")
                                    ], -1)),
                                    createBaseVNode("div", _hoisted_60, [
                                        createBaseVNode("div", {
                                            class: "wh-conic-lg",
                                            style: normalizeStyle({ background: simCountryDonut.value.bg })
                                        }, [
                                            createBaseVNode("div", _hoisted_61, [
                                                createBaseVNode("b", null, toDisplayString(simCountryDonut.value.total.toLocaleString()), 1),
                                                _cache[32] || (_cache[32] = createBaseVNode("span", null, "帧", -1))
                                            ])
                                        ], 4),
                                        createBaseVNode("div", _hoisted_62, [
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(simCountryDonut.value.legend, (x) => {
                                                return (openBlock(), createElementBlock("button", {
                                                    key: x.name,
                                                    class: "wh-leg-row sim-legend-btn",
                                                    onClick: ($event) => (openSimTasks('ALL', x.name))
                                                }, [
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ background: x.color })
                                                    }, null, 4),
                                                    createBaseVNode("span", null, toDisplayString(x.name), 1),
                                                    createBaseVNode("b", null, [
                                                        createTextVNode(toDisplayString(x.count.toLocaleString()) + " ", 1),
                                                        createBaseVNode("small", null, toDisplayString(x.pct) + "%", 1)
                                                    ])
                                                ], 8, _hoisted_63));
                                            }), 128))
                                        ])
                                    ])
                                ])
                            ]),
                            createBaseVNode("dialog", {
                                ref_key: "tsrDialog",
                                ref: tsrDialog,
                                class: "panel tsr-detail-dialog",
                                onClick: _cache[14] || (_cache[14] = withModifiers(($event) => (tsrDialog.value?.close()), ["self"]))
                            }, [
                                createBaseVNode("div", _hoisted_64, [
                                    createBaseVNode("strong", null, "TSR 标牌细类实际产出 · " + toDisplayString(simCountry.value || '全部国家'), 1),
                                    createBaseVNode("button", {
                                        class: "btn secondary",
                                        onClick: _cache[12] || (_cache[12] = ($event) => (tsrDialog.value?.close()))
                                    }, "关闭")
                                ]),
                                createBaseVNode("div", _hoisted_65, [
                                    withDirectives(createBaseVNode("input", {
                                        "onUpdate:modelValue": _cache[13] || (_cache[13] = ($event) => ((tsrSearch).value = $event)),
                                        placeholder: "搜索标牌类别",
                                        "aria-label": "搜索标牌类别"
                                    }, null, 512), [
                                        [vModelText, tsrSearch.value]
                                    ]),
                                    createBaseVNode("span", _hoisted_66, toDisplayString(visibleTsrClasses.value.length) + " / " + toDisplayString(simTsrClasses.value.length) + " 类", 1)
                                ]),
                                (visibleTsrClasses.value.length)
                                    ? (openBlock(), createElementBlock("div", _hoisted_67, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(visibleTsrClasses.value, (c) => {
                                            return (openBlock(), createElementBlock("button", {
                                                key: c.name,
                                                class: "wh-cls-item sim-legend-btn",
                                                onClick: ($event) => (openSimTasks('TSR', simCountry.value, c.name))
                                            }, [
                                                createBaseVNode("div", _hoisted_69, [
                                                    createBaseVNode("span", {
                                                        class: "mono",
                                                        title: c.name
                                                    }, toDisplayString(c.name), 9, _hoisted_70),
                                                    createBaseVNode("b", null, toDisplayString(c.count.toLocaleString()), 1)
                                                ]),
                                                createBaseVNode("div", _hoisted_71, [
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ width: c.pct + '%' })
                                                    }, null, 4)
                                                ])
                                            ], 8, _hoisted_68));
                                        }), 128))
                                    ]))
                                    : (openBlock(), createElementBlock("div", _hoisted_72, "暂无匹配类别"))
                            ], 512)
                        ], 64))
                        : (openBlock(), createElementBlock(Fragment, { key: 3 }, [
                            createCommentVNode(" ==================== TAB 4: Clip 分布与判定 ==================== "),
                            (openBlock(), createBlock(_sfc_main$1, {
                                key: String(unref(route).fullPath),
                                onPool: sendSelection
                            }))
                        ], 64))
            ]));
        };
    }
});

export { _sfc_main as default };
