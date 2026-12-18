import { d as defineComponent, u as useUiStore, B as useTasksStore, q as ref, w as watch, o as onMounted, c as createElementBlock, e as createBaseVNode, t as toDisplayString, g as createVNode, F as Fragment, n as normalizeClass, f as createTextVNode, h as withDirectives, j as vModelText, b as createCommentVNode, r as renderList, l as withCtx, m as _sfc_main$1, s as computed, y as useRoute, C as resolveComponent, z as openBlock, _ as _sfc_main$2, p as withModifiers, A as normalizeStyle, D as unref } from './index-Bleydxp4.js';

const _hoisted_1 = { class: "page" };
const _hoisted_2 = { class: "page-head" };
const _hoisted_3 = { class: "head-actions" };
const _hoisted_4 = {
    key: 0,
    class: "panel muted"
};
const _hoisted_5 = {
    key: 1,
    class: "alert-box danger"
};
const _hoisted_6 = { class: "stat-row" };
const _hoisted_7 = { class: "stat-card" };
const _hoisted_8 = { class: "stat-card warn" };
const _hoisted_9 = { class: "stat-card green" };
const _hoisted_10 = { class: "stat-card blue" };
const _hoisted_11 = { class: "filters" };
const _hoisted_12 = { class: "tabs" };
const _hoisted_13 = {
    key: 0,
    class: "filter-right"
};
const _hoisted_14 = { class: "search-box" };
const _hoisted_15 = {
    key: 0,
    class: "wb-layout"
};
const _hoisted_16 = { class: "wb-main" };
const _hoisted_17 = { class: "panel" };
const _hoisted_18 = { class: "panel-head-row" };
const _hoisted_19 = { style: { "display": "flex", "gap": "6px", "flex-wrap": "wrap" } };
const _hoisted_20 = ["onClick"];
const _hoisted_21 = { class: "path-row" };
const _hoisted_22 = ["disabled"];
const _hoisted_23 = { class: "panel" };
const _hoisted_24 = { class: "panel-head-row" };
const _hoisted_25 = { class: "tabs" };
const _hoisted_26 = ["onClick"];
const _hoisted_27 = { style: { "display": "flex", "align-items": "center", "gap": "8px" } };
const _hoisted_28 = {
    class: "quota-table-wrap",
    style: { "max-height": "360px" }
};
const _hoisted_29 = { class: "quota-table" };
const _hoisted_30 = ["onClick"];
const _hoisted_31 = ["checked", "onClick"];
const _hoisted_32 = { class: "mono" };
const _hoisted_33 = { class: "mono" };
const _hoisted_34 = { class: "wb-rail" };
const _hoisted_35 = { class: "panel" };
const _hoisted_36 = {
    class: "kv-grid",
    style: { "margin-bottom": "12px" }
};
const _hoisted_37 = { class: "kv-item" };
const _hoisted_38 = { class: "kv-item" };
const _hoisted_39 = { class: "mono" };
const _hoisted_40 = { class: "kv-item wide" };
const _hoisted_41 = { class: "mono break" };
const _hoisted_42 = ["disabled"];
const _hoisted_43 = {
    key: 0,
    class: "muted mono",
    style: { "margin-top": "10px" }
};
const _hoisted_44 = {
    key: 1,
    style: { "margin-top": "8px", "display": "flex", "flex-direction": "column", "gap": "4px", "max-height": "220px", "overflow-y": "auto" }
};
const _hoisted_45 = { class: "table-wrap" };
const _hoisted_46 = { class: "data-table" };
const _hoisted_47 = { class: "mono muted" };
const _hoisted_48 = { class: "mono" };
const _hoisted_49 = { class: "badge info mono" };
const _hoisted_50 = { class: "num" };
const _hoisted_51 = { style: { "display": "flex", "align-items": "center", "gap": "6px" } };
const _hoisted_52 = ["title"];
const _hoisted_53 = ["onClick"];
const _hoisted_54 = { key: 0 };
const _hoisted_55 = { class: "table-wrap" };
const _hoisted_56 = { class: "data-table" };
const _hoisted_57 = { class: "task-title-cell" };
const _hoisted_58 = ["title"];
const _hoisted_59 = ["title"];
const _hoisted_60 = { class: "num" };
const _hoisted_61 = { class: "num" };
const _hoisted_62 = { class: "mono" };
const _hoisted_63 = { class: "mono muted" };
const _hoisted_64 = { class: "col-sticky-right" };
const _hoisted_65 = { class: "row-actions" };
const _hoisted_66 = ["onClick"];
const _hoisted_67 = ["onClick"];
const _hoisted_68 = { key: 0 };
const _hoisted_69 = { class: "pager" };
const _hoisted_70 = { class: "pager-btns" };
const _hoisted_71 = ["disabled"];
const _hoisted_72 = ["disabled"];
const _hoisted_73 = {
    key: 0,
    class: "panel muted"
};
const _hoisted_74 = {
    key: 1,
    class: "alert-box danger"
};
const _hoisted_75 = {
    class: "panel",
    style: { "padding": "0", "overflow": "hidden" }
};
const _hoisted_76 = { class: "quota-table" };
const _hoisted_77 = { class: "mono muted" };
const _hoisted_78 = { class: "panel" };
const _hoisted_79 = { class: "path-row" };
const _hoisted_80 = ["disabled"];
const _hoisted_81 = { class: "panel" };
const _hoisted_82 = { style: { "display": "flex", "flex-direction": "column", "gap": "8px" } };
const _hoisted_83 = ["disabled", "onClick"];
const _hoisted_84 = { style: { "display": "flex", "justify-content": "space-between", "width": "100%", "align-items": "center" } };
const _hoisted_85 = {
    key: 0,
    class: "badge danger"
};
const _hoisted_86 = {
    key: 1,
    class: "badge neutral mono"
};
const _hoisted_87 = {
    key: 0,
    class: "alert-box danger"
};
const _hoisted_88 = {
    key: 1,
    class: "check-card"
};
const _hoisted_89 = { class: "check-head" };
const _hoisted_90 = { class: "check-ok" };
const _hoisted_91 = { class: "badge info mono" };
const _hoisted_92 = { style: { "display": "flex", "align-items": "center", "gap": "6px" } };
const _hoisted_93 = {
    class: "mono break",
    style: { "font-size": "12px" }
};
const _hoisted_94 = ["disabled"];
const _hoisted_95 = { style: { "display": "flex", "gap": "6px", "flex-wrap": "wrap" } };
const _hoisted_96 = ["onClick"];
const _hoisted_97 = {
    key: 0,
    class: "muted"
};
const _hoisted_98 = {
    key: 1,
    class: "alert-box danger"
};
const _hoisted_99 = {
    key: 2,
    class: "obj-target-list"
};
const _hoisted_100 = ["onClick"];
const _hoisted_101 = { class: "mono" };
const pageSize = 15;
const _sfc_main = defineComponent({
    __name: 'DeliveryView',
    setup(__props) {
        const route = useRoute();
        const ui = useUiStore();
        const tasksStore = useTasksStore();
        const datasets = ref([]);
        const records = ref([]);
        const loading = ref(true);
        const error = ref("");
        const activeTab = ref("ALL");
        const query = ref("");
        const page = ref(1);
        const precheckJob = ref("");
        const precheckLoading = ref(false);
        const precheckResult = ref(null);
        const precheckError = ref("");
        const exportJob = ref("");
        const exportDatasetRow = ref(null);
        const exportMode = ref("preview");
        const exporting = ref(false);
        const exportError = ref("");
        const exportResult = ref(null);
        const delivPresets = ref([
            { label: "/data/delivery", path: "/data/delivery" },
            { label: "网盘 V:\\", path: "V:\\" },
            { label: "网盘 W:\\", path: "W:\\" },
        ]);
        const delivPath = ref(localStorage.getItem("psim.delivery.path") || "/data/delivery");
        const delivCheckMsg = ref("");
        const delivWritable = ref(null);
        const delivChecking = ref(false);
        const delivModFilter = ref("OBJ");
        const delivTaskQuery = ref("");
        const pickedJobs = ref({});
        const batchExporting = ref(false);
        const batchResults = ref([]);
        const batchSummary = ref("");
        const browseOpen = ref(false);
        const browseLoading = ref(false);
        const browseCur = ref("");
        const browseParent = ref("");
        const browseRoots = ref([]);
        const browseDirs = ref([]);
        const browseError = ref("");
        const EXPORT_MODES = [
            { key: "preview", title: "预览包 (preview)", tag: "图片 + manifest" },
            { key: "prelabel", title: "预标注包 (prelabel)", tag: "图片 + JSON + XML" },
            { key: "qc", title: "质检通过包 (qc)", tag: "QC ≥ 90%" },
            { key: "formal", title: "正式训练包 (formal)", tag: "training_eligible" },
        ];
        const counts = computed(() => {
            const c = { ALL: datasets.value.length, pending: 0, complete: 0, restricted: 0 };
            for (const d of datasets.value) {
                if (d.quality_status === "pending_review")
                    c.pending++;
                if (d.annotation_status === "complete")
                    c.complete++;
                if (d.training_eligible !== true)
                    c.restricted++;
            }
            return c;
        });
        const filtered = computed(() => {
            const q = query.value.trim().toLowerCase();
            return datasets.value.filter((d) => {
                if (activeTab.value === "pending" && d.quality_status !== "pending_review")
                    return false;
                if (activeTab.value === "complete" && d.annotation_status !== "complete")
                    return false;
                if (activeTab.value === "restricted" && d.training_eligible === true)
                    return false;
                if (!q)
                    return true;
                return `${d.job} ${d.dataset || ""} ${d.country || ""} ${d.source || ""}`.toLowerCase().includes(q);
            });
        });
        const pageCount = computed(() => Math.max(1, Math.ceil(filtered.value.length / pageSize)));
        const paged = computed(() => {
            const start = (page.value - 1) * pageSize;
            return filtered.value.slice(start, start + pageSize);
        });
        const exportableTasks = computed(() => {
            const q = delivTaskQuery.value.trim().toLowerCase();
            return tasksStore.tasks
                .filter((t) => {
                if (t.module !== delivModFilter.value)
                    return false;
                if (!q)
                    return true;
                return `${t.job} ${t.displayName} ${t.source}`.toLowerCase().includes(q);
            })
                .slice(0, 120);
        });
        const pickedJobList = computed(() => Object.keys(pickedJobs.value).filter((k) => pickedJobs.value[k]));
        watch([activeTab, query], () => {
            page.value = 1;
        });
        watch(delivPath, (path) => {
            delivCheckMsg.value = "";
            delivWritable.value = null;
            localStorage.setItem("psim.delivery.path", path);
        });
        function stateCn(s) {
            return {
                complete: "完整匹配",
                partial: "部分匹配",
                prelabel_only: "仅预标注",
                unknown: "未知",
                passed: "通过",
                pending_review: "待复核",
                unchecked: "未检查",
                failed: "未通过",
            }[s || ""] || s || "未知";
        }
        function pct(v) {
            return v == null ? "—" : `${(Number(v) * 100).toFixed(1)}%`;
        }
        async function loadRecords() {
            try {
                const r = await fetch("/api/delivery/export_records", { cache: "no-store" });
                if (r.ok)
                    records.value = (await r.json()).records || [];
            }
            catch { }
        }
        async function checkDelivPath() {
            const p = delivPath.value.trim();
            if (!p)
                return;
            delivChecking.value = true;
            delivCheckMsg.value = "";
            delivWritable.value = null;
            try {
                const r = await fetch(`/api/delivery/check?path=${encodeURIComponent(p)}`, { cache: "no-store" });
                const d = await r.json();
                if (p !== delivPath.value.trim())
                    return;
                if (!r.ok || !d.ok)
                    throw new Error(d.error || "不可写");
                delivWritable.value = Boolean(d.writable);
                delivCheckMsg.value = d.writable
                    ? `可写 · 剩余 ${d.free_gb} GB / ${d.total_gb} GB`
                    : d.error || "目录不可写";
            }
            catch (e) {
                delivWritable.value = false;
                delivCheckMsg.value = String(e.message || e);
            }
            finally {
                delivChecking.value = false;
            }
        }
        async function openBrowser(targetPath = "") {
            browseOpen.value = true;
            browseLoading.value = true;
            browseError.value = "";
            try {
                const r = await fetch(`/api/delivery/browse?path=${encodeURIComponent(targetPath)}`, { cache: "no-store" });
                const d = await r.json();
                if (!r.ok || !d.ok)
                    throw new Error(d.error || "读取目录失败");
                browseCur.value = d.win || d.path || "";
                browseParent.value = d.parent || "";
                browseRoots.value = d.roots || [];
                browseDirs.value = d.dirs || [];
            }
            catch (e) {
                browseError.value = String(e.message || e);
            }
            finally {
                browseLoading.value = false;
            }
        }
        function confirmBrowsePick() {
            if (browseCur.value) {
                delivPath.value = browseCur.value;
                checkDelivPath();
            }
            browseOpen.value = false;
        }
        function toggleAllDelivTasks(on) {
            if (!on) {
                pickedJobs.value = {};
                return;
            }
            const next = { ...pickedJobs.value };
            for (const t of exportableTasks.value)
                next[t.job] = true;
            pickedJobs.value = next;
        }
        async function runBatchDeliveryExport() {
            const jobs = pickedJobList.value;
            if (!jobs.length) {
                ui.toast("请先勾选要导出的任务", "warn");
                return;
            }
            if (!delivPath.value.trim()) {
                ui.toast("请填写交付目标目录", "warn");
                return;
            }
            batchExporting.value = true;
            batchResults.value = [];
            batchSummary.value = "";
            try {
                const r = await fetch("/api/delivery/export", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        modules: [delivModFilter.value.toLowerCase()],
                        path: delivPath.value.trim(),
                        jobs,
                    }),
                });
                const d = await r.json();
                batchResults.value = d.results || [];
                batchSummary.value = `完成 ${d.succeeded}/${d.total} → ${d.win || d.path}`;
                if (!r.ok || !d.ok) {
                    batchSummary.value = d.error || `部分任务导出失败，完成 ${d.succeeded || 0}/${d.total || jobs.length}`;
                    ui.toast(batchSummary.value, "error");
                }
                else {
                    ui.toast(`导出完成：${d.succeeded}/${d.total}`, "success");
                }
            }
            catch (e) {
                batchSummary.value = String(e.message || e);
                ui.toast(batchSummary.value, "error");
            }
            finally {
                batchExporting.value = false;
            }
        }
        async function runPrecheck(jobId) {
            precheckJob.value = jobId;
            precheckLoading.value = true;
            precheckResult.value = null;
            precheckError.value = "";
            try {
                const r = await fetch(`/api/delivery/precheck?job=${encodeURIComponent(jobId)}`, { cache: "no-store" });
                const d = await r.json();
                if (!r.ok || !d.ok)
                    throw new Error(d.error || `HTTP ${r.status}`);
                precheckResult.value = d;
            }
            catch (e) {
                precheckError.value = String(e.message || e);
            }
            finally {
                precheckLoading.value = false;
            }
        }
        function openExportDrawer(row) {
            exportDatasetRow.value = row;
            exportJob.value = row.job;
            exportMode.value = row.training_eligible === true ? "formal" : "prelabel";
            exportError.value = "";
            exportResult.value = null;
        }
        async function runExport() {
            if (!exportJob.value || exporting.value)
                return;
            exporting.value = true;
            exportError.value = "";
            exportResult.value = null;
            try {
                if (exportMode.value === "formal") {
                    const checkResponse = await fetch(`/api/delivery/precheck?job=${encodeURIComponent(exportJob.value)}`, { cache: "no-store" });
                    const check = await checkResponse.json();
                    if (!checkResponse.ok || !check.ok)
                        throw new Error(check.error || "交付预检失败");
                    if (!check.pass) {
                        const failed = (check.checks || []).filter((item) => item.status === "FAIL").map((item) => item.name).join("、");
                        throw new Error(`交付预检未通过${failed ? `：${failed}` : ""}，请查看交付预检详情`);
                    }
                }
                const r = await fetch("/api/delivery/export_package", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ job: exportJob.value, mode: exportMode.value, target_path: delivPath.value.trim() }),
                });
                const d = await r.json();
                if (!r.ok || !d.ok)
                    throw new Error(d.error || `导出失败 (HTTP ${r.status})`);
                exportResult.value = d;
                ui.toast(`交付包已生成 (${d.file_count} 文件)`, "success");
                loadRecords();
            }
            catch (e) {
                exportError.value = String(e.message || e);
            }
            finally {
                exporting.value = false;
            }
        }
        onMounted(async () => {
            try {
                const [r, pr] = await Promise.all([
                    fetch("/api/delivery/datasets", { cache: "no-store" }),
                    fetch("/api/delivery/presets", { cache: "no-store" }).catch(() => null),
                    loadRecords(),
                    tasksStore.initialized ? Promise.resolve() : tasksStore.fetchAll(true),
                ]);
                const d = await r.json();
                if (!r.ok || !d.ok)
                    throw new Error(d.error || "数据集列表不可读");
                datasets.value = d.datasets || [];
                if (pr && pr.ok) {
                    const pd = await pr.json();
                    if (Array.isArray(pd.presets) && pd.presets.length)
                        delivPresets.value = pd.presets;
                }
                const qJob = String(route.query.job || "");
                if (qJob) {
                    query.value = qJob;
                    const found = datasets.value.find((x) => x.job === qJob);
                    if (found)
                        runPrecheck(found.job);
                }
            }
            catch (e) {
                error.value = String(e.message || e);
            }
            finally {
                loading.value = false;
            }
        });
        return (_ctx, _cache) => {
            const _component_router_link = resolveComponent("router-link");
            return (openBlock(), createElementBlock("div", _hoisted_1, [
                createBaseVNode("div", _hoisted_2, [
                    _cache[27] || (_cache[27] = createBaseVNode("h1", null, "数据交付", -1)),
                    createBaseVNode("div", _hoisted_3, [
                        createBaseVNode("button", {
                            type: "button",
                            class: "btn secondary",
                            onClick: _cache[0] || (_cache[0] = ($event) => (activeTab.value = 'batch_export'))
                        }, " OBJ / TSR / GND 批量导出 "),
                        createBaseVNode("button", {
                            type: "button",
                            class: "btn ghost",
                            onClick: _cache[1] || (_cache[1] = ($event) => { activeTab.value = 'records'; loadRecords(); })
                        }, " 导出记录 (" + toDisplayString(records.value.length) + ") ", 1)
                    ])
                ]),
                (loading.value)
                    ? (openBlock(), createElementBlock("div", _hoisted_4, "加载中…"))
                    : (error.value)
                        ? (openBlock(), createElementBlock("div", _hoisted_5, [
                            createVNode(_sfc_main$2, {
                                name: "alert",
                                size: 16
                            }),
                            createBaseVNode("span", null, toDisplayString(error.value), 1)
                        ]))
                        : (openBlock(), createElementBlock(Fragment, { key: 2 }, [
                            createBaseVNode("div", _hoisted_6, [
                                createBaseVNode("div", _hoisted_7, [
                                    _cache[28] || (_cache[28] = createBaseVNode("span", null, "数据集", -1)),
                                    createBaseVNode("b", null, toDisplayString(counts.value.ALL), 1)
                                ]),
                                createBaseVNode("div", _hoisted_8, [
                                    _cache[29] || (_cache[29] = createBaseVNode("span", null, "待复核", -1)),
                                    createBaseVNode("b", null, toDisplayString(counts.value.pending), 1)
                                ]),
                                createBaseVNode("div", _hoisted_9, [
                                    _cache[30] || (_cache[30] = createBaseVNode("span", null, "XML 完整", -1)),
                                    createBaseVNode("b", null, toDisplayString(counts.value.complete), 1)
                                ]),
                                createBaseVNode("div", _hoisted_10, [
                                    _cache[31] || (_cache[31] = createBaseVNode("span", null, "导出记录", -1)),
                                    createBaseVNode("b", null, toDisplayString(records.value.length), 1)
                                ])
                            ]),
                            createBaseVNode("div", _hoisted_11, [
                                createBaseVNode("div", _hoisted_12, [
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: normalizeClass({ active: activeTab.value === 'ALL' }),
                                        onClick: _cache[2] || (_cache[2] = ($event) => (activeTab.value = 'ALL'))
                                    }, [
                                        _cache[32] || (_cache[32] = createTextVNode(" 全部 ", -1)),
                                        createBaseVNode("small", null, toDisplayString(counts.value.ALL), 1)
                                    ], 2),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: normalizeClass({ active: activeTab.value === 'pending' }),
                                        onClick: _cache[3] || (_cache[3] = ($event) => (activeTab.value = 'pending'))
                                    }, [
                                        _cache[33] || (_cache[33] = createTextVNode(" 待复核 ", -1)),
                                        createBaseVNode("small", null, toDisplayString(counts.value.pending), 1)
                                    ], 2),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: normalizeClass({ active: activeTab.value === 'complete' }),
                                        onClick: _cache[4] || (_cache[4] = ($event) => (activeTab.value = 'complete'))
                                    }, [
                                        _cache[34] || (_cache[34] = createTextVNode(" 完整匹配 ", -1)),
                                        createBaseVNode("small", null, toDisplayString(counts.value.complete), 1)
                                    ], 2),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: normalizeClass({ active: activeTab.value === 'restricted' }),
                                        onClick: _cache[5] || (_cache[5] = ($event) => (activeTab.value = 'restricted'))
                                    }, [
                                        _cache[35] || (_cache[35] = createTextVNode(" 训练受限 ", -1)),
                                        createBaseVNode("small", null, toDisplayString(counts.value.restricted), 1)
                                    ], 2),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: normalizeClass({ active: activeTab.value === 'batch_export' }),
                                        onClick: _cache[6] || (_cache[6] = ($event) => (activeTab.value = 'batch_export'))
                                    }, " 按任务导出 (全模块) ", 2),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: normalizeClass({ active: activeTab.value === 'records' }),
                                        onClick: _cache[7] || (_cache[7] = ($event) => { activeTab.value = 'records'; loadRecords(); })
                                    }, [
                                        _cache[36] || (_cache[36] = createTextVNode(" 导出记录 ", -1)),
                                        createBaseVNode("small", null, toDisplayString(records.value.length), 1)
                                    ], 2)
                                ]),
                                (activeTab.value !== 'records' && activeTab.value !== 'batch_export')
                                    ? (openBlock(), createElementBlock("div", _hoisted_13, [
                                        createBaseVNode("div", _hoisted_14, [
                                            createVNode(_sfc_main$2, {
                                                name: "search",
                                                size: 14
                                            }),
                                            withDirectives(createBaseVNode("input", {
                                                "onUpdate:modelValue": _cache[8] || (_cache[8] = ($event) => ((query).value = $event)),
                                                placeholder: "搜索数据集 / 任务 ID…"
                                            }, null, 512), [
                                                [vModelText, query.value]
                                            ])
                                        ])
                                    ]))
                                    : createCommentVNode("v-if", true)
                            ]),
                            createCommentVNode(" 全模块按任务交付导出（对齐旧版 OBJ/TSR/GND 格式导出 + 网盘目录浏览） "),
                            (activeTab.value === 'batch_export')
                                ? (openBlock(), createElementBlock("div", _hoisted_15, [
                                    createBaseVNode("div", _hoisted_16, [
                                        createBaseVNode("section", _hoisted_17, [
                                            createBaseVNode("div", _hoisted_18, [
                                                _cache[37] || (_cache[37] = createBaseVNode("h2", null, "交付目标路径", -1)),
                                                createBaseVNode("div", _hoisted_19, [
                                                    (openBlock(true), createElementBlock(Fragment, null, renderList(delivPresets.value, (pr) => {
                                                        return (openBlock(), createElementBlock("button", {
                                                            key: pr.path,
                                                            type: "button",
                                                            class: normalizeClass(["chip-btn", { active: delivPath.value === pr.path }]),
                                                            onClick: ($event) => { delivPath.value = pr.path; checkDelivPath(); }
                                                        }, toDisplayString(pr.label), 11, _hoisted_20));
                                                    }), 128))
                                                ])
                                            ]),
                                            createBaseVNode("div", _hoisted_21, [
                                                withDirectives(createBaseVNode("input", {
                                                    "onUpdate:modelValue": _cache[9] || (_cache[9] = ($event) => ((delivPath).value = $event)),
                                                    placeholder: "/data/delivery 或 V:\\ / W:\\ 网盘目录"
                                                }, null, 512), [
                                                    [vModelText, delivPath.value]
                                                ]),
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "btn secondary",
                                                    onClick: _cache[10] || (_cache[10] = ($event) => (openBrowser('')))
                                                }, "浏览目录"),
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "btn ghost",
                                                    disabled: delivChecking.value,
                                                    onClick: checkDelivPath
                                                }, toDisplayString(delivChecking.value ? "检查中…" : "检查可写"), 9, _hoisted_22)
                                            ]),
                                            (delivCheckMsg.value)
                                                ? (openBlock(), createElementBlock("div", {
                                                    key: 0,
                                                    class: normalizeClass(["alert-box", delivWritable.value ? 'info' : 'danger']),
                                                    style: { "margin-top": "10px", "margin-bottom": "0" }
                                                }, [
                                                    createBaseVNode("span", null, toDisplayString(delivCheckMsg.value), 1)
                                                ], 2))
                                                : createCommentVNode("v-if", true)
                                        ]),
                                        createBaseVNode("section", _hoisted_23, [
                                            createBaseVNode("div", _hoisted_24, [
                                                createBaseVNode("div", _hoisted_25, [
                                                    (openBlock(), createElementBlock(Fragment, null, renderList(['OBJ', 'TSR', 'GND'], (m) => {
                                                        return createBaseVNode("button", {
                                                            key: m,
                                                            type: "button",
                                                            class: normalizeClass({ active: delivModFilter.value === m }),
                                                            onClick: ($event) => { delivModFilter.value = m; pickedJobs.value = {}; }
                                                        }, toDisplayString(m), 11, _hoisted_26);
                                                    }), 64))
                                                ]),
                                                createBaseVNode("div", _hoisted_27, [
                                                    withDirectives(createBaseVNode("input", {
                                                        "onUpdate:modelValue": _cache[11] || (_cache[11] = ($event) => ((delivTaskQuery).value = $event)),
                                                        placeholder: "搜索任务 ID…",
                                                        style: { "height": "30px", "width": "200px" }
                                                    }, null, 512), [
                                                        [vModelText, delivTaskQuery.value]
                                                    ]),
                                                    createBaseVNode("button", {
                                                        type: "button",
                                                        class: "link-btn",
                                                        onClick: _cache[12] || (_cache[12] = ($event) => (toggleAllDelivTasks(true)))
                                                    }, "全选"),
                                                    createBaseVNode("button", {
                                                        type: "button",
                                                        class: "link-btn",
                                                        onClick: _cache[13] || (_cache[13] = ($event) => (toggleAllDelivTasks(false)))
                                                    }, "清空")
                                                ])
                                            ]),
                                            createBaseVNode("div", _hoisted_28, [
                                                createBaseVNode("table", _hoisted_29, [
                                                    _cache[38] || (_cache[38] = createBaseVNode("thead", null, [
                                                        createBaseVNode("tr", null, [
                                                            createBaseVNode("th", { style: { "width": "38px" } }),
                                                            createBaseVNode("th", null, "任务 ID"),
                                                            createBaseVNode("th", { style: { "width": "90px" } }, "状态"),
                                                            createBaseVNode("th", { style: { "width": "90px" } }, "产出")
                                                        ])
                                                    ], -1)),
                                                    createBaseVNode("tbody", null, [
                                                        (openBlock(true), createElementBlock(Fragment, null, renderList(exportableTasks.value, (t) => {
                                                            return (openBlock(), createElementBlock("tr", {
                                                                key: t.job,
                                                                style: { "cursor": "pointer" },
                                                                onClick: ($event) => (pickedJobs.value[t.job] = !pickedJobs.value[t.job])
                                                            }, [
                                                                createBaseVNode("td", null, [
                                                                    createBaseVNode("input", {
                                                                        type: "checkbox",
                                                                        checked: Boolean(pickedJobs.value[t.job]),
                                                                        onClick: withModifiers(($event) => (pickedJobs.value[t.job] = !pickedJobs.value[t.job]), ["stop"])
                                                                    }, null, 8, _hoisted_31)
                                                                ]),
                                                                createBaseVNode("td", _hoisted_32, toDisplayString(t.job), 1),
                                                                createBaseVNode("td", null, [
                                                                    createBaseVNode("span", {
                                                                        class: normalizeClass(["badge", t.state])
                                                                    }, toDisplayString(t.state), 3)
                                                                ]),
                                                                createBaseVNode("td", _hoisted_33, toDisplayString(t.n || t.done || 0), 1)
                                                            ], 8, _hoisted_30));
                                                        }), 128))
                                                    ])
                                                ])
                                            ])
                                        ])
                                    ]),
                                    createBaseVNode("aside", _hoisted_34, [
                                        createBaseVNode("section", _hoisted_35, [
                                            _cache[42] || (_cache[42] = createBaseVNode("h2", null, "批量导出", -1)),
                                            createBaseVNode("div", _hoisted_36, [
                                                createBaseVNode("div", _hoisted_37, [
                                                    _cache[39] || (_cache[39] = createBaseVNode("span", null, "模块", -1)),
                                                    createBaseVNode("b", null, toDisplayString(delivModFilter.value), 1)
                                                ]),
                                                createBaseVNode("div", _hoisted_38, [
                                                    _cache[40] || (_cache[40] = createBaseVNode("span", null, "已选任务", -1)),
                                                    createBaseVNode("b", _hoisted_39, toDisplayString(pickedJobList.value.length) + " 个", 1)
                                                ]),
                                                createBaseVNode("div", _hoisted_40, [
                                                    _cache[41] || (_cache[41] = createBaseVNode("span", null, "目标目录", -1)),
                                                    createBaseVNode("b", _hoisted_41, toDisplayString(delivPath.value), 1)
                                                ])
                                            ]),
                                            createBaseVNode("button", {
                                                type: "button",
                                                class: "btn",
                                                style: { "width": "100%" },
                                                disabled: batchExporting.value || !pickedJobList.value.length,
                                                onClick: runBatchDeliveryExport
                                            }, toDisplayString(batchExporting.value ? "导出中…" : `导出选中 (${pickedJobList.value.length})`), 9, _hoisted_42),
                                            (batchSummary.value)
                                                ? (openBlock(), createElementBlock("div", _hoisted_43, toDisplayString(batchSummary.value), 1))
                                                : createCommentVNode("v-if", true),
                                            (batchResults.value.length)
                                                ? (openBlock(), createElementBlock("div", _hoisted_44, [
                                                    (openBlock(true), createElementBlock(Fragment, null, renderList(batchResults.value, (br, idx) => {
                                                        return (openBlock(), createElementBlock("div", {
                                                            key: idx,
                                                            class: "mono",
                                                            style: normalizeStyle([{ "font-size": "11.5px" }, { color: br.ok ? 'var(--success)' : 'var(--danger)' }])
                                                        }, toDisplayString(br.ok ? "✓" : "✕") + " " + toDisplayString(br.job) + " " + toDisplayString(br.count !== undefined ? `${br.count}/${br.total || "?"}` : br.error || ""), 5));
                                                    }), 128))
                                                ]))
                                                : createCommentVNode("v-if", true)
                                        ])
                                    ])
                                ]))
                                : (activeTab.value === 'records')
                                    ? (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                                        createCommentVNode(" 导出历史台账 "),
                                        createBaseVNode("div", _hoisted_45, [
                                            createBaseVNode("table", _hoisted_46, [
                                                _cache[44] || (_cache[44] = createBaseVNode("colgroup", null, [
                                                    createBaseVNode("col", { style: { "width": "170px" } }),
                                                    createBaseVNode("col", { style: { "width": "240px" } }),
                                                    createBaseVNode("col", { style: { "width": "120px" } }),
                                                    createBaseVNode("col", { style: { "width": "90px" } }),
                                                    createBaseVNode("col")
                                                ], -1)),
                                                _cache[45] || (_cache[45] = createBaseVNode("thead", null, [
                                                    createBaseVNode("tr", null, [
                                                        createBaseVNode("th", null, "时间"),
                                                        createBaseVNode("th", null, "任务 ID"),
                                                        createBaseVNode("th", null, "模式"),
                                                        createBaseVNode("th", null, "文件数"),
                                                        createBaseVNode("th", null, "输出目录")
                                                    ])
                                                ], -1)),
                                                createBaseVNode("tbody", null, [
                                                    (openBlock(true), createElementBlock(Fragment, null, renderList(records.value, (r, idx) => {
                                                        return (openBlock(), createElementBlock("tr", { key: idx }, [
                                                            createBaseVNode("td", _hoisted_47, toDisplayString(new Date((r.created || 0) * 1000).toLocaleString()), 1),
                                                            createBaseVNode("td", _hoisted_48, toDisplayString(r.job), 1),
                                                            createBaseVNode("td", null, [
                                                                createBaseVNode("span", _hoisted_49, toDisplayString(r.mode), 1)
                                                            ]),
                                                            createBaseVNode("td", _hoisted_50, toDisplayString(r.file_count), 1),
                                                            createBaseVNode("td", null, [
                                                                createBaseVNode("div", _hoisted_51, [
                                                                    createBaseVNode("span", {
                                                                        class: "mono truncate",
                                                                        title: r.out
                                                                    }, toDisplayString(r.out), 9, _hoisted_52),
                                                                    createBaseVNode("button", {
                                                                        type: "button",
                                                                        class: "icon-btn",
                                                                        onClick: ($event) => (unref(ui).copyText(r.out, '导出目录'))
                                                                    }, [
                                                                        createVNode(_sfc_main$2, {
                                                                            name: "copy",
                                                                            size: 12
                                                                        })
                                                                    ], 8, _hoisted_53)
                                                                ])
                                                            ])
                                                        ]));
                                                    }), 128)),
                                                    (!records.value.length)
                                                        ? (openBlock(), createElementBlock("tr", _hoisted_54, [...(_cache[43] || (_cache[43] = [
                                                                createBaseVNode("td", {
                                                                    colspan: "5",
                                                                    class: "empty"
                                                                }, "暂无导出记录", -1)
                                                            ]))]))
                                                        : createCommentVNode("v-if", true)
                                                ])
                                            ])
                                        ])
                                    ], 2112))
                                    : (openBlock(), createElementBlock(Fragment, { key: 2 }, [
                                        createCommentVNode(" 数据集交付表 "),
                                        createBaseVNode("div", _hoisted_55, [
                                            createBaseVNode("table", _hoisted_56, [
                                                _cache[48] || (_cache[48] = createBaseVNode("colgroup", null, [
                                                    createBaseVNode("col", { style: { "width": "26%" } }),
                                                    createBaseVNode("col", { style: { "width": "80px" } }),
                                                    createBaseVNode("col", { style: { "width": "84px" } }),
                                                    createBaseVNode("col", { style: { "width": "146px" } }),
                                                    createBaseVNode("col", { style: { "width": "116px" } }),
                                                    createBaseVNode("col", { style: { "width": "150px" } }),
                                                    createBaseVNode("col", { style: { "width": "96px" } }),
                                                    createBaseVNode("col", { style: { "width": "196px" } })
                                                ], -1)),
                                                _cache[49] || (_cache[49] = createBaseVNode("thead", null, [
                                                    createBaseVNode("tr", null, [
                                                        createBaseVNode("th", null, "数据集 / 任务"),
                                                        createBaseVNode("th", null, "图片"),
                                                        createBaseVNode("th", null, "目标"),
                                                        createBaseVNode("th", null, "QC"),
                                                        createBaseVNode("th", null, "标注状态"),
                                                        createBaseVNode("th", null, "人工复核"),
                                                        createBaseVNode("th", null, "训练准入"),
                                                        createBaseVNode("th", { class: "col-sticky-right" }, "操作")
                                                    ])
                                                ], -1)),
                                                createBaseVNode("tbody", null, [
                                                    (openBlock(true), createElementBlock(Fragment, null, renderList(paged.value, (d) => {
                                                        return (openBlock(), createElementBlock("tr", {
                                                            key: d.job
                                                        }, [
                                                            createBaseVNode("td", null, [
                                                                createBaseVNode("div", _hoisted_57, [
                                                                    createBaseVNode("strong", {
                                                                        title: d.dataset || d.job
                                                                    }, toDisplayString(d.dataset || d.job), 9, _hoisted_58),
                                                                    createBaseVNode("span", {
                                                                        class: "mono muted truncate",
                                                                        title: d.job
                                                                    }, toDisplayString(d.job), 9, _hoisted_59)
                                                                ])
                                                            ]),
                                                            createBaseVNode("td", _hoisted_60, toDisplayString(d.frames), 1),
                                                            createBaseVNode("td", _hoisted_61, toDisplayString(d.targets ?? "—"), 1),
                                                            createBaseVNode("td", null, [
                                                                createBaseVNode("span", _hoisted_62, toDisplayString(pct(d.auto_qc_rate)), 1),
                                                                createBaseVNode("span", {
                                                                    class: normalizeClass(["badge", d.quality_status]),
                                                                    style: { "margin-left": "6px" }
                                                                }, toDisplayString(stateCn(d.quality_status)), 3)
                                                            ]),
                                                            createBaseVNode("td", null, [
                                                                createBaseVNode("span", {
                                                                    class: normalizeClass(["badge", d.annotation_status])
                                                                }, toDisplayString(stateCn(d.annotation_status)), 3)
                                                            ]),
                                                            createBaseVNode("td", _hoisted_63, "✓" + toDisplayString(d.review?.approved || 0) + " · ✕" + toDisplayString(d.review?.issue || 0) + " · ●" + toDisplayString(d.review?.pending || 0), 1),
                                                            createBaseVNode("td", null, [
                                                                createBaseVNode("span", {
                                                                    class: normalizeClass(["badge", d.training_eligible === true ? 'success' : 'restricted'])
                                                                }, toDisplayString(d.training_eligible === true ? "通过" : "受限"), 3)
                                                            ]),
                                                            createBaseVNode("td", _hoisted_64, [
                                                                createBaseVNode("div", _hoisted_65, [
                                                                    createBaseVNode("button", {
                                                                        type: "button",
                                                                        class: "btn sm secondary",
                                                                        onClick: ($event) => (runPrecheck(d.job))
                                                                    }, "预检", 8, _hoisted_66),
                                                                    createBaseVNode("button", {
                                                                        type: "button",
                                                                        class: "btn sm",
                                                                        onClick: ($event) => (openExportDrawer(d))
                                                                    }, "导出", 8, _hoisted_67),
                                                                    createVNode(_component_router_link, {
                                                                        class: "link-btn",
                                                                        to: `/quality/${encodeURIComponent(d.job)}`
                                                                    }, {
                                                                        default: withCtx(() => [...(_cache[46] || (_cache[46] = [
                                                                                createTextVNode("报告", -1)
                                                                            ]))]),
                                                                        _: 1
                                                                    }, 8, ["to"])
                                                                ])
                                                            ])
                                                        ]));
                                                    }), 128)),
                                                    (!filtered.value.length)
                                                        ? (openBlock(), createElementBlock("tr", _hoisted_68, [...(_cache[47] || (_cache[47] = [
                                                                createBaseVNode("td", {
                                                                    colspan: "8",
                                                                    class: "empty"
                                                                }, "暂无匹配数据集", -1)
                                                            ]))]))
                                                        : createCommentVNode("v-if", true)
                                                ])
                                            ])
                                        ]),
                                        createBaseVNode("div", _hoisted_69, [
                                            createBaseVNode("span", null, [
                                                _cache[50] || (_cache[50] = createTextVNode("共 ", -1)),
                                                createBaseVNode("b", null, toDisplayString(filtered.value.length), 1),
                                                createTextVNode(" 个 · 第 " + toDisplayString(page.value) + " / " + toDisplayString(pageCount.value) + " 页", 1)
                                            ]),
                                            createBaseVNode("div", _hoisted_70, [
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "btn sm ghost",
                                                    disabled: page.value <= 1,
                                                    onClick: _cache[14] || (_cache[14] = ($event) => (page.value = Math.max(1, page.value - 1)))
                                                }, "上一页", 8, _hoisted_71),
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "btn sm ghost",
                                                    disabled: page.value >= pageCount.value,
                                                    onClick: _cache[15] || (_cache[15] = ($event) => (page.value = Math.min(pageCount.value, page.value + 1)))
                                                }, "下一页", 8, _hoisted_72)
                                            ])
                                        ])
                                    ], 64))
                        ], 64)),
                createCommentVNode(" 预检抽屉 "),
                createVNode(_sfc_main$1, {
                    open: Boolean(precheckJob.value),
                    title: "交付预检",
                    subtitle: precheckJob.value,
                    width: "520px",
                    onClose: _cache[18] || (_cache[18] = ($event) => (precheckJob.value = ''))
                }, {
                    footer: withCtx(() => [
                        createBaseVNode("button", {
                            type: "button",
                            class: "btn ghost",
                            onClick: _cache[16] || (_cache[16] = ($event) => (precheckJob.value = ''))
                        }, "关闭"),
                        (precheckResult.value?.pass)
                            ? (openBlock(), createElementBlock("button", {
                                key: 0,
                                type: "button",
                                class: "btn",
                                onClick: _cache[17] || (_cache[17] = ($event) => { const row = datasets.value.find((x) => x.job === precheckJob.value) || { job: precheckJob.value }; precheckJob.value = ''; openExportDrawer(_ctx.row); })
                            }, " 打包导出 → "))
                            : createCommentVNode("v-if", true)
                    ]),
                    default: withCtx(() => [
                        (precheckLoading.value)
                            ? (openBlock(), createElementBlock("div", _hoisted_73, "检查中…"))
                            : (precheckError.value)
                                ? (openBlock(), createElementBlock("div", _hoisted_74, [
                                    createVNode(_sfc_main$2, {
                                        name: "alert",
                                        size: 16
                                    }),
                                    createBaseVNode("span", null, toDisplayString(precheckError.value), 1)
                                ]))
                                : (precheckResult.value)
                                    ? (openBlock(), createElementBlock(Fragment, { key: 2 }, [
                                        createBaseVNode("div", {
                                            class: normalizeClass(["alert-box", precheckResult.value.pass ? 'info' : 'danger'])
                                        }, [
                                            createVNode(_sfc_main$2, {
                                                name: precheckResult.value.pass ? 'check' : 'alert',
                                                size: 16
                                            }, null, 8, ["name"]),
                                            createBaseVNode("strong", null, toDisplayString(precheckResult.value.pass ? "预检通过" : "存在失败项"), 1)
                                        ], 2),
                                        createBaseVNode("section", _hoisted_75, [
                                            createBaseVNode("table", _hoisted_76, [
                                                _cache[51] || (_cache[51] = createBaseVNode("thead", null, [
                                                    createBaseVNode("tr", null, [
                                                        createBaseVNode("th", null, "检查项"),
                                                        createBaseVNode("th", { style: { "width": "76px" } }, "状态"),
                                                        createBaseVNode("th", null, "详情")
                                                    ])
                                                ], -1)),
                                                createBaseVNode("tbody", null, [
                                                    (openBlock(true), createElementBlock(Fragment, null, renderList(precheckResult.value.checks, (c) => {
                                                        return (openBlock(), createElementBlock("tr", {
                                                            key: c.name
                                                        }, [
                                                            createBaseVNode("td", null, [
                                                                createBaseVNode("strong", null, toDisplayString(c.name), 1)
                                                            ]),
                                                            createBaseVNode("td", null, [
                                                                createBaseVNode("span", {
                                                                    class: normalizeClass(["badge", c.status === 'PASS' ? 'success' : c.status === 'WARN' ? 'warn' : 'danger'])
                                                                }, toDisplayString(c.status), 3)
                                                            ]),
                                                            createBaseVNode("td", _hoisted_77, toDisplayString(c.detail), 1)
                                                        ]));
                                                    }), 128))
                                                ])
                                            ])
                                        ])
                                    ], 64))
                                    : createCommentVNode("v-if", true)
                    ]),
                    _: 1
                }, 8, ["open", "subtitle"]),
                createCommentVNode(" 四模式导出抽屉 "),
                createVNode(_sfc_main$1, {
                    open: Boolean(exportJob.value),
                    title: "导出交付包",
                    subtitle: exportJob.value,
                    width: "480px",
                    onClose: _cache[23] || (_cache[23] = ($event) => (exportJob.value = ''))
                }, {
                    footer: withCtx(() => [
                        createBaseVNode("button", {
                            type: "button",
                            class: "btn ghost",
                            onClick: _cache[22] || (_cache[22] = ($event) => (exportJob.value = ''))
                        }, "关闭"),
                        createBaseVNode("button", {
                            type: "button",
                            class: "btn",
                            disabled: exporting.value || !delivPath.value.trim(),
                            onClick: runExport
                        }, toDisplayString(exporting.value ? "导出中…" : "执行导出"), 9, _hoisted_94)
                    ]),
                    default: withCtx(() => [
                        createBaseVNode("section", _hoisted_78, [
                            _cache[52] || (_cache[52] = createBaseVNode("h2", null, "交付目标目录", -1)),
                            createBaseVNode("div", _hoisted_79, [
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[19] || (_cache[19] = ($event) => ((delivPath).value = $event)),
                                    placeholder: "选择网盘或输入服务器路径"
                                }, null, 512), [
                                    [vModelText, delivPath.value]
                                ]),
                                createBaseVNode("button", {
                                    type: "button",
                                    class: "btn secondary",
                                    onClick: _cache[20] || (_cache[20] = ($event) => (openBrowser(delivPath.value || '')))
                                }, "浏览"),
                                createBaseVNode("button", {
                                    type: "button",
                                    class: "btn ghost",
                                    disabled: delivChecking.value,
                                    onClick: checkDelivPath
                                }, "检查", 8, _hoisted_80)
                            ]),
                            (delivCheckMsg.value)
                                ? (openBlock(), createElementBlock("div", {
                                    key: 0,
                                    class: normalizeClass(["alert-box", delivWritable.value ? 'info' : 'danger']),
                                    style: { "margin-top": "10px" }
                                }, toDisplayString(delivCheckMsg.value), 3))
                                : createCommentVNode("v-if", true),
                            _cache[53] || (_cache[53] = createBaseVNode("p", { class: "muted" }, "支持服务器已挂载的网盘路径、UNC 路径及 V: / W: 盘符。", -1))
                        ]),
                        createBaseVNode("section", _hoisted_81, [
                            createBaseVNode("div", _hoisted_82, [
                                (openBlock(), createElementBlock(Fragment, null, renderList(EXPORT_MODES, (m) => {
                                    return createBaseVNode("button", {
                                        key: m.key,
                                        type: "button",
                                        class: normalizeClass(["strategy-card", { active: exportMode.value === m.key }]),
                                        disabled: m.key === 'formal' && exportDatasetRow.value && exportDatasetRow.value.training_eligible !== true,
                                        onClick: ($event) => (exportMode.value = m.key)
                                    }, [
                                        createBaseVNode("div", _hoisted_84, [
                                            createBaseVNode("strong", null, toDisplayString(m.title), 1),
                                            (m.key === 'formal' && exportDatasetRow.value && exportDatasetRow.value.training_eligible !== true)
                                                ? (openBlock(), createElementBlock("span", _hoisted_85, "受限"))
                                                : (openBlock(), createElementBlock("span", _hoisted_86, toDisplayString(m.tag), 1))
                                        ])
                                    ], 10, _hoisted_83);
                                }), 64))
                            ])
                        ]),
                        (exportError.value)
                            ? (openBlock(), createElementBlock("div", _hoisted_87, [
                                createVNode(_sfc_main$2, {
                                    name: "alert",
                                    size: 16
                                }),
                                createBaseVNode("span", null, toDisplayString(exportError.value), 1)
                            ]))
                            : createCommentVNode("v-if", true),
                        (exportResult.value)
                            ? (openBlock(), createElementBlock("div", _hoisted_88, [
                                createBaseVNode("div", _hoisted_89, [
                                    createBaseVNode("span", _hoisted_90, [
                                        createVNode(_sfc_main$2, {
                                            name: "check",
                                            size: 15
                                        }),
                                        _cache[54] || (_cache[54] = createTextVNode(" 导出完成", -1))
                                    ]),
                                    createBaseVNode("span", _hoisted_91, toDisplayString(exportResult.value.file_count) + " 文件", 1)
                                ]),
                                createBaseVNode("div", _hoisted_92, [
                                    createBaseVNode("b", _hoisted_93, toDisplayString(exportResult.value.out), 1),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "icon-btn",
                                        onClick: _cache[21] || (_cache[21] = ($event) => (unref(ui).copyText(exportResult.value.out, '导出路径')))
                                    }, [
                                        createVNode(_sfc_main$2, {
                                            name: "copy",
                                            size: 13
                                        })
                                    ])
                                ])
                            ]))
                            : createCommentVNode("v-if", true)
                    ]),
                    _: 1
                }, 8, ["open", "subtitle"]),
                createCommentVNode(" 网盘/服务器目录浏览抽屉 (/api/delivery/browse) "),
                createVNode(_sfc_main$1, {
                    open: browseOpen.value,
                    title: "选择交付目录",
                    subtitle: browseCur.value,
                    width: "520px",
                    onClose: _cache[26] || (_cache[26] = ($event) => (browseOpen.value = false))
                }, {
                    footer: withCtx(() => [
                        createBaseVNode("button", {
                            type: "button",
                            class: "btn ghost",
                            onClick: _cache[25] || (_cache[25] = ($event) => (browseOpen.value = false))
                        }, "取消"),
                        createBaseVNode("button", {
                            type: "button",
                            class: "btn",
                            onClick: confirmBrowsePick
                        }, "选择此目录")
                    ]),
                    default: withCtx(() => [
                        createBaseVNode("div", _hoisted_95, [
                            (openBlock(true), createElementBlock(Fragment, null, renderList(browseRoots.value, (rt) => {
                                return (openBlock(), createElementBlock("button", {
                                    key: rt.path,
                                    type: "button",
                                    class: "chip-btn",
                                    onClick: ($event) => (openBrowser(rt.path))
                                }, toDisplayString(rt.label), 9, _hoisted_96));
                            }), 128))
                        ]),
                        (browseLoading.value)
                            ? (openBlock(), createElementBlock("div", _hoisted_97, "读取目录…"))
                            : (browseError.value)
                                ? (openBlock(), createElementBlock("div", _hoisted_98, toDisplayString(browseError.value), 1))
                                : (openBlock(), createElementBlock("div", _hoisted_99, [
                                    (browseParent.value)
                                        ? (openBlock(), createElementBlock("div", {
                                            key: 0,
                                            class: "obj-target-item",
                                            onClick: _cache[24] || (_cache[24] = ($event) => (openBrowser(browseParent.value)))
                                        }, [...(_cache[55] || (_cache[55] = [
                                                createBaseVNode("span", { class: "muted" }, "⬆ 返回上一级", -1)
                                            ]))]))
                                        : createCommentVNode("v-if", true),
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(browseDirs.value, (d) => {
                                        return (openBlock(), createElementBlock("div", {
                                            key: d.path,
                                            class: "obj-target-item",
                                            onClick: ($event) => (openBrowser(d.win || d.path))
                                        }, [
                                            createBaseVNode("span", _hoisted_101, toDisplayString(d.name), 1),
                                            _cache[56] || (_cache[56] = createBaseVNode("span", { class: "muted" }, "→", -1))
                                        ], 8, _hoisted_100));
                                    }), 128))
                                ]))
                    ]),
                    _: 1
                }, 8, ["open", "subtitle"])
            ]));
        };
    }
});

export { _sfc_main as default };
