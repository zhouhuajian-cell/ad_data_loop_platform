import { d as defineComponent, u as useUiStore, o as onMounted, c as createElementBlock, b as createCommentVNode, e as createBaseVNode, C as normalizeClass, h as createTextVNode, t as toDisplayString, i as withDirectives, v as vModelSelect, F as Fragment, j as renderList, g as createVNode, D as normalizeStyle, k as createStaticVNode, l as vModelText, r as ref, y as computed, x as useRoute, s as useRouter, A as openBlock, B as _sfc_main$1, m as vModelCheckbox, f as unref } from './index-BLq9WOPO.js';
import { _ as _sfc_main$2 } from './ClipFlow-PfqKKd1U.js';

const _hoisted_1 = { class: "page" };
const _hoisted_2 = { class: "page-head" };
const _hoisted_3 = { style: { "display": "flex", "align-items": "center", "gap": "14px", "flex-wrap": "wrap" } };
const _hoisted_4 = { class: "tabs" };
const _hoisted_5 = { class: "head-actions" };
const _hoisted_6 = ["value"];
const _hoisted_7 = ["disabled"];
const _hoisted_8 = {
    key: 0,
    class: "alert-box danger"
};
const _hoisted_9 = { class: "wh-kpi-grid" };
const _hoisted_10 = { class: "wh-kpi blue" };
const _hoisted_11 = { class: "wh-kpi-val" };
const _hoisted_12 = { class: "wh-kpi-sub" };
const _hoisted_13 = { class: "wh-kpi cyan" };
const _hoisted_14 = { class: "wh-kpi-val" };
const _hoisted_15 = { class: "wh-kpi-sub" };
const _hoisted_16 = { class: "wh-kpi emerald" };
const _hoisted_17 = { class: "wh-kpi-val" };
const _hoisted_18 = { class: "wh-kpi-sub" };
const _hoisted_19 = { class: "wh-kpi purple" };
const _hoisted_20 = { class: "wh-kpi-val" };
const _hoisted_21 = { class: "wh-kpi-sub" };
const _hoisted_22 = { class: "wh-kpi amber" };
const _hoisted_23 = { class: "wh-kpi-val" };
const _hoisted_24 = { class: "wh-kpi-sub" };
const _hoisted_25 = { class: "wh-charts-grid" };
const _hoisted_26 = { class: "panel wh-card" };
const _hoisted_27 = { class: "wh-sec-head" };
const _hoisted_28 = { class: "muted mono" };
const _hoisted_29 = { class: "wh-donut-body" };
const _hoisted_30 = { class: "wh-conic-hole" };
const _hoisted_31 = { class: "wh-leg-col" };
const _hoisted_32 = { class: "panel wh-card" };
const _hoisted_33 = { class: "wh-sec-head" };
const _hoisted_34 = { class: "muted mono" };
const _hoisted_35 = { class: "wh-donut-body" };
const _hoisted_36 = { class: "wh-conic-hole" };
const _hoisted_37 = { class: "wh-leg-col" };
const _hoisted_38 = { class: "panel wh-card" };
const _hoisted_39 = { class: "wh-sec-head" };
const _hoisted_40 = { class: "muted mono" };
const _hoisted_41 = { class: "wh-donut-body" };
const _hoisted_42 = { class: "wh-conic-hole" };
const _hoisted_43 = { class: "wh-leg-col" };
const _hoisted_44 = { class: "wh-charts-grid" };
const _hoisted_45 = { class: "panel wh-card" };
const _hoisted_46 = ["title"];
const _hoisted_47 = { class: "wh-hbar-track" };
const _hoisted_48 = {
    key: 0,
    class: "muted",
    style: { "padding": "24px", "text-align": "center" }
};
const _hoisted_49 = { class: "panel wh-card" };
const _hoisted_50 = ["title"];
const _hoisted_51 = { class: "wh-hbar-track" };
const _hoisted_52 = {
    key: 0,
    class: "muted",
    style: { "padding": "24px", "text-align": "center" }
};
const _hoisted_53 = { class: "panel wh-card" };
const _hoisted_54 = { class: "wh-sec-head" };
const _hoisted_55 = { class: "muted" };
const _hoisted_56 = { class: "wh-hbar-track" };
const _hoisted_57 = {
    key: 0,
    class: "panel wh-card"
};
const _hoisted_58 = { class: "wh-sec-head" };
const _hoisted_59 = { class: "muted mono" };
const _hoisted_60 = { class: "wh-obj-grid" };
const _hoisted_61 = { class: "wh-hbar-track" };
const _hoisted_62 = { class: "filter-bar" };
const _hoisted_63 = { class: "seg-tabs" };
const _hoisted_64 = { class: "filter-right" };
const _hoisted_65 = ["value"];
const _hoisted_66 = { class: "search-box" };
const _hoisted_67 = { class: "wh-export-bar" };
const _hoisted_68 = {
    class: "muted",
    style: { "font-size": "12px" }
};
const _hoisted_69 = { style: { "color": "var(--text)" } };
const _hoisted_70 = { style: { "color": "#60a5fa" } };
const _hoisted_71 = { style: { "display": "flex", "gap": "8px", "align-items": "center" } };
const _hoisted_72 = ["disabled"];
const _hoisted_73 = { class: "table-wrap" };
const _hoisted_74 = { class: "data-table" };
const _hoisted_75 = ["checked"];
const _hoisted_76 = ["onUpdate:modelValue"];
const _hoisted_77 = { class: "task-title-cell" };
const _hoisted_78 = ["title"];
const _hoisted_79 = { class: "task-id-sub mono" };
const _hoisted_80 = ["title"];
const _hoisted_81 = { class: "mono muted" };
const _hoisted_82 = { class: "mono" };
const _hoisted_83 = {
    class: "muted",
    style: { "font-size": "12px" }
};
const _hoisted_84 = {
    class: "mono muted",
    style: { "font-size": "12px" }
};
const _hoisted_85 = { class: "col-sticky-right" };
const _hoisted_86 = { style: { "display": "flex", "gap": "6px", "align-items": "center" } };
const _hoisted_87 = ["onClick"];
const _hoisted_88 = ["disabled", "onClick"];
const _hoisted_89 = { key: 0 };
const _hoisted_90 = { class: "wh-charts-grid" };
const _hoisted_91 = { class: "panel wh-card" };
const _hoisted_92 = { class: "wh-sec-head" };
const _hoisted_93 = { class: "muted" };
const _hoisted_94 = { class: "wh-hbar-track" };
const _hoisted_95 = { class: "panel wh-card" };
const _hoisted_96 = { class: "wh-hbar-track" };
const _hoisted_97 = { class: "panel wh-card" };
const _hoisted_98 = { class: "wh-hbar-track" };
const _hoisted_99 = { class: "table-wrap" };
const _hoisted_100 = { class: "data-table" };
const _hoisted_101 = { class: "mono" };
const _hoisted_102 = ["title"];
const _hoisted_103 = { class: "mono" };
const _hoisted_104 = {
    class: "mono muted",
    style: { "font-size": "12px" }
};
const _hoisted_105 = { key: 0 };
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
        const miningTotalFrames = ref(0);
        const miningProjectCount = ref(0);
        const cleanPoolsCount = ref(0);
        const cleanPoolsFrames = ref(0);
        const clipProjects = ref([]);
        const clipProject = ref("");
        const clipTotal = ref(0);
        const clipTime = ref([]);
        const clipWeather = ref([]);
        const clipScene = ref([]);
        const clipSigns = ref([]);
        const clipLoading = ref(false);
        const query = ref("");
        const country = ref("");
        const quality = ref("");
        const moduleFilter = ref("ALL");
        const selectedJobs = ref({});
        const exportPath = ref("/mnt/Data_Platform/delivery");
        const exporting = ref(false);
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
        const clipTimeDonut = computed(() => {
            const map = { 白天: 0, 夜晚: 0, "逆光/低照度": 0 };
            for (const x of clipTime.value) {
                if (x.val === "白天")
                    map["白天"] += x.n;
                else if (x.val === "夜晚" || x.val === "黄昏")
                    map["夜晚"] += x.n;
                else if (x.val === "逆光" || x.val === "低照度")
                    map["逆光/低照度"] += x.n;
            }
            const items = Object.entries(map)
                .filter(([, c]) => c > 0)
                .map(([name, count]) => ({ name, count }));
            return makeConicDonut(items);
        });
        const clipWeatherDonut = computed(() => makeConicDonut(clipWeather.value.map((x) => ({ name: x.val, count: x.n }))));
        const clipSceneBars = computed(() => {
            const list = clipScene.value
                .filter((x) => !/^[a-z_]+$/i.test(x.val))
                .slice(0, 6);
            const max = Math.max(1, ...list.map((x) => x.n));
            return list.map((x) => ({ name: x.val, count: x.n, pct: Math.round((x.n / max) * 100) }));
        });
        const clipSignBars = computed(() => {
            const list = clipSigns.value.filter((x) => x.val !== "无标识").slice(0, 8);
            const max = Math.max(1, ...list.map((x) => x.n));
            return list.map((x) => ({ name: x.val, count: x.n, pct: Math.round((x.n / max) * 100) }));
        });
        const tsrShapeDonut = computed(() => {
            const shapes = assets.value?.tsr?.shapes || {};
            const items = Object.entries(shapes)
                .map(([name, count]) => ({ name, count: Number(count || 0) }))
                .filter((x) => x.count > 0)
                .sort((a, b) => b.count - a.count);
            return makeConicDonut(items);
        });
        const tsrCountryCount = computed(() => Object.keys(assets.value?.tsr?.countries || {}).length);
        const tsrTopCountries = computed(() => {
            const c = assets.value?.tsr?.countries || {};
            const list = Object.entries(c)
                .map(([name, count]) => ({ name, count: Number(count || 0) }))
                .sort((a, b) => b.count - a.count)
                .slice(0, 8);
            const max = Math.max(1, ...list.map((x) => x.count));
            return list.map((x) => ({ ...x, pct: Math.round((x.count / max) * 100) }));
        });
        const objTopClasses = computed(() => {
            const c = assets.value?.obj?.classes || {};
            const list = Object.entries(c)
                .map(([name, count]) => ({ name, count: Number(count || 0) }))
                .sort((a, b) => b.count - a.count)
                .slice(0, 8);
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
        const countries = computed(() => [...new Set(datasets.value.map((d) => d.country).filter(Boolean))]);
        const totalDatasetFrames = computed(() => datasets.value.reduce((s, d) => s + Number(d.frames || 0), 0));
        const totalDatasetTargets = computed(() => datasets.value.reduce((s, d) => s + Number(d.targets || 0), 0));
        const distTarType = computed(() => countBy(records.value, (r) => r.mode || r.type || r.module || "其他"));
        const distTarCountry = computed(() => countBy(records.value, (r) => r.country || countryOf(r.job) || "未知"));
        const distTarState = computed(() => countBy(records.value, (r) => r.status || "done"));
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
                return `${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")} ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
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
        async function loadClipDims() {
            clipLoading.value = true;
            try {
                const p = clipProject.value ? `&project=${encodeURIComponent(clipProject.value)}` : "";
                const [rT, rW, rS, rTS] = await Promise.all([
                    fetch(`/api/clip-flow?dim=time${p}`),
                    fetch(`/api/clip-flow?dim=weather${p}`),
                    fetch(`/api/clip-flow?dim=scene${p}`),
                    fetch(`/api/clip-flow?dim=traffic_sign${p}`),
                ]);
                const [dT, dW, dS, dTS] = await Promise.all([rT.json(), rW.json(), rS.json(), rTS.json()]);
                clipProjects.value = dT.projects || clipProjects.value;
                if (!clipProject.value)
                    clipProject.value = dT.project || clipProjects.value[0]?.project || "";
                clipTotal.value = Number(dT.total || 0);
                clipTime.value = dT.facets || [];
                clipWeather.value = dW.facets || [];
                clipScene.value = dS.facets || [];
                clipSigns.value = dTS.facets || [];
            }
            finally {
                clipLoading.value = false;
            }
        }
        async function load() {
            loading.value = true;
            error.value = "";
            try {
                const [dr, er, ar, mr, pr] = await Promise.all([
                    fetch("/api/delivery/datasets"),
                    fetch("/api/delivery/export_records"),
                    fetch("/api/assets/distribution"),
                    fetch("/api/mining/projects"),
                    fetch("/api/mining/pools"),
                ]);
                const [dd, ed, ad, md, pd] = await Promise.all([
                    dr.json(),
                    er.json(),
                    ar.json(),
                    mr.json(),
                    pr.json(),
                ]);
                datasets.value = dd.datasets || [];
                records.value = ed.records || [];
                assets.value = ad;
                miningTotalFrames.value = Number(md.total_assets || 0);
                miningProjectCount.value = (md.projects || []).length;
                const pools = pd.pools || [];
                cleanPoolsCount.value = pools.length;
                cleanPoolsFrames.value = pools.reduce((s, p) => s + Number(p.frame_count || 0), 0);
                await loadClipDims();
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
            if (qt === "datasets" || qt === "clips" || qt === "tar" || qt === "dashboard")
                tab.value = qt;
            load();
        });
        return (_ctx, _cache) => {
            return (openBlock(), createElementBlock("div", _hoisted_1, [
                createCommentVNode(" 统一高级顶栏 "),
                createBaseVNode("div", _hoisted_2, [
                    createBaseVNode("div", _hoisted_3, [
                        _cache[17] || (_cache[17] = createBaseVNode("h1", null, "数据仓库", -1)),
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
                                _cache[15] || (_cache[15] = createTextVNode(" 数据集管理 ", -1)),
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
                                _cache[16] || (_cache[16] = createTextVNode(" Tar 交付包 ", -1)),
                                createBaseVNode("small", null, toDisplayString(records.value.length), 1)
                            ], 2)
                        ])
                    ]),
                    createBaseVNode("div", _hoisted_5, [
                        (tab.value === 'dashboard' && clipProjects.value.length)
                            ? withDirectives((openBlock(), createElementBlock("select", {
                                key: 0,
                                "onUpdate:modelValue": _cache[4] || (_cache[4] = ($event) => ((clipProject).value = $event)),
                                style: { "height": "32px", "font-size": "12px" },
                                onChange: loadClipDims
                            }, [
                                (openBlock(true), createElementBlock(Fragment, null, renderList(clipProjects.value, (p) => {
                                    return (openBlock(), createElementBlock("option", {
                                        key: p.project,
                                        value: p.project
                                    }, " Clip 项目：" + toDisplayString(p.project), 9, _hoisted_6));
                                }), 128))
                            ], 544)), [
                                [vModelSelect, clipProject.value]
                            ])
                            : createCommentVNode("v-if", true),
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
                        ], 8, _hoisted_7)
                    ])
                ]),
                (error.value)
                    ? (openBlock(), createElementBlock("div", _hoisted_8, [
                        createVNode(_sfc_main$1, {
                            name: "alert",
                            size: 15
                        }),
                        createBaseVNode("span", null, toDisplayString(error.value), 1)
                    ]))
                    : createCommentVNode("v-if", true),
                createCommentVNode(" ==================== TAB 1: 总览仪表盘（全量真实数据可视化） ==================== "),
                (tab.value === 'dashboard')
                    ? (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                        createCommentVNode(" 5-KPI 核心指标 "),
                        createBaseVNode("div", _hoisted_9, [
                            createBaseVNode("div", _hoisted_10, [
                                _cache[18] || (_cache[18] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "原始采集库", -1)),
                                createBaseVNode("strong", _hoisted_11, toDisplayString(fmtCompact(miningTotalFrames.value)), 1),
                                createBaseVNode("span", _hoisted_12, toDisplayString(miningProjectCount.value) + " 项目", 1)
                            ]),
                            createBaseVNode("div", _hoisted_13, [
                                _cache[19] || (_cache[19] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "Clip 全量库", -1)),
                                createBaseVNode("strong", _hoisted_14, toDisplayString(clipTotal.value.toLocaleString()), 1),
                                createBaseVNode("span", _hoisted_15, toDisplayString(clipProject.value || "—") + " · " + toDisplayString(clipProjects.value.length) + " 项目", 1)
                            ]),
                            createBaseVNode("div", _hoisted_16, [
                                _cache[20] || (_cache[20] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "TSR 标牌库", -1)),
                                createBaseVNode("strong", _hoisted_17, toDisplayString(Number(assets.value?.tsr?.total || 0).toLocaleString()), 1),
                                createBaseVNode("span", _hoisted_18, toDisplayString(tsrCountryCount.value) + " 国家 · OBJ " + toDisplayString(assets.value?.obj?.total || 0) + " · GND " + toDisplayString(assets.value?.gnd?.total || 0), 1)
                            ]),
                            createBaseVNode("div", _hoisted_19, [
                                _cache[21] || (_cache[21] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "仿真数据集", -1)),
                                createBaseVNode("strong", _hoisted_20, toDisplayString(datasets.value.length), 1),
                                createBaseVNode("span", _hoisted_21, toDisplayString(totalDatasetFrames.value.toLocaleString()) + " 帧 · " + toDisplayString(totalDatasetTargets.value.toLocaleString()) + " 目标", 1)
                            ]),
                            createBaseVNode("div", _hoisted_22, [
                                _cache[22] || (_cache[22] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "清洗池 & Tar", -1)),
                                createBaseVNode("strong", _hoisted_23, toDisplayString(cleanPoolsFrames.value.toLocaleString()), 1),
                                createBaseVNode("span", _hoisted_24, toDisplayString(cleanPoolsCount.value) + " 池 · " + toDisplayString(records.value.length) + " Tar 包", 1)
                            ])
                        ]),
                        createCommentVNode(" Row 1: 3 个核心环形仪表盘（Clip 昼夜 / Clip 天气 / TSR 标牌形状） "),
                        createBaseVNode("div", _hoisted_25, [
                            createBaseVNode("section", _hoisted_26, [
                                createBaseVNode("div", _hoisted_27, [
                                    _cache[23] || (_cache[23] = createBaseVNode("strong", null, "Clip 昼夜光照分布", -1)),
                                    createBaseVNode("span", _hoisted_28, toDisplayString(clipLoading.value ? "…" : clipTotal.value.toLocaleString()), 1)
                                ]),
                                createBaseVNode("div", _hoisted_29, [
                                    createBaseVNode("div", {
                                        class: "wh-conic-lg",
                                        style: normalizeStyle({ background: clipTimeDonut.value.bg })
                                    }, [
                                        createBaseVNode("div", _hoisted_30, [
                                            createBaseVNode("b", null, toDisplayString(clipTimeDonut.value.legend[0]?.pct ?? 0) + "%", 1),
                                            createBaseVNode("span", null, toDisplayString(clipTimeDonut.value.legend[0]?.name || "—"), 1)
                                        ])
                                    ], 4),
                                    createBaseVNode("div", _hoisted_31, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(clipTimeDonut.value.legend, (x) => {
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
                                                    createBaseVNode("small", null, "(" + toDisplayString(x.pct) + "%)", 1)
                                                ])
                                            ]));
                                        }), 128))
                                    ])
                                ])
                            ]),
                            createBaseVNode("section", _hoisted_32, [
                                createBaseVNode("div", _hoisted_33, [
                                    _cache[24] || (_cache[24] = createBaseVNode("strong", null, "Clip 天气分布", -1)),
                                    createBaseVNode("span", _hoisted_34, toDisplayString(clipWeatherDonut.value.total.toLocaleString()), 1)
                                ]),
                                createBaseVNode("div", _hoisted_35, [
                                    createBaseVNode("div", {
                                        class: "wh-conic-lg",
                                        style: normalizeStyle({ background: clipWeatherDonut.value.bg })
                                    }, [
                                        createBaseVNode("div", _hoisted_36, [
                                            createBaseVNode("b", null, toDisplayString(clipWeatherDonut.value.legend[0]?.pct ?? 0) + "%", 1),
                                            createBaseVNode("span", null, toDisplayString(clipWeatherDonut.value.legend[0]?.name || "—"), 1)
                                        ])
                                    ], 4),
                                    createBaseVNode("div", _hoisted_37, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(clipWeatherDonut.value.legend, (x) => {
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
                                                    createBaseVNode("small", null, "(" + toDisplayString(x.pct) + "%)", 1)
                                                ])
                                            ]));
                                        }), 128))
                                    ])
                                ])
                            ]),
                            createBaseVNode("section", _hoisted_38, [
                                createBaseVNode("div", _hoisted_39, [
                                    _cache[25] || (_cache[25] = createBaseVNode("strong", null, "TSR 标牌形状分布", -1)),
                                    createBaseVNode("span", _hoisted_40, toDisplayString(Number(assets.value?.tsr?.total || 0).toLocaleString()), 1)
                                ]),
                                createBaseVNode("div", _hoisted_41, [
                                    createBaseVNode("div", {
                                        class: "wh-conic-lg",
                                        style: normalizeStyle({ background: tsrShapeDonut.value.bg })
                                    }, [
                                        createBaseVNode("div", _hoisted_42, [
                                            createBaseVNode("b", null, toDisplayString(tsrShapeDonut.value.legend[0]?.pct ?? 0) + "%", 1),
                                            createBaseVNode("span", null, toDisplayString(tsrShapeDonut.value.legend[0]?.name || "—"), 1)
                                        ])
                                    ], 4),
                                    createBaseVNode("div", _hoisted_43, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(tsrShapeDonut.value.legend, (x) => {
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
                                                    createBaseVNode("small", null, "(" + toDisplayString(x.pct) + "%)", 1)
                                                ])
                                            ]));
                                        }), 128))
                                    ])
                                ])
                            ])
                        ]),
                        createCommentVNode(" Row 2: 3 个排行柱状分布图（Clip 交通标志 / Clip 场景 / TSR 国家 Top-8） "),
                        createBaseVNode("div", _hoisted_44, [
                            createBaseVNode("section", _hoisted_45, [
                                _cache[26] || (_cache[26] = createBaseVNode("div", { class: "wh-sec-head" }, [
                                    createBaseVNode("strong", null, "Clip 交通标志类型汇总"),
                                    createBaseVNode("span", { class: "muted" }, "全量标签")
                                ], -1)),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(clipSignBars.value, (x) => {
                                    return (openBlock(), createElementBlock("div", {
                                        key: x.name,
                                        class: "wh-hbar"
                                    }, [
                                        createBaseVNode("label", {
                                            title: x.name
                                        }, toDisplayString(x.name), 9, _hoisted_46),
                                        createBaseVNode("div", _hoisted_47, [
                                            createBaseVNode("i", {
                                                style: normalizeStyle({ width: x.pct + '%' })
                                            }, null, 4)
                                        ]),
                                        createBaseVNode("b", null, toDisplayString(x.count.toLocaleString()), 1)
                                    ]));
                                }), 128)),
                                (!clipSignBars.value.length)
                                    ? (openBlock(), createElementBlock("div", _hoisted_48, "暂无数据"))
                                    : createCommentVNode("v-if", true)
                            ]),
                            createBaseVNode("section", _hoisted_49, [
                                _cache[27] || (_cache[27] = createBaseVNode("div", { class: "wh-sec-head" }, [
                                    createBaseVNode("strong", null, "Clip 道路场景汇总"),
                                    createBaseVNode("span", { class: "muted" }, "全量标签")
                                ], -1)),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(clipSceneBars.value, (x) => {
                                    return (openBlock(), createElementBlock("div", {
                                        key: x.name,
                                        class: "wh-hbar"
                                    }, [
                                        createBaseVNode("label", {
                                            title: x.name
                                        }, toDisplayString(x.name), 9, _hoisted_50),
                                        createBaseVNode("div", _hoisted_51, [
                                            createBaseVNode("i", {
                                                style: normalizeStyle({ width: x.pct + '%', background: 'linear-gradient(90deg,#06b6d4,#38bdf8)' })
                                            }, null, 4)
                                        ]),
                                        createBaseVNode("b", null, toDisplayString(x.count.toLocaleString()), 1)
                                    ]));
                                }), 128)),
                                (!clipSceneBars.value.length)
                                    ? (openBlock(), createElementBlock("div", _hoisted_52, "暂无数据"))
                                    : createCommentVNode("v-if", true)
                            ]),
                            createBaseVNode("section", _hoisted_53, [
                                createBaseVNode("div", _hoisted_54, [
                                    _cache[28] || (_cache[28] = createBaseVNode("strong", null, "TSR 国家 Top-8 & OBJ 类别", -1)),
                                    createBaseVNode("span", _hoisted_55, toDisplayString(tsrCountryCount.value) + " 国", 1)
                                ]),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(tsrTopCountries.value, (x) => {
                                    return (openBlock(), createElementBlock("div", {
                                        key: x.name,
                                        class: "wh-hbar"
                                    }, [
                                        createBaseVNode("label", null, toDisplayString(x.name), 1),
                                        createBaseVNode("div", _hoisted_56, [
                                            createBaseVNode("i", {
                                                style: normalizeStyle({ width: x.pct + '%', background: 'linear-gradient(90deg,#10b981,#34d399)' })
                                            }, null, 4)
                                        ]),
                                        createBaseVNode("b", null, toDisplayString(x.count.toLocaleString()), 1)
                                    ]));
                                }), 128))
                            ])
                        ]),
                        createCommentVNode(" Row 3: OBJ 障碍物类别全量汇总 "),
                        (objTopClasses.value.length)
                            ? (openBlock(), createElementBlock("section", _hoisted_57, [
                                createBaseVNode("div", _hoisted_58, [
                                    _cache[29] || (_cache[29] = createBaseVNode("strong", null, "OBJ 3D 障碍物资产类别分布", -1)),
                                    createBaseVNode("span", _hoisted_59, "共 " + toDisplayString(assets.value?.obj?.total || 0) + " 个", 1)
                                ]),
                                createBaseVNode("div", _hoisted_60, [
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(objTopClasses.value, (x) => {
                                        return (openBlock(), createElementBlock("div", {
                                            key: x.name,
                                            class: "wh-hbar",
                                            style: { "margin": "3px 0" }
                                        }, [
                                            createBaseVNode("label", null, toDisplayString(x.name), 1),
                                            createBaseVNode("div", _hoisted_61, [
                                                createBaseVNode("i", {
                                                    style: normalizeStyle({ width: x.pct + '%', background: 'linear-gradient(90deg,#a855f7,#c084fc)' })
                                                }, null, 4)
                                            ]),
                                            createBaseVNode("b", null, toDisplayString(x.count), 1)
                                        ]));
                                    }), 128))
                                ])
                            ]))
                            : createCommentVNode("v-if", true)
                    ], 64))
                    : (tab.value === 'datasets')
                        ? (openBlock(), createElementBlock(Fragment, { key: 2 }, [
                            createCommentVNode(" ==================== TAB 2: 数据集管理（与任务中心 100% 统一） ==================== "),
                            createBaseVNode("div", _hoisted_62, [
                                createBaseVNode("div", _hoisted_63, [
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: normalizeClass({ active: moduleFilter.value === 'ALL' }),
                                        onClick: _cache[5] || (_cache[5] = ($event) => (moduleFilter.value = 'ALL'))
                                    }, [
                                        _cache[30] || (_cache[30] = createTextVNode(" 全部 ", -1)),
                                        createBaseVNode("small", null, toDisplayString(datasets.value.length), 1)
                                    ], 2),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: normalizeClass({ active: moduleFilter.value === 'TSR' }),
                                        onClick: _cache[6] || (_cache[6] = ($event) => (moduleFilter.value = 'TSR'))
                                    }, "TSR", 2),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: normalizeClass({ active: moduleFilter.value === 'OBJ' }),
                                        onClick: _cache[7] || (_cache[7] = ($event) => (moduleFilter.value = 'OBJ'))
                                    }, "OBJ", 2),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: normalizeClass({ active: moduleFilter.value === 'GND' }),
                                        onClick: _cache[8] || (_cache[8] = ($event) => (moduleFilter.value = 'GND'))
                                    }, "GND", 2)
                                ]),
                                createBaseVNode("div", _hoisted_64, [
                                    withDirectives(createBaseVNode("select", {
                                        "onUpdate:modelValue": _cache[9] || (_cache[9] = ($event) => ((country).value = $event))
                                    }, [
                                        _cache[31] || (_cache[31] = createBaseVNode("option", { value: "" }, "国家：全部", -1)),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(countries.value, (c) => {
                                            return (openBlock(), createElementBlock("option", {
                                                key: c,
                                                value: c
                                            }, toDisplayString(c), 9, _hoisted_65));
                                        }), 128))
                                    ], 512), [
                                        [vModelSelect, country.value]
                                    ]),
                                    withDirectives(createBaseVNode("select", {
                                        "onUpdate:modelValue": _cache[10] || (_cache[10] = ($event) => ((quality).value = $event))
                                    }, [...(_cache[32] || (_cache[32] = [
                                            createStaticVNode("<option value=\"\" data-v-11e34867>质量：全部</option><option value=\"passed\" data-v-11e34867>质检通过</option><option value=\"pending_review\" data-v-11e34867>待复核</option><option value=\"failed\" data-v-11e34867>未通过</option><option value=\"unchecked\" data-v-11e34867>未检查</option>", 5)
                                        ]))], 512), [
                                        [vModelSelect, quality.value]
                                    ]),
                                    createBaseVNode("div", _hoisted_66, [
                                        createVNode(_sfc_main$1, {
                                            name: "search",
                                            size: 14
                                        }),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[11] || (_cache[11] = ($event) => ((query).value = $event)),
                                            placeholder: "搜索数据集 / 任务 ID / 国家…"
                                        }, null, 512), [
                                            [vModelText, query.value]
                                        ])
                                    ])
                                ])
                            ]),
                            createBaseVNode("div", _hoisted_67, [
                                createBaseVNode("span", _hoisted_68, [
                                    _cache[35] || (_cache[35] = createTextVNode(" 已筛选 ", -1)),
                                    createBaseVNode("b", _hoisted_69, toDisplayString(datasetsFiltered.value.length), 1),
                                    _cache[36] || (_cache[36] = createTextVNode(" 个数据集 ", -1)),
                                    (selectedJobList.value.length)
                                        ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                            _cache[33] || (_cache[33] = createTextVNode(" · 已勾选 ", -1)),
                                            createBaseVNode("b", _hoisted_70, toDisplayString(selectedJobList.value.length), 1),
                                            _cache[34] || (_cache[34] = createTextVNode(" 个", -1))
                                        ], 64))
                                        : createCommentVNode("v-if", true)
                                ]),
                                createBaseVNode("div", _hoisted_71, [
                                    withDirectives(createBaseVNode("input", {
                                        "onUpdate:modelValue": _cache[12] || (_cache[12] = ($event) => ((exportPath).value = $event)),
                                        placeholder: "导出目标目录（如 /mnt/Data_Platform/delivery）",
                                        style: { "height": "30px", "width": "270px", "font-size": "12px" }
                                    }, null, 512), [
                                        [vModelText, exportPath.value]
                                    ]),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm",
                                        disabled: exporting.value || !selectedJobList.value.length,
                                        onClick: _cache[13] || (_cache[13] = ($event) => (exportDatasets(selectedJobList.value)))
                                    }, toDisplayString(exporting.value ? "导出中…" : `批量导出选中 (${selectedJobList.value.length})`), 9, _hoisted_72)
                                ])
                            ]),
                            createBaseVNode("div", _hoisted_73, [
                                createBaseVNode("table", _hoisted_74, [
                                    _cache[48] || (_cache[48] = createBaseVNode("colgroup", null, [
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
                                                    onChange: _cache[14] || (_cache[14] = ($event) => (toggleAllFiltered($event.target.checked)))
                                                }, null, 40, _hoisted_75)
                                            ]),
                                            _cache[37] || (_cache[37] = createBaseVNode("th", null, "数据集 / 任务 ID", -1)),
                                            _cache[38] || (_cache[38] = createBaseVNode("th", null, "模块", -1)),
                                            _cache[39] || (_cache[39] = createBaseVNode("th", null, "国家", -1)),
                                            _cache[40] || (_cache[40] = createBaseVNode("th", null, "版本", -1)),
                                            _cache[41] || (_cache[41] = createBaseVNode("th", null, "帧数", -1)),
                                            _cache[42] || (_cache[42] = createBaseVNode("th", null, "标注状态", -1)),
                                            _cache[43] || (_cache[43] = createBaseVNode("th", null, "质量状态", -1)),
                                            _cache[44] || (_cache[44] = createBaseVNode("th", null, "创建时间", -1)),
                                            _cache[45] || (_cache[45] = createBaseVNode("th", { class: "col-sticky-right" }, "操作", -1))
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
                                                    }, null, 8, _hoisted_76), [
                                                        [vModelCheckbox, selectedJobs.value[d.job]]
                                                    ])
                                                ]),
                                                createBaseVNode("td", null, [
                                                    createBaseVNode("div", _hoisted_77, [
                                                        createBaseVNode("strong", {
                                                            title: d.dataset || d.job
                                                        }, toDisplayString(d.dataset || d.job), 9, _hoisted_78),
                                                        createBaseVNode("div", _hoisted_79, [
                                                            createBaseVNode("span", {
                                                                title: d.job
                                                            }, toDisplayString(d.job), 9, _hoisted_80)
                                                        ])
                                                    ])
                                                ]),
                                                createBaseVNode("td", null, [
                                                    createBaseVNode("span", {
                                                        class: normalizeClass(["mod-badge", String(d.module || 'tsr').toLowerCase()])
                                                    }, toDisplayString(String(d.module || "TSR").toUpperCase()), 3)
                                                ]),
                                                createBaseVNode("td", null, toDisplayString(d.country || "—"), 1),
                                                createBaseVNode("td", _hoisted_81, toDisplayString(d.version || "—"), 1),
                                                createBaseVNode("td", _hoisted_82, toDisplayString(Number(d.frames || 0).toLocaleString()), 1),
                                                createBaseVNode("td", null, [
                                                    createBaseVNode("span", _hoisted_83, toDisplayString(annLabel(d.annotation_status)), 1)
                                                ]),
                                                createBaseVNode("td", null, [
                                                    createBaseVNode("span", {
                                                        class: normalizeClass(["status-pill", qualityClass(d.quality_status)])
                                                    }, [
                                                        _cache[46] || (_cache[46] = createBaseVNode("i", { class: "status-dot" }, null, -1)),
                                                        createTextVNode(" " + toDisplayString(qualityLabel(d.quality_status)), 1)
                                                    ], 2)
                                                ]),
                                                createBaseVNode("td", _hoisted_84, toDisplayString(fmtTime(d.created)), 1),
                                                createBaseVNode("td", _hoisted_85, [
                                                    createBaseVNode("div", _hoisted_86, [
                                                        createBaseVNode("button", {
                                                            type: "button",
                                                            class: "btn sm secondary",
                                                            onClick: ($event) => (unref(router).push(`/results/${encodeURIComponent(d.job)}`))
                                                        }, "查看", 8, _hoisted_87),
                                                        createBaseVNode("button", {
                                                            type: "button",
                                                            class: "btn sm",
                                                            disabled: exporting.value,
                                                            onClick: ($event) => (exportDatasets([d]))
                                                        }, "导出", 8, _hoisted_88)
                                                    ])
                                                ])
                                            ]));
                                        }), 128)),
                                        (!datasetsFiltered.value.length)
                                            ? (openBlock(), createElementBlock("tr", _hoisted_89, [...(_cache[47] || (_cache[47] = [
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
                                createBaseVNode("div", _hoisted_90, [
                                    createBaseVNode("section", _hoisted_91, [
                                        createBaseVNode("div", _hoisted_92, [
                                            _cache[49] || (_cache[49] = createBaseVNode("strong", null, "按导出类型", -1)),
                                            createBaseVNode("span", _hoisted_93, toDisplayString(records.value.length) + " 包", 1)
                                        ]),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(distTarType.value, (x) => {
                                            return (openBlock(), createElementBlock("div", {
                                                key: x.name,
                                                class: "wh-hbar"
                                            }, [
                                                createBaseVNode("label", null, toDisplayString(x.name), 1),
                                                createBaseVNode("div", _hoisted_94, [
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ width: (x.count / Math.max(1, records.value.length)) * 100 + '%' })
                                                    }, null, 4)
                                                ]),
                                                createBaseVNode("b", null, toDisplayString(x.count), 1)
                                            ]));
                                        }), 128))
                                    ]),
                                    createBaseVNode("section", _hoisted_95, [
                                        _cache[50] || (_cache[50] = createBaseVNode("div", { class: "wh-sec-head" }, [
                                            createBaseVNode("strong", null, "按国家 / 区域")
                                        ], -1)),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(distTarCountry.value, (x) => {
                                            return (openBlock(), createElementBlock("div", {
                                                key: x.name,
                                                class: "wh-hbar"
                                            }, [
                                                createBaseVNode("label", null, toDisplayString(x.name), 1),
                                                createBaseVNode("div", _hoisted_96, [
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ width: (x.count / Math.max(1, records.value.length)) * 100 + '%' })
                                                    }, null, 4)
                                                ]),
                                                createBaseVNode("b", null, toDisplayString(x.count), 1)
                                            ]));
                                        }), 128))
                                    ]),
                                    createBaseVNode("section", _hoisted_97, [
                                        _cache[51] || (_cache[51] = createBaseVNode("div", { class: "wh-sec-head" }, [
                                            createBaseVNode("strong", null, "按交付状态")
                                        ], -1)),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(distTarState.value, (x) => {
                                            return (openBlock(), createElementBlock("div", {
                                                key: x.name,
                                                class: "wh-hbar"
                                            }, [
                                                createBaseVNode("label", null, toDisplayString(x.name), 1),
                                                createBaseVNode("div", _hoisted_98, [
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ width: (x.count / Math.max(1, records.value.length)) * 100 + '%' })
                                                    }, null, 4)
                                                ]),
                                                createBaseVNode("b", null, toDisplayString(x.count), 1)
                                            ]));
                                        }), 128))
                                    ])
                                ]),
                                createBaseVNode("div", _hoisted_99, [
                                    createBaseVNode("table", _hoisted_100, [
                                        _cache[53] || (_cache[53] = createBaseVNode("colgroup", null, [
                                            createBaseVNode("col", { style: { "width": "22%" } }),
                                            createBaseVNode("col", { style: { "width": "8%" } }),
                                            createBaseVNode("col", { style: { "width": "10%" } }),
                                            createBaseVNode("col", { style: { "width": "38%" } }),
                                            createBaseVNode("col", { style: { "width": "10%" } }),
                                            createBaseVNode("col", { style: { "width": "12%" } })
                                        ], -1)),
                                        _cache[54] || (_cache[54] = createBaseVNode("thead", null, [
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
                                                    createBaseVNode("td", _hoisted_101, toDisplayString(r.job || "—"), 1),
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
                                                    }, toDisplayString(r.tar || r.path || r.out || "—"), 9, _hoisted_102),
                                                    createBaseVNode("td", _hoisted_103, toDisplayString(fmtSize(r.size || r.bytes)), 1),
                                                    createBaseVNode("td", _hoisted_104, toDisplayString(fmtTime(r.created || r.at)), 1)
                                                ]));
                                            }), 128)),
                                            (!records.value.length)
                                                ? (openBlock(), createElementBlock("tr", _hoisted_105, [...(_cache[52] || (_cache[52] = [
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
