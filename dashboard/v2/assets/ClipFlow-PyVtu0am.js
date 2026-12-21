import { d as defineComponent, r as ref, o as onMounted, a as onUnmounted, A as openBlock, c as createElementBlock, e as createBaseVNode, i as withDirectives, v as vModelSelect, F as Fragment, j as renderList, t as toDisplayString, l as vModelText, b as createCommentVNode, m as vModelCheckbox, h as createTextVNode, C as normalizeClass, q as withModifiers, n as createBlock, p as withCtx, D as normalizeStyle, x as useRoute, y as computed, z as resolveComponent, s as useRouter } from './index-BhVdU1-G.js';

const _hoisted_1 = { class: "flow" };
const _hoisted_2 = { class: "panel" };
const _hoisted_3 = { class: "bar" };
const _hoisted_4 = ["value"];
const _hoisted_5 = ["value"];
const _hoisted_6 = ["value"];
const _hoisted_7 = ["disabled"];
const _hoisted_8 = ["value"];
const _hoisted_9 = {
    key: 0,
    style: { "display": "grid", "gap": "8px" }
};
const _hoisted_10 = { class: "bar" };
const _hoisted_11 = {
    class: "muted",
    style: { "display": "inline-flex", "align-items": "center", "gap": "4px" }
};
const _hoisted_12 = {
    class: "muted",
    style: { "display": "inline-flex", "align-items": "center", "gap": "4px" },
    title: "每 N 帧取 1 帧；1 = 全收/default 0.5s sampling"
};
const _hoisted_13 = ["disabled"];
const _hoisted_14 = {
    key: 0,
    class: "bar",
    style: { "margin-top": "-2px" }
};
const _hoisted_15 = { class: "muted" };
const _hoisted_16 = { class: "muted" };
const _hoisted_17 = { class: "muted" };
const _hoisted_18 = ["title"];
const _hoisted_19 = {
    key: 1,
    class: "bar",
    style: { "margin-top": "10px" }
};
const _hoisted_20 = {
    class: "muted",
    style: { "display": "inline-flex", "align-items": "center", "gap": "4px" },
    title: "每 N 帧取 1 帧；1 = 全帧"
};
const _hoisted_21 = ["disabled"];
const _hoisted_22 = {
    key: 2,
    class: "bar"
};
const _hoisted_23 = {
    key: 3,
    class: "facets"
};
const _hoisted_24 = ["onClick"];
const _hoisted_25 = {
    key: 4,
    class: "facets"
};
const _hoisted_26 = ["onClick"];
const _hoisted_27 = { key: 0 };
const _hoisted_28 = {
    key: 0,
    role: "alert"
};
const _hoisted_29 = { class: "bar" };
const _hoisted_30 = ["disabled"];
const _hoisted_31 = ["disabled"];
const _hoisted_32 = ["disabled"];
const _hoisted_33 = {
    key: 3,
    class: "muted"
};
const _hoisted_34 = ["disabled"];
const _hoisted_35 = ["disabled"];
const _hoisted_36 = {
    key: 1,
    class: "panel"
};
const _hoisted_37 = { class: "cards" };
const _hoisted_38 = ["onClick"];
const _hoisted_39 = { class: "bar" };
const _hoisted_40 = ["aria-label", "checked", "onChange"];
const _hoisted_41 = { class: "muted" };
const _hoisted_42 = {
    key: 0,
    title: "含原生雷达点云、逐帧标注与标定",
    style: { "font-size": "11px", "line-height": "16px", "padding": "1px 7px", "border-radius": "4px", "background": "#0e7490", "color": "#e0f2fe" }
};
const _hoisted_43 = ["src"];
const _hoisted_44 = ["title"];
const _hoisted_45 = { class: "muted" };
const _hoisted_46 = {
    class: "panel review",
    role: "dialog",
    "aria-label": "片段复核"
};
const _hoisted_47 = { class: "bar" };
const _hoisted_48 = {
    key: 0,
    title: "含原生雷达点云、逐帧标注与标定",
    style: { "font-size": "11px", "line-height": "16px", "padding": "1px 7px", "border-radius": "4px", "background": "#0e7490", "color": "#e0f2fe" }
};
const _hoisted_49 = ["disabled"];
const _hoisted_50 = ["disabled"];
const _hoisted_51 = { class: "player-stage" };
const _hoisted_52 = ["src"];
const _hoisted_53 = ["viewBox"];
const _hoisted_54 = ["x", "y", "width", "height", "stroke", "stroke-width"];
const _hoisted_55 = ["x", "y", "width", "height", "fill"];
const _hoisted_56 = ["x", "y", "font-size"];
const _hoisted_57 = { class: "bar" };
const _hoisted_58 = ["disabled"];
const _hoisted_59 = { style: { "display": "inline-flex", "align-items": "center", "gap": "5px", "font-size": "12px", "cursor": "pointer" } };
const _hoisted_60 = ["max"];
const _hoisted_61 = {
    key: 0,
    class: "bar",
    style: { "font-size": "12px", "margin-top": "4px" }
};
const _hoisted_62 = {
    key: 0,
    class: "muted"
};
const _hoisted_63 = {
    key: 1,
    role: "alert"
};
const _hoisted_64 = { class: "bar" };
const _hoisted_65 = ["disabled", "onClick"];
const _hoisted_66 = {
    key: 2,
    class: "panel"
};
const _hoisted_67 = {
    key: 0,
    class: "panel",
    style: { "margin": "10px 0" }
};
const _hoisted_68 = { class: "muted" };
const _hoisted_69 = {
    class: "muted",
    style: { "font-size": "12px" }
};
const _hoisted_70 = {
    key: 0,
    class: "muted"
};
const _hoisted_71 = {
    key: 1,
    class: "muted"
};
const _hoisted_72 = {
    key: 2,
    class: "muted"
};
const _hoisted_73 = ["onClick"];
const _hoisted_74 = { class: "bar" };
const _hoisted_75 = ["disabled"];
const _hoisted_76 = {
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
        const vlmOnly = ref(route.query.vlm === "1");
        const qualityNames = { verified: "已验证", confident: "校准高置信", pending: "待确认", conflict: "互斥冲突", unknown: "未知" };
        const router = useRouter();
        const job = ref(String(route.query.job || ""));
        const project = ref(String(route.query.project || "")), dim = ref(String(route.query.dim || "time")), val = ref(String(route.query.val || "")), status = ref(""), q = ref("");
        const scope = ref("verified"), verifyDim = ref("scene"), verifyValues = ref(""), verifyFrames = ref(""), verifyNote = ref("");
        const page = ref(1), data = ref(null), selected = ref({});
        const detail = ref(null), frame = ref(0), note = ref(""), error = ref(""), busy = ref(false), loading = ref(false);
        function dimensionValue(k) {
            const ev = detail.value?.evidence;
            const confirmed = ev?.confirmed?.[k] || [];
            if (confirmed.length)
                return confirmed.join(" · ");
            if (ev?.manual?.[k])
                return "无（已人工核验）";
            if (!ev?.context && ["weather", "scene", "road_shape", "road_surface", "junction"].includes(k))
                return "待判定";
            return "尚无确认标签";
        }
        function dimensionCandidates(k) {
            const q = detail.value?.evidence?.quality?.[k];
            return (q?.pending || []).join(" · ");
        }
        const playing = ref(false), playSpeed = ref(6), buffering = ref(false), bufferDone = ref(0), playMode = ref(false);
        const showBoxes = ref(true), clipBoxes = ref({});
        const currentFrameMeta = computed(() => clipBoxes.value[String(frame.value)] || { width: 0, height: 0, boxes: [] });
        const currentFrameBoxes = computed(() => currentFrameMeta.value.boxes || []);
        const currentFrameSummary = computed(() => {
            const m = {};
            for (const b of currentFrameBoxes.value) {
                const k = String(b.label || "obj");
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
        let playTimer = 0;
        let playToken = 0;
        const ids = computed(() => Object.keys(selected.value));
        const ready = computed(() => scope.value === "verified" && ids.value.length > 0 && Object.values(selected.value).every(x => x.evidence_checked && !["queued", "running", "failed"].includes(x.state) && ["AUTO_PASS", "APPROVED"].includes(x.status)));
        let controller, record;
        let timer = 0, debounce = 0;
        const pageCursors = {};
        let cursorFilters = "";
        function image(id, i = -1, play = false) { return "/api/clip-flow/frame?id=" + id + "&frame=" + i + (play ? "&play=1" : ""); }
        async function load(n = 1) {
            controller?.abort();
            const current = controller = new AbortController();
            void loadIntake();
            loading.value = true;
            window.clearTimeout(timer);
            try {
                const query = new URLSearchParams({ quality: quality.value, scope: scope.value, job: job.value, project: project.value, dim: dim.value, val: val.value, status: status.value, q: q.value.trim(), vlm: vlmOnly.value ? "1" : "", page: String(n) });
                const filters = JSON.stringify([quality.value, scope.value, job.value, project.value, dim.value, val.value, status.value, q.value.trim(), vlmOnly.value]);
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
        const intakeOpen = ref(route.query.intake === "1"), intakePath = ref(""), intakeProject = ref(""), intakeStep = ref(1), intakeJobs = ref([]);
        const intakeEvent = ref(false), intakeSampleEvery = ref(10), intakeWindowSeconds = ref(15), intakeStrideSeconds = ref(7.5);
        const registerOpen = ref(false), nativePath = ref(""), nativeModule = ref("gnd"), nativeProject = ref("原始多传感器片段"), nativeStep = ref(1);
        async function loadIntake() {
            try {
                const d = await (await fetch("/api/clip-flow/intake")).json();
                if (d.ok)
                    intakeJobs.value = d.jobs;
            }
            catch { }
        }
        async function submitIntake() {
            if (!intakePath.value.trim() || !intakeProject.value.trim() || busy.value)
                return;
            busy.value = true;
            try {
                const d = await (await fetch("/api/raw/register_project", { method: "POST", headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ path: intakePath.value.trim(), project: intakeProject.value.trim(), step: Math.max(1, Math.min(100, Number(intakeStep.value) || 1)), event_window: intakeEvent.value, sample_every: Math.max(1, Number(intakeSampleEvery.value) || 10), window_seconds: Number(intakeWindowSeconds.value) || 15, stride_seconds: Number(intakeStrideSeconds.value) || 7.5 }) })).json();
                if (!d.ok)
                    throw new Error(d.error);
                intakePath.value = "";
                await loadIntake();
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
                val.value = "";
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
        async function sensor(module) {
            if (!detail.value?.id || busy.value)
                return;
            busy.value = true;
            try {
                const result = await (await fetch("/api/clip-flow/sensor?" + new URLSearchParams({ id: detail.value.id, module }))).json();
                if (!result.ok)
                    throw new Error(result.error);
                router.push({ path: "/workbench", query: { module, source: result.path, clip_uid: detail.value.id } });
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
        function reset() { job.value = ""; selected.value = {}; val.value = ""; status.value = ""; q.value = ""; data.value = null; load(); }
        function pick(x) {
            if (selected.value[x.id])
                delete selected.value[x.id];
            else if (ids.value.length < 100)
                selected.value[x.id] = x;
            else
                error.value = "每批最多 100 段";
        }
        async function inspect(x, initial = 0) {
            stopPlay();
            playMode.value = false;
            record?.abort();
            const current = record = new AbortController();
            note.value = "";
            frame.value = initial;
            detail.value = { ...x };
            clipBoxes.value = {};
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
        function stopPlay() {
            playToken++;
            playing.value = false;
            buffering.value = false;
            if (playTimer) {
                window.clearInterval(playTimer);
                playTimer = 0;
            }
        }
        async function togglePlay() {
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
            const token = ++playToken, id = detail.value.id;
            playMode.value = true;
            buffering.value = true;
            bufferDone.value = 0;
            const start = frame.value, ready = new Set();
            let next = 0;
            const preload = async () => {
                while (token === playToken && next < n) {
                    const i = (start + next++) % n;
                    try {
                        const im = new Image();
                        im.decoding = "async";
                        im.src = image(id, i, true);
                        await im.decode();
                    }
                    catch { }
                    if (token !== playToken)
                        return;
                    ready.add(i);
                    bufferDone.value = ready.size;
                }
            };
            Promise.all([preload(), preload(), preload()]);
            while (token === playToken && !ready.has(start)) {
                await new Promise(resolve => window.setTimeout(resolve, 30));
            }
            if (token !== playToken)
                return;
            buffering.value = false;
            playing.value = true;
            playTimer = window.setInterval(() => {
                if (!detail.value) {
                    stopPlay();
                    return;
                }
                const total = Math.max(1, Number(detail.value.n) || 1);
                const following = (frame.value + 1) % total;
                if (ready.has(following))
                    frame.value = following;
            }, Math.max(60, Math.round(1000 / playSpeed.value)));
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
        function close() { stopPlay(); playMode.value = false; record?.abort(); detail.value = null; }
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
            if (document.hidden)
                window.clearTimeout(timer);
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
        onUnmounted(() => { stopPlay(); document.removeEventListener("visibilitychange", onVisibilityChange); window.removeEventListener("keydown", keydown); controller?.abort(); record?.abort(); window.clearTimeout(timer); window.clearTimeout(debounce); });
        return (_ctx, _cache) => {
            const _component_router_link = resolveComponent("router-link");
            return (openBlock(), createElementBlock("div", _hoisted_1, [
                createBaseVNode("div", _hoisted_2, [
                    createBaseVNode("div", _hoisted_3, [
                        withDirectives(createBaseVNode("select", {
                            "onUpdate:modelValue": _cache[0] || (_cache[0] = ($event) => ((project).value = $event)),
                            "aria-label": "项目",
                            onChange: reset
                        }, [
                            (openBlock(true), createElementBlock(Fragment, null, renderList(data.value?.projects, (p) => {
                                return (openBlock(), createElementBlock("option", {
                                    key: p.project,
                                    value: p.project
                                }, toDisplayString(p.project), 9, _hoisted_4));
                            }), 128))
                        ], 544), [
                            [vModelSelect, project.value]
                        ]),
                        withDirectives(createBaseVNode("select", {
                            "onUpdate:modelValue": _cache[1] || (_cache[1] = ($event) => ((dim).value = $event)),
                            "aria-label": "分布维度",
                            onChange: _cache[2] || (_cache[2] = ($event) => { val.value = ''; load(); })
                        }, [
                            (openBlock(), createElementBlock(Fragment, null, renderList(dims, (label, k) => {
                                return createBaseVNode("option", {
                                    key: k,
                                    value: k
                                }, toDisplayString(label), 9, _hoisted_5);
                            }), 64))
                        ], 544), [
                            [vModelSelect, dim.value]
                        ]),
                        withDirectives(createBaseVNode("select", {
                            "onUpdate:modelValue": _cache[3] || (_cache[3] = ($event) => ((status).value = $event)),
                            "aria-label": "判定状态",
                            onChange: _cache[4] || (_cache[4] = ($event) => (load()))
                        }, [
                            _cache[44] || (_cache[44] = createBaseVNode("option", { value: "" }, "全部状态", -1)),
                            (openBlock(true), createElementBlock(Fragment, null, renderList(data.value?.statuses, (count, key) => {
                                return (openBlock(), createElementBlock("option", {
                                    key: key,
                                    value: key
                                }, toDisplayString(labels[key] || key) + " · " + toDisplayString(count), 9, _hoisted_6));
                            }), 128))
                        ], 544), [
                            [vModelSelect, status.value]
                        ]),
                        withDirectives(createBaseVNode("input", {
                            "onUpdate:modelValue": _cache[5] || (_cache[5] = ($event) => ((q).value = $event)),
                            placeholder: "搜索视频路径或 Clip ID",
                            onInput: search
                        }, null, 544), [
                            [vModelText, q.value]
                        ]),
                        createBaseVNode("button", {
                            class: "btn secondary",
                            onClick: _cache[6] || (_cache[6] = ($event) => (intakeOpen.value = !intakeOpen.value))
                        }, "导入原始数据"),
                        createBaseVNode("button", {
                            class: "btn secondary",
                            onClick: _cache[7] || (_cache[7] = ($event) => (registerOpen.value = !registerOpen.value))
                        }, "登记多传感器片段"),
                        createBaseVNode("button", {
                            class: "btn secondary",
                            disabled: busy.value || data.value?.syncing,
                            title: "每 15 分钟自动同步一次",
                            onClick: _cache[8] || (_cache[8] = ($event) => (act('sync', [])))
                        }, toDisplayString(data.value?.syncing ? '同步中…' : '同步索引'), 9, _hoisted_7),
                        (job.value || Object.keys(data.value?.jobs || {}).length)
                            ? withDirectives((openBlock(), createElementBlock("select", {
                                key: 0,
                                "onUpdate:modelValue": _cache[9] || (_cache[9] = ($event) => ((job).value = $event)),
                                onChange: _cache[10] || (_cache[10] = ($event) => (load())),
                                "aria-label": "模型任务"
                            }, [
                                _cache[45] || (_cache[45] = createBaseVNode("option", { value: "" }, "全部判定任务", -1)),
                                (openBlock(), createElementBlock(Fragment, null, renderList(['queued', 'running', 'failed', 'done'], (state) => {
                                    return createBaseVNode("option", {
                                        key: state,
                                        value: state
                                    }, toDisplayString(labels[state] || '已判定') + " " + toDisplayString(data.value?.jobs?.[state] || 0), 9, _hoisted_8);
                                }), 64))
                            ], 544)), [
                                [vModelSelect, job.value]
                            ])
                            : createCommentVNode("v-if", true)
                    ]),
                    (intakeOpen.value)
                        ? (openBlock(), createElementBlock("div", _hoisted_9, [
                            createBaseVNode("div", _hoisted_10, [
                                createBaseVNode("label", _hoisted_11, [
                                    withDirectives(createBaseVNode("input", {
                                        type: "checkbox",
                                        "onUpdate:modelValue": _cache[11] || (_cache[11] = ($event) => ((intakeEvent).value = $event))
                                    }, null, 512), [
                                        [vModelCheckbox, intakeEvent.value]
                                    ]),
                                    _cache[46] || (_cache[46] = createTextVNode(" 事件窗口", -1))
                                ]),
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[12] || (_cache[12] = ($event) => ((intakePath).value = $event)),
                                    style: { "flex": "1" },
                                    placeholder: "原始视频或图片目录"
                                }, null, 512), [
                                    [vModelText, intakePath.value]
                                ]),
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[13] || (_cache[13] = ($event) => ((intakeProject).value = $event)),
                                    placeholder: "项目名称"
                                }, null, 512), [
                                    [vModelText, intakeProject.value]
                                ]),
                                createBaseVNode("label", _hoisted_12, [
                                    (!intakeEvent.value)
                                        ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                            _cache[47] || (_cache[47] = createTextVNode("抽帧 ", -1)),
                                            withDirectives(createBaseVNode("input", {
                                                "onUpdate:modelValue": _cache[14] || (_cache[14] = ($event) => ((intakeStep).value = $event)),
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
                                            _cache[48] || (_cache[48] = createTextVNode(" 帧取 1", -1))
                                        ], 64))
                                        : (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                                            createTextVNode("事件窗口")
                                        ], 64))
                                ]),
                                createBaseVNode("button", {
                                    class: "btn",
                                    disabled: busy.value || !intakePath.value || !intakeProject.value,
                                    onClick: submitIntake
                                }, "入库与抽帧", 8, _hoisted_13),
                                createBaseVNode("button", {
                                    class: "btn secondary",
                                    onClick: loadIntake
                                }, "刷新任务")
                            ]),
                            (intakeEvent.value)
                                ? (openBlock(), createElementBlock("div", _hoisted_14, [
                                    createBaseVNode("label", _hoisted_15, [
                                        _cache[49] || (_cache[49] = createTextVNode("每 ", -1)),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[15] || (_cache[15] = ($event) => ((intakeSampleEvery).value = $event)),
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
                                        _cache[50] || (_cache[50] = createTextVNode(" 帧取 1", -1))
                                    ]),
                                    createBaseVNode("label", _hoisted_16, [
                                        _cache[51] || (_cache[51] = createTextVNode("窗口 ", -1)),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[16] || (_cache[16] = ($event) => ((intakeWindowSeconds).value = $event)),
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
                                        _cache[52] || (_cache[52] = createTextVNode(" 秒", -1))
                                    ]),
                                    createBaseVNode("label", _hoisted_17, [
                                        _cache[53] || (_cache[53] = createTextVNode("步长 ", -1)),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[17] || (_cache[17] = ($event) => ((intakeStrideSeconds).value = $event)),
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
                                        _cache[54] || (_cache[54] = createTextVNode(" 秒", -1))
                                    ]),
                                    _cache[55] || (_cache[55] = createBaseVNode("small", { class: "muted" }, "事件窗口：10抽1 + 15秒窗口 + 7.5秒步长 = 50%重叠", -1))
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
                                    }, toDisplayString(j.error), 9, _hoisted_18)
                                ]));
                            }), 128))
                        ]))
                        : createCommentVNode("v-if", true),
                    (registerOpen.value)
                        ? (openBlock(), createElementBlock("div", _hoisted_19, [
                            withDirectives(createBaseVNode("input", {
                                "onUpdate:modelValue": _cache[18] || (_cache[18] = ($event) => ((nativePath).value = $event)),
                                placeholder: "原始片段完整目录",
                                style: { "flex": "1" }
                            }, null, 512), [
                                [vModelText, nativePath.value]
                            ]),
                            withDirectives(createBaseVNode("input", {
                                "onUpdate:modelValue": _cache[19] || (_cache[19] = ($event) => ((nativeProject).value = $event)),
                                placeholder: "项目名称"
                            }, null, 512), [
                                [vModelText, nativeProject.value]
                            ]),
                            withDirectives(createBaseVNode("select", {
                                "onUpdate:modelValue": _cache[20] || (_cache[20] = ($event) => ((nativeModule).value = $event))
                            }, [...(_cache[56] || (_cache[56] = [
                                    createBaseVNode("option", { value: "gnd" }, "GND", -1),
                                    createBaseVNode("option", { value: "obj" }, "OBJ", -1)
                                ]))], 512), [
                                [vModelSelect, nativeModule.value]
                            ]),
                            createBaseVNode("label", _hoisted_20, [
                                _cache[57] || (_cache[57] = createTextVNode("抽帧 ", -1)),
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[21] || (_cache[21] = ($event) => ((nativeStep).value = $event)),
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
                                _cache[58] || (_cache[58] = createTextVNode(" 帧取 1（1=全帧）", -1))
                            ]),
                            createBaseVNode("button", {
                                class: "btn",
                                disabled: busy.value || !nativePath.value.trim(),
                                onClick: registerSensor
                            }, "校验并登记", 8, _hoisted_21)
                        ]))
                        : createCommentVNode("v-if", true),
                    (data.value)
                        ? (openBlock(), createElementBlock("div", _hoisted_22, [
                            _cache[59] || (_cache[59] = createBaseVNode("strong", null, "新标签", -1)),
                            createBaseVNode("small", null, [
                                createTextVNode("扫描完成 " + toDisplayString(data.value.evidence_status?.detection?.done || 0) + " 段 · 排队 " + toDisplayString(data.value.evidence_status?.detection?.queued || 0) + " · 失败 " + toDisplayString(data.value.evidence_status?.detection?.failed || 0) + " · 上下文候选 " + toDisplayString(data.value.evidence_status?.context?.done || 0) + " 段 ", 1),
                                (data.value.evidence_status?.recovered)
                                    ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                        createTextVNode("· 已恢复源帧 " + toDisplayString(data.value.evidence_status.recovered) + " 段", 1)
                                    ], 64))
                                    : createCommentVNode("v-if", true)
                            ])
                        ]))
                        : createCommentVNode("v-if", true),
                    (data.value?.quality)
                        ? (openBlock(), createElementBlock("div", _hoisted_23, [
                            createBaseVNode("button", {
                                class: normalizeClass({ chosen: !quality.value }),
                                onClick: _cache[22] || (_cache[22] = ($event) => { quality.value = ''; load(); })
                            }, "全部状态", 2),
                            (openBlock(), createElementBlock(Fragment, null, renderList(qualityNames, (name, key) => {
                                return createBaseVNode("button", {
                                    key: key,
                                    class: normalizeClass({ chosen: quality.value === key }),
                                    onClick: ($event) => { quality.value = String(key); val.value = ''; selected.value = {}; load(); }
                                }, toDisplayString(name) + " " + toDisplayString(data.value.quality[key]), 11, _hoisted_24);
                            }), 64)),
                            createBaseVNode("button", {
                                class: normalizeClass({ chosen: vlmOnly.value }),
                                onClick: _cache[23] || (_cache[23] = ($event) => { vlmOnly.value = !vlmOnly.value; selected.value = {}; load(); })
                            }, "Qwen复核候选", 2)
                        ]))
                        : createCommentVNode("v-if", true),
                    (data.value)
                        ? (openBlock(), createElementBlock("div", _hoisted_25, [
                            createBaseVNode("button", {
                                class: normalizeClass({ chosen: !val.value }),
                                onClick: _cache[24] || (_cache[24] = ($event) => { val.value = ''; load(); })
                            }, "全项目分布", 2),
                            (openBlock(true), createElementBlock(Fragment, null, renderList(data.value.facets, (f) => {
                                return (openBlock(), createElementBlock("button", {
                                    key: f.val,
                                    class: normalizeClass({ chosen: val.value === f.val }),
                                    onClick: ($event) => { val.value = val.value === f.val ? '' : f.val; load(); }
                                }, [
                                    createTextVNode(toDisplayString(f.val) + " ", 1),
                                    createBaseVNode("b", null, toDisplayString(f.n.toLocaleString()), 1)
                                ], 10, _hoisted_26));
                            }), 128)),
                            (!data.value.facets.length)
                                ? (openBlock(), createElementBlock("small", _hoisted_27, "当前维度尚无标签"))
                                : createCommentVNode("v-if", true)
                        ]))
                        : createCommentVNode("v-if", true),
                    _cache[60] || (_cache[60] = createBaseVNode("small", { class: "muted" }, toDisplayString('新标签分布') + " · 同一片段可有多个标签", -1))
                ]),
                (error.value || data.value?.sync_error)
                    ? (openBlock(), createElementBlock("div", _hoisted_28, [
                        createTextVNode(toDisplayString(error.value || '索引更新失败，仍使用上次快照') + " ", 1),
                        createBaseVNode("button", {
                            class: "btn secondary",
                            onClick: _cache[25] || (_cache[25] = ($event) => (load(page.value)))
                        }, "刷新")
                    ]))
                    : createCommentVNode("v-if", true),
                createBaseVNode("div", _hoisted_29, [
                    createBaseVNode("strong", null, toDisplayString(loading.value ? '加载中…' : (data.value?.total || 0).toLocaleString() + ' 段'), 1),
                    createBaseVNode("button", {
                        class: "btn secondary",
                        onClick: _cache[26] || (_cache[26] = ($event) => (data.value.items.forEach((x) => { if (!selected.value[x.id])
                            pick(x); }))),
                        disabled: !data.value || loading.value
                    }, "选本页", 8, _hoisted_30),
                    (ids.value.length)
                        ? (openBlock(), createElementBlock("button", {
                            key: 0,
                            class: "btn secondary",
                            onClick: _cache[27] || (_cache[27] = ($event) => (selected.value = {}))
                        }, "清空已选 " + toDisplayString(ids.value.length), 1))
                        : createCommentVNode("v-if", true),
                    (ids.value.length)
                        ? (openBlock(), createElementBlock("button", {
                            key: 1,
                            class: "btn secondary",
                            disabled: busy.value || !ids.value.length,
                            onClick: _cache[28] || (_cache[28] = ($event) => (act('judge', ids.value)))
                        }, "逐帧核验", 8, _hoisted_31))
                        : createCommentVNode("v-if", true),
                    (ids.value.length)
                        ? (openBlock(), createElementBlock("button", {
                            key: 2,
                            class: "btn",
                            disabled: !ready.value,
                            title: "仅通过的片段可建池",
                            onClick: _cache[29] || (_cache[29] = ($event) => (emit('pool', project.value, ids.value)))
                        }, "按选段建池", 8, _hoisted_32))
                        : createCommentVNode("v-if", true),
                    (ids.value.length && !ready.value)
                        ? (openBlock(), createElementBlock("span", _hoisted_33, "需逐帧核验并通过复核"))
                        : createCommentVNode("v-if", true),
                    createBaseVNode("button", {
                        class: "btn secondary prev",
                        disabled: page.value <= 1 || loading.value,
                        onClick: _cache[30] || (_cache[30] = ($event) => (load(page.value - 1)))
                    }, "上一页", 8, _hoisted_34),
                    createBaseVNode("span", null, toDisplayString(page.value) + " / " + toDisplayString(Math.max(1, Math.ceil((data.value?.total || 0) / 12))), 1),
                    createBaseVNode("button", {
                        class: "btn secondary",
                        disabled: !data.value || page.value * 12 >= data.value.total || loading.value,
                        onClick: _cache[31] || (_cache[31] = ($event) => (load(page.value + 1)))
                    }, "下一页", 8, _hoisted_35)
                ]),
                (data.value && !data.value.total && !loading.value)
                    ? (openBlock(), createElementBlock("div", _hoisted_36, [
                        _cache[61] || (_cache[61] = createTextVNode("当前条件没有匹配片段 ", -1)),
                        createBaseVNode("button", {
                            class: "btn secondary",
                            onClick: reset
                        }, "清除筛选")
                    ]))
                    : createCommentVNode("v-if", true),
                createBaseVNode("div", _hoisted_37, [
                    (openBlock(true), createElementBlock(Fragment, null, renderList(data.value?.items, (x) => {
                        return (openBlock(), createElementBlock("article", {
                            key: x.id,
                            class: normalizeClass(["panel", { chosen: selected.value[x.id] }]),
                            style: { "cursor": "pointer" },
                            onClick: ($event) => (inspect(x))
                        }, [
                            createBaseVNode("div", _hoisted_39, [
                                createBaseVNode("input", {
                                    type: "checkbox",
                                    "aria-label": x.name,
                                    checked: !!selected.value[x.id],
                                    onClick: _cache[32] || (_cache[32] = withModifiers(() => { }, ["stop"])),
                                    onChange: ($event) => (pick(x))
                                }, null, 40, _hoisted_40),
                                createBaseVNode("span", null, toDisplayString(labels[x.state] || labels[x.status] || x.status) + " · " + toDisplayString(dims[dim.value]) + " " + toDisplayString(qualityNames[x.quality] || "未知"), 1),
                                createBaseVNode("small", _hoisted_41, toDisplayString(x.n) + " 帧", 1),
                                (x.has_lidar)
                                    ? (openBlock(), createElementBlock("span", _hoisted_42, "含雷达"))
                                    : createCommentVNode("v-if", true)
                            ]),
                            createBaseVNode("img", {
                                loading: "lazy",
                                decoding: "async",
                                src: image(x.id),
                                alt: "预览不可用"
                            }, null, 8, _hoisted_43),
                            createBaseVNode("div", {
                                title: x.video
                            }, toDisplayString(x.name), 9, _hoisted_44),
                            createBaseVNode("small", _hoisted_45, toDisplayString([...(x.tags.time || []), ...(x.tags.weather || []), ...(x.tags[dim.value] || [])].filter((v, i, a) => a.indexOf(v) === i).join(' · ') || '暂无标签'), 1),
                            (x.sim?.length)
                                ? (openBlock(), createBlock(_component_router_link, {
                                    key: 0,
                                    class: "btn secondary",
                                    to: { path: '/results/' + x.sim[0].job },
                                    onClick: _cache[33] || (_cache[33] = withModifiers(() => { }, ["stop"]))
                                }, {
                                    default: withCtx(() => [
                                        createTextVNode("仿真结果 · " + toDisplayString(labels[x.sim[0].status] || x.sim[0].status), 1)
                                    ]),
                                    _: 2
                                }, 1032, ["to"]))
                                : createCommentVNode("v-if", true)
                        ], 10, _hoisted_38));
                    }), 128))
                ]),
                (detail.value)
                    ? (openBlock(), createElementBlock("div", {
                        key: 2,
                        class: "shade",
                        onClick: withModifiers(close, ["self"])
                    }, [
                        createBaseVNode("section", _hoisted_46, [
                            createBaseVNode("div", _hoisted_47, [
                                createBaseVNode("strong", null, toDisplayString(detail.value.name), 1),
                                (detail.value.has_lidar)
                                    ? (openBlock(), createElementBlock("span", _hoisted_48, "含雷达"))
                                    : createCommentVNode("v-if", true),
                                (detail.value.native_sensor && detail.value.evidence && ['APPROVED', 'AUTO_PASS'].includes(detail.value.status))
                                    ? (openBlock(), createElementBlock("button", {
                                        key: 1,
                                        class: "btn secondary",
                                        disabled: busy.value,
                                        onClick: _cache[34] || (_cache[34] = ($event) => (sensor('obj')))
                                    }, "OBJ 仿真", 8, _hoisted_49))
                                    : createCommentVNode("v-if", true),
                                (detail.value.native_sensor && detail.value.evidence && ['APPROVED', 'AUTO_PASS'].includes(detail.value.status))
                                    ? (openBlock(), createElementBlock("button", {
                                        key: 2,
                                        class: "btn secondary",
                                        disabled: busy.value,
                                        onClick: _cache[35] || (_cache[35] = ($event) => (sensor('gnd')))
                                    }, "GND 仿真", 8, _hoisted_50))
                                    : createCommentVNode("v-if", true),
                                createBaseVNode("button", {
                                    class: "btn secondary prev",
                                    onClick: close
                                }, "关闭")
                            ]),
                            createBaseVNode("small", null, toDisplayString(detail.value.source_mapping?.resolved_video || detail.value.video) + " · " + toDisplayString(detail.value.start || detail.value.end ? `${detail.value.start} – ${detail.value.end} 秒` : '时间未记录'), 1),
                            createBaseVNode("div", _hoisted_51, [
                                createBaseVNode("img", {
                                    src: image(detail.value.id, frame.value, playMode.value),
                                    alt: "源帧不可用"
                                }, null, 8, _hoisted_52),
                                (showBoxes.value && currentFrameMeta.value.width && currentFrameMeta.value.height && currentFrameBoxes.value.length)
                                    ? (openBlock(), createElementBlock("svg", {
                                        key: 0,
                                        class: "box-overlay",
                                        viewBox: `0 0 ${currentFrameMeta.value.width} ${currentFrameMeta.value.height}`,
                                        preserveAspectRatio: "xMidYMid meet"
                                    }, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(currentFrameBoxes.value, (b, bi) => {
                                            return (openBlock(), createElementBlock("g", { key: bi }, [
                                                createBaseVNode("rect", {
                                                    x: b.box[0],
                                                    y: b.box[1],
                                                    width: Math.max(2, b.box[2] - b.box[0]),
                                                    height: Math.max(2, b.box[3] - b.box[1]),
                                                    fill: "none",
                                                    stroke: boxColor(b.label),
                                                    "stroke-width": Math.max(2, Math.round(currentFrameMeta.value.width / 520))
                                                }, null, 8, _hoisted_54),
                                                createBaseVNode("rect", {
                                                    x: b.box[0],
                                                    y: Math.max(0, b.box[1] - Math.round(currentFrameMeta.value.width / 58)),
                                                    width: Math.max(60, (String(b.label).length + 5) * Math.round(currentFrameMeta.value.width / 115)),
                                                    height: Math.round(currentFrameMeta.value.width / 58),
                                                    fill: boxColor(b.label),
                                                    "fill-opacity": "0.88"
                                                }, null, 8, _hoisted_55),
                                                createBaseVNode("text", {
                                                    x: b.box[0] + 4,
                                                    y: Math.max(Math.round(currentFrameMeta.value.width / 72), b.box[1] - 4),
                                                    fill: "#0b1220",
                                                    "font-size": Math.max(12, Math.round(currentFrameMeta.value.width / 80)),
                                                    "font-weight": "700"
                                                }, toDisplayString(b.label) + " " + toDisplayString(Math.round((b.confidence || 0) * 100)) + "%", 9, _hoisted_56)
                                            ]));
                                        }), 128))
                                    ], 8, _hoisted_53))
                                    : createCommentVNode("v-if", true)
                            ]),
                            createBaseVNode("div", _hoisted_57, [
                                createBaseVNode("button", {
                                    class: "btn",
                                    disabled: (detail.value.n || 1) <= 1,
                                    onClick: togglePlay
                                }, toDisplayString(buffering.value ? `缓冲中 ${bufferDone.value}/${detail.value.n}` : playing.value ? "暂停" : "播放"), 9, _hoisted_58),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[36] || (_cache[36] = ($event) => ((playSpeed).value = $event)),
                                    "aria-label": "播放帧率"
                                }, [...(_cache[62] || (_cache[62] = [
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
                                createBaseVNode("label", _hoisted_59, [
                                    withDirectives(createBaseVNode("input", {
                                        type: "checkbox",
                                        "onUpdate:modelValue": _cache[37] || (_cache[37] = ($event) => ((showBoxes).value = $event))
                                    }, null, 512), [
                                        [vModelCheckbox, showBoxes.value]
                                    ]),
                                    createTextVNode(" 已核验轨迹框 (" + toDisplayString(currentFrameMeta.value.boxes?.length || 0) + ") ", 1)
                                ]),
                                withDirectives(createBaseVNode("input", {
                                    type: "range",
                                    min: "0",
                                    max: Math.max(0, detail.value.n - 1),
                                    "onUpdate:modelValue": _cache[38] || (_cache[38] = ($event) => ((frame).value = $event)),
                                    style: { "flex": "1" },
                                    onInput: stopPlay
                                }, null, 40, _hoisted_60), [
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
                                createTextVNode(" " + toDisplayString(frame.value + 1) + " / " + toDisplayString(detail.value.n), 1)
                            ]),
                            _cache[68] || (_cache[68] = createBaseVNode("div", {
                                class: "bar",
                                style: { "font-size": "11px", "margin-top": "-2px" }
                            }, [
                                createBaseVNode("span", { class: "muted" }, "快捷键：空格 播放/暂停 · ← / → 上一帧 / 下一帧")
                            ], -1)),
                            (showBoxes.value)
                                ? (openBlock(), createElementBlock("div", _hoisted_61, [
                                    _cache[63] || (_cache[63] = createBaseVNode("span", { class: "muted" }, "当前帧检出：", -1)),
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(currentFrameSummary.value, ([lbl, cnt]) => {
                                        return (openBlock(), createElementBlock("span", {
                                            key: lbl,
                                            style: normalizeStyle({ background: 'rgba(255,255,255,0.06)', borderLeft: `3px solid ${boxColor(lbl)}`, padding: '2px 7px', borderRadius: '4px' })
                                        }, toDisplayString(lbl) + " ×" + toDisplayString(cnt), 5));
                                    }), 128)),
                                    (!currentFrameSummary.value.length)
                                        ? (openBlock(), createElementBlock("span", _hoisted_62, "当前帧无检测框"))
                                        : createCommentVNode("v-if", true)
                                ]))
                                : createCommentVNode("v-if", true),
                            (detail.value.error || error.value)
                                ? (openBlock(), createElementBlock("p", _hoisted_63, toDisplayString(error.value || detail.value.error), 1))
                                : createCommentVNode("v-if", true),
                            createBaseVNode("div", _hoisted_64, [
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[39] || (_cache[39] = ($event) => ((note).value = $event)),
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
                                    }, toDisplayString(labels[a] || '逐帧核验'), 9, _hoisted_65);
                                }), 64))
                            ]),
                            (detail.value.evidence)
                                ? (openBlock(), createElementBlock("div", _hoisted_66, [
                                    _cache[66] || (_cache[66] = createBaseVNode("strong", null, "十维证据核验", -1)),
                                    (detail.value.evidence.context?.vlm_review?.length)
                                        ? (openBlock(), createElementBlock("div", _hoisted_67, [
                                            _cache[64] || (_cache[64] = createBaseVNode("strong", null, "Qwen2-VL 未知字段复核", -1)),
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(detail.value.evidence.context.vlm_review, (v, vi) => {
                                                return (openBlock(), createElementBlock("div", {
                                                    key: vi,
                                                    style: { "margin-top": "6px" }
                                                }, [
                                                    (openBlock(true), createElementBlock(Fragment, null, renderList(v.labels, (vals, dim) => {
                                                        return (openBlock(), createElementBlock("span", {
                                                            key: dim,
                                                            style: { "background": "rgba(255,255,255,0.06)", "padding": "2px 7px", "border-radius": "4px", "margin-right": "6px" }
                                                        }, [
                                                            createTextVNode(toDisplayString(dims[dim] || dim) + "：" + toDisplayString((vals || []).join('、')) + " ", 1),
                                                            createBaseVNode("small", _hoisted_68, toDisplayString(typeof v.confidence === 'object' ? (v.confidence?.[dim] || '') : v.confidence), 1)
                                                        ]));
                                                    }), 128)),
                                                    createBaseVNode("div", _hoisted_69, "依据：" + toDisplayString(v.reason) + " · 抽帧索引（0起）：" + toDisplayString((v.frames || []).join(', ')), 1)
                                                ]));
                                            }), 128))
                                        ]))
                                        : createCommentVNode("v-if", true),
                                    (openBlock(), createElementBlock(Fragment, null, renderList(dims, (label, k) => {
                                        return createBaseVNode("div", {
                                            key: k,
                                            class: "bar",
                                            style: { "padding": "6px 0" }
                                        }, [
                                            createBaseVNode("strong", null, toDisplayString(label) + " · " + toDisplayString(qualityNames[detail.value.evidence.quality?.[k]?.state] || "未知"), 1),
                                            createBaseVNode("span", null, toDisplayString(dimensionValue(k)), 1),
                                            (dimensionCandidates(k))
                                                ? (openBlock(), createElementBlock("span", _hoisted_70, "候选：" + toDisplayString(dimensionCandidates(k)) + "（尚未确认）", 1))
                                                : createCommentVNode("v-if", true),
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(detail.value.evidence.context?.ten_checks?.[k]?.review, (why, name) => {
                                                return (openBlock(), createElementBlock("span", {
                                                    key: name,
                                                    class: "muted"
                                                }, "建议复核 " + toDisplayString(name) + " · " + toDisplayString(why), 1));
                                            }), 128)),
                                            (k === 'events')
                                                ? (openBlock(), createElementBlock("span", _hoisted_71, "当前自动事件主要覆盖横穿，空白不代表不存在其他事件"))
                                                : createCommentVNode("v-if", true),
                                            (k === 'static_obstacles' && !detail.value.evidence.context?.static_obstacle_observations)
                                                ? (openBlock(), createElementBlock("span", _hoisted_72, "暂无静态障碍物专项检测记录"))
                                                : createCommentVNode("v-if", true),
                                            createBaseVNode("button", {
                                                class: "btn secondary",
                                                onClick: ($event) => { verifyDim.value = k; verifyValues.value = (detail.value.evidence.confirmed[k] || []).join('、'); verifyFrames.value = String(frame.value + 1); }
                                            }, "复核", 8, _hoisted_73)
                                        ]);
                                    }), 64)),
                                    createBaseVNode("div", _hoisted_74, [
                                        createBaseVNode("strong", null, toDisplayString(dims[verifyDim.value]), 1),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[40] || (_cache[40] = ($event) => ((verifyValues).value = $event)),
                                            placeholder: "标签（用顿号分隔）"
                                        }, null, 512), [
                                            [vModelText, verifyValues.value]
                                        ]),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[41] || (_cache[41] = ($event) => ((verifyFrames).value = $event)),
                                            placeholder: "证据帧号（逗号分隔）"
                                        }, null, 512), [
                                            [vModelText, verifyFrames.value]
                                        ]),
                                        createBaseVNode("button", {
                                            class: "btn secondary",
                                            onClick: _cache[42] || (_cache[42] = ($event) => (verifyFrames.value = [...new Set([...verifyFrames.value.split(/[,，]/).filter(Boolean), String(frame.value + 1)])].join(',')))
                                        }, "引用当前帧"),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[43] || (_cache[43] = ($event) => ((verifyNote).value = $event)),
                                            placeholder: "复核理由"
                                        }, null, 512), [
                                            [vModelText, verifyNote.value]
                                        ]),
                                        createBaseVNode("button", {
                                            class: "btn",
                                            disabled: busy.value || !verifyNote.value.trim() || !verifyFrames.value,
                                            onClick: verifyDimension
                                        }, "保存复核", 8, _hoisted_75)
                                    ]),
                                    createBaseVNode("details", null, [
                                        _cache[65] || (_cache[65] = createBaseVNode("summary", null, "逐帧检测、轨迹及复核证据", -1)),
                                        createBaseVNode("pre", null, toDisplayString(JSON.stringify({ policy: detail.value.evidence.policy, object_policy: detail.value.evidence.object_policy, models: detail.value.evidence.models, source_hash: detail.value.evidence.source_hash, source_lineage: detail.value.evidence.source_lineage, source_mapping: detail.value.source_mapping, proof: detail.value.evidence.proof, manual: detail.value.evidence.manual, context: detail.value.evidence.context }, null, 2)), 1)
                                    ])
                                ]))
                                : (openBlock(), createElementBlock("div", _hoisted_76, [...(_cache[67] || (_cache[67] = [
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

export { _sfc_main as _ };
