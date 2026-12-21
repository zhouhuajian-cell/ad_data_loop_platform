import { d as defineComponent, u as useUiStore, w as watch, o as onMounted, a as onUnmounted, c as createElementBlock, b as createCommentVNode, e as createBaseVNode, C as normalizeClass, g as createVNode, t as toDisplayString, F as Fragment, i as withDirectives, v as vModelSelect, j as renderList, D as normalizeStyle, h as createTextVNode, k as createStaticVNode, l as vModelText, n as createBlock, f as unref, x as useRoute, r as ref, y as computed, s as useRouter, A as openBlock, B as _sfc_main$2, E as withKeys, q as withModifiers, m as vModelCheckbox } from './index-Dp47kdzc.js';
import { _ as _sfc_main$1 } from './ClipFlow-CsnYwMLj.js';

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
const _hoisted_12 = { class: "wh-kpi cyan" };
const _hoisted_13 = { class: "wh-kpi-val" };
const _hoisted_14 = { class: "wh-kpi-sub" };
const _hoisted_15 = { class: "wh-kpi emerald" };
const _hoisted_16 = { class: "wh-kpi-val" };
const _hoisted_17 = { class: "wh-kpi-sub" };
const _hoisted_18 = { class: "wh-kpi purple" };
const _hoisted_19 = { class: "wh-kpi-val" };
const _hoisted_20 = { class: "wh-proj-strip" };
const _hoisted_21 = ["value"];
const _hoisted_22 = {
    class: "muted mono",
    style: { "margin-left": "auto", "font-size": "12px" }
};
const _hoisted_23 = { class: "wh-charts-grid" };
const _hoisted_24 = { class: "wh-sec-head" };
const _hoisted_25 = { class: "muted mono" };
const _hoisted_26 = {
    key: 0,
    style: { "display": "flex", "flex-wrap": "wrap", "gap": "4px", "padding": "6px" }
};
const _hoisted_27 = ["onClick"];
const _hoisted_28 = {
    key: 1,
    class: "wh-real-chart"
};
const _hoisted_29 = { class: "wh-real-ring" };
const _hoisted_30 = {
    viewBox: "0 0 120 120",
    "aria-label": "标签 Clip 数分布"
};
const _hoisted_31 = ["stroke", "stroke-dasharray", "stroke-dashoffset", "aria-label", "onClick", "onKeydown"];
const _hoisted_32 = { class: "wh-real-ring-label" };
const _hoisted_33 = { class: "wh-real-legend" };
const _hoisted_34 = ["title", "onClick"];
const _hoisted_35 = {
    key: 2,
    class: "muted",
    style: { "padding": "28px", "text-align": "center", "font-size": "12px" }
};
const _hoisted_36 = {
    class: "wh-kpi-grid",
    style: { "grid-template-columns": "repeat(4,minmax(0,1fr))" }
};
const _hoisted_37 = { class: "wh-kpi blue" };
const _hoisted_38 = { class: "wh-kpi-val" };
const _hoisted_39 = { class: "wh-kpi-sub" };
const _hoisted_40 = { class: "wh-kpi cyan" };
const _hoisted_41 = { class: "wh-kpi-val" };
const _hoisted_42 = { class: "wh-kpi emerald" };
const _hoisted_43 = { class: "wh-kpi-val" };
const _hoisted_44 = { class: "wh-kpi-sub" };
const _hoisted_45 = { class: "wh-kpi amber" };
const _hoisted_46 = { class: "wh-kpi-val" };
const _hoisted_47 = { class: "wh-kpi-sub" };
const _hoisted_48 = { class: "wh-proj-strip" };
const _hoisted_49 = { value: "" };
const _hoisted_50 = ["value"];
const _hoisted_51 = {
    class: "muted mono",
    style: { "margin-left": "auto", "font-size": "12px" }
};
const _hoisted_52 = { class: "wh-charts-grid" };
const _hoisted_53 = { class: "panel wh-card" };
const _hoisted_54 = { class: "wh-sec-head" };
const _hoisted_55 = { class: "muted mono" };
const _hoisted_56 = {
    key: 0,
    class: "wh-donut-body"
};
const _hoisted_57 = { class: "wh-conic-hole" };
const _hoisted_58 = { class: "wh-leg-col" };
const _hoisted_59 = {
    key: 1,
    class: "muted",
    style: { "padding": "28px", "text-align": "center", "font-size": "12px" }
};
const _hoisted_60 = { class: "panel wh-card" };
const _hoisted_61 = { class: "wh-sec-head" };
const _hoisted_62 = { class: "muted mono" };
const _hoisted_63 = {
    key: 0,
    class: "wh-donut-body"
};
const _hoisted_64 = { class: "wh-conic-hole" };
const _hoisted_65 = { class: "wh-leg-col" };
const _hoisted_66 = { class: "panel wh-card" };
const _hoisted_67 = { class: "wh-sec-head" };
const _hoisted_68 = { class: "muted mono" };
const _hoisted_69 = {
    key: 0,
    class: "wh-donut-body"
};
const _hoisted_70 = { class: "wh-conic-hole" };
const _hoisted_71 = { class: "wh-leg-col" };
const _hoisted_72 = { class: "panel wh-card" };
const _hoisted_73 = { class: "wh-sec-head" };
const _hoisted_74 = { class: "muted mono" };
const _hoisted_75 = {
    key: 0,
    class: "wh-cls-grid"
};
const _hoisted_76 = { class: "wh-cls-top" };
const _hoisted_77 = ["title"];
const _hoisted_78 = { class: "wh-hbar-track" };
const _hoisted_79 = {
    key: 1,
    class: "muted",
    style: { "padding": "28px", "text-align": "center", "font-size": "12px" }
};
const _hoisted_80 = { class: "filter-bar" };
const _hoisted_81 = { class: "seg-tabs" };
const _hoisted_82 = { class: "filter-right" };
const _hoisted_83 = ["value"];
const _hoisted_84 = { class: "search-box" };
const _hoisted_85 = { class: "wh-export-bar" };
const _hoisted_86 = {
    class: "muted",
    style: { "font-size": "12px" }
};
const _hoisted_87 = { style: { "color": "var(--text)" } };
const _hoisted_88 = { style: { "color": "#60a5fa" } };
const _hoisted_89 = { style: { "display": "flex", "gap": "8px", "align-items": "center" } };
const _hoisted_90 = ["disabled"];
const _hoisted_91 = {
    key: 0,
    class: "panel",
    style: { "padding": "12px" }
};
const _hoisted_92 = ["open"];
const _hoisted_93 = {
    key: 0,
    style: { "color": "var(--danger)" }
};
const _hoisted_94 = { class: "table-wrap" };
const _hoisted_95 = { class: "data-table" };
const _hoisted_96 = ["checked"];
const _hoisted_97 = ["onUpdate:modelValue"];
const _hoisted_98 = { class: "task-title-cell" };
const _hoisted_99 = ["title"];
const _hoisted_100 = { class: "task-id-sub mono" };
const _hoisted_101 = ["title"];
const _hoisted_102 = { class: "mono muted" };
const _hoisted_103 = { class: "mono" };
const _hoisted_104 = {
    class: "muted",
    style: { "font-size": "12px" }
};
const _hoisted_105 = {
    class: "mono muted",
    style: { "font-size": "12px" }
};
const _hoisted_106 = { class: "col-sticky-right" };
const _hoisted_107 = { style: { "display": "flex", "gap": "6px", "align-items": "center" } };
const _hoisted_108 = ["onClick"];
const _hoisted_109 = ["disabled", "onClick"];
const _hoisted_110 = { key: 0 };
const _hoisted_111 = { style: { "display": "flex", "justify-content": "flex-end", "align-items": "center", "gap": "10px" } };
const _hoisted_112 = ["disabled"];
const _hoisted_113 = ["disabled"];
const _sfc_main = defineComponent({
    __name: 'WarehouseView',
    setup(__props) {
        const route = useRoute();
        const router = useRouter();
        const ui = useUiStore();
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
        const qualityNames = { verified: "已验证", confident: "校准高置信", pending: "待确认", conflict: "冲突", unknown: "未知" };
        const clipEvidence = ref({});
        const clipScope = ref("verified");
        let clipRequest;
        const clipLoading = ref(false);
        const simCountry = ref("");
        const simStats = ref(null);
        const simLoading = ref(false);
        const assets = ref(null);
        const datasets = ref([]);
        const datasetTotal = ref(0), datasetPage = ref(1), datasetCountries = ref([]);
        let datasetTimer = 0;
        let datasetRequest;
        const query = ref("");
        const country = ref("");
        const quality = ref("");
        const moduleFilter = ref("ALL");
        const selectedJobs = ref({});
        const exportPath = ref("/mnt/Data_Platform/delivery");
        const exporting = ref(false);
        const deliveryJobs = ref([]);
        let deliveryTimer = 0;
        const palette = ["#3b82f6", "#10b981", "#f59e0b", "#a855f7", "#ec4899", "#06b6d4", "#f97316", "#84cc16"];
        function makeConicDonut(items) {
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
        const simTsrCatDonut = computed(() => makeConicDonut((simStats.value?.tsr_categories || []).map((x) => ({ name: x.name, count: Number(x.count || 0) }))));
        const simCountryDonut = computed(() => makeConicDonut((simStats.value?.countries || [])
            .slice(0, 6)
            .map((x) => ({ name: x.name, count: Number(x.targets || x.frames || 0) }))));
        const objClassDonut = computed(() => {
            const c = assets.value?.obj?.classes || {};
            const list = Object.entries(c)
                .map(([name, count]) => ({ name, count: Number(count || 0) }))
                .sort((a, b) => b.count - a.count)
                .slice(0, 6);
            return makeConicDonut(list);
        });
        const simTsrClasses = computed(() => {
            const list = (simStats.value?.tsr_classes || []).slice(0, 24);
            const max = Math.max(1, ...list.map((x) => x.count));
            return list.map((x) => ({ ...x, pct: Math.round((x.count / max) * 100) }));
        });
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
        const allFilteredSelected = computed(() => datasetsFiltered.value.length > 0 && datasetsFiltered.value.every((d) => selectedJobs.value[d.job]));
        const countries = computed(() => datasetCountries.value);
        function fmtCompact(n) {
            if (!n)
                return "0";
            if (n >= 10000)
                return `${(n / 10000).toFixed(1)}w`;
            return n.toLocaleString();
        }
        function fmtTime(v) {
            if (!v)
                return "—";
            const n = Number(v);
            if (Number.isFinite(n) && n > 1e9) {
                const d = new Date(n < 1e11 ? n * 1000 : n);
                return `${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")} ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
            }
            return String(v);
        }
        function qualityLabel(s) {
            return { passed: "质检通过", pending_review: "待复核", failed: "未通过", unchecked: "未检查" }[s || "unchecked"] || s || "未检查";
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
            return { complete: "XML 完整", partial: "部分匹配", prelabel_only: "仅预标注", unknown: "未知" }[s || "unknown"] || s || "未知";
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
        async function loadDeliveryJobs() {
            try {
                const result = await (await fetch("/api/clip-flow/delivery")).json();
                if (result.ok)
                    deliveryJobs.value = result.jobs || [];
            }
            catch { }
        }
        async function exportDatasets(list) {
            if (!list.length)
                return ui.toast("请先勾选要导出的数据集", "warn");
            const target = exportPath.value.trim();
            if (!target)
                return ui.toast("请填写导出目标目录", "warn");
            exporting.value = true;
            try {
                const mods = [...new Set(list.map((d) => String(d.module || "TSR").toLowerCase()))];
                const jobs = list.map((d) => d.job);
                const r = await fetch("/api/clip-flow/delivery", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ modules: mods, path: target, jobs, mode: "preview" }),
                });
                const d = await r.json();
                if (!r.ok || !d.ok)
                    throw new Error(d.error || "导出失败");
                ui.toast("交付任务已提交至任务中心", "success");
                selectedJobs.value = {};
                await loadDeliveryJobs();
            }
            catch (e) {
                ui.toast(String(e?.message || e || "导出失败"), "error");
            }
            finally {
                exporting.value = false;
            }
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
        async function loadDatasets(page = 1) {
            datasetRequest?.abort();
            const request = datasetRequest = new AbortController();
            try {
                const params = new URLSearchParams({ page: String(page), module: moduleFilter.value, country: country.value, quality: quality.value, q: query.value });
                const d = await (await fetch("/api/delivery/datasets?" + params, { signal: request.signal })).json();
                if (request.signal.aborted)
                    return;
                if (!d.ok)
                    throw new Error(d.error || "数据集加载失败");
                selectedJobs.value = {};
                datasets.value = d.datasets || [];
                datasetTotal.value = d.total || 0;
                datasetPage.value = d.page;
                datasetCountries.value = d.countries || [];
            }
            catch (e) {
                if (!request.signal.aborted)
                    error.value = e.message;
            }
        }
        watch([query, country, quality, moduleFilter], () => {
            window.clearTimeout(datasetTimer);
            datasetTimer = window.setTimeout(() => { if (tab.value === "datasets")
                void loadDatasets(); }, 250);
        });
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
                    assets.value = await fetch("/api/assets/distribution").then(r => r.json());
                    await loadSimStats();
                }
                else if (tab.value === "datasets") {
                    await Promise.all([loadDatasets(datasetPage.value), loadDeliveryJobs()]);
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
        onMounted(() => {
            const qt = String(route.query.tab || "");
            if (qt === "sim" || qt === "datasets" || qt === "clips" || qt === "real")
                tab.value = qt;
            load();
            deliveryTimer = window.setInterval(() => { if (tab.value === "datasets" && !document.hidden)
                void loadDeliveryJobs(); }, 5000);
        });
        onUnmounted(() => { window.clearInterval(deliveryTimer); window.clearTimeout(datasetTimer); datasetRequest?.abort(); clipRequest?.abort(); });
        return (_ctx, _cache) => {
            return (openBlock(), createElementBlock("div", _hoisted_1, [
                createCommentVNode(" 统一顶栏：真实与仿真彻底分开，已移除 Tar 交付包 "),
                createBaseVNode("div", _hoisted_2, [
                    createBaseVNode("div", _hoisted_3, [
                        _cache[18] || (_cache[18] = createBaseVNode("h1", null, "数据仓库", -1)),
                        createBaseVNode("div", _hoisted_4, [
                            createBaseVNode("button", {
                                type: "button",
                                class: normalizeClass({ active: tab.value === 'real' }),
                                onClick: _cache[0] || (_cache[0] = ($event) => (tab.value = 'real'))
                            }, " 真实数据分布 ", 2),
                            createBaseVNode("button", {
                                type: "button",
                                class: normalizeClass({ active: tab.value === 'sim' }),
                                onClick: _cache[1] || (_cache[1] = ($event) => (tab.value = 'sim'))
                            }, " 仿真数据分布 ", 2),
                            createBaseVNode("button", {
                                type: "button",
                                class: normalizeClass({ active: tab.value === 'datasets' }),
                                onClick: _cache[2] || (_cache[2] = ($event) => (tab.value = 'datasets'))
                            }, " 数据集管理 ", 2),
                            createBaseVNode("button", {
                                type: "button",
                                class: normalizeClass({ active: tab.value === 'clips' }),
                                onClick: _cache[3] || (_cache[3] = ($event) => (tab.value = 'clips'))
                            }, " Clip 分布与判定 ", 2)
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
                                _cache[19] || (_cache[19] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "已索引原始帧", -1)),
                                createBaseVNode("strong", _hoisted_10, toDisplayString(fmtCompact(miningTotalFrames.value)), 1),
                                createBaseVNode("span", _hoisted_11, toDisplayString(miningProjectCount.value) + " 个区域项目", 1)
                            ]),
                            createBaseVNode("div", _hoisted_12, [
                                _cache[20] || (_cache[20] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "当前项目 Clip", -1)),
                                createBaseVNode("strong", _hoisted_13, toDisplayString(clipTotal.value.toLocaleString()), 1),
                                createBaseVNode("span", _hoisted_14, toDisplayString(clipProject.value || "—"), 1)
                            ]),
                            createBaseVNode("div", _hoisted_15, [
                                _cache[21] || (_cache[21] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "已完成清洗帧", -1)),
                                createBaseVNode("strong", _hoisted_16, toDisplayString(cleanPoolsFrames.value.toLocaleString()), 1),
                                createBaseVNode("span", _hoisted_17, toDisplayString(cleanPoolsCount.value) + " 个清洗池", 1)
                            ]),
                            createBaseVNode("div", _hoisted_18, [
                                _cache[22] || (_cache[22] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "已接入 Clip 项目", -1)),
                                createBaseVNode("strong", _hoisted_19, toDisplayString(clipProjects.value.length), 1),
                                _cache[23] || (_cache[23] = createBaseVNode("span", { class: "wh-kpi-sub" }, "十维数据分布", -1))
                            ])
                        ]),
                        createCommentVNode(" 简洁下拉筛选条 "),
                        createBaseVNode("div", _hoisted_20, [
                            _cache[24] || (_cache[24] = createBaseVNode("span", { class: "wh-strip-lbl" }, "项目 / 区域", -1)),
                            withDirectives(createBaseVNode("select", {
                                "onUpdate:modelValue": _cache[4] || (_cache[4] = ($event) => ((clipProject).value = $event)),
                                class: "wh-select",
                                onChange: loadClipDims
                            }, [
                                (openBlock(true), createElementBlock(Fragment, null, renderList(realClipProjects.value, (p) => {
                                    return (openBlock(), createElementBlock("option", {
                                        key: p.project,
                                        value: p.project
                                    }, toDisplayString(p.project), 9, _hoisted_21));
                                }), 128))
                            ], 544), [
                                [vModelSelect, clipProject.value]
                            ]),
                            createBaseVNode("span", _hoisted_22, toDisplayString(clipLoading.value ? "同步中…" : `${clipTotal.value.toLocaleString()} 段 Clip · 检测 ${(clipEvidence.value.detection?.done || 0).toLocaleString()} 段 · 上下文 ${(clipEvidence.value.context?.done || 0).toLocaleString()} 段`), 1)
                        ]),
                        createBaseVNode("div", _hoisted_23, [
                            (openBlock(true), createElementBlock(Fragment, null, renderList(clipCards.value, (card) => {
                                return (openBlock(), createElementBlock("section", {
                                    key: card.key,
                                    class: "panel wh-card"
                                }, [
                                    createBaseVNode("div", _hoisted_24, [
                                        createBaseVNode("strong", null, toDisplayString(card.label), 1),
                                        createBaseVNode("span", _hoisted_25, "有标签 " + toDisplayString((clipCoverage.value[card.key] || 0).toLocaleString() + "/" + clipTotal.value.toLocaleString()), 1)
                                    ]),
                                    (clipQuality.value[card.key])
                                        ? (openBlock(), createElementBlock("div", _hoisted_26, [
                                            (openBlock(), createElementBlock(Fragment, null, renderList(qualityNames, (label, key) => {
                                                return createBaseVNode("button", {
                                                    key: key,
                                                    class: "btn secondary",
                                                    onClick: ($event) => (unref(router).push({ path: '/warehouse', query: { tab: 'clips', project: clipProject.value, dim: card.key, quality: key, scope: clipScope.value } }))
                                                }, toDisplayString(label) + " " + toDisplayString(clipQuality.value[card.key][key]), 9, _hoisted_27);
                                            }), 64))
                                        ]))
                                        : createCommentVNode("v-if", true),
                                    (card.slices.length)
                                        ? (openBlock(), createElementBlock("div", _hoisted_28, [
                                            createBaseVNode("div", _hoisted_29, [
                                                (openBlock(), createElementBlock("svg", _hoisted_30, [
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
                                                        ], 40, _hoisted_31));
                                                    }), 128))
                                                ])),
                                                createBaseVNode("div", _hoisted_32, [
                                                    createBaseVNode("b", null, toDisplayString((clipCoverage.value[card.key] || 0).toLocaleString()), 1),
                                                    _cache[25] || (_cache[25] = createBaseVNode("small", null, "Clip数", -1))
                                                ])
                                            ]),
                                            createBaseVNode("div", _hoisted_33, [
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
                                                    ], 8, _hoisted_34));
                                                }), 128))
                                            ])
                                        ]))
                                        : (openBlock(), createElementBlock("div", _hoisted_35, "暂无标签"))
                                ]));
                            }), 128))
                        ])
                    ], 64))
                    : (tab.value === 'sim')
                        ? (openBlock(), createElementBlock(Fragment, { key: 2 }, [
                            createCommentVNode(" ==================== TAB 2: 仿真数据分布（TSR 具体标牌种类 + 配额 + 国家） ==================== "),
                            createBaseVNode("div", _hoisted_36, [
                                createBaseVNode("div", _hoisted_37, [
                                    _cache[26] || (_cache[26] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "仿真数据集", -1)),
                                    createBaseVNode("strong", _hoisted_38, toDisplayString((simStats.value?.total_jobs || 0).toLocaleString()), 1),
                                    createBaseVNode("span", _hoisted_39, toDisplayString(simCountry.value || "全部国家"), 1)
                                ]),
                                createBaseVNode("div", _hoisted_40, [
                                    _cache[27] || (_cache[27] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "仿真总帧数", -1)),
                                    createBaseVNode("strong", _hoisted_41, toDisplayString((simStats.value?.total_frames || 0).toLocaleString()), 1),
                                    _cache[28] || (_cache[28] = createBaseVNode("span", { class: "wh-kpi-sub" }, "TSR / OBJ / GND", -1))
                                ]),
                                createBaseVNode("div", _hoisted_42, [
                                    _cache[29] || (_cache[29] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "TSR 标牌目标数", -1)),
                                    createBaseVNode("strong", _hoisted_43, toDisplayString((simStats.value?.total_targets || 0).toLocaleString()), 1),
                                    createBaseVNode("span", _hoisted_44, toDisplayString((simStats.value?.tsr_classes || []).length) + " 种 TSR 标牌", 1)
                                ]),
                                createBaseVNode("div", _hoisted_45, [
                                    _cache[30] || (_cache[30] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "配额达成率", -1)),
                                    createBaseVNode("strong", _hoisted_46, toDisplayString(simQuotaRate.value), 1),
                                    createBaseVNode("span", _hoisted_47, " 实产 " + toDisplayString((simStats.value?.targets_actual || 0).toLocaleString()) + " / 计划 " + toDisplayString((simStats.value?.targets_planned || 0).toLocaleString()), 1)
                                ])
                            ]),
                            createCommentVNode(" 按国家下拉筛选条 "),
                            createBaseVNode("div", _hoisted_48, [
                                _cache[31] || (_cache[31] = createBaseVNode("span", { class: "wh-strip-lbl" }, "国家 / 区域", -1)),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[5] || (_cache[5] = ($event) => ((simCountry).value = $event)),
                                    class: "wh-select",
                                    onChange: loadSimStats
                                }, [
                                    createBaseVNode("option", _hoisted_49, "全部国家 (" + toDisplayString((simStats.value?.countries || []).length) + ")", 1),
                                    (openBlock(true), createElementBlock(Fragment, null, renderList((simStats.value?.countries || []), (c) => {
                                        return (openBlock(), createElementBlock("option", {
                                            key: c.name,
                                            value: c.name
                                        }, toDisplayString(c.name) + "（" + toDisplayString(c.jobs) + " 个数据集 · " + toDisplayString(c.targets) + " 目标） ", 9, _hoisted_50));
                                    }), 128))
                                ], 544), [
                                    [vModelSelect, simCountry.value]
                                ]),
                                createBaseVNode("span", _hoisted_51, toDisplayString(simLoading.value ? "汇总中…" : `${(simStats.value?.total_jobs || 0)} 个仿真数据集`), 1)
                            ]),
                            createCommentVNode(" 3 张仿真核心环形饼图 "),
                            createBaseVNode("div", _hoisted_52, [
                                createBaseVNode("section", _hoisted_53, [
                                    createBaseVNode("div", _hoisted_54, [
                                        _cache[32] || (_cache[32] = createBaseVNode("strong", null, "TSR 标牌大类分布", -1)),
                                        createBaseVNode("span", _hoisted_55, toDisplayString(simTsrCatDonut.value.total.toLocaleString()), 1)
                                    ]),
                                    (simTsrCatDonut.value.legend.length)
                                        ? (openBlock(), createElementBlock("div", _hoisted_56, [
                                            createBaseVNode("div", {
                                                class: "wh-conic-lg",
                                                style: normalizeStyle({ background: simTsrCatDonut.value.bg })
                                            }, [
                                                createBaseVNode("div", _hoisted_57, [
                                                    createBaseVNode("b", null, toDisplayString(simTsrCatDonut.value.legend[0]?.pct ?? 0) + "%", 1),
                                                    createBaseVNode("span", null, toDisplayString(simTsrCatDonut.value.legend[0]?.name || "—"), 1)
                                                ])
                                            ], 4),
                                            createBaseVNode("div", _hoisted_58, [
                                                (openBlock(true), createElementBlock(Fragment, null, renderList(simTsrCatDonut.value.legend, (x) => {
                                                    return (openBlock(), createElementBlock("div", {
                                                        key: x.name,
                                                        class: "wh-leg-row"
                                                    }, [
                                                        createBaseVNode("i", {
                                                            style: normalizeStyle({ background: x.color })
                                                        }, null, 4),
                                                        createBaseVNode("span", null, toDisplayString(x.name), 1),
                                                        createBaseVNode("b", null, [
                                                            createTextVNode(toDisplayString(x.count.toLocaleString()) + " ", 1),
                                                            createBaseVNode("small", null, toDisplayString(x.pct) + "%", 1)
                                                        ])
                                                    ]));
                                                }), 128))
                                            ])
                                        ]))
                                        : (openBlock(), createElementBlock("div", _hoisted_59, "暂无配额记录"))
                                ]),
                                createBaseVNode("section", _hoisted_60, [
                                    createBaseVNode("div", _hoisted_61, [
                                        _cache[33] || (_cache[33] = createBaseVNode("strong", null, "按国家统计标牌目标", -1)),
                                        createBaseVNode("span", _hoisted_62, toDisplayString((simStats.value?.countries || []).length) + " 国", 1)
                                    ]),
                                    (simCountryDonut.value.legend.length)
                                        ? (openBlock(), createElementBlock("div", _hoisted_63, [
                                            createBaseVNode("div", {
                                                class: "wh-conic-lg",
                                                style: normalizeStyle({ background: simCountryDonut.value.bg })
                                            }, [
                                                createBaseVNode("div", _hoisted_64, [
                                                    createBaseVNode("b", null, toDisplayString(simCountryDonut.value.legend[0]?.pct ?? 0) + "%", 1),
                                                    createBaseVNode("span", null, toDisplayString(simCountryDonut.value.legend[0]?.name || "—"), 1)
                                                ])
                                            ], 4),
                                            createBaseVNode("div", _hoisted_65, [
                                                (openBlock(true), createElementBlock(Fragment, null, renderList(simCountryDonut.value.legend, (x) => {
                                                    return (openBlock(), createElementBlock("div", {
                                                        key: x.name,
                                                        class: "wh-leg-row"
                                                    }, [
                                                        createBaseVNode("i", {
                                                            style: normalizeStyle({ background: x.color })
                                                        }, null, 4),
                                                        createBaseVNode("span", null, toDisplayString(x.name), 1),
                                                        createBaseVNode("b", null, [
                                                            createTextVNode(toDisplayString(x.count.toLocaleString()) + " ", 1),
                                                            createBaseVNode("small", null, toDisplayString(x.pct) + "%", 1)
                                                        ])
                                                    ]));
                                                }), 128))
                                            ])
                                        ]))
                                        : createCommentVNode("v-if", true)
                                ]),
                                createBaseVNode("section", _hoisted_66, [
                                    createBaseVNode("div", _hoisted_67, [
                                        _cache[34] || (_cache[34] = createBaseVNode("strong", null, "OBJ 可用素材类别", -1)),
                                        createBaseVNode("span", _hoisted_68, toDisplayString(assets.value?.obj?.total || 0) + " 个", 1)
                                    ]),
                                    (objClassDonut.value.legend.length)
                                        ? (openBlock(), createElementBlock("div", _hoisted_69, [
                                            createBaseVNode("div", {
                                                class: "wh-conic-lg",
                                                style: normalizeStyle({ background: objClassDonut.value.bg })
                                            }, [
                                                createBaseVNode("div", _hoisted_70, [
                                                    createBaseVNode("b", null, toDisplayString(objClassDonut.value.legend[0]?.pct ?? 0) + "%", 1),
                                                    createBaseVNode("span", null, toDisplayString(objClassDonut.value.legend[0]?.name || "—"), 1)
                                                ])
                                            ], 4),
                                            createBaseVNode("div", _hoisted_71, [
                                                (openBlock(true), createElementBlock(Fragment, null, renderList(objClassDonut.value.legend, (x) => {
                                                    return (openBlock(), createElementBlock("div", {
                                                        key: x.name,
                                                        class: "wh-leg-row"
                                                    }, [
                                                        createBaseVNode("i", {
                                                            style: normalizeStyle({ background: x.color })
                                                        }, null, 4),
                                                        createBaseVNode("span", null, toDisplayString(x.name), 1),
                                                        createBaseVNode("b", null, [
                                                            createTextVNode(toDisplayString(x.count.toLocaleString()) + " ", 1),
                                                            createBaseVNode("small", null, toDisplayString(x.pct) + "%", 1)
                                                        ])
                                                    ]));
                                                }), 128))
                                            ])
                                        ]))
                                        : createCommentVNode("v-if", true)
                                ])
                            ]),
                            createCommentVNode(" TSR 具体标牌种类与配额产出明细 "),
                            createBaseVNode("section", _hoisted_72, [
                                createBaseVNode("div", _hoisted_73, [
                                    _cache[35] || (_cache[35] = createBaseVNode("strong", null, "TSR 具体标牌种类配额产出（Top 24）", -1)),
                                    createBaseVNode("span", _hoisted_74, "共 " + toDisplayString((simStats.value?.tsr_classes || []).length) + " 种标牌", 1)
                                ]),
                                (simTsrClasses.value.length)
                                    ? (openBlock(), createElementBlock("div", _hoisted_75, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(simTsrClasses.value, (c) => {
                                            return (openBlock(), createElementBlock("div", {
                                                key: c.name,
                                                class: "wh-cls-item"
                                            }, [
                                                createBaseVNode("div", _hoisted_76, [
                                                    createBaseVNode("span", {
                                                        class: "mono",
                                                        title: c.name
                                                    }, toDisplayString(c.name), 9, _hoisted_77),
                                                    createBaseVNode("b", null, toDisplayString(c.count.toLocaleString()), 1)
                                                ]),
                                                createBaseVNode("div", _hoisted_78, [
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ width: c.pct + '%' })
                                                    }, null, 4)
                                                ])
                                            ]));
                                        }), 128))
                                    ]))
                                    : (openBlock(), createElementBlock("div", _hoisted_79, "当前筛选下暂无 TSR 种类配额记录"))
                            ])
                        ], 64))
                        : (tab.value === 'datasets')
                            ? (openBlock(), createElementBlock(Fragment, { key: 3 }, [
                                createCommentVNode(" ==================== TAB 3: 数据集管理（与任务中心 100% 统一） ==================== "),
                                createBaseVNode("div", _hoisted_80, [
                                    createBaseVNode("div", _hoisted_81, [
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: moduleFilter.value === 'ALL' }),
                                            onClick: _cache[6] || (_cache[6] = ($event) => (moduleFilter.value = 'ALL'))
                                        }, [
                                            _cache[36] || (_cache[36] = createTextVNode(" 全部 ", -1)),
                                            createBaseVNode("small", null, toDisplayString(datasets.value.length), 1)
                                        ], 2),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: moduleFilter.value === 'TSR' }),
                                            onClick: _cache[7] || (_cache[7] = ($event) => (moduleFilter.value = 'TSR'))
                                        }, "TSR", 2),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: moduleFilter.value === 'OBJ' }),
                                            onClick: _cache[8] || (_cache[8] = ($event) => (moduleFilter.value = 'OBJ'))
                                        }, "OBJ", 2),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: moduleFilter.value === 'GND' }),
                                            onClick: _cache[9] || (_cache[9] = ($event) => (moduleFilter.value = 'GND'))
                                        }, "GND", 2)
                                    ]),
                                    createBaseVNode("div", _hoisted_82, [
                                        withDirectives(createBaseVNode("select", {
                                            "onUpdate:modelValue": _cache[10] || (_cache[10] = ($event) => ((country).value = $event))
                                        }, [
                                            _cache[37] || (_cache[37] = createBaseVNode("option", { value: "" }, "国家：全部", -1)),
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(countries.value, (c) => {
                                                return (openBlock(), createElementBlock("option", {
                                                    key: c,
                                                    value: c
                                                }, toDisplayString(c), 9, _hoisted_83));
                                            }), 128))
                                        ], 512), [
                                            [vModelSelect, country.value]
                                        ]),
                                        withDirectives(createBaseVNode("select", {
                                            "onUpdate:modelValue": _cache[11] || (_cache[11] = ($event) => ((quality).value = $event))
                                        }, [...(_cache[38] || (_cache[38] = [
                                                createStaticVNode("<option value=\"\">质量：全部</option><option value=\"passed\">质检通过</option><option value=\"pending_review\">待复核</option><option value=\"failed\">未通过</option><option value=\"unchecked\">未检查</option>", 5)
                                            ]))], 512), [
                                            [vModelSelect, quality.value]
                                        ]),
                                        createBaseVNode("div", _hoisted_84, [
                                            createVNode(_sfc_main$2, {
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
                                createBaseVNode("div", _hoisted_85, [
                                    createBaseVNode("span", _hoisted_86, [
                                        _cache[41] || (_cache[41] = createTextVNode(" 已筛选 ", -1)),
                                        createBaseVNode("b", _hoisted_87, toDisplayString(datasetTotal.value), 1),
                                        _cache[42] || (_cache[42] = createTextVNode(" 个数据集 ", -1)),
                                        (selectedJobList.value.length)
                                            ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                                _cache[39] || (_cache[39] = createTextVNode(" · 已勾选 ", -1)),
                                                createBaseVNode("b", _hoisted_88, toDisplayString(selectedJobList.value.length), 1),
                                                _cache[40] || (_cache[40] = createTextVNode(" 个", -1))
                                            ], 64))
                                            : createCommentVNode("v-if", true)
                                    ]),
                                    createBaseVNode("div", _hoisted_89, [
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
                                        }, toDisplayString(exporting.value ? "导出中…" : `导出预览包选中 (${selectedJobList.value.length})`), 9, _hoisted_90)
                                    ])
                                ]),
                                (deliveryJobs.value.length)
                                    ? (openBlock(), createElementBlock("div", _hoisted_91, [
                                        createBaseVNode("details", {
                                            open: deliveryJobs.value.some(x => x.state === 'running' || x.state === 'queued')
                                        }, [
                                            createBaseVNode("summary", null, "交付任务（" + toDisplayString(deliveryJobs.value.length) + "）", 1),
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(deliveryJobs.value.slice(0, 10), (job) => {
                                                return (openBlock(), createElementBlock("div", {
                                                    key: job.id,
                                                    style: { "padding": "8px", "display": "flex", "gap": "14px", "align-items": "center", "flex-wrap": "wrap" }
                                                }, [
                                                    createBaseVNode("span", null, toDisplayString(job.state === 'done' ? '已完成' : job.state === 'failed' ? '失败' : job.state === 'running' ? '导出中' : '排队中'), 1),
                                                    createBaseVNode("span", null, toDisplayString(job.results.length) + " / " + toDisplayString(job.items.length), 1),
                                                    createBaseVNode("small", null, toDisplayString(job.target) + "/delivery_" + toDisplayString(job.id), 1),
                                                    (job.error)
                                                        ? (openBlock(), createElementBlock("small", _hoisted_93, toDisplayString(job.error), 1))
                                                        : createCommentVNode("v-if", true)
                                                ]));
                                            }), 128))
                                        ], 8, _hoisted_92)
                                    ]))
                                    : createCommentVNode("v-if", true),
                                createBaseVNode("div", _hoisted_94, [
                                    createBaseVNode("table", _hoisted_95, [
                                        _cache[54] || (_cache[54] = createBaseVNode("colgroup", null, [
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
                                                    }, null, 40, _hoisted_96)
                                                ]),
                                                _cache[43] || (_cache[43] = createBaseVNode("th", null, "数据集 / 任务 ID", -1)),
                                                _cache[44] || (_cache[44] = createBaseVNode("th", null, "模块", -1)),
                                                _cache[45] || (_cache[45] = createBaseVNode("th", null, "国家", -1)),
                                                _cache[46] || (_cache[46] = createBaseVNode("th", null, "版本", -1)),
                                                _cache[47] || (_cache[47] = createBaseVNode("th", null, "帧数", -1)),
                                                _cache[48] || (_cache[48] = createBaseVNode("th", null, "标注状态", -1)),
                                                _cache[49] || (_cache[49] = createBaseVNode("th", null, "质量状态", -1)),
                                                _cache[50] || (_cache[50] = createBaseVNode("th", null, "创建时间", -1)),
                                                _cache[51] || (_cache[51] = createBaseVNode("th", { class: "col-sticky-right" }, "操作", -1))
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
                                                        createBaseVNode("div", _hoisted_98, [
                                                            createBaseVNode("strong", {
                                                                title: d.dataset || d.job
                                                            }, toDisplayString(d.dataset || d.job), 9, _hoisted_99),
                                                            createBaseVNode("div", _hoisted_100, [
                                                                createBaseVNode("span", {
                                                                    title: d.job
                                                                }, toDisplayString(d.job), 9, _hoisted_101)
                                                            ])
                                                        ])
                                                    ]),
                                                    createBaseVNode("td", null, [
                                                        createBaseVNode("span", {
                                                            class: normalizeClass(["mod-badge", String(d.module || 'tsr').toLowerCase()])
                                                        }, toDisplayString(String(d.module || "TSR").toUpperCase()), 3)
                                                    ]),
                                                    createBaseVNode("td", null, toDisplayString(d.country || "—"), 1),
                                                    createBaseVNode("td", _hoisted_102, toDisplayString(d.version || "—"), 1),
                                                    createBaseVNode("td", _hoisted_103, toDisplayString(Number(d.frames || 0).toLocaleString()), 1),
                                                    createBaseVNode("td", null, [
                                                        createBaseVNode("span", _hoisted_104, toDisplayString(annLabel(d.annotation_status)), 1)
                                                    ]),
                                                    createBaseVNode("td", null, [
                                                        createBaseVNode("span", {
                                                            class: normalizeClass(["status-pill", qualityClass(d.quality_status)])
                                                        }, [
                                                            _cache[52] || (_cache[52] = createBaseVNode("i", { class: "status-dot" }, null, -1)),
                                                            createTextVNode(" " + toDisplayString(qualityLabel(d.quality_status)), 1)
                                                        ], 2)
                                                    ]),
                                                    createBaseVNode("td", _hoisted_105, toDisplayString(fmtTime(d.created)), 1),
                                                    createBaseVNode("td", _hoisted_106, [
                                                        createBaseVNode("div", _hoisted_107, [
                                                            createBaseVNode("button", {
                                                                type: "button",
                                                                class: "btn sm secondary",
                                                                onClick: ($event) => (unref(router).push(`/results/${encodeURIComponent(d.job)}`))
                                                            }, "查看", 8, _hoisted_108),
                                                            createBaseVNode("button", {
                                                                type: "button",
                                                                class: "btn sm",
                                                                disabled: exporting.value,
                                                                onClick: ($event) => (exportDatasets([d]))
                                                            }, "导出预览包", 8, _hoisted_109)
                                                        ])
                                                    ])
                                                ]));
                                            }), 128)),
                                            (!datasetsFiltered.value.length)
                                                ? (openBlock(), createElementBlock("tr", _hoisted_110, [...(_cache[53] || (_cache[53] = [
                                                        createBaseVNode("td", {
                                                            colspan: "10",
                                                            class: "muted",
                                                            style: { "text-align": "center", "padding": "36px" }
                                                        }, "暂无匹配数据集", -1)
                                                    ]))]))
                                                : createCommentVNode("v-if", true)
                                        ])
                                    ])
                                ]),
                                createBaseVNode("div", _hoisted_111, [
                                    createBaseVNode("button", {
                                        class: "btn secondary",
                                        disabled: datasetPage.value <= 1,
                                        onClick: _cache[16] || (_cache[16] = ($event) => (loadDatasets(datasetPage.value - 1)))
                                    }, "上一页", 8, _hoisted_112),
                                    createBaseVNode("span", null, toDisplayString(datasetPage.value) + " / " + toDisplayString(Math.max(1, Math.ceil(datasetTotal.value / 30))), 1),
                                    createBaseVNode("button", {
                                        class: "btn secondary",
                                        disabled: datasetPage.value * 30 >= datasetTotal.value,
                                        onClick: _cache[17] || (_cache[17] = ($event) => (loadDatasets(datasetPage.value + 1)))
                                    }, "下一页", 8, _hoisted_113)
                                ])
                            ], 64))
                            : (openBlock(), createElementBlock(Fragment, { key: 4 }, [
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
