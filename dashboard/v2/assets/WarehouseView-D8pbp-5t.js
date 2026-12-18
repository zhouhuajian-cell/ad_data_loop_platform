import { d as defineComponent, u as useUiStore, o as onMounted, c as createElementBlock, b as createCommentVNode, e as createBaseVNode, C as normalizeClass, h as createTextVNode, t as toDisplayString, g as createVNode, F as Fragment, i as withDirectives, v as vModelSelect, j as renderList, D as normalizeStyle, k as createStaticVNode, l as vModelText, r as ref, y as computed, x as useRoute, s as useRouter, A as openBlock, B as _sfc_main$1, m as vModelCheckbox, f as unref } from './index-DxmiFacx.js';
import { _ as _sfc_main$2 } from './ClipFlow-DzRdEFeF.js';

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
    class: "wh-donut-body"
};
const _hoisted_27 = { class: "wh-conic-hole" };
const _hoisted_28 = { class: "wh-leg-col" };
const _hoisted_29 = ["title"];
const _hoisted_30 = {
    key: 1,
    class: "muted",
    style: { "padding": "28px", "text-align": "center", "font-size": "12px" }
};
const _hoisted_31 = {
    class: "wh-kpi-grid",
    style: { "grid-template-columns": "repeat(4,minmax(0,1fr))" }
};
const _hoisted_32 = { class: "wh-kpi blue" };
const _hoisted_33 = { class: "wh-kpi-val" };
const _hoisted_34 = { class: "wh-kpi-sub" };
const _hoisted_35 = { class: "wh-kpi cyan" };
const _hoisted_36 = { class: "wh-kpi-val" };
const _hoisted_37 = { class: "wh-kpi emerald" };
const _hoisted_38 = { class: "wh-kpi-val" };
const _hoisted_39 = { class: "wh-kpi-sub" };
const _hoisted_40 = { class: "wh-kpi amber" };
const _hoisted_41 = { class: "wh-kpi-val" };
const _hoisted_42 = { class: "wh-kpi-sub" };
const _hoisted_43 = { class: "wh-proj-strip" };
const _hoisted_44 = { value: "" };
const _hoisted_45 = ["value"];
const _hoisted_46 = {
    class: "muted mono",
    style: { "margin-left": "auto", "font-size": "12px" }
};
const _hoisted_47 = { class: "wh-charts-grid" };
const _hoisted_48 = { class: "panel wh-card" };
const _hoisted_49 = { class: "wh-sec-head" };
const _hoisted_50 = { class: "muted mono" };
const _hoisted_51 = {
    key: 0,
    class: "wh-donut-body"
};
const _hoisted_52 = { class: "wh-conic-hole" };
const _hoisted_53 = { class: "wh-leg-col" };
const _hoisted_54 = {
    key: 1,
    class: "muted",
    style: { "padding": "28px", "text-align": "center", "font-size": "12px" }
};
const _hoisted_55 = { class: "panel wh-card" };
const _hoisted_56 = { class: "wh-sec-head" };
const _hoisted_57 = { class: "muted mono" };
const _hoisted_58 = {
    key: 0,
    class: "wh-donut-body"
};
const _hoisted_59 = { class: "wh-conic-hole" };
const _hoisted_60 = { class: "wh-leg-col" };
const _hoisted_61 = { class: "panel wh-card" };
const _hoisted_62 = { class: "wh-sec-head" };
const _hoisted_63 = { class: "muted mono" };
const _hoisted_64 = {
    key: 0,
    class: "wh-donut-body"
};
const _hoisted_65 = { class: "wh-conic-hole" };
const _hoisted_66 = { class: "wh-leg-col" };
const _hoisted_67 = { class: "panel wh-card" };
const _hoisted_68 = { class: "wh-sec-head" };
const _hoisted_69 = { class: "muted mono" };
const _hoisted_70 = {
    key: 0,
    class: "wh-cls-grid"
};
const _hoisted_71 = { class: "wh-cls-top" };
const _hoisted_72 = ["title"];
const _hoisted_73 = { class: "wh-hbar-track" };
const _hoisted_74 = {
    key: 1,
    class: "muted",
    style: { "padding": "28px", "text-align": "center", "font-size": "12px" }
};
const _hoisted_75 = { class: "filter-bar" };
const _hoisted_76 = { class: "seg-tabs" };
const _hoisted_77 = { class: "filter-right" };
const _hoisted_78 = ["value"];
const _hoisted_79 = { class: "search-box" };
const _hoisted_80 = { class: "wh-export-bar" };
const _hoisted_81 = {
    class: "muted",
    style: { "font-size": "12px" }
};
const _hoisted_82 = { style: { "color": "var(--text)" } };
const _hoisted_83 = { style: { "color": "#60a5fa" } };
const _hoisted_84 = { style: { "display": "flex", "gap": "8px", "align-items": "center" } };
const _hoisted_85 = ["disabled"];
const _hoisted_86 = { class: "table-wrap" };
const _hoisted_87 = { class: "data-table" };
const _hoisted_88 = ["checked"];
const _hoisted_89 = ["onUpdate:modelValue"];
const _hoisted_90 = { class: "task-title-cell" };
const _hoisted_91 = ["title"];
const _hoisted_92 = { class: "task-id-sub mono" };
const _hoisted_93 = ["title"];
const _hoisted_94 = { class: "mono muted" };
const _hoisted_95 = { class: "mono" };
const _hoisted_96 = {
    class: "muted",
    style: { "font-size": "12px" }
};
const _hoisted_97 = {
    class: "mono muted",
    style: { "font-size": "12px" }
};
const _hoisted_98 = { class: "col-sticky-right" };
const _hoisted_99 = { style: { "display": "flex", "gap": "6px", "align-items": "center" } };
const _hoisted_100 = ["onClick"];
const _hoisted_101 = ["disabled", "onClick"];
const _hoisted_102 = { key: 0 };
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
            { key: "time", label: "时段 / 光照" },
            { key: "weather", label: "天气" },
            { key: "scene", label: "道路场景" },
            { key: "traffic_sign", label: "交通标志" },
            { key: "objects", label: "交通参与者" },
            { key: "road_shape", label: "道路形态" },
            { key: "road_surface", label: "路面状况" },
            { key: "junction", label: "路口形态" },
            { key: "events", label: "交通事件" },
        ];
        const clipProjects = ref([]);
        const clipProject = ref("");
        const clipTotal = ref(0);
        const clipDimMap = ref({});
        const clipLoading = ref(false);
        const simCountry = ref("");
        const simStats = ref(null);
        const simLoading = ref(false);
        const assets = ref(null);
        const datasets = ref([]);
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
        function cleanFacets(list, limit = 6) {
            const arr = (list || [])
                .filter((x) => x.val && !/^[a-z_]+$/i.test(x.val) && x.val !== "无标识")
                .slice(0, limit);
            const max = Math.max(1, ...arr.map((x) => x.n));
            return arr.map((x) => ({ name: x.val, count: x.n, pct: Math.round((x.n / max) * 100) }));
        }
        const realClipProjects = computed(() => {
            const list = clipProjects.value || [];
            const filtered = list.filter((p) => !/^E2E_SI_/i.test(String(p.project || "")));
            return filtered.length ? filtered : list;
        });
        const clip9Cards = computed(() => CLIP_DIMS.map((d) => {
            const bars = cleanFacets(clipDimMap.value[d.key] || [], 6);
            const donut = makeConicDonut(bars.map((x) => ({ name: x.name, count: x.count })));
            return { ...d, bars, donut };
        }));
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
        const countries = computed(() => [...new Set(datasets.value.map((d) => d.country).filter(Boolean))]);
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
                const responses = await Promise.all(CLIP_DIMS.map((d) => fetch(`/api/clip-flow?dim=${d.key}${p}`).then((r) => r.json())));
                const first = responses[0] || {};
                clipProjects.value = first.projects || clipProjects.value;
                if (!clipProject.value)
                    clipProject.value = first.project || clipProjects.value[0]?.project || "";
                clipTotal.value = Number(first.total || 0);
                const next = {};
                CLIP_DIMS.forEach((d, idx) => {
                    next[d.key] = responses[idx]?.facets || [];
                });
                clipDimMap.value = next;
            }
            finally {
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
                const [dr, ar, mr, pr] = await Promise.all([
                    fetch("/api/delivery/datasets"),
                    fetch("/api/assets/distribution"),
                    fetch("/api/mining/projects"),
                    fetch("/api/mining/pools"),
                ]);
                const [dd, ad, md, pd] = await Promise.all([dr.json(), ar.json(), mr.json(), pr.json()]);
                datasets.value = dd.datasets || [];
                assets.value = ad;
                miningTotalFrames.value = Number(md.total_assets || 0);
                miningProjectCount.value = (md.projects || []).length;
                const pools = pd.pools || [];
                cleanPoolsCount.value = pools.length;
                cleanPoolsFrames.value = pools.reduce((s, p) => s + Number(p.frame_count || 0), 0);
                await Promise.all([loadClipDims(), loadSimStats()]);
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
            if (qt === "sim" || qt === "datasets" || qt === "clips" || qt === "real")
                tab.value = qt;
            load();
        });
        return (_ctx, _cache) => {
            return (openBlock(), createElementBlock("div", _hoisted_1, [
                createCommentVNode(" 统一顶栏：真实与仿真彻底分开，已移除 Tar 交付包 "),
                createBaseVNode("div", _hoisted_2, [
                    createBaseVNode("div", _hoisted_3, [
                        _cache[17] || (_cache[17] = createBaseVNode("h1", null, "数据仓库", -1)),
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
                            }, [
                                _cache[16] || (_cache[16] = createTextVNode(" 数据集管理 ", -1)),
                                createBaseVNode("small", null, toDisplayString(datasets.value.length), 1)
                            ], 2),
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
                            createVNode(_sfc_main$1, {
                                name: "refresh",
                                size: 14
                            }),
                            createBaseVNode("span", null, toDisplayString(loading.value ? "同步中…" : "刷新"), 1)
                        ], 8, _hoisted_6)
                    ])
                ]),
                (error.value)
                    ? (openBlock(), createElementBlock("div", _hoisted_7, [
                        createVNode(_sfc_main$1, {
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
                                _cache[18] || (_cache[18] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "原始采集总量", -1)),
                                createBaseVNode("strong", _hoisted_10, toDisplayString(fmtCompact(miningTotalFrames.value)), 1),
                                createBaseVNode("span", _hoisted_11, toDisplayString(miningProjectCount.value) + " 个区域项目", 1)
                            ]),
                            createBaseVNode("div", _hoisted_12, [
                                _cache[19] || (_cache[19] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "当前项目 Clip", -1)),
                                createBaseVNode("strong", _hoisted_13, toDisplayString(clipTotal.value.toLocaleString()), 1),
                                createBaseVNode("span", _hoisted_14, toDisplayString(clipProject.value || "—"), 1)
                            ]),
                            createBaseVNode("div", _hoisted_15, [
                                _cache[20] || (_cache[20] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "清洗池交付", -1)),
                                createBaseVNode("strong", _hoisted_16, toDisplayString(cleanPoolsFrames.value.toLocaleString()), 1),
                                createBaseVNode("span", _hoisted_17, toDisplayString(cleanPoolsCount.value) + " 个清洗池", 1)
                            ]),
                            createBaseVNode("div", _hoisted_18, [
                                _cache[21] || (_cache[21] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "已接入 Clip 项目", -1)),
                                createBaseVNode("strong", _hoisted_19, toDisplayString(clipProjects.value.length), 1),
                                _cache[22] || (_cache[22] = createBaseVNode("span", { class: "wh-kpi-sub" }, "9 维全量标签汇总", -1))
                            ])
                        ]),
                        createCommentVNode(" 简洁下拉筛选条 "),
                        createBaseVNode("div", _hoisted_20, [
                            _cache[23] || (_cache[23] = createBaseVNode("span", { class: "wh-strip-lbl" }, "项目 / 区域", -1)),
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
                            createBaseVNode("span", _hoisted_22, toDisplayString(clipLoading.value ? "同步中…" : `${clipTotal.value.toLocaleString()} 段 Clip`), 1)
                        ]),
                        createCommentVNode(" 3x3 Clip 9 维环形饼图 "),
                        createBaseVNode("div", _hoisted_23, [
                            (openBlock(true), createElementBlock(Fragment, null, renderList(clip9Cards.value, (card) => {
                                return (openBlock(), createElementBlock("section", {
                                    key: card.key,
                                    class: "panel wh-card"
                                }, [
                                    createBaseVNode("div", _hoisted_24, [
                                        createBaseVNode("strong", null, toDisplayString(card.label), 1),
                                        createBaseVNode("span", _hoisted_25, toDisplayString(card.bars.length ? card.bars.reduce((s, x) => s + x.count, 0).toLocaleString() : "0"), 1)
                                    ]),
                                    (card.bars.length)
                                        ? (openBlock(), createElementBlock("div", _hoisted_26, [
                                            createBaseVNode("div", {
                                                class: "wh-conic-lg",
                                                style: normalizeStyle({ background: card.donut.bg })
                                            }, [
                                                createBaseVNode("div", _hoisted_27, [
                                                    createBaseVNode("b", null, toDisplayString(card.donut.legend[0]?.pct ?? 0) + "%", 1),
                                                    createBaseVNode("span", null, toDisplayString(card.donut.legend[0]?.name || "—"), 1)
                                                ])
                                            ], 4),
                                            createBaseVNode("div", _hoisted_28, [
                                                (openBlock(true), createElementBlock(Fragment, null, renderList(card.donut.legend, (x) => {
                                                    return (openBlock(), createElementBlock("div", {
                                                        key: x.name,
                                                        class: "wh-leg-row"
                                                    }, [
                                                        createBaseVNode("i", {
                                                            style: normalizeStyle({ background: x.color })
                                                        }, null, 4),
                                                        createBaseVNode("span", {
                                                            title: x.name
                                                        }, toDisplayString(x.name), 9, _hoisted_29),
                                                        createBaseVNode("b", null, [
                                                            createTextVNode(toDisplayString(x.count.toLocaleString()) + " ", 1),
                                                            createBaseVNode("small", null, toDisplayString(x.pct) + "%", 1)
                                                        ])
                                                    ]));
                                                }), 128))
                                            ])
                                        ]))
                                        : (openBlock(), createElementBlock("div", _hoisted_30, "暂无标签"))
                                ]));
                            }), 128))
                        ])
                    ], 64))
                    : (tab.value === 'sim')
                        ? (openBlock(), createElementBlock(Fragment, { key: 2 }, [
                            createCommentVNode(" ==================== TAB 2: 仿真数据分布（TSR 具体标牌种类 + 配额 + 国家） ==================== "),
                            createBaseVNode("div", _hoisted_31, [
                                createBaseVNode("div", _hoisted_32, [
                                    _cache[24] || (_cache[24] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "仿真数据集", -1)),
                                    createBaseVNode("strong", _hoisted_33, toDisplayString((simStats.value?.total_jobs || 0).toLocaleString()), 1),
                                    createBaseVNode("span", _hoisted_34, toDisplayString(simCountry.value || "全部国家"), 1)
                                ]),
                                createBaseVNode("div", _hoisted_35, [
                                    _cache[25] || (_cache[25] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "仿真总帧数", -1)),
                                    createBaseVNode("strong", _hoisted_36, toDisplayString((simStats.value?.total_frames || 0).toLocaleString()), 1),
                                    _cache[26] || (_cache[26] = createBaseVNode("span", { class: "wh-kpi-sub" }, "TSR / OBJ / GND", -1))
                                ]),
                                createBaseVNode("div", _hoisted_37, [
                                    _cache[27] || (_cache[27] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "仿真目标总数", -1)),
                                    createBaseVNode("strong", _hoisted_38, toDisplayString((simStats.value?.total_targets || 0).toLocaleString()), 1),
                                    createBaseVNode("span", _hoisted_39, toDisplayString((simStats.value?.tsr_classes || []).length) + " 种 TSR 标牌", 1)
                                ]),
                                createBaseVNode("div", _hoisted_40, [
                                    _cache[28] || (_cache[28] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "配额达成率", -1)),
                                    createBaseVNode("strong", _hoisted_41, toDisplayString(simQuotaRate.value), 1),
                                    createBaseVNode("span", _hoisted_42, " 实产 " + toDisplayString((simStats.value?.targets_actual || 0).toLocaleString()) + " / 计划 " + toDisplayString((simStats.value?.targets_planned || 0).toLocaleString()), 1)
                                ])
                            ]),
                            createCommentVNode(" 按国家下拉筛选条 "),
                            createBaseVNode("div", _hoisted_43, [
                                _cache[29] || (_cache[29] = createBaseVNode("span", { class: "wh-strip-lbl" }, "国家 / 区域", -1)),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[5] || (_cache[5] = ($event) => ((simCountry).value = $event)),
                                    class: "wh-select",
                                    onChange: loadSimStats
                                }, [
                                    createBaseVNode("option", _hoisted_44, "全部国家 (" + toDisplayString((simStats.value?.countries || []).length) + ")", 1),
                                    (openBlock(true), createElementBlock(Fragment, null, renderList((simStats.value?.countries || []), (c) => {
                                        return (openBlock(), createElementBlock("option", {
                                            key: c.name,
                                            value: c.name
                                        }, toDisplayString(c.name) + "（" + toDisplayString(c.jobs) + " 个数据集 · " + toDisplayString(c.targets) + " 目标） ", 9, _hoisted_45));
                                    }), 128))
                                ], 544), [
                                    [vModelSelect, simCountry.value]
                                ]),
                                createBaseVNode("span", _hoisted_46, toDisplayString(simLoading.value ? "汇总中…" : `${(simStats.value?.total_jobs || 0)} 个仿真数据集`), 1)
                            ]),
                            createCommentVNode(" 3 张仿真核心环形饼图 "),
                            createBaseVNode("div", _hoisted_47, [
                                createBaseVNode("section", _hoisted_48, [
                                    createBaseVNode("div", _hoisted_49, [
                                        _cache[30] || (_cache[30] = createBaseVNode("strong", null, "TSR 标牌大类分布", -1)),
                                        createBaseVNode("span", _hoisted_50, toDisplayString(simTsrCatDonut.value.total.toLocaleString()), 1)
                                    ]),
                                    (simTsrCatDonut.value.legend.length)
                                        ? (openBlock(), createElementBlock("div", _hoisted_51, [
                                            createBaseVNode("div", {
                                                class: "wh-conic-lg",
                                                style: normalizeStyle({ background: simTsrCatDonut.value.bg })
                                            }, [
                                                createBaseVNode("div", _hoisted_52, [
                                                    createBaseVNode("b", null, toDisplayString(simTsrCatDonut.value.legend[0]?.pct ?? 0) + "%", 1),
                                                    createBaseVNode("span", null, toDisplayString(simTsrCatDonut.value.legend[0]?.name || "—"), 1)
                                                ])
                                            ], 4),
                                            createBaseVNode("div", _hoisted_53, [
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
                                        : (openBlock(), createElementBlock("div", _hoisted_54, "暂无配额记录"))
                                ]),
                                createBaseVNode("section", _hoisted_55, [
                                    createBaseVNode("div", _hoisted_56, [
                                        _cache[31] || (_cache[31] = createBaseVNode("strong", null, "仿真国家产出分布", -1)),
                                        createBaseVNode("span", _hoisted_57, toDisplayString((simStats.value?.countries || []).length) + " 国", 1)
                                    ]),
                                    (simCountryDonut.value.legend.length)
                                        ? (openBlock(), createElementBlock("div", _hoisted_58, [
                                            createBaseVNode("div", {
                                                class: "wh-conic-lg",
                                                style: normalizeStyle({ background: simCountryDonut.value.bg })
                                            }, [
                                                createBaseVNode("div", _hoisted_59, [
                                                    createBaseVNode("b", null, toDisplayString(simCountryDonut.value.legend[0]?.pct ?? 0) + "%", 1),
                                                    createBaseVNode("span", null, toDisplayString(simCountryDonut.value.legend[0]?.name || "—"), 1)
                                                ])
                                            ], 4),
                                            createBaseVNode("div", _hoisted_60, [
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
                                createBaseVNode("section", _hoisted_61, [
                                    createBaseVNode("div", _hoisted_62, [
                                        _cache[32] || (_cache[32] = createBaseVNode("strong", null, "OBJ 障碍物资产类别", -1)),
                                        createBaseVNode("span", _hoisted_63, toDisplayString(assets.value?.obj?.total || 0) + " 个", 1)
                                    ]),
                                    (objClassDonut.value.legend.length)
                                        ? (openBlock(), createElementBlock("div", _hoisted_64, [
                                            createBaseVNode("div", {
                                                class: "wh-conic-lg",
                                                style: normalizeStyle({ background: objClassDonut.value.bg })
                                            }, [
                                                createBaseVNode("div", _hoisted_65, [
                                                    createBaseVNode("b", null, toDisplayString(objClassDonut.value.legend[0]?.pct ?? 0) + "%", 1),
                                                    createBaseVNode("span", null, toDisplayString(objClassDonut.value.legend[0]?.name || "—"), 1)
                                                ])
                                            ], 4),
                                            createBaseVNode("div", _hoisted_66, [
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
                            createBaseVNode("section", _hoisted_67, [
                                createBaseVNode("div", _hoisted_68, [
                                    _cache[33] || (_cache[33] = createBaseVNode("strong", null, "TSR 具体标牌种类配额产出（Top 24）", -1)),
                                    createBaseVNode("span", _hoisted_69, "共 " + toDisplayString((simStats.value?.tsr_classes || []).length) + " 种标牌", 1)
                                ]),
                                (simTsrClasses.value.length)
                                    ? (openBlock(), createElementBlock("div", _hoisted_70, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(simTsrClasses.value, (c) => {
                                            return (openBlock(), createElementBlock("div", {
                                                key: c.name,
                                                class: "wh-cls-item"
                                            }, [
                                                createBaseVNode("div", _hoisted_71, [
                                                    createBaseVNode("span", {
                                                        class: "mono",
                                                        title: c.name
                                                    }, toDisplayString(c.name), 9, _hoisted_72),
                                                    createBaseVNode("b", null, toDisplayString(c.count.toLocaleString()), 1)
                                                ]),
                                                createBaseVNode("div", _hoisted_73, [
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ width: c.pct + '%' })
                                                    }, null, 4)
                                                ])
                                            ]));
                                        }), 128))
                                    ]))
                                    : (openBlock(), createElementBlock("div", _hoisted_74, "当前筛选下暂无 TSR 种类配额记录"))
                            ])
                        ], 64))
                        : (tab.value === 'datasets')
                            ? (openBlock(), createElementBlock(Fragment, { key: 3 }, [
                                createCommentVNode(" ==================== TAB 3: 数据集管理（与任务中心 100% 统一） ==================== "),
                                createBaseVNode("div", _hoisted_75, [
                                    createBaseVNode("div", _hoisted_76, [
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: moduleFilter.value === 'ALL' }),
                                            onClick: _cache[6] || (_cache[6] = ($event) => (moduleFilter.value = 'ALL'))
                                        }, [
                                            _cache[34] || (_cache[34] = createTextVNode(" 全部 ", -1)),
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
                                    createBaseVNode("div", _hoisted_77, [
                                        withDirectives(createBaseVNode("select", {
                                            "onUpdate:modelValue": _cache[10] || (_cache[10] = ($event) => ((country).value = $event))
                                        }, [
                                            _cache[35] || (_cache[35] = createBaseVNode("option", { value: "" }, "国家：全部", -1)),
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(countries.value, (c) => {
                                                return (openBlock(), createElementBlock("option", {
                                                    key: c,
                                                    value: c
                                                }, toDisplayString(c), 9, _hoisted_78));
                                            }), 128))
                                        ], 512), [
                                            [vModelSelect, country.value]
                                        ]),
                                        withDirectives(createBaseVNode("select", {
                                            "onUpdate:modelValue": _cache[11] || (_cache[11] = ($event) => ((quality).value = $event))
                                        }, [...(_cache[36] || (_cache[36] = [
                                                createStaticVNode("<option value=\"\">质量：全部</option><option value=\"passed\">质检通过</option><option value=\"pending_review\">待复核</option><option value=\"failed\">未通过</option><option value=\"unchecked\">未检查</option>", 5)
                                            ]))], 512), [
                                            [vModelSelect, quality.value]
                                        ]),
                                        createBaseVNode("div", _hoisted_79, [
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
                                createBaseVNode("div", _hoisted_80, [
                                    createBaseVNode("span", _hoisted_81, [
                                        _cache[39] || (_cache[39] = createTextVNode(" 已筛选 ", -1)),
                                        createBaseVNode("b", _hoisted_82, toDisplayString(datasetsFiltered.value.length), 1),
                                        _cache[40] || (_cache[40] = createTextVNode(" 个数据集 ", -1)),
                                        (selectedJobList.value.length)
                                            ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                                _cache[37] || (_cache[37] = createTextVNode(" · 已勾选 ", -1)),
                                                createBaseVNode("b", _hoisted_83, toDisplayString(selectedJobList.value.length), 1),
                                                _cache[38] || (_cache[38] = createTextVNode(" 个", -1))
                                            ], 64))
                                            : createCommentVNode("v-if", true)
                                    ]),
                                    createBaseVNode("div", _hoisted_84, [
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
                                        }, toDisplayString(exporting.value ? "导出中…" : `批量导出选中 (${selectedJobList.value.length})`), 9, _hoisted_85)
                                    ])
                                ]),
                                createBaseVNode("div", _hoisted_86, [
                                    createBaseVNode("table", _hoisted_87, [
                                        _cache[52] || (_cache[52] = createBaseVNode("colgroup", null, [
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
                                                    }, null, 40, _hoisted_88)
                                                ]),
                                                _cache[41] || (_cache[41] = createBaseVNode("th", null, "数据集 / 任务 ID", -1)),
                                                _cache[42] || (_cache[42] = createBaseVNode("th", null, "模块", -1)),
                                                _cache[43] || (_cache[43] = createBaseVNode("th", null, "国家", -1)),
                                                _cache[44] || (_cache[44] = createBaseVNode("th", null, "版本", -1)),
                                                _cache[45] || (_cache[45] = createBaseVNode("th", null, "帧数", -1)),
                                                _cache[46] || (_cache[46] = createBaseVNode("th", null, "标注状态", -1)),
                                                _cache[47] || (_cache[47] = createBaseVNode("th", null, "质量状态", -1)),
                                                _cache[48] || (_cache[48] = createBaseVNode("th", null, "创建时间", -1)),
                                                _cache[49] || (_cache[49] = createBaseVNode("th", { class: "col-sticky-right" }, "操作", -1))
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
                                                        }, null, 8, _hoisted_89), [
                                                            [vModelCheckbox, selectedJobs.value[d.job]]
                                                        ])
                                                    ]),
                                                    createBaseVNode("td", null, [
                                                        createBaseVNode("div", _hoisted_90, [
                                                            createBaseVNode("strong", {
                                                                title: d.dataset || d.job
                                                            }, toDisplayString(d.dataset || d.job), 9, _hoisted_91),
                                                            createBaseVNode("div", _hoisted_92, [
                                                                createBaseVNode("span", {
                                                                    title: d.job
                                                                }, toDisplayString(d.job), 9, _hoisted_93)
                                                            ])
                                                        ])
                                                    ]),
                                                    createBaseVNode("td", null, [
                                                        createBaseVNode("span", {
                                                            class: normalizeClass(["mod-badge", String(d.module || 'tsr').toLowerCase()])
                                                        }, toDisplayString(String(d.module || "TSR").toUpperCase()), 3)
                                                    ]),
                                                    createBaseVNode("td", null, toDisplayString(d.country || "—"), 1),
                                                    createBaseVNode("td", _hoisted_94, toDisplayString(d.version || "—"), 1),
                                                    createBaseVNode("td", _hoisted_95, toDisplayString(Number(d.frames || 0).toLocaleString()), 1),
                                                    createBaseVNode("td", null, [
                                                        createBaseVNode("span", _hoisted_96, toDisplayString(annLabel(d.annotation_status)), 1)
                                                    ]),
                                                    createBaseVNode("td", null, [
                                                        createBaseVNode("span", {
                                                            class: normalizeClass(["status-pill", qualityClass(d.quality_status)])
                                                        }, [
                                                            _cache[50] || (_cache[50] = createBaseVNode("i", { class: "status-dot" }, null, -1)),
                                                            createTextVNode(" " + toDisplayString(qualityLabel(d.quality_status)), 1)
                                                        ], 2)
                                                    ]),
                                                    createBaseVNode("td", _hoisted_97, toDisplayString(fmtTime(d.created)), 1),
                                                    createBaseVNode("td", _hoisted_98, [
                                                        createBaseVNode("div", _hoisted_99, [
                                                            createBaseVNode("button", {
                                                                type: "button",
                                                                class: "btn sm secondary",
                                                                onClick: ($event) => (unref(router).push(`/results/${encodeURIComponent(d.job)}`))
                                                            }, "查看", 8, _hoisted_100),
                                                            createBaseVNode("button", {
                                                                type: "button",
                                                                class: "btn sm",
                                                                disabled: exporting.value,
                                                                onClick: ($event) => (exportDatasets([d]))
                                                            }, "导出", 8, _hoisted_101)
                                                        ])
                                                    ])
                                                ]));
                                            }), 128)),
                                            (!datasetsFiltered.value.length)
                                                ? (openBlock(), createElementBlock("tr", _hoisted_102, [...(_cache[51] || (_cache[51] = [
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
                            : (openBlock(), createElementBlock(Fragment, { key: 4 }, [
                                createCommentVNode(" ==================== TAB 4: Clip 分布与判定 ==================== "),
                                createVNode(_sfc_main$2)
                            ], 64))
            ]));
        };
    }
});

export { _sfc_main as default };
