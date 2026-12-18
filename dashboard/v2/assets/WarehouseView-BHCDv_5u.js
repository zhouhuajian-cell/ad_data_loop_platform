import { d as defineComponent, o as onMounted, c as createElementBlock, e as createBaseVNode, t as toDisplayString, b as createCommentVNode, F as Fragment, j as renderList, D as normalizeStyle, i as withDirectives, v as vModelSelect, k as createStaticVNode, h as createTextVNode, l as vModelText, C as normalizeClass, g as createVNode, r as ref, y as computed, s as useRouter, A as openBlock, m as vModelCheckbox, f as unref } from './index-AaUq3cSt.js';
import { _ as _sfc_main$1 } from './ClipFlow-CRXd7niy.js';

const _hoisted_1 = { class: "wh wh-dashboard" };
const _hoisted_2 = {
    class: "page-head",
    style: { "display": "flex", "justify-content": "space-between", "align-items": "center", "gap": "12px", "flex-wrap": "wrap" }
};
const _hoisted_3 = { style: { "display": "flex", "gap": "8px", "align-items": "center" } };
const _hoisted_4 = {
    key: 0,
    class: "tag-pill"
};
const _hoisted_5 = ["disabled"];
const _hoisted_6 = {
    class: "tabs",
    style: { "margin": "16px 0" }
};
const _hoisted_7 = ["onClick"];
const _hoisted_8 = {
    key: 0,
    class: "alert-box danger"
};
const _hoisted_9 = {
    class: "wh-kpi-grid",
    style: { "grid-template-columns": "repeat(6,minmax(0,1fr))", "margin-bottom": "16px" }
};
const _hoisted_10 = { class: "wh-kpi blue" };
const _hoisted_11 = { class: "wh-kpi-val" };
const _hoisted_12 = { class: "wh-kpi-sub" };
const _hoisted_13 = { class: "wh-kpi emerald" };
const _hoisted_14 = { class: "wh-kpi-val" };
const _hoisted_15 = { class: "wh-kpi-sub" };
const _hoisted_16 = { class: "wh-kpi amber" };
const _hoisted_17 = { class: "wh-kpi-val" };
const _hoisted_18 = { class: "wh-kpi-sub" };
const _hoisted_19 = { class: "wh-kpi purple" };
const _hoisted_20 = { class: "wh-kpi-val" };
const _hoisted_21 = { class: "wh-kpi-sub" };
const _hoisted_22 = { class: "wh-kpi cyan" };
const _hoisted_23 = { class: "wh-kpi-val" };
const _hoisted_24 = { class: "wh-kpi-sub" };
const _hoisted_25 = { class: "wh-kpi rose" };
const _hoisted_26 = { class: "wh-kpi-val" };
const _hoisted_27 = { class: "wh-kpi-sub" };
const _hoisted_28 = {
    class: "panel",
    style: { "margin-bottom": "16px", "padding": "16px 18px" }
};
const _hoisted_29 = {
    class: "panel-head-row",
    style: { "margin-bottom": "12px" }
};
const _hoisted_30 = { class: "wh-proj-grid" };
const _hoisted_31 = ["onClick"];
const _hoisted_32 = { class: "wh-proj-top" };
const _hoisted_33 = { class: "wh-proj-name" };
const _hoisted_34 = { class: "wh-proj-pct" };
const _hoisted_35 = { class: "wh-proj-num" };
const _hoisted_36 = { class: "wh-proj-bar" };
const _hoisted_37 = {
    class: "wh-charts-grid",
    style: { "margin-bottom": "16px" }
};
const _hoisted_38 = { class: "panel wh-chart" };
const _hoisted_39 = { class: "panel-head-row" };
const _hoisted_40 = { class: "muted" };
const _hoisted_41 = { class: "wh-donut-wrap" };
const _hoisted_42 = {
    class: "wh-donut-svg",
    viewBox: "0 0 100 100"
};
const _hoisted_43 = ["stroke-dasharray"];
const _hoisted_44 = ["stroke-dasharray", "stroke-dashoffset"];
const _hoisted_45 = {
    x: "50",
    y: "47",
    "text-anchor": "middle",
    fill: "#f8fafc",
    "font-size": "14",
    "font-weight": "700"
};
const _hoisted_46 = { class: "wh-donut-legend" };
const _hoisted_47 = { class: "wh-leg-row" };
const _hoisted_48 = { class: "wh-leg-row" };
const _hoisted_49 = { class: "panel wh-chart" };
const _hoisted_50 = ["title"];
const _hoisted_51 = { class: "track" };
const _hoisted_52 = {
    key: 0,
    class: "muted",
    style: { "padding": "30px", "text-align": "center" }
};
const _hoisted_53 = { class: "panel wh-chart" };
const _hoisted_54 = { class: "panel-head-row" };
const _hoisted_55 = { class: "muted" };
const _hoisted_56 = ["onClick"];
const _hoisted_57 = { class: "wh-rank-name" };
const _hoisted_58 = { class: "wh-rank-track" };
const _hoisted_59 = { class: "wh-rank-num" };
const _hoisted_60 = {
    key: 0,
    class: "muted",
    style: { "padding": "30px", "text-align": "center" }
};
const _hoisted_61 = {
    class: "dash-grid",
    style: { "margin-bottom": "16px" }
};
const _hoisted_62 = { class: "panel wh-chart" };
const _hoisted_63 = { class: "panel-head-row" };
const _hoisted_64 = { class: "muted" };
const _hoisted_65 = {
    key: 0,
    class: "donut-wrap",
    style: { "margin-top": "0", "padding-top": "0", "border-top": "none", "margin-bottom": "14px" }
};
const _hoisted_66 = { class: "track" };
const _hoisted_67 = {
    key: 1,
    class: "muted",
    style: { "padding": "24px", "text-align": "center" }
};
const _hoisted_68 = { class: "panel wh-chart" };
const _hoisted_69 = { class: "panel-head-row" };
const _hoisted_70 = { style: { "display": "flex", "gap": "8px" } };
const _hoisted_71 = ["value"];
const _hoisted_72 = {
    class: "muted",
    style: { "margin-bottom": "8px", "font-size": "12px" }
};
const _hoisted_73 = { style: { "color": "var(--text)" } };
const _hoisted_74 = ["title"];
const _hoisted_75 = { class: "track" };
const _hoisted_76 = {
    key: 0,
    class: "muted",
    style: { "padding": "24px", "text-align": "center" }
};
const _hoisted_77 = {
    class: "panel",
    style: { "padding": "16px 18px" }
};
const _hoisted_78 = {
    class: "panel-head-row",
    style: { "margin-bottom": "12px" }
};
const _hoisted_79 = { style: { "margin": "0", "font-size": "14px" } };
const _hoisted_80 = {
    key: 0,
    class: "tag-pill",
    style: { "margin-left": "8px" }
};
const _hoisted_81 = { style: { "display": "flex", "gap": "8px" } };
const _hoisted_82 = ["disabled"];
const _hoisted_83 = { class: "wh-thumb-grid" };
const _hoisted_84 = ["src"];
const _hoisted_85 = { class: "wh-thumb-meta" };
const _hoisted_86 = {
    key: 0,
    class: "muted",
    style: { "grid-column": "1/-1", "text-align": "center", "padding": "28px" }
};
const _hoisted_87 = { class: "panel" };
const _hoisted_88 = { style: { "display": "flex", "gap": "8px", "flex-wrap": "wrap", "margin-bottom": "12px", "align-items": "center", "justify-content": "space-between" } };
const _hoisted_89 = { style: { "display": "flex", "gap": "8px", "flex-wrap": "wrap", "align-items": "center" } };
const _hoisted_90 = {
    class: "muted",
    style: { "font-size": "12px" }
};
const _hoisted_91 = { style: { "display": "flex", "gap": "8px", "flex-wrap": "wrap", "align-items": "center" } };
const _hoisted_92 = ["disabled"];
const _hoisted_93 = { style: { "overflow": "auto" } };
const _hoisted_94 = { class: "table" };
const _hoisted_95 = { style: { "width": "32px" } };
const _hoisted_96 = ["checked"];
const _hoisted_97 = ["onUpdate:modelValue"];
const _hoisted_98 = { class: "mono" };
const _hoisted_99 = {
    class: "muted",
    style: { "font-size": "11px" }
};
const _hoisted_100 = { style: { "white-space": "nowrap", "display": "flex", "gap": "10px", "align-items": "center" } };
const _hoisted_101 = ["onClick"];
const _hoisted_102 = ["disabled", "onClick"];
const _hoisted_103 = { key: 0 };
const _hoisted_104 = { class: "grid3" };
const _hoisted_105 = { class: "panel" };
const _hoisted_106 = { class: "panel" };
const _hoisted_107 = { class: "panel" };
const _hoisted_108 = { class: "panel" };
const _hoisted_109 = { class: "grid3" };
const _hoisted_110 = { class: "panel" };
const _hoisted_111 = { class: "panel" };
const _hoisted_112 = { class: "panel" };
const _hoisted_113 = {
    class: "panel",
    style: { "margin-top": "12px" }
};
const _hoisted_114 = { class: "table" };
const _hoisted_115 = { class: "mono" };
const _hoisted_116 = {
    class: "mono",
    style: { "font-size": "11px" }
};
const _hoisted_117 = { key: 0 };
const _sfc_main = defineComponent({
    __name: 'WarehouseView',
    setup(__props) {
        const router = useRouter();
        const tab = ref("dashboard");
        const loading = ref(false);
        const error = ref("");
        const datasets = ref([]);
        const records = ref([]);
        const assets = ref(null);
        const clips = ref(null);
        const clipProjects = ref([]);
        const clipProject = ref("");
        const clipDim = ref("time");
        const clipData = ref(null);
        const miningProjects = ref([]);
        const miningTotalFrames = ref(0);
        const cacheFrames = ref(0);
        const cursorCount = ref(0);
        const cleanPoolsCount = ref(0);
        const cleanPoolsFrames = ref(0);
        const selectedMiningProject = ref("");
        const analytics = ref(null);
        const analyticsLoading = ref(false);
        const sampleLabel = ref("");
        const samples = ref([]);
        const samplesLoading = ref(false);
        const query = ref("");
        const country = ref("");
        const quality = ref("");
        const moduleFilter = ref("");
        const selectedJobs = ref({});
        const exportPath = ref("/mnt/Data_Platform/delivery");
        const exporting = ref(false);
        const exportMsg = ref("");
        const exportIsErr = ref(false);
        const selectedJobList = computed(() => datasetsFiltered.value.filter((d) => selectedJobs.value[d.job]).map((d) => d));
        const allFilteredSelected = computed(() => datasetsFiltered.value.length > 0 &&
            datasetsFiltered.value.every((d) => selectedJobs.value[d.job]));
        function toggleAllFiltered(checked) {
            const next = { ...selectedJobs.value };
            for (const d of datasetsFiltered.value) {
                if (checked)
                    next[d.job] = true;
                else
                    delete next[d.job];
            }
            selectedJobs.value = next;
        }
        async function exportDatasets(list) {
            if (!list.length) {
                exportIsErr.value = true;
                exportMsg.value = "请先勾选或选择要导出的数据集";
                return;
            }
            const target = exportPath.value.trim();
            if (!target) {
                exportIsErr.value = true;
                exportMsg.value = "请填写导出目标目录";
                return;
            }
            exporting.value = true;
            exportMsg.value = "";
            exportIsErr.value = false;
            try {
                const mods = [...new Set(list.map((d) => String(d.module || "TSR").toLowerCase()))];
                const jobs = list.map((d) => d.job);
                const r = await fetch("/api/delivery/export", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ modules: mods, path: target, jobs }),
                });
                const d = await r.json();
                if (!r.ok || !d.ok)
                    throw new Error(d.error || "导出失败");
                exportIsErr.value = false;
                exportMsg.value = `导出完成：成功 ${d.succeeded ?? jobs.length}/${d.total ?? jobs.length} → ${d.win || d.path || target}`;
                const er = await fetch("/api/delivery/export_records");
                if (er.ok)
                    records.value = (await er.json()).records || [];
            }
            catch (e) {
                exportIsErr.value = true;
                exportMsg.value = String(e?.message || e || "导出失败");
            }
            finally {
                exporting.value = false;
            }
        }
        const tabs = [
            ["dashboard", "总览仪表盘"],
            ["datasets", "数据集管理"],
            ["clips", "Clip 分布与判定"],
            ["datasetDist", "数据集分布"],
            ["tarDist", "Tar 分布"],
        ];
        const clipProjectName = computed(() => clipProject.value || clipData.value?.project || "");
        const datasetsFiltered = computed(() => datasets.value.filter((d) => (!query.value ||
            `${d.job} ${d.dataset} ${d.country}`.toLowerCase().includes(query.value.toLowerCase())) &&
            (!country.value || d.country === country.value) &&
            (!quality.value || d.quality_status === quality.value) &&
            (!moduleFilter.value || (d.module || "TSR") === moduleFilter.value)));
        const countries = computed(() => [
            ...new Set(datasets.value.map((d) => d.country).filter(Boolean)),
        ]);
        const distCountry = computed(() => countBy(datasets.value, (d) => d.country || "未知"));
        const distModule = computed(() => countBy(datasets.value, (d) => d.module || "TSR"));
        const distQuality = computed(() => countBy(datasets.value, (d) => d.quality_status || "unchecked"));
        const distAnn = computed(() => countBy(datasets.value, (d) => d.annotation_status || "unknown"));
        const distTarType = computed(() => countBy(records.value, (r) => r.mode || r.type || r.module || "其他"));
        const distTarCountry = computed(() => countBy(records.value, (r) => r.country || countryOf(r.job) || "未知"));
        const distTarState = computed(() => countBy(records.value, (r) => r.status || "done"));
        const totalAssets = computed(() => Number(assets.value?.tsr?.total || 0) +
            Number(assets.value?.obj?.total || 0) +
            Number(assets.value?.gnd?.total || 0));
        const clipFacetBars = computed(() => (clipData.value?.facets || []).map((f) => ({ name: f.val, count: f.n })));
        const datasetCountryMax = computed(() => Math.max(1, ...distCountry.value.map((x) => x.count)));
        const clipMax = computed(() => Math.max(1, ...clipFacetBars.value.map((x) => x.count)));
        const palette = ["#3b82f6", "#22c55e", "#f59e0b", "#a855f7", "#ec4899"];
        const donutBg = computed(() => {
            const total = distModule.value.reduce((s, x) => s + x.count, 0) || 1;
            let acc = 0;
            const parts = distModule.value.map((x, i) => {
                const from = acc;
                acc += (x.count / total) * 100;
                return `${palette[i % palette.length]} ${from}% ${acc}%`;
            });
            return `conic-gradient(${parts.join(",")})`;
        });
        const sortedMiningProjects = computed(() => [...miningProjects.value].sort((a, b) => (b.frames || 0) - (a.frames || 0)));
        const dayNightDonut = computed(() => {
            const t = analytics.value?.time_of_day || {};
            const day = Number(t["白天"] || t["day"] || 0);
            const night = Number(t["夜晚"] || t["night"] || 0) + Number(t["黄昏"] || t["dusk"] || 0);
            const total = Math.max(1, day + night);
            const dayPct = Math.round((day / total) * 100);
            const nightPct = 100 - dayPct;
            const C = 2 * Math.PI * 40;
            const dayLen = (day / total) * C;
            const nightLen = C - dayLen;
            return {
                day,
                night,
                total: day + night,
                dayPct,
                nightPct,
                dayDash: `${dayLen.toFixed(1)} ${(C - dayLen).toFixed(1)}`,
                nightDash: `${nightLen.toFixed(1)} ${(C - nightLen).toFixed(1)}`,
                nightOffset: `-${dayLen.toFixed(1)}`,
            };
        });
        const resolutionList = computed(() => {
            const res = analytics.value?.resolutions || {};
            const entries = Object.entries(res)
                .map(([name, count]) => ({ name, count: Number(count || 0) }))
                .sort((a, b) => b.count - a.count)
                .slice(0, 6);
            const max = Math.max(1, ...entries.map((e) => e.count));
            return entries.map((e) => ({ ...e, pct: Math.round((e.count / max) * 100) }));
        });
        const topLabelsList = computed(() => {
            const raw = analytics.value?.top_labels || analytics.value?.labels || [];
            let entries = [];
            if (Array.isArray(raw)) {
                entries = raw.map((x) => Array.isArray(x)
                    ? { name: String(x[0]), count: Number(x[1] || 0) }
                    : { name: String(x.label || x.name || ""), count: Number(x.count || x.n || 0) });
            }
            else if (raw && typeof raw === "object") {
                entries = Object.entries(raw).map(([name, count]) => ({ name, count: Number(count || 0) }));
            }
            entries = entries.filter((e) => e.name).sort((a, b) => b.count - a.count).slice(0, 8);
            const max = Math.max(1, ...entries.map((e) => e.count));
            return entries.map((e) => ({ ...e, pct: Math.round((e.count / max) * 100) }));
        });
        function projectSharePct(frames) {
            const total = Math.max(1, miningTotalFrames.value);
            return Math.max(1, Math.round((frames / total) * 100));
        }
        function fmtCompact(n) {
            if (!n)
                return "0";
            if (n >= 10000)
                return `${(n / 10000).toFixed(1)}w`;
            return n.toLocaleString();
        }
        function countBy(list, fn) {
            const m = {};
            for (const x of list) {
                const k = String(fn(x) || "未知");
                m[k] = (m[k] || 0) + 1;
            }
            return Object.entries(m)
                .sort((a, b) => b[1] - a[1])
                .map(([name, count]) => ({ name, count }));
        }
        function countryOf(job) {
            return datasets.value.find((d) => d.job === job)?.country || "";
        }
        function fmtTime(v) {
            if (!v)
                return "-";
            const n = Number(v);
            if (Number.isFinite(n) && n > 1e9)
                return new Date(n < 1e11 ? n * 1000 : n).toLocaleString();
            return String(v);
        }
        function fmtSize(n) {
            const v = Number(n || 0);
            if (!v)
                return "-";
            if (v < 1024)
                return `${v} B`;
            if (v < 1048576)
                return `${(v / 1024).toFixed(1)} KB`;
            return `${(v / 1048576).toFixed(1)} MB`;
        }
        function quickCleanProject(proj) {
            router.push({ path: "/cleaning", query: { project: proj, create: "1" } });
        }
        async function selectMiningProject(proj) {
            selectedMiningProject.value = proj;
            sampleLabel.value = "";
            await Promise.all([loadMiningAnalytics(), loadMiningSamples()]);
        }
        async function toggleSampleLabel(lbl) {
            sampleLabel.value = sampleLabel.value === lbl ? "" : lbl;
            await loadMiningSamples();
        }
        async function loadMiningAnalytics() {
            if (!selectedMiningProject.value)
                return;
            analyticsLoading.value = true;
            try {
                const r = await fetch(`/api/mining/analytics?project=${encodeURIComponent(selectedMiningProject.value)}`);
                if (r.ok)
                    analytics.value = await r.json();
            }
            finally {
                analyticsLoading.value = false;
            }
        }
        async function loadMiningSamples() {
            if (!selectedMiningProject.value)
                return;
            samplesLoading.value = true;
            try {
                const q = new URLSearchParams({
                    project: selectedMiningProject.value,
                    limit: "12",
                });
                if (sampleLabel.value)
                    q.set("label", sampleLabel.value);
                const r = await fetch(`/api/mining/samples?${q.toString()}`);
                if (r.ok) {
                    const d = await r.json();
                    samples.value = d.samples || d.items || [];
                }
            }
            finally {
                samplesLoading.value = false;
            }
        }
        async function loadClips() {
            if (!clipProject.value)
                return;
            const r = await fetch(`/api/clip-flow?project=${encodeURIComponent(clipProject.value)}&dim=${encodeURIComponent(clipDim.value)}&page=1`);
            if (r.ok)
                clipData.value = await r.json();
        }
        async function load() {
            loading.value = true;
            error.value = "";
            try {
                const [dr, er, ar, cr, mr, pr] = await Promise.all([
                    fetch("/api/delivery/datasets"),
                    fetch("/api/delivery/export_records"),
                    fetch("/api/assets/distribution"),
                    fetch("/api/clip-flow"),
                    fetch("/api/mining/projects"),
                    fetch("/api/mining/clean_pools"),
                ]);
                const [dd, ed, ad, cd, md, pd] = await Promise.all([
                    dr.json(),
                    er.json(),
                    ar.json(),
                    cr.json(),
                    mr.json(),
                    pr.json(),
                ]);
                datasets.value = dd.datasets || [];
                records.value = ed.records || [];
                assets.value = ad;
                clips.value = cd;
                clipProjects.value = cd.projects || [];
                if (!clipProject.value)
                    clipProject.value = cd.project || clipProjects.value[0]?.project || "";
                miningProjects.value = md.projects || [];
                miningTotalFrames.value =
                    Number(md.total_frames || 0) ||
                        miningProjects.value.reduce((s, p) => s + Number(p.frames || 0), 0);
                cacheFrames.value = Number(md.cache_frames || 0);
                cursorCount.value = Number(md.cursor_count || 0);
                const pools = pd.pools || [];
                cleanPoolsCount.value = pools.length;
                cleanPoolsFrames.value = pools.reduce((s, p) => s + Number(p.selected_frames || p.frames || 0), 0);
                if (!selectedMiningProject.value && sortedMiningProjects.value.length) {
                    selectedMiningProject.value = sortedMiningProjects.value[0].project || sortedMiningProjects.value[0].name;
                }
                await Promise.all([loadClips(), loadMiningAnalytics(), loadMiningSamples()]);
            }
            catch (e) {
                error.value = e?.message || String(e);
            }
            finally {
                loading.value = false;
            }
        }
        onMounted(load);
        return (_ctx, _cache) => {
            return (openBlock(), createElementBlock("div", _hoisted_1, [
                createBaseVNode("div", _hoisted_2, [
                    _cache[11] || (_cache[11] = createBaseVNode("div", null, [
                        createBaseVNode("h1", null, "数据仓库"),
                        createBaseVNode("p", {
                            class: "muted",
                            style: { "margin": "4px 0 0", "font-size": "12px" }
                        }, " 原始采集索引库 · 仿真数据集 · Clip 9 维分布 · 昼夜/分辨率/标签遥测与 Tar 交付包统一管理 ")
                    ], -1)),
                    createBaseVNode("div", _hoisted_3, [
                        (assets.value?.ok)
                            ? (openBlock(), createElementBlock("span", _hoisted_4, " 素材 TSR " + toDisplayString(assets.value.tsr?.total) + " · OBJ " + toDisplayString(assets.value.obj?.total) + " · GND " + toDisplayString(assets.value.gnd?.total), 1))
                            : createCommentVNode("v-if", true),
                        createBaseVNode("button", {
                            class: "btn secondary",
                            disabled: loading.value,
                            onClick: load
                        }, toDisplayString(loading.value ? "加载中…" : "刷新"), 9, _hoisted_5)
                    ])
                ]),
                createBaseVNode("div", _hoisted_6, [
                    (openBlock(), createElementBlock(Fragment, null, renderList(tabs, ([k, label]) => {
                        return createBaseVNode("button", {
                            key: k,
                            class: normalizeClass({ active: tab.value === k }),
                            onClick: ($event) => (tab.value = k)
                        }, toDisplayString(label), 11, _hoisted_7);
                    }), 64))
                ]),
                (error.value)
                    ? (openBlock(), createElementBlock("div", _hoisted_8, toDisplayString(error.value), 1))
                    : createCommentVNode("v-if", true),
                createCommentVNode(" ==================== TAB 1: 总览仪表盘 ==================== "),
                (tab.value === 'dashboard')
                    ? (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                        createCommentVNode(" 6-KPI Executive Telemetry Strip "),
                        createBaseVNode("div", _hoisted_9, [
                            createBaseVNode("div", _hoisted_10, [
                                _cache[12] || (_cache[12] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "原始索引总量", -1)),
                                createBaseVNode("strong", _hoisted_11, toDisplayString(fmtCompact(miningTotalFrames.value)), 1),
                                createBaseVNode("span", _hoisted_12, toDisplayString(miningProjects.value.length) + " 个区域项目", 1)
                            ]),
                            createBaseVNode("div", _hoisted_13, [
                                _cache[13] || (_cache[13] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "TSR 缓存库", -1)),
                                createBaseVNode("strong", _hoisted_14, toDisplayString(cacheFrames.value.toLocaleString()), 1),
                                createBaseVNode("span", _hoisted_15, "增量游标 " + toDisplayString(cursorCount.value) + " 个断点", 1)
                            ]),
                            createBaseVNode("div", _hoisted_16, [
                                _cache[14] || (_cache[14] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "清洗池交付", -1)),
                                createBaseVNode("strong", _hoisted_17, toDisplayString(cleanPoolsFrames.value.toLocaleString()), 1),
                                createBaseVNode("span", _hoisted_18, toDisplayString(cleanPoolsCount.value) + " 个清洗池", 1)
                            ]),
                            createBaseVNode("div", _hoisted_19, [
                                _cache[15] || (_cache[15] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "仿真数据集", -1)),
                                createBaseVNode("strong", _hoisted_20, toDisplayString(datasets.value.length), 1),
                                createBaseVNode("span", _hoisted_21, "覆盖 " + toDisplayString(countries.value.length) + " 个国家", 1)
                            ]),
                            createBaseVNode("div", _hoisted_22, [
                                _cache[16] || (_cache[16] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "Clip 数据", -1)),
                                createBaseVNode("strong", _hoisted_23, toDisplayString((clipData.value?.total || 0).toLocaleString()), 1),
                                createBaseVNode("span", _hoisted_24, toDisplayString(clipProjectName.value || "当前项目"), 1)
                            ]),
                            createBaseVNode("div", _hoisted_25, [
                                _cache[17] || (_cache[17] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "素材 / Tar 包", -1)),
                                createBaseVNode("strong", _hoisted_26, toDisplayString(totalAssets.value.toLocaleString()), 1),
                                createBaseVNode("span", _hoisted_27, "导出 Tar " + toDisplayString(records.value.length) + " 个", 1)
                            ])
                        ]),
                        createCommentVNode(" Regional Raw Project Matrix "),
                        createBaseVNode("section", _hoisted_28, [
                            createBaseVNode("div", _hoisted_29, [
                                _cache[18] || (_cache[18] = createBaseVNode("div", null, [
                                    createBaseVNode("h2", { style: { "margin": "0", "font-size": "14px" } }, "原始数据仓 · 区域项目矩阵"),
                                    createBaseVNode("span", {
                                        class: "muted",
                                        style: { "font-size": "12px" }
                                    }, "点击任意项目切换下方昼夜 / 分辨率 / 标签分布与实时抽样")
                                ], -1)),
                                (selectedMiningProject.value)
                                    ? (openBlock(), createElementBlock("button", {
                                        key: 0,
                                        class: "btn primary",
                                        style: { "height": "30px", "font-size": "12px" },
                                        onClick: _cache[0] || (_cache[0] = ($event) => (quickCleanProject(selectedMiningProject.value)))
                                    }, " 基于 " + toDisplayString(selectedMiningProject.value) + " 新建清洗 → ", 1))
                                    : createCommentVNode("v-if", true)
                            ]),
                            createBaseVNode("div", _hoisted_30, [
                                (openBlock(true), createElementBlock(Fragment, null, renderList(sortedMiningProjects.value, (p) => {
                                    return (openBlock(), createElementBlock("button", {
                                        key: p.project || p.name,
                                        type: "button",
                                        class: normalizeClass(["wh-proj-card", { active: selectedMiningProject.value === (p.project || p.name) }]),
                                        onClick: ($event) => (selectMiningProject(p.project || p.name))
                                    }, [
                                        createBaseVNode("div", _hoisted_32, [
                                            createBaseVNode("strong", _hoisted_33, toDisplayString(p.project || p.name), 1),
                                            createBaseVNode("span", _hoisted_34, toDisplayString(projectSharePct(p.frames || 0)) + "%", 1)
                                        ]),
                                        createBaseVNode("div", _hoisted_35, [
                                            createTextVNode(toDisplayString(fmtCompact(p.frames || 0)) + " ", 1),
                                            _cache[19] || (_cache[19] = createBaseVNode("small", null, "帧", -1))
                                        ]),
                                        createBaseVNode("div", _hoisted_36, [
                                            createBaseVNode("span", {
                                                style: normalizeStyle({ width: projectSharePct(p.frames || 0) + '%' })
                                            }, null, 4)
                                        ])
                                    ], 10, _hoisted_31));
                                }), 128))
                            ])
                        ]),
                        createCommentVNode(" 3-Column Visual Analytics Grid (Day/Night Donut, Resolution, YOLO Top-8) "),
                        createBaseVNode("div", _hoisted_37, [
                            createCommentVNode(" Day / Night SVG Donut "),
                            createBaseVNode("section", _hoisted_38, [
                                createBaseVNode("div", _hoisted_39, [
                                    createBaseVNode("h2", null, "昼夜分布 · " + toDisplayString(selectedMiningProject.value || "-"), 1),
                                    createBaseVNode("span", _hoisted_40, toDisplayString(analyticsLoading.value ? "加载中…" : `${dayNightDonut.value.total.toLocaleString()} 抽样帧`), 1)
                                ]),
                                createBaseVNode("div", _hoisted_41, [
                                    (openBlock(), createElementBlock("svg", _hoisted_42, [
                                        _cache[20] || (_cache[20] = createBaseVNode("circle", {
                                            cx: "50",
                                            cy: "50",
                                            r: "40",
                                            fill: "none",
                                            stroke: "rgba(255,255,255,0.06)",
                                            "stroke-width": "14"
                                        }, null, -1)),
                                        createBaseVNode("circle", {
                                            cx: "50",
                                            cy: "50",
                                            r: "40",
                                            fill: "none",
                                            stroke: "#f59e0b",
                                            "stroke-width": "14",
                                            "stroke-linecap": "butt",
                                            "stroke-dasharray": dayNightDonut.value.dayDash,
                                            transform: "rotate(-90 50 50)"
                                        }, null, 8, _hoisted_43),
                                        createBaseVNode("circle", {
                                            cx: "50",
                                            cy: "50",
                                            r: "40",
                                            fill: "none",
                                            stroke: "#3b82f6",
                                            "stroke-width": "14",
                                            "stroke-linecap": "butt",
                                            "stroke-dasharray": dayNightDonut.value.nightDash,
                                            "stroke-dashoffset": dayNightDonut.value.nightOffset,
                                            transform: "rotate(-90 50 50)"
                                        }, null, 8, _hoisted_44),
                                        createBaseVNode("text", _hoisted_45, toDisplayString(dayNightDonut.value.dayPct) + "% ", 1),
                                        _cache[21] || (_cache[21] = createBaseVNode("text", {
                                            x: "50",
                                            y: "61",
                                            "text-anchor": "middle",
                                            fill: "#94a3b8",
                                            "font-size": "8"
                                        }, "白天占比", -1))
                                    ])),
                                    createBaseVNode("div", _hoisted_46, [
                                        createBaseVNode("div", _hoisted_47, [
                                            _cache[22] || (_cache[22] = createBaseVNode("i", { style: { "background": "#f59e0b" } }, null, -1)),
                                            _cache[23] || (_cache[23] = createBaseVNode("span", null, "白天", -1)),
                                            createBaseVNode("b", null, toDisplayString(dayNightDonut.value.day.toLocaleString()) + " (" + toDisplayString(dayNightDonut.value.dayPct) + "%)", 1)
                                        ]),
                                        createBaseVNode("div", _hoisted_48, [
                                            _cache[24] || (_cache[24] = createBaseVNode("i", { style: { "background": "#3b82f6" } }, null, -1)),
                                            _cache[25] || (_cache[25] = createBaseVNode("span", null, "夜晚 / 暗光", -1)),
                                            createBaseVNode("b", null, toDisplayString(dayNightDonut.value.night.toLocaleString()) + " (" + toDisplayString(dayNightDonut.value.nightPct) + "%)", 1)
                                        ])
                                    ])
                                ])
                            ]),
                            createCommentVNode(" Resolution Breakdown "),
                            createBaseVNode("section", _hoisted_49, [
                                _cache[26] || (_cache[26] = createBaseVNode("div", { class: "panel-head-row" }, [
                                    createBaseVNode("h2", null, "图像分辨率分布"),
                                    createBaseVNode("span", { class: "muted" }, "Top 6")
                                ], -1)),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(resolutionList.value, (r) => {
                                    return (openBlock(), createElementBlock("div", {
                                        key: r.name,
                                        class: "hbar"
                                    }, [
                                        createBaseVNode("label", {
                                            title: r.name
                                        }, toDisplayString(r.name), 9, _hoisted_50),
                                        createBaseVNode("div", _hoisted_51, [
                                            createBaseVNode("i", {
                                                style: normalizeStyle({ width: r.pct + '%' })
                                            }, null, 4)
                                        ]),
                                        createBaseVNode("b", null, toDisplayString(r.count.toLocaleString()), 1)
                                    ]));
                                }), 128)),
                                (!resolutionList.value.length)
                                    ? (openBlock(), createElementBlock("div", _hoisted_52, " 暂无分辨率统计 "))
                                    : createCommentVNode("v-if", true)
                            ]),
                            createCommentVNode(" Top-8 YOLO / Scene Labels "),
                            createBaseVNode("section", _hoisted_53, [
                                createBaseVNode("div", _hoisted_54, [
                                    _cache[27] || (_cache[27] = createBaseVNode("h2", null, "YOLO / 场景标签 Top-8", -1)),
                                    createBaseVNode("span", _hoisted_55, toDisplayString(sampleLabel.value ? `已选: ${sampleLabel.value}` : "点击筛选抽样"), 1)
                                ]),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(topLabelsList.value, (lb) => {
                                    return (openBlock(), createElementBlock("button", {
                                        key: lb.name,
                                        type: "button",
                                        class: normalizeClass(["wh-rank-btn", { active: sampleLabel.value === lb.name }]),
                                        onClick: ($event) => (toggleSampleLabel(lb.name))
                                    }, [
                                        createBaseVNode("span", _hoisted_57, toDisplayString(lb.name), 1),
                                        createBaseVNode("span", _hoisted_58, [
                                            createBaseVNode("i", {
                                                style: normalizeStyle({ width: lb.pct + '%' })
                                            }, null, 4)
                                        ]),
                                        createBaseVNode("b", _hoisted_59, toDisplayString(lb.count.toLocaleString()), 1)
                                    ], 10, _hoisted_56));
                                }), 128)),
                                (!topLabelsList.value.length)
                                    ? (openBlock(), createElementBlock("div", _hoisted_60, " 暂无标签统计 "))
                                    : createCommentVNode("v-if", true)
                            ])
                        ]),
                        createCommentVNode(" Simulation Datasets & Clip 9-Dim Row "),
                        createBaseVNode("div", _hoisted_61, [
                            createBaseVNode("section", _hoisted_62, [
                                createBaseVNode("div", _hoisted_63, [
                                    _cache[28] || (_cache[28] = createBaseVNode("h2", null, "仿真数据集模块 & 国家分布", -1)),
                                    createBaseVNode("span", _hoisted_64, toDisplayString(datasets.value.length) + " 个数据集", 1)
                                ]),
                                (distModule.value.length)
                                    ? (openBlock(), createElementBlock("div", _hoisted_65, [
                                        createBaseVNode("div", {
                                            class: "donut",
                                            style: normalizeStyle({ background: donutBg.value })
                                        }, null, 4),
                                        createBaseVNode("div", null, [
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(distModule.value, (x, i) => {
                                                return (openBlock(), createElementBlock("div", {
                                                    key: x.name,
                                                    class: "legend-row"
                                                }, [
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ background: palette[i % palette.length] })
                                                    }, null, 4),
                                                    createTextVNode(toDisplayString(x.name) + " ", 1),
                                                    createBaseVNode("b", null, toDisplayString(x.count), 1)
                                                ]));
                                            }), 128))
                                        ])
                                    ]))
                                    : createCommentVNode("v-if", true),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(distCountry.value.slice(0, 6), (x) => {
                                    return (openBlock(), createElementBlock("div", {
                                        key: x.name,
                                        class: "hbar"
                                    }, [
                                        createBaseVNode("label", null, toDisplayString(x.name), 1),
                                        createBaseVNode("div", _hoisted_66, [
                                            createBaseVNode("i", {
                                                style: normalizeStyle({ width: (x.count / datasetCountryMax.value) * 100 + '%' })
                                            }, null, 4)
                                        ]),
                                        createBaseVNode("b", null, toDisplayString(x.count), 1)
                                    ]));
                                }), 128)),
                                (!distCountry.value.length)
                                    ? (openBlock(), createElementBlock("div", _hoisted_67, "暂无数据集"))
                                    : createCommentVNode("v-if", true)
                            ]),
                            createBaseVNode("section", _hoisted_68, [
                                createBaseVNode("div", _hoisted_69, [
                                    _cache[30] || (_cache[30] = createBaseVNode("h2", null, "项目 Clip 9 维分布", -1)),
                                    createBaseVNode("div", _hoisted_70, [
                                        withDirectives(createBaseVNode("select", {
                                            "onUpdate:modelValue": _cache[1] || (_cache[1] = ($event) => ((clipProject).value = $event)),
                                            style: { "height": "30px" },
                                            onChange: loadClips
                                        }, [
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(clipProjects.value, (p) => {
                                                return (openBlock(), createElementBlock("option", {
                                                    key: p.project,
                                                    value: p.project
                                                }, toDisplayString(p.project), 9, _hoisted_71));
                                            }), 128))
                                        ], 544), [
                                            [vModelSelect, clipProject.value]
                                        ]),
                                        withDirectives(createBaseVNode("select", {
                                            "onUpdate:modelValue": _cache[2] || (_cache[2] = ($event) => ((clipDim).value = $event)),
                                            style: { "height": "30px" },
                                            onChange: loadClips
                                        }, [...(_cache[29] || (_cache[29] = [
                                                createStaticVNode("<option value=\"time\" data-v-11e34867>时段</option><option value=\"weather\" data-v-11e34867>天气</option><option value=\"scene\" data-v-11e34867>场景</option><option value=\"objects\" data-v-11e34867>交通参与者</option><option value=\"events\" data-v-11e34867>事件</option><option value=\"traffic_sign\" data-v-11e34867>交通标志</option><option value=\"road_shape\" data-v-11e34867>道路形态</option><option value=\"road_surface\" data-v-11e34867>路面</option><option value=\"junction\" data-v-11e34867>路口</option>", 9)
                                            ]))], 544), [
                                            [vModelSelect, clipDim.value]
                                        ])
                                    ])
                                ]),
                                createBaseVNode("div", _hoisted_72, [
                                    _cache[31] || (_cache[31] = createTextVNode(" 当前项目共 ", -1)),
                                    createBaseVNode("b", _hoisted_73, toDisplayString(clipData.value?.total || 0), 1),
                                    _cache[32] || (_cache[32] = createTextVNode(" 段 Clip ", -1))
                                ]),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(clipFacetBars.value.slice(0, 8), (x) => {
                                    return (openBlock(), createElementBlock("div", {
                                        key: x.name,
                                        class: "hbar"
                                    }, [
                                        createBaseVNode("label", {
                                            title: x.name
                                        }, toDisplayString(x.name), 9, _hoisted_74),
                                        createBaseVNode("div", _hoisted_75, [
                                            createBaseVNode("i", {
                                                style: normalizeStyle({ width: (x.count / clipMax.value) * 100 + '%' })
                                            }, null, 4)
                                        ]),
                                        createBaseVNode("b", null, toDisplayString(x.count), 1)
                                    ]));
                                }), 128)),
                                (!clipFacetBars.value.length)
                                    ? (openBlock(), createElementBlock("div", _hoisted_76, " 当前项目暂无该维度标签 "))
                                    : createCommentVNode("v-if", true)
                            ])
                        ]),
                        createCommentVNode(" 12-Card Sample Gallery "),
                        createBaseVNode("section", _hoisted_77, [
                            createBaseVNode("div", _hoisted_78, [
                                createBaseVNode("div", null, [
                                    createBaseVNode("h2", _hoisted_79, [
                                        createTextVNode(" 原始库实时抽样画廊 · " + toDisplayString(selectedMiningProject.value || "-") + " ", 1),
                                        (sampleLabel.value)
                                            ? (openBlock(), createElementBlock("span", _hoisted_80, toDisplayString(sampleLabel.value), 1))
                                            : createCommentVNode("v-if", true)
                                    ])
                                ]),
                                createBaseVNode("div", _hoisted_81, [
                                    (sampleLabel.value)
                                        ? (openBlock(), createElementBlock("button", {
                                            key: 0,
                                            class: "btn secondary",
                                            style: { "height": "28px", "font-size": "12px" },
                                            onClick: _cache[3] || (_cache[3] = ($event) => (toggleSampleLabel(sampleLabel.value)))
                                        }, " 清除标签筛选 "))
                                        : createCommentVNode("v-if", true),
                                    createBaseVNode("button", {
                                        class: "btn secondary",
                                        style: { "height": "28px", "font-size": "12px" },
                                        disabled: samplesLoading.value,
                                        onClick: loadMiningSamples
                                    }, toDisplayString(samplesLoading.value ? "抽样中…" : "换一批"), 9, _hoisted_82)
                                ])
                            ]),
                            createBaseVNode("div", _hoisted_83, [
                                (openBlock(true), createElementBlock(Fragment, null, renderList(samples.value, (s, idx) => {
                                    return (openBlock(), createElementBlock("div", {
                                        key: s.frame_id || idx,
                                        class: "wh-thumb-card"
                                    }, [
                                        createBaseVNode("img", {
                                            src: s.thumb_url || s.url || s.img_url,
                                            loading: "lazy",
                                            alt: "sample"
                                        }, null, 8, _hoisted_84),
                                        createBaseVNode("div", _hoisted_85, [
                                            createBaseVNode("span", null, toDisplayString(s.time_of_day || s.tod || "-"), 1),
                                            createBaseVNode("span", null, toDisplayString(s.resolution || (s.w && s.h ? `${s.w}×${s.h}` : "")), 1)
                                        ])
                                    ]));
                                }), 128)),
                                (!samples.value.length && !samplesLoading.value)
                                    ? (openBlock(), createElementBlock("div", _hoisted_86, " 暂无抽样图片 "))
                                    : createCommentVNode("v-if", true)
                            ])
                        ])
                    ], 64))
                    : (tab.value === 'datasets')
                        ? (openBlock(), createElementBlock(Fragment, { key: 2 }, [
                            createCommentVNode(" ==================== TAB 2: 数据集管理 ==================== "),
                            createBaseVNode("section", _hoisted_87, [
                                createBaseVNode("div", _hoisted_88, [
                                    createBaseVNode("div", _hoisted_89, [
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[4] || (_cache[4] = ($event) => ((query).value = $event)),
                                            placeholder: "搜索任务 / 数据集 / 国家…",
                                            style: { "height": "32px", "width": "220px" }
                                        }, null, 512), [
                                            [vModelText, query.value]
                                        ]),
                                        withDirectives(createBaseVNode("select", {
                                            "onUpdate:modelValue": _cache[5] || (_cache[5] = ($event) => ((country).value = $event)),
                                            style: { "height": "32px" }
                                        }, [
                                            _cache[33] || (_cache[33] = createBaseVNode("option", { value: "" }, "全部国家", -1)),
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(countries.value, (c) => {
                                                return (openBlock(), createElementBlock("option", { key: c }, toDisplayString(c), 1));
                                            }), 128))
                                        ], 512), [
                                            [vModelSelect, country.value]
                                        ]),
                                        withDirectives(createBaseVNode("select", {
                                            "onUpdate:modelValue": _cache[6] || (_cache[6] = ($event) => ((moduleFilter).value = $event)),
                                            style: { "height": "32px" }
                                        }, [...(_cache[34] || (_cache[34] = [
                                                createBaseVNode("option", { value: "" }, "全部模块", -1),
                                                createBaseVNode("option", null, "TSR", -1),
                                                createBaseVNode("option", null, "OBJ", -1),
                                                createBaseVNode("option", null, "GND", -1)
                                            ]))], 512), [
                                            [vModelSelect, moduleFilter.value]
                                        ]),
                                        withDirectives(createBaseVNode("select", {
                                            "onUpdate:modelValue": _cache[7] || (_cache[7] = ($event) => ((quality).value = $event)),
                                            style: { "height": "32px" }
                                        }, [...(_cache[35] || (_cache[35] = [
                                                createBaseVNode("option", { value: "" }, "全部质量状态", -1),
                                                createBaseVNode("option", null, "passed", -1),
                                                createBaseVNode("option", null, "pending_review", -1),
                                                createBaseVNode("option", null, "failed", -1),
                                                createBaseVNode("option", null, "unchecked", -1)
                                            ]))], 512), [
                                            [vModelSelect, quality.value]
                                        ]),
                                        createBaseVNode("span", _hoisted_90, toDisplayString(datasetsFiltered.value.length) + " 个数据集", 1)
                                    ]),
                                    createBaseVNode("div", _hoisted_91, [
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[8] || (_cache[8] = ($event) => ((exportPath).value = $event)),
                                            placeholder: "导出目标目录（如 /mnt/Data_Platform/delivery）",
                                            style: { "height": "32px", "width": "250px", "font-size": "12px" }
                                        }, null, 512), [
                                            [vModelText, exportPath.value]
                                        ]),
                                        createBaseVNode("button", {
                                            class: "btn primary",
                                            style: { "height": "32px", "font-size": "12px" },
                                            disabled: exporting.value || !selectedJobList.value.length,
                                            onClick: _cache[9] || (_cache[9] = ($event) => (exportDatasets(selectedJobList.value)))
                                        }, toDisplayString(exporting.value ? "导出中…" : `批量导出 (${selectedJobList.value.length})`), 9, _hoisted_92)
                                    ])
                                ]),
                                (exportMsg.value)
                                    ? (openBlock(), createElementBlock("div", {
                                        key: 0,
                                        class: normalizeClass(["alert-box", exportIsErr.value ? 'danger' : '']),
                                        style: { "margin-bottom": "12px", "font-size": "12px" }
                                    }, toDisplayString(exportMsg.value), 3))
                                    : createCommentVNode("v-if", true),
                                createBaseVNode("div", _hoisted_93, [
                                    createBaseVNode("table", _hoisted_94, [
                                        createBaseVNode("thead", null, [
                                            createBaseVNode("tr", null, [
                                                createBaseVNode("th", _hoisted_95, [
                                                    createBaseVNode("input", {
                                                        type: "checkbox",
                                                        checked: allFilteredSelected.value,
                                                        onChange: _cache[10] || (_cache[10] = ($event) => (toggleAllFiltered($event.target.checked)))
                                                    }, null, 40, _hoisted_96)
                                                ]),
                                                _cache[36] || (_cache[36] = createBaseVNode("th", null, "任务 / 数据集", -1)),
                                                _cache[37] || (_cache[37] = createBaseVNode("th", null, "模块", -1)),
                                                _cache[38] || (_cache[38] = createBaseVNode("th", null, "国家", -1)),
                                                _cache[39] || (_cache[39] = createBaseVNode("th", null, "版本", -1)),
                                                _cache[40] || (_cache[40] = createBaseVNode("th", null, "帧数", -1)),
                                                _cache[41] || (_cache[41] = createBaseVNode("th", null, "标注状态", -1)),
                                                _cache[42] || (_cache[42] = createBaseVNode("th", null, "质量状态", -1)),
                                                _cache[43] || (_cache[43] = createBaseVNode("th", null, "训练资格", -1)),
                                                _cache[44] || (_cache[44] = createBaseVNode("th", null, "创建时间", -1)),
                                                _cache[45] || (_cache[45] = createBaseVNode("th", null, "操作", -1))
                                            ])
                                        ]),
                                        createBaseVNode("tbody", null, [
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(datasetsFiltered.value, (d) => {
                                                return (openBlock(), createElementBlock("tr", {
                                                    key: d.job
                                                }, [
                                                    createBaseVNode("td", null, [
                                                        withDirectives(createBaseVNode("input", {
                                                            type: "checkbox",
                                                            "onUpdate:modelValue": ($event) => ((selectedJobs.value[d.job]) = $event)
                                                        }, null, 8, _hoisted_97), [
                                                            [vModelCheckbox, selectedJobs.value[d.job]]
                                                        ])
                                                    ]),
                                                    createBaseVNode("td", null, [
                                                        createBaseVNode("div", _hoisted_98, toDisplayString(d.job), 1),
                                                        createBaseVNode("div", _hoisted_99, toDisplayString(d.dataset || "-"), 1)
                                                    ]),
                                                    createBaseVNode("td", null, toDisplayString(d.module || "TSR"), 1),
                                                    createBaseVNode("td", null, toDisplayString(d.country || "-"), 1),
                                                    createBaseVNode("td", null, toDisplayString(d.version || "-"), 1),
                                                    createBaseVNode("td", null, toDisplayString(d.frames), 1),
                                                    createBaseVNode("td", null, toDisplayString(d.annotation_status), 1),
                                                    createBaseVNode("td", null, toDisplayString(d.quality_status), 1),
                                                    createBaseVNode("td", null, toDisplayString(d.training_eligible === true ? "可训练" : d.training_eligible === false ? "受限" : "-"), 1),
                                                    createBaseVNode("td", null, toDisplayString(fmtTime(d.created)), 1),
                                                    createBaseVNode("td", _hoisted_100, [
                                                        createBaseVNode("button", {
                                                            class: "link-btn",
                                                            onClick: ($event) => (unref(router).push(`/results/${encodeURIComponent(d.job)}`))
                                                        }, " 查看结果 ", 8, _hoisted_101),
                                                        createBaseVNode("button", {
                                                            class: "link-btn",
                                                            disabled: exporting.value,
                                                            onClick: ($event) => (exportDatasets([d]))
                                                        }, " 导出 ", 8, _hoisted_102)
                                                    ])
                                                ]));
                                            }), 128)),
                                            (!datasetsFiltered.value.length)
                                                ? (openBlock(), createElementBlock("tr", _hoisted_103, [...(_cache[46] || (_cache[46] = [
                                                        createBaseVNode("td", {
                                                            colspan: "11",
                                                            class: "muted",
                                                            style: { "text-align": "center", "padding": "30px" }
                                                        }, "暂无已登记数据集", -1)
                                                    ]))]))
                                                : createCommentVNode("v-if", true)
                                        ])
                                    ])
                                ])
                            ])
                        ], 64))
                        : (tab.value === 'clips')
                            ? (openBlock(), createElementBlock(Fragment, { key: 3 }, [
                                createCommentVNode(" ==================== TAB 3: Clip 分布与判定 ==================== "),
                                createVNode(_sfc_main$1)
                            ], 64))
                            : (tab.value === 'datasetDist')
                                ? (openBlock(), createElementBlock(Fragment, { key: 4 }, [
                                    createCommentVNode(" ==================== TAB 4: 数据集分布 ==================== "),
                                    createBaseVNode("div", _hoisted_104, [
                                        createBaseVNode("section", _hoisted_105, [
                                            _cache[47] || (_cache[47] = createBaseVNode("h2", null, "按国家", -1)),
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(distCountry.value, (x) => {
                                                return (openBlock(), createElementBlock("div", {
                                                    key: x.name,
                                                    class: "barline"
                                                }, [
                                                    createBaseVNode("span", null, toDisplayString(x.name), 1),
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ width: (x.count / Math.max(1, datasets.value.length)) * 100 + '%' })
                                                    }, null, 4),
                                                    createBaseVNode("b", null, toDisplayString(x.count), 1)
                                                ]));
                                            }), 128))
                                        ]),
                                        createBaseVNode("section", _hoisted_106, [
                                            _cache[48] || (_cache[48] = createBaseVNode("h2", null, "按模块", -1)),
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(distModule.value, (x) => {
                                                return (openBlock(), createElementBlock("div", {
                                                    key: x.name,
                                                    class: "barline"
                                                }, [
                                                    createBaseVNode("span", null, toDisplayString(x.name), 1),
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ width: (x.count / Math.max(1, datasets.value.length)) * 100 + '%' })
                                                    }, null, 4),
                                                    createBaseVNode("b", null, toDisplayString(x.count), 1)
                                                ]));
                                            }), 128))
                                        ]),
                                        createBaseVNode("section", _hoisted_107, [
                                            _cache[49] || (_cache[49] = createBaseVNode("h2", null, "按质量状态", -1)),
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(distQuality.value, (x) => {
                                                return (openBlock(), createElementBlock("div", {
                                                    key: x.name,
                                                    class: "barline"
                                                }, [
                                                    createBaseVNode("span", null, toDisplayString(x.name), 1),
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ width: (x.count / Math.max(1, datasets.value.length)) * 100 + '%' })
                                                    }, null, 4),
                                                    createBaseVNode("b", null, toDisplayString(x.count), 1)
                                                ]));
                                            }), 128))
                                        ]),
                                        createBaseVNode("section", _hoisted_108, [
                                            _cache[50] || (_cache[50] = createBaseVNode("h2", null, "按标注状态", -1)),
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(distAnn.value, (x) => {
                                                return (openBlock(), createElementBlock("div", {
                                                    key: x.name,
                                                    class: "barline"
                                                }, [
                                                    createBaseVNode("span", null, toDisplayString(x.name), 1),
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ width: (x.count / Math.max(1, datasets.value.length)) * 100 + '%' })
                                                    }, null, 4),
                                                    createBaseVNode("b", null, toDisplayString(x.count), 1)
                                                ]));
                                            }), 128))
                                        ])
                                    ])
                                ], 64))
                                : (openBlock(), createElementBlock(Fragment, { key: 5 }, [
                                    createCommentVNode(" ==================== TAB 5: Tar 分布 ==================== "),
                                    createBaseVNode("div", _hoisted_109, [
                                        createBaseVNode("section", _hoisted_110, [
                                            _cache[51] || (_cache[51] = createBaseVNode("h2", null, "按 Tar 类型", -1)),
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(distTarType.value, (x) => {
                                                return (openBlock(), createElementBlock("div", {
                                                    key: x.name,
                                                    class: "barline"
                                                }, [
                                                    createBaseVNode("span", null, toDisplayString(x.name), 1),
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ width: (x.count / Math.max(1, records.value.length)) * 100 + '%' })
                                                    }, null, 4),
                                                    createBaseVNode("b", null, toDisplayString(x.count), 1)
                                                ]));
                                            }), 128))
                                        ]),
                                        createBaseVNode("section", _hoisted_111, [
                                            _cache[52] || (_cache[52] = createBaseVNode("h2", null, "按国家", -1)),
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(distTarCountry.value, (x) => {
                                                return (openBlock(), createElementBlock("div", {
                                                    key: x.name,
                                                    class: "barline"
                                                }, [
                                                    createBaseVNode("span", null, toDisplayString(x.name), 1),
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ width: (x.count / Math.max(1, records.value.length)) * 100 + '%' })
                                                    }, null, 4),
                                                    createBaseVNode("b", null, toDisplayString(x.count), 1)
                                                ]));
                                            }), 128))
                                        ]),
                                        createBaseVNode("section", _hoisted_112, [
                                            _cache[53] || (_cache[53] = createBaseVNode("h2", null, "按状态", -1)),
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(distTarState.value, (x) => {
                                                return (openBlock(), createElementBlock("div", {
                                                    key: x.name,
                                                    class: "barline"
                                                }, [
                                                    createBaseVNode("span", null, toDisplayString(x.name), 1),
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ width: (x.count / Math.max(1, records.value.length)) * 100 + '%' })
                                                    }, null, 4),
                                                    createBaseVNode("b", null, toDisplayString(x.count), 1)
                                                ]));
                                            }), 128))
                                        ])
                                    ]),
                                    createBaseVNode("section", _hoisted_113, [
                                        createBaseVNode("h2", null, "Tar 包列表（" + toDisplayString(records.value.length) + "）", 1),
                                        createBaseVNode("table", _hoisted_114, [
                                            _cache[55] || (_cache[55] = createBaseVNode("thead", null, [
                                                createBaseVNode("tr", null, [
                                                    createBaseVNode("th", null, "任务"),
                                                    createBaseVNode("th", null, "类型"),
                                                    createBaseVNode("th", null, "模式"),
                                                    createBaseVNode("th", null, "文件 / 包"),
                                                    createBaseVNode("th", null, "大小"),
                                                    createBaseVNode("th", null, "时间")
                                                ])
                                            ], -1)),
                                            createBaseVNode("tbody", null, [
                                                (openBlock(true), createElementBlock(Fragment, null, renderList(records.value, (r, i) => {
                                                    return (openBlock(), createElementBlock("tr", { key: i }, [
                                                        createBaseVNode("td", _hoisted_115, toDisplayString(r.job || "-"), 1),
                                                        createBaseVNode("td", null, toDisplayString(r.module || r.type || "-"), 1),
                                                        createBaseVNode("td", null, toDisplayString(r.mode || "-"), 1),
                                                        createBaseVNode("td", _hoisted_116, toDisplayString(r.tar || r.path || r.out || "-"), 1),
                                                        createBaseVNode("td", null, toDisplayString(fmtSize(r.size || r.bytes)), 1),
                                                        createBaseVNode("td", null, toDisplayString(fmtTime(r.created || r.at)), 1)
                                                    ]));
                                                }), 128)),
                                                (!records.value.length)
                                                    ? (openBlock(), createElementBlock("tr", _hoisted_117, [...(_cache[54] || (_cache[54] = [
                                                            createBaseVNode("td", {
                                                                colspan: "6",
                                                                class: "muted",
                                                                style: { "text-align": "center", "padding": "30px" }
                                                            }, "暂无导出记录", -1)
                                                        ]))]))
                                                    : createCommentVNode("v-if", true)
                                            ])
                                        ])
                                    ])
                                ], 64))
            ]));
        };
    }
});

export { _sfc_main as default };
