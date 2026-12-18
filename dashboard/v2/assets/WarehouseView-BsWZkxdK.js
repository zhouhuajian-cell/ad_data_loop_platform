import { d as defineComponent, u as useUiStore, o as onMounted, c as createElementBlock, b as createCommentVNode, e as createBaseVNode, C as normalizeClass, h as createTextVNode, t as toDisplayString, g as createVNode, F as Fragment, j as renderList, D as normalizeStyle, i as withDirectives, v as vModelSelect, k as createStaticVNode, l as vModelText, r as ref, y as computed, s as useRouter, x as useRoute, A as openBlock, B as _sfc_main$1, m as vModelCheckbox, f as unref } from './index-BW25RcwP.js';
import { _ as _sfc_main$2 } from './ClipFlow-UNnxIN9O.js';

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
const _hoisted_8 = { class: "wh-kpi-grid" };
const _hoisted_9 = { class: "wh-kpi blue" };
const _hoisted_10 = { class: "wh-kpi-val" };
const _hoisted_11 = { class: "wh-kpi-sub" };
const _hoisted_12 = { class: "wh-kpi emerald" };
const _hoisted_13 = { class: "wh-kpi-val" };
const _hoisted_14 = { class: "wh-kpi-sub" };
const _hoisted_15 = { class: "wh-kpi purple" };
const _hoisted_16 = { class: "wh-kpi-val" };
const _hoisted_17 = { class: "wh-kpi-sub" };
const _hoisted_18 = { class: "wh-kpi amber" };
const _hoisted_19 = { class: "wh-kpi-val" };
const _hoisted_20 = { class: "wh-kpi-sub" };
const _hoisted_21 = { class: "wh-kpi cyan" };
const _hoisted_22 = { class: "wh-kpi-val" };
const _hoisted_23 = { class: "wh-kpi-sub" };
const _hoisted_24 = {
    class: "panel",
    style: { "padding": "16px 18px" }
};
const _hoisted_25 = { class: "wh-sec-head" };
const _hoisted_26 = {
    class: "muted mono",
    style: { "font-size": "12px" }
};
const _hoisted_27 = { class: "wh-proj-grid" };
const _hoisted_28 = ["onClick"];
const _hoisted_29 = { class: "wh-proj-top" };
const _hoisted_30 = { class: "wh-proj-name" };
const _hoisted_31 = { class: "wh-proj-pct" };
const _hoisted_32 = { class: "wh-proj-num" };
const _hoisted_33 = { class: "wh-proj-bar" };
const _hoisted_34 = { class: "wh-charts-grid" };
const _hoisted_35 = { class: "panel wh-card" };
const _hoisted_36 = { class: "wh-sec-head" };
const _hoisted_37 = { class: "muted" };
const _hoisted_38 = { class: "wh-donut-wrap" };
const _hoisted_39 = {
    class: "wh-donut-svg",
    viewBox: "0 0 100 100"
};
const _hoisted_40 = ["stroke-dasharray"];
const _hoisted_41 = ["stroke-dasharray", "stroke-dashoffset"];
const _hoisted_42 = {
    x: "50",
    y: "47",
    "text-anchor": "middle",
    fill: "#f8fafc",
    "font-size": "14",
    "font-weight": "700"
};
const _hoisted_43 = { class: "wh-donut-legend" };
const _hoisted_44 = { class: "wh-leg-row" };
const _hoisted_45 = { class: "wh-leg-row" };
const _hoisted_46 = { class: "panel wh-card" };
const _hoisted_47 = { class: "wh-sec-head" };
const _hoisted_48 = { class: "muted" };
const _hoisted_49 = {
    key: 0,
    class: "wh-mini-donut-row"
};
const _hoisted_50 = { style: { "display": "flex", "flex-direction": "column", "gap": "5px" } };
const _hoisted_51 = { class: "wh-hbar-track" };
const _hoisted_52 = {
    key: 1,
    class: "muted",
    style: { "padding": "24px", "text-align": "center" }
};
const _hoisted_53 = { class: "panel wh-card" };
const _hoisted_54 = { class: "wh-sec-head" };
const _hoisted_55 = { class: "muted" };
const _hoisted_56 = ["onClick"];
const _hoisted_57 = { class: "wh-rank-name" };
const _hoisted_58 = { class: "wh-rank-track" };
const _hoisted_59 = { class: "wh-rank-num" };
const _hoisted_60 = {
    key: 0,
    class: "muted",
    style: { "padding": "24px", "text-align": "center" }
};
const _hoisted_61 = {
    class: "panel",
    style: { "padding": "16px 18px" }
};
const _hoisted_62 = { class: "wh-sec-head" };
const _hoisted_63 = {
    key: 0,
    class: "mod-badge tsr",
    style: { "margin-left": "8px" }
};
const _hoisted_64 = { style: { "display": "flex", "gap": "8px" } };
const _hoisted_65 = ["disabled"];
const _hoisted_66 = { class: "wh-thumb-grid" };
const _hoisted_67 = ["src"];
const _hoisted_68 = { class: "wh-thumb-meta" };
const _hoisted_69 = {
    key: 0,
    class: "muted",
    style: { "grid-column": "1/-1", "text-align": "center", "padding": "24px" }
};
const _hoisted_70 = { class: "filter-bar" };
const _hoisted_71 = { class: "seg-tabs" };
const _hoisted_72 = { class: "filter-right" };
const _hoisted_73 = ["value"];
const _hoisted_74 = { class: "search-box" };
const _hoisted_75 = { class: "wh-export-bar" };
const _hoisted_76 = {
    class: "muted",
    style: { "font-size": "12px" }
};
const _hoisted_77 = { style: { "color": "var(--text)" } };
const _hoisted_78 = { style: { "color": "#60a5fa" } };
const _hoisted_79 = { style: { "display": "flex", "gap": "8px", "align-items": "center" } };
const _hoisted_80 = ["disabled"];
const _hoisted_81 = { class: "table-wrap" };
const _hoisted_82 = { class: "data-table" };
const _hoisted_83 = ["checked"];
const _hoisted_84 = ["onUpdate:modelValue"];
const _hoisted_85 = { class: "task-title-cell" };
const _hoisted_86 = ["title"];
const _hoisted_87 = { class: "task-id-sub mono" };
const _hoisted_88 = ["title"];
const _hoisted_89 = { class: "mono muted" };
const _hoisted_90 = { class: "mono" };
const _hoisted_91 = {
    class: "muted",
    style: { "font-size": "12px" }
};
const _hoisted_92 = {
    class: "mono muted",
    style: { "font-size": "12px" }
};
const _hoisted_93 = { class: "col-sticky-right" };
const _hoisted_94 = { style: { "display": "flex", "gap": "6px", "align-items": "center" } };
const _hoisted_95 = ["onClick"];
const _hoisted_96 = ["disabled", "onClick"];
const _hoisted_97 = { key: 0 };
const _hoisted_98 = { class: "wh-charts-grid" };
const _hoisted_99 = { class: "panel wh-card" };
const _hoisted_100 = { class: "wh-sec-head" };
const _hoisted_101 = { class: "muted" };
const _hoisted_102 = { class: "wh-hbar-track" };
const _hoisted_103 = { class: "panel wh-card" };
const _hoisted_104 = { class: "wh-hbar-track" };
const _hoisted_105 = { class: "panel wh-card" };
const _hoisted_106 = { class: "wh-hbar-track" };
const _hoisted_107 = { class: "table-wrap" };
const _hoisted_108 = { class: "data-table" };
const _hoisted_109 = { class: "mono" };
const _hoisted_110 = ["title"];
const _hoisted_111 = { class: "mono" };
const _hoisted_112 = {
    class: "mono muted",
    style: { "font-size": "12px" }
};
const _hoisted_113 = { key: 0 };
const _sfc_main = defineComponent({
    __name: 'WarehouseView',
    setup(__props) {
        const route = useRoute();
        const router = useRouter();
        const ui = useUiStore();
        const tab = ref("dashboard");
        const loading = ref(false);
        const error = ref("");
        const datasets = ref([]);
        const records = ref([]);
        const assets = ref(null);
        const clipData = ref(null);
        const clipProjects = ref([]);
        const clipProject = ref("");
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
        const moduleFilter = ref("ALL");
        const selectedJobs = ref({});
        const exportPath = ref("/mnt/Data_Platform/delivery");
        const exporting = ref(false);
        const datasetsFiltered = computed(() => datasets.value.filter((d) => {
            const mod = String(d.module || "TSR").toUpperCase();
            if (moduleFilter.value !== "ALL" && mod !== moduleFilter.value)
                return false;
            if (country.value && d.country !== country.value)
                return false;
            if (quality.value && (d.quality_status || "unchecked") !== quality.value)
                return false;
            const q = query.value.trim().toLowerCase();
            if (q && !`${d.job} ${d.dataset || ""} ${d.country || ""}`.toLowerCase().includes(q))
                return false;
            return true;
        }));
        const selectedJobList = computed(() => datasetsFiltered.value.filter((d) => selectedJobs.value[d.job]));
        const allFilteredSelected = computed(() => datasetsFiltered.value.length > 0 &&
            datasetsFiltered.value.every((d) => selectedJobs.value[d.job]));
        const countries = computed(() => [
            ...new Set(datasets.value.map((d) => d.country).filter(Boolean)),
        ]);
        const distCountry = computed(() => countBy(datasets.value, (d) => d.country || "未知"));
        const distModule = computed(() => countBy(datasets.value, (d) => String(d.module || "TSR").toUpperCase()));
        const distTarType = computed(() => countBy(records.value, (r) => r.mode || r.type || r.module || "其他"));
        const distTarCountry = computed(() => countBy(records.value, (r) => r.country || countryOf(r.job) || "未知"));
        const distTarState = computed(() => countBy(records.value, (r) => r.status || "done"));
        const totalAssets = computed(() => Number(assets.value?.tsr?.total || 0) +
            Number(assets.value?.obj?.total || 0) +
            Number(assets.value?.gnd?.total || 0));
        const datasetCountryMax = computed(() => Math.max(1, ...distCountry.value.map((x) => x.count)));
        const palette = ["#3b82f6", "#10b981", "#f59e0b", "#a855f7", "#ec4899"];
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
            return Math.max(1, Math.round((frames / Math.max(1, miningTotalFrames.value)) * 100));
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
                return "—";
            const n = Number(v);
            if (Number.isFinite(n) && n > 1e9) {
                const d = new Date(n < 1e11 ? n * 1000 : n);
                const mm = String(d.getMonth() + 1).padStart(2, "0");
                const dd = String(d.getDate()).padStart(2, "0");
                const hh = String(d.getHours()).padStart(2, "0");
                const mi = String(d.getMinutes()).padStart(2, "0");
                return `${mm}-${dd} ${hh}:${mi}`;
            }
            return String(v);
        }
        function fmtSize(n) {
            const v = Number(n || 0);
            if (!v)
                return "—";
            if (v < 1024)
                return `${v} B`;
            if (v < 1048576)
                return `${(v / 1024).toFixed(1)} KB`;
            return `${(v / 1048576).toFixed(1)} MB`;
        }
        function qualityLabel(s) {
            return ({
                passed: "质检通过",
                pending_review: "待复核",
                failed: "未通过",
                unchecked: "未检查",
            }[s || "unchecked"] || s || "未检查");
        }
        function qualityClass(s) {
            if (s === "passed")
                return "done";
            if (s === "failed")
                return "failed";
            if (s === "pending_review")
                return "running";
            return "queued";
        }
        function annLabel(s) {
            return ({
                complete: "XML 完整",
                partial: "部分匹配",
                prelabel_only: "仅预标注",
                unknown: "未知",
            }[s || "unknown"] || s || "未知");
        }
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
                ui.toast("请先勾选要导出的数据集", "warn");
                return;
            }
            const target = exportPath.value.trim();
            if (!target) {
                ui.toast("请填写导出目标目录", "warn");
                return;
            }
            exporting.value = true;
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
                ui.toast(`导出完成：${d.succeeded ?? jobs.length}/${d.total ?? jobs.length} → ${d.win || d.path || target}`, "success");
                const er = await fetch("/api/delivery/export_records");
                if (er.ok)
                    records.value = (await er.json()).records || [];
            }
            catch (e) {
                ui.toast(String(e?.message || e || "导出失败"), "error");
            }
            finally {
                exporting.value = false;
            }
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
                const q = new URLSearchParams({ project: selectedMiningProject.value, limit: "12" });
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
                clipData.value = cd;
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
                await Promise.all([loadMiningAnalytics(), loadMiningSamples()]);
            }
            catch (e) {
                error.value = e?.message || String(e);
            }
            finally {
                loading.value = false;
            }
        }
        onMounted(() => {
            const qt = String(route.query.tab || "");
            if (qt === "datasets" || qt === "clips" || qt === "tar" || qt === "dashboard") {
                tab.value = qt;
            }
            load();
        });
        return (_ctx, _cache) => {
            return (openBlock(), createElementBlock("div", _hoisted_1, [
                createCommentVNode(" 统一高级顶栏（对齐任务中心与数据清洗） "),
                createBaseVNode("div", _hoisted_2, [
                    createBaseVNode("div", _hoisted_3, [
                        _cache[18] || (_cache[18] = createBaseVNode("h1", null, "数据仓库", -1)),
                        createBaseVNode("div", _hoisted_4, [
                            createBaseVNode("button", {
                                type: "button",
                                class: normalizeClass({ active: tab.value === 'dashboard' }),
                                onClick: _cache[0] || (_cache[0] = ($event) => (tab.value = 'dashboard'))
                            }, " 总览仪表盘 ", 2),
                            createBaseVNode("button", {
                                type: "button",
                                class: normalizeClass({ active: tab.value === 'datasets' }),
                                onClick: _cache[1] || (_cache[1] = ($event) => (tab.value = 'datasets'))
                            }, [
                                _cache[16] || (_cache[16] = createTextVNode(" 数据集管理 ", -1)),
                                createBaseVNode("small", null, toDisplayString(datasets.value.length), 1)
                            ], 2),
                            createBaseVNode("button", {
                                type: "button",
                                class: normalizeClass({ active: tab.value === 'clips' }),
                                onClick: _cache[2] || (_cache[2] = ($event) => (tab.value = 'clips'))
                            }, " Clip 分布与判定 ", 2),
                            createBaseVNode("button", {
                                type: "button",
                                class: normalizeClass({ active: tab.value === 'tar' }),
                                onClick: _cache[3] || (_cache[3] = ($event) => (tab.value = 'tar'))
                            }, [
                                _cache[17] || (_cache[17] = createTextVNode(" Tar 交付包 ", -1)),
                                createBaseVNode("small", null, toDisplayString(records.value.length), 1)
                            ], 2)
                        ])
                    ]),
                    createBaseVNode("div", _hoisted_5, [
                        createBaseVNode("button", {
                            type: "button",
                            class: "btn secondary",
                            disabled: loading.value,
                            onClick: load
                        }, [
                            createVNode(_sfc_main$1, {
                                name: "refresh",
                                size: 14
                            }),
                            createBaseVNode("span", null, toDisplayString(loading.value ? "同步中…" : "刷新"), 1)
                        ], 8, _hoisted_6),
                        (selectedMiningProject.value)
                            ? (openBlock(), createElementBlock("button", {
                                key: 0,
                                type: "button",
                                class: "btn",
                                onClick: _cache[4] || (_cache[4] = ($event) => (quickCleanProject(selectedMiningProject.value)))
                            }, [
                                createVNode(_sfc_main$1, {
                                    name: "plus",
                                    size: 14
                                }),
                                createBaseVNode("span", null, "基于 " + toDisplayString(selectedMiningProject.value) + " 清洗", 1)
                            ]))
                            : createCommentVNode("v-if", true)
                    ])
                ]),
                (error.value)
                    ? (openBlock(), createElementBlock("div", _hoisted_7, [
                        createVNode(_sfc_main$1, {
                            name: "alert",
                            size: 15
                        }),
                        createBaseVNode("span", null, "数据仓库同步异常：" + toDisplayString(error.value), 1)
                    ]))
                    : createCommentVNode("v-if", true),
                createCommentVNode(" ==================== TAB 1: 总览仪表盘 ==================== "),
                (tab.value === 'dashboard')
                    ? (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                        createBaseVNode("div", _hoisted_8, [
                            createBaseVNode("div", _hoisted_9, [
                                _cache[19] || (_cache[19] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "原始索引总量", -1)),
                                createBaseVNode("strong", _hoisted_10, toDisplayString(fmtCompact(miningTotalFrames.value)), 1),
                                createBaseVNode("span", _hoisted_11, toDisplayString(miningProjects.value.length) + " 个区域项目 · 零拷贝接入", 1)
                            ]),
                            createBaseVNode("div", _hoisted_12, [
                                _cache[20] || (_cache[20] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "TSR 缓存库", -1)),
                                createBaseVNode("strong", _hoisted_13, toDisplayString(cacheFrames.value.toLocaleString()), 1),
                                createBaseVNode("span", _hoisted_14, "增量游标 " + toDisplayString(cursorCount.value) + " 个断点", 1)
                            ]),
                            createBaseVNode("div", _hoisted_15, [
                                _cache[21] || (_cache[21] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "仿真数据集", -1)),
                                createBaseVNode("strong", _hoisted_16, toDisplayString(datasets.value.length), 1),
                                createBaseVNode("span", _hoisted_17, "覆盖 " + toDisplayString(countries.value.length) + " 个国家 / 区域", 1)
                            ]),
                            createBaseVNode("div", _hoisted_18, [
                                _cache[22] || (_cache[22] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "清洗池交付", -1)),
                                createBaseVNode("strong", _hoisted_19, toDisplayString(cleanPoolsFrames.value.toLocaleString()), 1),
                                createBaseVNode("span", _hoisted_20, toDisplayString(cleanPoolsCount.value) + " 个清洗池 · Clip " + toDisplayString((clipData.value?.total || 0).toLocaleString()), 1)
                            ]),
                            createBaseVNode("div", _hoisted_21, [
                                _cache[23] || (_cache[23] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "素材与 Tar 包", -1)),
                                createBaseVNode("strong", _hoisted_22, toDisplayString(totalAssets.value.toLocaleString()), 1),
                                createBaseVNode("span", _hoisted_23, "TSR/OBJ/GND · 导出 " + toDisplayString(records.value.length) + " 包", 1)
                            ])
                        ]),
                        createCommentVNode(" 区域原始项目矩阵 "),
                        createBaseVNode("section", _hoisted_24, [
                            createBaseVNode("div", _hoisted_25, [
                                _cache[24] || (_cache[24] = createBaseVNode("div", null, [
                                    createBaseVNode("strong", null, "原始数据仓 · 区域项目矩阵"),
                                    createBaseVNode("span", { class: "muted" }, "点击项目切换下方昼夜、标签分布与实时抽样")
                                ], -1)),
                                createBaseVNode("span", _hoisted_26, toDisplayString(selectedMiningProject.value || "—"), 1)
                            ]),
                            createBaseVNode("div", _hoisted_27, [
                                (openBlock(true), createElementBlock(Fragment, null, renderList(sortedMiningProjects.value, (p) => {
                                    return (openBlock(), createElementBlock("button", {
                                        key: p.project || p.name,
                                        type: "button",
                                        class: normalizeClass(["wh-proj-card", { active: selectedMiningProject.value === (p.project || p.name) }]),
                                        onClick: ($event) => (selectMiningProject(p.project || p.name))
                                    }, [
                                        createBaseVNode("div", _hoisted_29, [
                                            createBaseVNode("strong", _hoisted_30, toDisplayString(p.project || p.name), 1),
                                            createBaseVNode("span", _hoisted_31, toDisplayString(projectSharePct(p.frames || 0)) + "%", 1)
                                        ]),
                                        createBaseVNode("div", _hoisted_32, [
                                            createTextVNode(toDisplayString(fmtCompact(p.frames || 0)) + " ", 1),
                                            _cache[25] || (_cache[25] = createBaseVNode("small", null, "帧", -1))
                                        ]),
                                        createBaseVNode("div", _hoisted_33, [
                                            createBaseVNode("span", {
                                                style: normalizeStyle({ width: projectSharePct(p.frames || 0) + '%' })
                                            }, null, 4)
                                        ])
                                    ], 10, _hoisted_28));
                                }), 128))
                            ])
                        ]),
                        createCommentVNode(" 三栏核心分布图 "),
                        createBaseVNode("div", _hoisted_34, [
                            createCommentVNode(" 1. 昼夜分布 SVG Donut "),
                            createBaseVNode("section", _hoisted_35, [
                                createBaseVNode("div", _hoisted_36, [
                                    _cache[26] || (_cache[26] = createBaseVNode("strong", null, "昼夜光照分布", -1)),
                                    createBaseVNode("span", _hoisted_37, toDisplayString(analyticsLoading.value ? "加载中…" : `${dayNightDonut.value.total.toLocaleString()} 抽样`), 1)
                                ]),
                                createBaseVNode("div", _hoisted_38, [
                                    (openBlock(), createElementBlock("svg", _hoisted_39, [
                                        _cache[27] || (_cache[27] = createBaseVNode("circle", {
                                            cx: "50",
                                            cy: "50",
                                            r: "40",
                                            fill: "none",
                                            stroke: "rgba(255,255,255,0.06)",
                                            "stroke-width": "13"
                                        }, null, -1)),
                                        createBaseVNode("circle", {
                                            cx: "50",
                                            cy: "50",
                                            r: "40",
                                            fill: "none",
                                            stroke: "#f59e0b",
                                            "stroke-width": "13",
                                            "stroke-dasharray": dayNightDonut.value.dayDash,
                                            transform: "rotate(-90 50 50)"
                                        }, null, 8, _hoisted_40),
                                        createBaseVNode("circle", {
                                            cx: "50",
                                            cy: "50",
                                            r: "40",
                                            fill: "none",
                                            stroke: "#3b82f6",
                                            "stroke-width": "13",
                                            "stroke-dasharray": dayNightDonut.value.nightDash,
                                            "stroke-dashoffset": dayNightDonut.value.nightOffset,
                                            transform: "rotate(-90 50 50)"
                                        }, null, 8, _hoisted_41),
                                        createBaseVNode("text", _hoisted_42, toDisplayString(dayNightDonut.value.dayPct) + "% ", 1),
                                        _cache[28] || (_cache[28] = createBaseVNode("text", {
                                            x: "50",
                                            y: "61",
                                            "text-anchor": "middle",
                                            fill: "#94a3b8",
                                            "font-size": "8"
                                        }, "白天占比", -1))
                                    ])),
                                    createBaseVNode("div", _hoisted_43, [
                                        createBaseVNode("div", _hoisted_44, [
                                            _cache[29] || (_cache[29] = createBaseVNode("i", { style: { "background": "#f59e0b" } }, null, -1)),
                                            _cache[30] || (_cache[30] = createBaseVNode("span", null, "白天", -1)),
                                            createBaseVNode("b", null, toDisplayString(dayNightDonut.value.day.toLocaleString()) + " (" + toDisplayString(dayNightDonut.value.dayPct) + "%)", 1)
                                        ]),
                                        createBaseVNode("div", _hoisted_45, [
                                            _cache[31] || (_cache[31] = createBaseVNode("i", { style: { "background": "#3b82f6" } }, null, -1)),
                                            _cache[32] || (_cache[32] = createBaseVNode("span", null, "夜晚 / 暗光", -1)),
                                            createBaseVNode("b", null, toDisplayString(dayNightDonut.value.night.toLocaleString()) + " (" + toDisplayString(dayNightDonut.value.nightPct) + "%)", 1)
                                        ])
                                    ])
                                ])
                            ]),
                            createCommentVNode(" 2. 数据集模块 & 国家分布 "),
                            createBaseVNode("section", _hoisted_46, [
                                createBaseVNode("div", _hoisted_47, [
                                    _cache[33] || (_cache[33] = createBaseVNode("strong", null, "数据集模块 & 国家分布", -1)),
                                    createBaseVNode("span", _hoisted_48, toDisplayString(datasets.value.length) + " 个数据集", 1)
                                ]),
                                (distModule.value.length)
                                    ? (openBlock(), createElementBlock("div", _hoisted_49, [
                                        createBaseVNode("div", {
                                            class: "wh-conic-donut",
                                            style: normalizeStyle({ background: donutBg.value })
                                        }, null, 4),
                                        createBaseVNode("div", _hoisted_50, [
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(distModule.value, (x, i) => {
                                                return (openBlock(), createElementBlock("div", {
                                                    key: x.name,
                                                    class: "wh-leg-row"
                                                }, [
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ background: palette[i % palette.length] })
                                                    }, null, 4),
                                                    createBaseVNode("span", null, toDisplayString(x.name), 1),
                                                    createBaseVNode("b", null, toDisplayString(x.count), 1)
                                                ]));
                                            }), 128))
                                        ])
                                    ]))
                                    : createCommentVNode("v-if", true),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(distCountry.value.slice(0, 5), (x) => {
                                    return (openBlock(), createElementBlock("div", {
                                        key: x.name,
                                        class: "wh-hbar"
                                    }, [
                                        createBaseVNode("label", null, toDisplayString(x.name), 1),
                                        createBaseVNode("div", _hoisted_51, [
                                            createBaseVNode("i", {
                                                style: normalizeStyle({ width: (x.count / datasetCountryMax.value) * 100 + '%' })
                                            }, null, 4)
                                        ]),
                                        createBaseVNode("b", null, toDisplayString(x.count), 1)
                                    ]));
                                }), 128)),
                                (!distCountry.value.length)
                                    ? (openBlock(), createElementBlock("div", _hoisted_52, "暂无数据集"))
                                    : createCommentVNode("v-if", true)
                            ]),
                            createCommentVNode(" 3. YOLO / 场景标签 Top-8 "),
                            createBaseVNode("section", _hoisted_53, [
                                createBaseVNode("div", _hoisted_54, [
                                    _cache[34] || (_cache[34] = createBaseVNode("strong", null, "YOLO / 场景标签 Top-8", -1)),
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
                                    ? (openBlock(), createElementBlock("div", _hoisted_60, "暂无标签统计"))
                                    : createCommentVNode("v-if", true)
                            ])
                        ]),
                        createCommentVNode(" 12 帧实时抽样画廊 "),
                        createBaseVNode("section", _hoisted_61, [
                            createBaseVNode("div", _hoisted_62, [
                                createBaseVNode("div", null, [
                                    createBaseVNode("strong", null, "原始库实时抽样 · " + toDisplayString(selectedMiningProject.value || "—"), 1),
                                    (sampleLabel.value)
                                        ? (openBlock(), createElementBlock("span", _hoisted_63, toDisplayString(sampleLabel.value), 1))
                                        : createCommentVNode("v-if", true)
                                ]),
                                createBaseVNode("div", _hoisted_64, [
                                    (sampleLabel.value)
                                        ? (openBlock(), createElementBlock("button", {
                                            key: 0,
                                            type: "button",
                                            class: "btn sm secondary",
                                            onClick: _cache[5] || (_cache[5] = ($event) => (toggleSampleLabel(sampleLabel.value)))
                                        }, " 清除筛选 "))
                                        : createCommentVNode("v-if", true),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm secondary",
                                        disabled: samplesLoading.value,
                                        onClick: loadMiningSamples
                                    }, toDisplayString(samplesLoading.value ? "抽样中…" : "换一批"), 9, _hoisted_65)
                                ])
                            ]),
                            createBaseVNode("div", _hoisted_66, [
                                (openBlock(true), createElementBlock(Fragment, null, renderList(samples.value, (s, idx) => {
                                    return (openBlock(), createElementBlock("div", {
                                        key: s.frame_id || idx,
                                        class: "wh-thumb-card"
                                    }, [
                                        createBaseVNode("img", {
                                            src: s.thumb_url || s.url || s.img_url,
                                            loading: "lazy",
                                            alt: "sample"
                                        }, null, 8, _hoisted_67),
                                        createBaseVNode("div", _hoisted_68, [
                                            createBaseVNode("span", null, toDisplayString(s.time_of_day || s.tod || "—"), 1),
                                            createBaseVNode("span", null, toDisplayString(s.resolution || (s.w && s.h ? `${s.w}×${s.h}` : "")), 1)
                                        ])
                                    ]));
                                }), 128)),
                                (!samples.value.length && !samplesLoading.value)
                                    ? (openBlock(), createElementBlock("div", _hoisted_69, " 暂无抽样图片 "))
                                    : createCommentVNode("v-if", true)
                            ])
                        ])
                    ], 64))
                    : (tab.value === 'datasets')
                        ? (openBlock(), createElementBlock(Fragment, { key: 2 }, [
                            createCommentVNode(" ==================== TAB 2: 数据集管理（与任务中心 100% 统一） ==================== "),
                            createBaseVNode("div", _hoisted_70, [
                                createBaseVNode("div", _hoisted_71, [
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: normalizeClass({ active: moduleFilter.value === 'ALL' }),
                                        onClick: _cache[6] || (_cache[6] = ($event) => (moduleFilter.value = 'ALL'))
                                    }, [
                                        _cache[35] || (_cache[35] = createTextVNode(" 全部 ", -1)),
                                        createBaseVNode("small", null, toDisplayString(datasets.value.length), 1)
                                    ], 2),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: normalizeClass({ active: moduleFilter.value === 'TSR' }),
                                        onClick: _cache[7] || (_cache[7] = ($event) => (moduleFilter.value = 'TSR'))
                                    }, " TSR ", 2),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: normalizeClass({ active: moduleFilter.value === 'OBJ' }),
                                        onClick: _cache[8] || (_cache[8] = ($event) => (moduleFilter.value = 'OBJ'))
                                    }, " OBJ ", 2),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: normalizeClass({ active: moduleFilter.value === 'GND' }),
                                        onClick: _cache[9] || (_cache[9] = ($event) => (moduleFilter.value = 'GND'))
                                    }, " GND ", 2)
                                ]),
                                createBaseVNode("div", _hoisted_72, [
                                    withDirectives(createBaseVNode("select", {
                                        "onUpdate:modelValue": _cache[10] || (_cache[10] = ($event) => ((country).value = $event))
                                    }, [
                                        _cache[36] || (_cache[36] = createBaseVNode("option", { value: "" }, "国家：全部", -1)),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(countries.value, (c) => {
                                            return (openBlock(), createElementBlock("option", {
                                                key: c,
                                                value: c
                                            }, toDisplayString(c), 9, _hoisted_73));
                                        }), 128))
                                    ], 512), [
                                        [vModelSelect, country.value]
                                    ]),
                                    withDirectives(createBaseVNode("select", {
                                        "onUpdate:modelValue": _cache[11] || (_cache[11] = ($event) => ((quality).value = $event))
                                    }, [...(_cache[37] || (_cache[37] = [
                                            createStaticVNode("<option value=\"\" data-v-11e34867>质量：全部</option><option value=\"passed\" data-v-11e34867>质检通过</option><option value=\"pending_review\" data-v-11e34867>待复核</option><option value=\"failed\" data-v-11e34867>未通过</option><option value=\"unchecked\" data-v-11e34867>未检查</option>", 5)
                                        ]))], 512), [
                                        [vModelSelect, quality.value]
                                    ]),
                                    createBaseVNode("div", _hoisted_74, [
                                        createVNode(_sfc_main$1, {
                                            name: "search",
                                            size: 14
                                        }),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[12] || (_cache[12] = ($event) => ((query).value = $event)),
                                            placeholder: "搜索数据集 / 任务 ID / 国家…"
                                        }, null, 512), [
                                            [vModelText, query.value]
                                        ])
                                    ])
                                ])
                            ]),
                            createCommentVNode(" 导出控制条 "),
                            createBaseVNode("div", _hoisted_75, [
                                createBaseVNode("span", _hoisted_76, [
                                    _cache[40] || (_cache[40] = createTextVNode(" 已筛选 ", -1)),
                                    createBaseVNode("b", _hoisted_77, toDisplayString(datasetsFiltered.value.length), 1),
                                    _cache[41] || (_cache[41] = createTextVNode(" 个数据集 ", -1)),
                                    (selectedJobList.value.length)
                                        ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                            _cache[38] || (_cache[38] = createTextVNode(" · 已勾选 ", -1)),
                                            createBaseVNode("b", _hoisted_78, toDisplayString(selectedJobList.value.length), 1),
                                            _cache[39] || (_cache[39] = createTextVNode(" 个", -1))
                                        ], 64))
                                        : createCommentVNode("v-if", true)
                                ]),
                                createBaseVNode("div", _hoisted_79, [
                                    withDirectives(createBaseVNode("input", {
                                        "onUpdate:modelValue": _cache[13] || (_cache[13] = ($event) => ((exportPath).value = $event)),
                                        placeholder: "导出目标目录（如 /mnt/Data_Platform/delivery）",
                                        style: { "height": "30px", "width": "270px", "font-size": "12px" }
                                    }, null, 512), [
                                        [vModelText, exportPath.value]
                                    ]),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm",
                                        disabled: exporting.value || !selectedJobList.value.length,
                                        onClick: _cache[14] || (_cache[14] = ($event) => (exportDatasets(selectedJobList.value)))
                                    }, toDisplayString(exporting.value ? "导出中…" : `批量导出选中 (${selectedJobList.value.length})`), 9, _hoisted_80)
                                ])
                            ]),
                            createCommentVNode(" 与任务中心完全一致的紧凑数据表 "),
                            createBaseVNode("div", _hoisted_81, [
                                createBaseVNode("table", _hoisted_82, [
                                    _cache[53] || (_cache[53] = createBaseVNode("colgroup", null, [
                                        createBaseVNode("col", { style: { "width": "36px" } }),
                                        createBaseVNode("col", { style: { "width": "22%" } }),
                                        createBaseVNode("col", { style: { "width": "7%" } }),
                                        createBaseVNode("col", { style: { "width": "8%" } }),
                                        createBaseVNode("col", { style: { "width": "7%" } }),
                                        createBaseVNode("col", { style: { "width": "8%" } }),
                                        createBaseVNode("col", { style: { "width": "10%" } }),
                                        createBaseVNode("col", { style: { "width": "10%" } }),
                                        createBaseVNode("col", { style: { "width": "10%" } }),
                                        createBaseVNode("col", { style: { "width": "132px" } })
                                    ], -1)),
                                    createBaseVNode("thead", null, [
                                        createBaseVNode("tr", null, [
                                            createBaseVNode("th", null, [
                                                createBaseVNode("input", {
                                                    type: "checkbox",
                                                    checked: allFilteredSelected.value,
                                                    onChange: _cache[15] || (_cache[15] = ($event) => (toggleAllFiltered($event.target.checked)))
                                                }, null, 40, _hoisted_83)
                                            ]),
                                            _cache[42] || (_cache[42] = createBaseVNode("th", null, "数据集 / 任务 ID", -1)),
                                            _cache[43] || (_cache[43] = createBaseVNode("th", null, "模块", -1)),
                                            _cache[44] || (_cache[44] = createBaseVNode("th", null, "国家", -1)),
                                            _cache[45] || (_cache[45] = createBaseVNode("th", null, "版本", -1)),
                                            _cache[46] || (_cache[46] = createBaseVNode("th", null, "帧数", -1)),
                                            _cache[47] || (_cache[47] = createBaseVNode("th", null, "标注状态", -1)),
                                            _cache[48] || (_cache[48] = createBaseVNode("th", null, "质量状态", -1)),
                                            _cache[49] || (_cache[49] = createBaseVNode("th", null, "创建时间", -1)),
                                            _cache[50] || (_cache[50] = createBaseVNode("th", { class: "col-sticky-right" }, "操作", -1))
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
                                                    }, null, 8, _hoisted_84), [
                                                        [vModelCheckbox, selectedJobs.value[d.job]]
                                                    ])
                                                ]),
                                                createBaseVNode("td", null, [
                                                    createBaseVNode("div", _hoisted_85, [
                                                        createBaseVNode("strong", {
                                                            title: d.dataset || d.job
                                                        }, toDisplayString(d.dataset || d.job), 9, _hoisted_86),
                                                        createBaseVNode("div", _hoisted_87, [
                                                            createBaseVNode("span", {
                                                                title: d.job
                                                            }, toDisplayString(d.job), 9, _hoisted_88)
                                                        ])
                                                    ])
                                                ]),
                                                createBaseVNode("td", null, [
                                                    createBaseVNode("span", {
                                                        class: normalizeClass(["mod-badge", String(d.module || 'tsr').toLowerCase()])
                                                    }, toDisplayString(String(d.module || "TSR").toUpperCase()), 3)
                                                ]),
                                                createBaseVNode("td", null, toDisplayString(d.country || "—"), 1),
                                                createBaseVNode("td", _hoisted_89, toDisplayString(d.version || "—"), 1),
                                                createBaseVNode("td", _hoisted_90, toDisplayString(Number(d.frames || 0).toLocaleString()), 1),
                                                createBaseVNode("td", null, [
                                                    createBaseVNode("span", _hoisted_91, toDisplayString(annLabel(d.annotation_status)), 1)
                                                ]),
                                                createBaseVNode("td", null, [
                                                    createBaseVNode("span", {
                                                        class: normalizeClass(["status-pill", qualityClass(d.quality_status)])
                                                    }, [
                                                        _cache[51] || (_cache[51] = createBaseVNode("i", { class: "status-dot" }, null, -1)),
                                                        createTextVNode(" " + toDisplayString(qualityLabel(d.quality_status)), 1)
                                                    ], 2)
                                                ]),
                                                createBaseVNode("td", _hoisted_92, toDisplayString(fmtTime(d.created)), 1),
                                                createBaseVNode("td", _hoisted_93, [
                                                    createBaseVNode("div", _hoisted_94, [
                                                        createBaseVNode("button", {
                                                            type: "button",
                                                            class: "btn sm secondary",
                                                            onClick: ($event) => (unref(router).push(`/results/${encodeURIComponent(d.job)}`))
                                                        }, " 查看 ", 8, _hoisted_95),
                                                        createBaseVNode("button", {
                                                            type: "button",
                                                            class: "btn sm",
                                                            disabled: exporting.value,
                                                            onClick: ($event) => (exportDatasets([d]))
                                                        }, " 导出 ", 8, _hoisted_96)
                                                    ])
                                                ])
                                            ]));
                                        }), 128)),
                                        (!datasetsFiltered.value.length)
                                            ? (openBlock(), createElementBlock("tr", _hoisted_97, [...(_cache[52] || (_cache[52] = [
                                                    createBaseVNode("td", {
                                                        colspan: "10",
                                                        class: "muted",
                                                        style: { "text-align": "center", "padding": "36px" }
                                                    }, "暂无匹配数据集", -1)
                                                ]))]))
                                            : createCommentVNode("v-if", true)
                                    ])
                                ])
                            ])
                        ], 64))
                        : (tab.value === 'clips')
                            ? (openBlock(), createElementBlock(Fragment, { key: 3 }, [
                                createCommentVNode(" ==================== TAB 3: Clip 分布与判定 ==================== "),
                                createVNode(_sfc_main$2)
                            ], 64))
                            : (openBlock(), createElementBlock(Fragment, { key: 4 }, [
                                createCommentVNode(" ==================== TAB 4: Tar 交付包 ==================== "),
                                createBaseVNode("div", _hoisted_98, [
                                    createBaseVNode("section", _hoisted_99, [
                                        createBaseVNode("div", _hoisted_100, [
                                            _cache[54] || (_cache[54] = createBaseVNode("strong", null, "按导出类型", -1)),
                                            createBaseVNode("span", _hoisted_101, toDisplayString(records.value.length) + " 包", 1)
                                        ]),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(distTarType.value, (x) => {
                                            return (openBlock(), createElementBlock("div", {
                                                key: x.name,
                                                class: "wh-hbar"
                                            }, [
                                                createBaseVNode("label", null, toDisplayString(x.name), 1),
                                                createBaseVNode("div", _hoisted_102, [
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ width: (x.count / Math.max(1, records.value.length)) * 100 + '%' })
                                                    }, null, 4)
                                                ]),
                                                createBaseVNode("b", null, toDisplayString(x.count), 1)
                                            ]));
                                        }), 128))
                                    ]),
                                    createBaseVNode("section", _hoisted_103, [
                                        _cache[55] || (_cache[55] = createBaseVNode("div", { class: "wh-sec-head" }, [
                                            createBaseVNode("strong", null, "按国家 / 区域")
                                        ], -1)),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(distTarCountry.value, (x) => {
                                            return (openBlock(), createElementBlock("div", {
                                                key: x.name,
                                                class: "wh-hbar"
                                            }, [
                                                createBaseVNode("label", null, toDisplayString(x.name), 1),
                                                createBaseVNode("div", _hoisted_104, [
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ width: (x.count / Math.max(1, records.value.length)) * 100 + '%' })
                                                    }, null, 4)
                                                ]),
                                                createBaseVNode("b", null, toDisplayString(x.count), 1)
                                            ]));
                                        }), 128))
                                    ]),
                                    createBaseVNode("section", _hoisted_105, [
                                        _cache[56] || (_cache[56] = createBaseVNode("div", { class: "wh-sec-head" }, [
                                            createBaseVNode("strong", null, "按交付状态")
                                        ], -1)),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(distTarState.value, (x) => {
                                            return (openBlock(), createElementBlock("div", {
                                                key: x.name,
                                                class: "wh-hbar"
                                            }, [
                                                createBaseVNode("label", null, toDisplayString(x.name), 1),
                                                createBaseVNode("div", _hoisted_106, [
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ width: (x.count / Math.max(1, records.value.length)) * 100 + '%' })
                                                    }, null, 4)
                                                ]),
                                                createBaseVNode("b", null, toDisplayString(x.count), 1)
                                            ]));
                                        }), 128))
                                    ])
                                ]),
                                createBaseVNode("div", _hoisted_107, [
                                    createBaseVNode("table", _hoisted_108, [
                                        _cache[58] || (_cache[58] = createBaseVNode("colgroup", null, [
                                            createBaseVNode("col", { style: { "width": "22%" } }),
                                            createBaseVNode("col", { style: { "width": "8%" } }),
                                            createBaseVNode("col", { style: { "width": "10%" } }),
                                            createBaseVNode("col", { style: { "width": "38%" } }),
                                            createBaseVNode("col", { style: { "width": "10%" } }),
                                            createBaseVNode("col", { style: { "width": "12%" } })
                                        ], -1)),
                                        _cache[59] || (_cache[59] = createBaseVNode("thead", null, [
                                            createBaseVNode("tr", null, [
                                                createBaseVNode("th", null, "任务 ID"),
                                                createBaseVNode("th", null, "模块"),
                                                createBaseVNode("th", null, "导出模式"),
                                                createBaseVNode("th", null, "交付文件路径"),
                                                createBaseVNode("th", null, "大小"),
                                                createBaseVNode("th", null, "导出时间")
                                            ])
                                        ], -1)),
                                        createBaseVNode("tbody", null, [
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(records.value, (r, i) => {
                                                return (openBlock(), createElementBlock("tr", { key: i }, [
                                                    createBaseVNode("td", _hoisted_109, toDisplayString(r.job || "—"), 1),
                                                    createBaseVNode("td", null, [
                                                        createBaseVNode("span", {
                                                            class: normalizeClass(["mod-badge", String(r.module || r.type || 'tsr').toLowerCase()])
                                                        }, toDisplayString(String(r.module || r.type || "TSR").toUpperCase()), 3)
                                                    ]),
                                                    createBaseVNode("td", null, toDisplayString(r.mode || "—"), 1),
                                                    createBaseVNode("td", {
                                                        class: "mono muted",
                                                        style: { "font-size": "11.5px", "overflow": "hidden", "text-overflow": "ellipsis", "white-space": "nowrap" },
                                                        title: r.tar || r.path || r.out
                                                    }, toDisplayString(r.tar || r.path || r.out || "—"), 9, _hoisted_110),
                                                    createBaseVNode("td", _hoisted_111, toDisplayString(fmtSize(r.size || r.bytes)), 1),
                                                    createBaseVNode("td", _hoisted_112, toDisplayString(fmtTime(r.created || r.at)), 1)
                                                ]));
                                            }), 128)),
                                            (!records.value.length)
                                                ? (openBlock(), createElementBlock("tr", _hoisted_113, [...(_cache[57] || (_cache[57] = [
                                                        createBaseVNode("td", {
                                                            colspan: "6",
                                                            class: "muted",
                                                            style: { "text-align": "center", "padding": "36px" }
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
