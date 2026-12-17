import { d as defineComponent, u as useUiStore, w as watch, o as onMounted, c as createElementBlock, a as createBaseVNode, b as createTextVNode, e as createVNode, t as toDisplayString, f as createCommentVNode, g as createStaticVNode, n as normalizeClass, F as Fragment, h as withDirectives, v as vModelText, i as vModelSelect, r as renderList, j as vModelCheckbox, k as withModifiers, l as ref, m as computed, p as useRouter, q as openBlock, _ as _sfc_main$1, s as normalizeStyle } from './index-C5tPuOK8.js';

const _hoisted_1 = { class: "page" };
const _hoisted_2 = { class: "page-head" };
const _hoisted_3 = { class: "head-actions" };
const _hoisted_4 = ["disabled"];
const _hoisted_5 = { style: { "display": "grid", "grid-template-columns": "340px minmax(0, 1fr)", "gap": "16px", "align-items": "start" } };
const _hoisted_6 = {
    class: "panel",
    style: { "padding": "16px", "display": "flex", "flex-direction": "column", "gap": "12px" }
};
const _hoisted_7 = {
    class: "tabs",
    style: { "width": "100%" }
};
const _hoisted_8 = { class: "field" };
const _hoisted_9 = { style: { "display": "grid", "grid-template-columns": "1fr 1fr", "gap": "10px" } };
const _hoisted_10 = { class: "field" };
const _hoisted_11 = { class: "field" };
const _hoisted_12 = { class: "field" };
const _hoisted_13 = ["value"];
const _hoisted_14 = { class: "field" };
const _hoisted_15 = { style: { "display": "grid", "grid-template-columns": "1fr 1fr", "gap": "10px" } };
const _hoisted_16 = { class: "field" };
const _hoisted_17 = { class: "field" };
const _hoisted_18 = { style: { "display": "flex", "align-items": "center", "gap": "14px", "font-size": "12px" } };
const _hoisted_19 = { style: { "display": "flex", "align-items": "center", "gap": "5px", "cursor": "pointer" } };
const _hoisted_20 = { style: { "display": "flex", "align-items": "center", "gap": "5px", "cursor": "pointer" } };
const _hoisted_21 = { style: { "display": "grid", "grid-template-columns": "1fr 1fr 1fr", "gap": "8px" } };
const _hoisted_22 = { class: "field" };
const _hoisted_23 = { class: "field" };
const _hoisted_24 = { class: "field" };
const _hoisted_25 = { class: "field" };
const _hoisted_26 = { style: { "display": "flex", "gap": "8px", "margin-top": "4px" } };
const _hoisted_27 = ["disabled"];
const _hoisted_28 = ["disabled"];
const _hoisted_29 = { style: { "display": "flex", "flex-direction": "column", "gap": "14px" } };
const _hoisted_30 = { class: "table-wrap" };
const _hoisted_31 = { class: "data-table" };
const _hoisted_32 = { key: 0 };
const _hoisted_33 = { class: "task-title-cell" };
const _hoisted_34 = ["title"];
const _hoisted_35 = { class: "task-id-sub mono" };
const _hoisted_36 = ["title"];
const _hoisted_37 = {
    key: 0,
    style: { "display": "flex", "align-items": "center", "gap": "6px" }
};
const _hoisted_38 = {
    class: "mono",
    style: { "font-size": "11.5px" }
};
const _hoisted_39 = { key: 1 };
const _hoisted_40 = ["title"];
const _hoisted_41 = {
    class: "num",
    style: { "font-weight": "600" }
};
const _hoisted_42 = {
    class: "muted mono",
    style: { "font-size": "11px" }
};
const _hoisted_43 = {
    class: "mono",
    style: { "font-size": "12px", "color": "#F5B84B", "font-weight": "600" }
};
const _hoisted_44 = {
    key: 0,
    class: "muted mono",
    style: { "font-size": "11px" }
};
const _hoisted_45 = { class: "mono muted" };
const _hoisted_46 = { class: "col-sticky-right" };
const _hoisted_47 = { class: "row-actions" };
const _hoisted_48 = ["onClick"];
const _hoisted_49 = ["onClick"];
const _hoisted_50 = ["onClick"];
const _hoisted_51 = {
    key: 0,
    class: "panel",
    style: { "padding": "14px 16px", "display": "flex", "flex-direction": "column", "gap": "10px" }
};
const _hoisted_52 = { style: { "display": "flex", "align-items": "center", "justify-content": "space-between", "flex-wrap": "wrap", "gap": "8px" } };
const _hoisted_53 = { style: { "display": "flex", "align-items": "center", "gap": "8px" } };
const _hoisted_54 = { style: { "font-size": "13.5px" } };
const _hoisted_55 = { class: "badge done" };
const _hoisted_56 = { class: "badge running" };
const _hoisted_57 = { style: { "display": "flex", "gap": "8px", "flex-wrap": "wrap" } };
const _hoisted_58 = {
    key: 0,
    style: { "display": "flex", "gap": "10px", "flex-wrap": "wrap" }
};
const _hoisted_59 = { class: "mono" };
const _hoisted_60 = { class: "mono" };
const _hoisted_61 = { style: { "display": "flex", "align-items": "center", "justify-content": "space-between", "flex-wrap": "wrap", "gap": "8px" } };
const _hoisted_62 = { class: "tabs" };
const _hoisted_63 = { style: { "display": "flex", "align-items": "center", "gap": "8px", "font-size": "12px" } };
const _hoisted_64 = { class: "muted mono" };
const _hoisted_65 = ["disabled"];
const _hoisted_66 = ["disabled"];
const _hoisted_67 = {
    key: 1,
    class: "muted",
    style: { "padding": "16px 0", "font-size": "12px" }
};
const _hoisted_68 = {
    key: 2,
    style: { "display": "grid", "grid-template-columns": "repeat(auto-fill, minmax(136px, 1fr))", "gap": "8px" }
};
const _hoisted_69 = ["onClick"];
const _hoisted_70 = ["src", "alt"];
const _hoisted_71 = { style: { "padding": "4px 6px", "font-size": "11px", "display": "flex", "justify-content": "space-between", "align-items": "center" } };
const _hoisted_72 = { class: "muted" };
const _hoisted_73 = {
    key: 0,
    class: "mono",
    style: { "color": "#FBBF24", "font-weight": "700" }
};
const _hoisted_74 = {
    key: 1,
    class: "mono muted"
};
const _hoisted_75 = {
    class: "panel",
    style: { "padding": "14px 16px", "display": "flex", "flex-direction": "column", "gap": "12px" }
};
const _hoisted_76 = { style: { "display": "flex", "align-items": "center", "justify-content": "space-between", "gap": "10px", "flex-wrap": "wrap" } };
const _hoisted_77 = { style: { "display": "flex", "align-items": "center", "gap": "10px" } };
const _hoisted_78 = ["value"];
const _hoisted_79 = {
    key: 0,
    class: "muted mono",
    style: { "font-size": "11.5px" }
};
const _hoisted_80 = {
    key: 0,
    class: "muted",
    style: { "padding": "12px 0", "font-size": "12.5px" }
};
const _hoisted_81 = {
    key: 1,
    style: { "display": "grid", "grid-template-columns": "repeat(3, minmax(0, 1fr))", "gap": "14px" }
};
const _hoisted_82 = { style: { "background": "rgba(13, 20, 29, 0.7)", "border": "1px solid var(--border)", "border-radius": "8px", "padding": "10px 12px" } };
const _hoisted_83 = { style: { "width": "72px", "flex-shrink": "0" } };
const _hoisted_84 = {
    class: "progress-track",
    style: { "flex": "1" }
};
const _hoisted_85 = {
    class: "mono muted",
    style: { "width": "40px", "text-align": "right" }
};
const _hoisted_86 = { style: { "background": "rgba(13, 20, 29, 0.7)", "border": "1px solid var(--border)", "border-radius": "8px", "padding": "10px 12px" } };
const _hoisted_87 = { style: { "width": "96px", "flex-shrink": "0" } };
const _hoisted_88 = {
    class: "progress-track done",
    style: { "flex": "1" }
};
const _hoisted_89 = {
    class: "mono muted",
    style: { "width": "40px", "text-align": "right" }
};
const _hoisted_90 = { style: { "background": "rgba(13, 20, 29, 0.7)", "border": "1px solid var(--border)", "border-radius": "8px", "padding": "10px 12px" } };
const _hoisted_91 = { style: { "display": "flex", "flex-wrap": "wrap", "gap": "6px" } };
const _hoisted_92 = ["onClick"];
const _hoisted_93 = {
    class: "mono",
    style: { "margin-left": "4px", "color": "#6EA8FE" }
};
const _hoisted_94 = {
    key: 2,
    style: { "display": "grid", "grid-template-columns": "repeat(auto-fill, minmax(150px, 1fr))", "gap": "8px" }
};
const _hoisted_95 = ["onClick"];
const _hoisted_96 = ["src", "alt"];
const _hoisted_97 = { style: { "padding": "5px 7px", "display": "flex", "align-items": "center", "justify-content": "space-between", "font-size": "11px" } };
const _hoisted_98 = { class: "muted" };
const _hoisted_99 = {
    key: 0,
    class: "mono",
    style: { "color": "#FBBF24", "font-weight": "700" }
};
const _hoisted_100 = {
    key: 1,
    class: "mono muted"
};
const _hoisted_101 = {
    class: "panel",
    style: { "width": "min(1080px, 95vw)", "max-height": "92vh", "overflow": "auto", "padding": "16px", "display": "flex", "flex-direction": "column", "gap": "12px" }
};
const _hoisted_102 = { style: { "display": "flex", "align-items": "center", "justify-content": "space-between", "gap": "10px" } };
const _hoisted_103 = { style: { "display": "flex", "align-items": "center", "gap": "8px" } };
const _hoisted_104 = { class: "badge neutral" };
const _hoisted_105 = { class: "badge warn" };
const _hoisted_106 = {
    key: 0,
    class: "badge running"
};
const _hoisted_107 = { style: { "display": "flex", "align-items": "center", "gap": "10px" } };
const _hoisted_108 = { style: { "display": "flex", "align-items": "center", "gap": "5px", "font-size": "12px", "cursor": "pointer" } };
const _hoisted_109 = { style: { "display": "flex", "align-items": "center", "gap": "5px", "font-size": "12px", "cursor": "pointer" } };
const _hoisted_110 = { style: { "position": "relative", "width": "100%", "background": "#000", "border-radius": "6px", "overflow": "hidden" } };
const _hoisted_111 = ["src", "alt"];
const _hoisted_112 = ["viewBox"];
const _hoisted_113 = ["x", "y", "width", "height", "fill", "stroke", "stroke-width"];
const _hoisted_114 = ["x", "y", "fill"];
const _hoisted_115 = {
    class: "mono muted",
    style: { "font-size": "11.5px", "word-break": "break-all" }
};
const inspectPageSize = 48;
const _sfc_main = defineComponent({
    __name: 'DataCleaningView',
    setup(__props) {
        const router = useRouter();
        const ui = useUiStore();
        const sourceMode = ref("raw_dir");
        const loading = ref(false);
        const statsLoading = ref(false);
        const cleaning = ref(false);
        const totalAssets = ref(0);
        const projects = ref([]);
        const pools = ref([]);
        const stats = ref(null);
        const previewFrame = ref(null);
        const inspectPool = ref(null);
        const inspectSamples = ref([]);
        const inspectPage = ref(1);
        const inspectTotalPages = ref(1);
        const inspectFilteredTotal = ref(0);
        const inspectTimeFilter = ref("");
        const inspectLoading = ref(false);
        const showBoxes = ref(true);
        const tsrOnlyBoxes = ref(true);
        function isTsrBox(b) {
            const s = `${b.label || ""} ${b.engine || ""}`.toLowerCase();
            return (s.includes("sign") ||
                s.includes("tsr") ||
                s.includes("stop") ||
                s.includes("limit") ||
                s.includes("标牌") ||
                s.includes("标志"));
        }
        function tsrBoxCount(sf) {
            return (sf.boxes || []).filter(isTsrBox).length;
        }
        const visiblePreviewBoxes = computed(() => {
            if (!previewFrame.value)
                return [];
            const all = previewFrame.value.boxes || [];
            return tsrOnlyBoxes.value ? all.filter(isTsrBox) : all;
        });
        const rawDir = ref("");
        const dedupThreshold = ref(6);
        const selectedProject = ref("");
        const targetModule = ref("TSR");
        const country = ref("FI");
        const poolName = ref("");
        const keyword = ref("");
        const minWidth = ref(1280);
        const minHeight = ref(720);
        const stride = ref(2);
        const maxFrames = ref(500);
        const dedup = ref(true);
        const dayQuota = ref(500);
        const nightQuota = ref(500);
        const requireTsr = ref(true);
        function formatNum(n) {
            if (n >= 10000)
                return `${(n / 10000).toFixed(1)}w`;
            return String(n);
        }
        function formatTime(ts) {
            if (!ts)
                return "—";
            const d = new Date(ts * 1000);
            if (Number.isNaN(d.getTime()))
                return "—";
            const mm = String(d.getMonth() + 1).padStart(2, "0");
            const dd = String(d.getDate()).padStart(2, "0");
            const hh = String(d.getHours()).padStart(2, "0");
            const mi = String(d.getMinutes()).padStart(2, "0");
            return `${mm}-${dd} ${hh}:${mi}`;
        }
        function barPct(count, list) {
            const max = Math.max(1, ...list.map((x) => x.count));
            return `${Math.max(6, Math.round((count / max) * 100))}%`;
        }
        function thumbUrl(path, max = 480) {
            return `/api/mining/thumb?path=${encodeURIComponent(path)}&max=${max}`;
        }
        async function fetchStats(projectName) {
            statsLoading.value = true;
            try {
                const r = await fetch(`/api/mining/project_stats?project=${encodeURIComponent(projectName)}`);
                const d = await r.json();
                if (d.ok)
                    stats.value = d;
            }
            catch {
                stats.value = null;
            }
            finally {
                statsLoading.value = false;
            }
        }
        async function fetchAll(force = false) {
            loading.value = true;
            try {
                const [pr, pl] = await Promise.all([
                    fetch(`/api/mining/projects${force ? "?force=1" : ""}`).then((r) => r.json()),
                    fetch("/api/mining/pools").then((r) => r.json()),
                ]);
                totalAssets.value = Number(pr.total_assets || 0);
                projects.value = Array.isArray(pr.projects) ? pr.projects : [];
                if (!selectedProject.value && projects.value.length > 0) {
                    const eu = projects.value.find((p) => p.name.includes("欧洲")) || projects.value[0];
                    selectedProject.value = eu.name;
                }
                pools.value = Array.isArray(pl.pools) ? pl.pools : [];
            }
            catch (e) {
                ui.toast(`加载索引失败：${String(e.message || e)}`, "error");
            }
            finally {
                loading.value = false;
            }
        }
        watch(selectedProject, (val) => {
            if (val !== undefined)
                fetchStats(val);
        });
        async function runAnalyzeRawDir(autoSend = false) {
            if (!rawDir.value.trim()) {
                ui.toast("请先输入原始数据目录路径（支持 Linux 路径或 W:\\ 网盘路径）", "warn");
                return;
            }
            cleaning.value = true;
            try {
                const r = await fetch("/api/mining/analyze_dir", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        source_dir: rawDir.value.trim(),
                        module: targetModule.value,
                        country: country.value,
                        name: poolName.value.trim(),
                        stride: stride.value,
                        dedup_threshold: dedupThreshold.value,
                        max_frames: maxFrames.value,
                    }),
                });
                const d = await r.json();
                if (!r.ok || !d.ok)
                    throw new Error(d.error || "分析失败");
                const pool = d.pool;
                ui.toast(`已提交后台清洗任务 ${d.pool_id || pool.pool_id}，可在任务中心实时查看进度`, "success");
                poolName.value = "";
                await fetchAll(false);
                setTimeout(() => fetchAll(false), 2500);
                setTimeout(() => fetchAll(false), 6000);
                if (autoSend)
                    sendToWorkbench(pool);
            }
            catch (e) {
                ui.toast(String(e.message || e), "error");
            }
            finally {
                cleaning.value = false;
            }
        }
        async function runCleanProject(autoSend = false) {
            if (cleaning.value)
                return;
            cleaning.value = true;
            try {
                const r = await fetch("/api/mining/clean", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        project: selectedProject.value,
                        module: targetModule.value,
                        country: country.value,
                        name: poolName.value.trim(),
                        keyword: keyword.value.trim(),
                        min_width: minWidth.value,
                        min_height: minHeight.value,
                        stride: stride.value,
                        max_frames: maxFrames.value,
                        dedup: dedup.value,
                        day_quota: dayQuota.value,
                        night_quota: nightQuota.value,
                        require_tsr: requireTsr.value,
                    }),
                });
                const d = await r.json();
                if (!r.ok || !d.ok)
                    throw new Error(d.error || "清洗失败");
                const pool = d.pool;
                ui.toast(`已提交后台清洗任务 ${d.pool_id || pool.pool_id}，可在任务中心实时查看进度`, "success");
                poolName.value = "";
                await fetchAll(false);
                setTimeout(() => fetchAll(false), 2500);
                setTimeout(() => fetchAll(false), 6000);
                if (autoSend)
                    sendToWorkbench(pool);
            }
            catch (e) {
                ui.toast(String(e.message || e), "error");
            }
            finally {
                cleaning.value = false;
            }
        }
        async function fetchPoolPage(poolId, page = 1, tf = inspectTimeFilter.value) {
            inspectLoading.value = true;
            try {
                const qs = new URLSearchParams({
                    id: poolId,
                    page: String(page),
                    page_size: String(inspectPageSize),
                    time_filter: tf,
                });
                const r = await fetch(`/api/mining/pool?${qs.toString()}`);
                const d = await r.json();
                if (d.ok && d.pool) {
                    inspectPage.value = Number(d.pool.page || 1);
                    inspectTotalPages.value = Number(d.pool.total_pages || 1);
                    inspectFilteredTotal.value = Number(d.pool.filtered_total ?? d.pool.frame_count ?? 0);
                    inspectSamples.value = (d.pool.sample_frames || []).map((f) => ({
                        asset_id: f.asset_id || f.path,
                        path: f.path,
                        name: f.name || String(f.path || "").split("/").pop() || "",
                        width: f.width || 0,
                        height: f.height || 0,
                        time_tag: f.time_tag || "已检",
                        weather_tag: f.weather_tag || "原图",
                        boxes: f.boxes || [],
                    }));
                }
            }
            catch {
            }
            finally {
                inspectLoading.value = false;
            }
        }
        async function openPoolConfirm(pool) {
            inspectPool.value = pool;
            inspectTimeFilter.value = "";
            inspectPage.value = 1;
            inspectSamples.value = [];
            await fetchPoolPage(pool.pool_id, 1, "");
        }
        function setInspectTimeFilter(tf) {
            inspectTimeFilter.value = tf;
            if (inspectPool.value)
                fetchPoolPage(inspectPool.value.pool_id, 1, tf);
        }
        function stepPreviewFrame(delta) {
            if (!previewFrame.value)
                return;
            const list = inspectSamples.value.length ? inspectSamples.value : (stats.value?.samples || []);
            const idx = list.findIndex((x) => x.path === previewFrame.value?.path);
            if (idx < 0)
                return;
            const next = list[idx + delta];
            if (next)
                previewFrame.value = next;
        }
        function sendToWorkbench(pool) {
            const mod = (pool.module || "TSR").toLowerCase();
            ui.setActiveModule(mod);
            router.push({
                path: "/workbench",
                query: {
                    module: mod,
                    source: pool.common_dir || pool.manifest_path,
                    country: pool.country || "FI",
                    pool_id: pool.pool_id,
                },
            });
        }
        async function deletePool(pool) {
            if (!window.confirm(`删除清洗池「${pool.name}」？（仅删除索引清单，不删除原始数据）`))
                return;
            try {
                const r = await fetch("/api/mining/pool/delete", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ pool_id: pool.pool_id }),
                });
                const d = await r.json();
                if (!r.ok || !d.ok)
                    throw new Error(d.error || "删除失败");
                if (inspectPool.value?.pool_id === pool.pool_id)
                    inspectPool.value = null;
                ui.toast("已删除清洗池索引", "info");
                await fetchAll(false);
            }
            catch (e) {
                ui.toast(String(e.message || e), "error");
            }
        }
        onMounted(() => {
            fetchAll(false);
        });
        return (_ctx, _cache) => {
            return (openBlock(), createElementBlock("div", _hoisted_1, [
                createBaseVNode("div", _hoisted_2, [
                    _cache[32] || (_cache[32] = createBaseVNode("div", { style: { "display": "flex", "align-items": "center", "gap": "10px" } }, [
                        createBaseVNode("h1", null, "数据清洗中心"),
                        createBaseVNode("span", { class: "badge done" }, [
                            createBaseVNode("i", { class: "status-lamp done" }),
                            createTextVNode(" 零拷贝索引 · 像素亮度判定 · 感知去重 ")
                        ])
                    ], -1)),
                    createBaseVNode("div", _hoisted_3, [
                        createBaseVNode("button", {
                            type: "button",
                            class: "btn secondary",
                            disabled: loading.value,
                            onClick: _cache[0] || (_cache[0] = ($event) => (fetchAll(true)))
                        }, [
                            createVNode(_sfc_main$1, {
                                name: "refresh",
                                size: 14
                            }),
                            createBaseVNode("span", null, toDisplayString(loading.value ? "同步中…" : "刷新索引"), 1)
                        ], 8, _hoisted_4)
                    ])
                ]),
                createCommentVNode(" 清晰的 3 步闭环操作指引 "),
                _cache[61] || (_cache[61] = createStaticVNode("<div class=\"panel\" style=\"padding:12px 16px;display:grid;grid-template-columns:repeat(3, minmax(0, 1fr));gap:12px;\"><div style=\"display:flex;align-items:center;gap:10px;\"><span class=\"badge running\">步骤 1</span><div><strong style=\"font-size:13px;\">指定原始目录 / 选 Mining 项目</strong><div class=\"muted\" style=\"font-size:11.5px;\">输入服务器路径或复用已有 350w 帧索引库</div></div></div><div style=\"display:flex;align-items:center;gap:10px;\"><span class=\"badge done\">步骤 2</span><div><strong style=\"font-size:13px;\">抽帧去重与质量/分布核验</strong><div class=\"muted\" style=\"font-size:11.5px;\">自动计算去重比例、像素昼夜分布与目标框</div></div></div><div style=\"display:flex;align-items:center;gap:10px;\"><span class=\"badge warn\">步骤 3</span><div><strong style=\"font-size:13px;\">确认质量后一键送入仿真</strong><div class=\"muted\" style=\"font-size:11.5px;\">零拷贝直通 TSR / OBJ / GND 仿真工作台</div></div></div></div>", 1)),
                createCommentVNode(" 主工作区：左侧操作配置，右侧清洗池与下游质量确认 "),
                createBaseVNode("div", _hoisted_5, [
                    createCommentVNode(" 左侧：新建清洗分析任务 "),
                    createBaseVNode("div", _hoisted_6, [
                        createBaseVNode("div", _hoisted_7, [
                            createBaseVNode("button", {
                                type: "button",
                                style: { "flex": "1" },
                                class: normalizeClass({ active: sourceMode.value === 'raw_dir' }),
                                onClick: _cache[1] || (_cache[1] = ($event) => (sourceMode.value = 'raw_dir'))
                            }, " ① 指定原始目录分析 ", 2),
                            createBaseVNode("button", {
                                type: "button",
                                style: { "flex": "1" },
                                class: normalizeClass({ active: sourceMode.value === 'mining_project' }),
                                onClick: _cache[2] || (_cache[2] = ($event) => (sourceMode.value = 'mining_project'))
                            }, " ② 已有 Mining 项目 ", 2)
                        ]),
                        createCommentVNode(" 模式 A：指定原始目录 "),
                        (sourceMode.value === 'raw_dir')
                            ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                createBaseVNode("label", _hoisted_8, [
                                    _cache[33] || (_cache[33] = createBaseVNode("span", null, "原始数据目录路径（支持 Linux / W:\\ 网盘路径）", -1)),
                                    withDirectives(createBaseVNode("input", {
                                        "onUpdate:modelValue": _cache[3] || (_cache[3] = ($event) => ((rawDir).value = $event)),
                                        placeholder: "例如：/mnt/Data_Platform/zhj_datamining/... 或 W:\\..."
                                    }, null, 512), [
                                        [vModelText, rawDir.value]
                                    ])
                                ]),
                                createBaseVNode("div", _hoisted_9, [
                                    createBaseVNode("label", _hoisted_10, [
                                        _cache[34] || (_cache[34] = createBaseVNode("span", null, "抽帧步长 (每 N 帧取 1 帧)", -1)),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[4] || (_cache[4] = ($event) => ((stride).value = $event)),
                                            type: "number",
                                            min: "1",
                                            max: "100"
                                        }, null, 512), [
                                            [
                                                vModelText,
                                                stride.value,
                                                void 0,
                                                { number: true }
                                            ]
                                        ])
                                    ]),
                                    createBaseVNode("label", _hoisted_11, [
                                        _cache[35] || (_cache[35] = createBaseVNode("span", null, "感知去重阈值 (dHash 0-20)", -1)),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[5] || (_cache[5] = ($event) => ((dedupThreshold).value = $event)),
                                            type: "number",
                                            min: "0",
                                            max: "20"
                                        }, null, 512), [
                                            [
                                                vModelText,
                                                dedupThreshold.value,
                                                void 0,
                                                { number: true }
                                            ]
                                        ])
                                    ])
                                ]),
                                _cache[36] || (_cache[36] = createBaseVNode("div", {
                                    class: "muted",
                                    style: { "font-size": "11px", "margin-top": "-4px" }
                                }, " 去重阈值说明：0=不去重，6=推荐（过滤连续相似帧），10+=严格去重 ", -1))
                            ], 64))
                            : (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                                createCommentVNode(" 模式 B：已有 Mining 项目 "),
                                createBaseVNode("label", _hoisted_12, [
                                    createBaseVNode("span", null, "选择 Mining 数据项目（共 " + toDisplayString(formatNum(totalAssets.value)) + " 帧）", 1),
                                    withDirectives(createBaseVNode("select", {
                                        "onUpdate:modelValue": _cache[6] || (_cache[6] = ($event) => ((selectedProject).value = $event))
                                    }, [
                                        _cache[37] || (_cache[37] = createBaseVNode("option", { value: "" }, "全部项目（跨库筛选）", -1)),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(projects.value, (p) => {
                                            return (openBlock(), createElementBlock("option", {
                                                key: p.id,
                                                value: p.name
                                            }, toDisplayString(p.display_name) + " (" + toDisplayString(formatNum(p.asset_count)) + " 帧) ", 9, _hoisted_13));
                                        }), 128))
                                    ], 512), [
                                        [vModelSelect, selectedProject.value]
                                    ])
                                ]),
                                createBaseVNode("label", _hoisted_14, [
                                    _cache[38] || (_cache[38] = createBaseVNode("span", null, "YOLO 标签 / 路径关键词（可选）", -1)),
                                    withDirectives(createBaseVNode("input", {
                                        "onUpdate:modelValue": _cache[7] || (_cache[7] = ($event) => ((keyword).value = $event)),
                                        placeholder: "如：car / truck / traffic_sign…"
                                    }, null, 512), [
                                        [vModelText, keyword.value]
                                    ])
                                ]),
                                createBaseVNode("div", _hoisted_15, [
                                    createBaseVNode("label", _hoisted_16, [
                                        _cache[39] || (_cache[39] = createBaseVNode("span", null, "白天配额 (帧)", -1)),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[8] || (_cache[8] = ($event) => ((dayQuota).value = $event)),
                                            type: "number",
                                            min: "0",
                                            max: "10000",
                                            step: "100"
                                        }, null, 512), [
                                            [
                                                vModelText,
                                                dayQuota.value,
                                                void 0,
                                                { number: true }
                                            ]
                                        ])
                                    ]),
                                    createBaseVNode("label", _hoisted_17, [
                                        _cache[40] || (_cache[40] = createBaseVNode("span", null, "黑夜/暗光配额 (帧)", -1)),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[9] || (_cache[9] = ($event) => ((nightQuota).value = $event)),
                                            type: "number",
                                            min: "0",
                                            max: "10000",
                                            step: "100"
                                        }, null, 512), [
                                            [
                                                vModelText,
                                                nightQuota.value,
                                                void 0,
                                                { number: true }
                                            ]
                                        ])
                                    ])
                                ]),
                                createBaseVNode("div", _hoisted_18, [
                                    createBaseVNode("label", _hoisted_19, [
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[10] || (_cache[10] = ($event) => ((requireTsr).value = $event)),
                                            type: "checkbox"
                                        }, null, 512), [
                                            [vModelCheckbox, requireTsr.value]
                                        ]),
                                        _cache[41] || (_cache[41] = createBaseVNode("span", null, "必含 TSR 标牌", -1))
                                    ]),
                                    createBaseVNode("label", _hoisted_20, [
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[11] || (_cache[11] = ($event) => ((dedup).value = $event)),
                                            type: "checkbox"
                                        }, null, 512), [
                                            [vModelCheckbox, dedup.value]
                                        ]),
                                        _cache[42] || (_cache[42] = createBaseVNode("span", null, "启用去重", -1))
                                    ])
                                ])
                            ], 64)),
                        createBaseVNode("div", _hoisted_21, [
                            createBaseVNode("label", _hoisted_22, [
                                _cache[44] || (_cache[44] = createBaseVNode("span", null, "下游模块", -1)),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[12] || (_cache[12] = ($event) => ((targetModule).value = $event))
                                }, [...(_cache[43] || (_cache[43] = [
                                        createBaseVNode("option", { value: "TSR" }, "TSR 标牌", -1),
                                        createBaseVNode("option", { value: "OBJ" }, "OBJ 目标", -1),
                                        createBaseVNode("option", { value: "GND" }, "GND 标线", -1)
                                    ]))], 512), [
                                    [vModelSelect, targetModule.value]
                                ])
                            ]),
                            createBaseVNode("label", _hoisted_23, [
                                _cache[46] || (_cache[46] = createBaseVNode("span", null, "国家/区域", -1)),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[13] || (_cache[13] = ($event) => ((country).value = $event))
                                }, [...(_cache[45] || (_cache[45] = [
                                        createStaticVNode("<option value=\"FI\">芬兰 FI</option><option value=\"DE\">德国 DE</option><option value=\"EU\">欧洲 EU</option><option value=\"CN\">中国 CN</option><option value=\"BR\">巴西 BR</option><option value=\"TH\">泰国 TH</option>", 6)
                                    ]))], 512), [
                                    [vModelSelect, country.value]
                                ])
                            ]),
                            createBaseVNode("label", _hoisted_24, [
                                _cache[47] || (_cache[47] = createBaseVNode("span", null, "最大帧数", -1)),
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[14] || (_cache[14] = ($event) => ((maxFrames).value = $event)),
                                    type: "number",
                                    min: "10",
                                    max: "5000",
                                    step: "100"
                                }, null, 512), [
                                    [
                                        vModelText,
                                        maxFrames.value,
                                        void 0,
                                        { number: true }
                                    ]
                                ])
                            ])
                        ]),
                        createBaseVNode("label", _hoisted_25, [
                            _cache[48] || (_cache[48] = createBaseVNode("span", null, "清洗池名称（留空自动生成）", -1)),
                            withDirectives(createBaseVNode("input", {
                                "onUpdate:modelValue": _cache[15] || (_cache[15] = ($event) => ((poolName).value = $event)),
                                placeholder: "例如：下周 TSR 芬兰仿真底图池"
                            }, null, 512), [
                                [vModelText, poolName.value]
                            ])
                        ]),
                        createBaseVNode("div", _hoisted_26, [
                            createBaseVNode("button", {
                                type: "button",
                                class: "btn secondary",
                                style: { "flex": "1" },
                                disabled: cleaning.value,
                                onClick: _cache[16] || (_cache[16] = ($event) => (sourceMode.value === 'raw_dir' ? runAnalyzeRawDir(false) : runCleanProject(false)))
                            }, [
                                createBaseVNode("span", null, toDisplayString(cleaning.value ? "分析中…" : "分析并生成清洗池"), 1)
                            ], 8, _hoisted_27),
                            createBaseVNode("button", {
                                type: "button",
                                class: "btn",
                                style: { "flex": "1" },
                                disabled: cleaning.value,
                                onClick: _cache[17] || (_cache[17] = ($event) => (sourceMode.value === 'raw_dir' ? runAnalyzeRawDir(true) : runCleanProject(true)))
                            }, [
                                createBaseVNode("span", null, toDisplayString(cleaning.value ? "处理中…" : "清洗并送入仿真 →"), 1)
                            ], 8, _hoisted_28)
                        ])
                    ]),
                    createCommentVNode(" 右侧：已建清洗池列表（含去重比例与质量确认入口） "),
                    createBaseVNode("div", _hoisted_29, [
                        createBaseVNode("div", _hoisted_30, [
                            createBaseVNode("table", _hoisted_31, [
                                _cache[51] || (_cache[51] = createBaseVNode("colgroup", null, [
                                    createBaseVNode("col", { style: { "width": "28%" } }),
                                    createBaseVNode("col", { style: { "width": "58px" } }),
                                    createBaseVNode("col", { style: { "width": "112px" } }),
                                    createBaseVNode("col", { style: { "width": "118px" } }),
                                    createBaseVNode("col", { style: { "width": "92px" } }),
                                    createBaseVNode("col", { style: { "width": "186px" } })
                                ], -1)),
                                _cache[52] || (_cache[52] = createBaseVNode("thead", null, [
                                    createBaseVNode("tr", null, [
                                        createBaseVNode("th", null, "清洗池名称 / 索引 ID"),
                                        createBaseVNode("th", null, "模块"),
                                        createBaseVNode("th", null, "有效 / 扫描帧"),
                                        createBaseVNode("th", null, "去重比例 / 质检"),
                                        createBaseVNode("th", null, "创建时间"),
                                        createBaseVNode("th", { class: "col-sticky-right" }, "确认与交付下游")
                                    ])
                                ], -1)),
                                createBaseVNode("tbody", null, [
                                    (!pools.value.length)
                                        ? (openBlock(), createElementBlock("tr", _hoisted_32, [...(_cache[49] || (_cache[49] = [
                                                createBaseVNode("td", {
                                                    colspan: "6",
                                                    class: "muted",
                                                    style: { "text-align": "center", "height": "90px" }
                                                }, " 暂无清洗池。在左侧指定原始目录或选择 Mining 项目即可生成零拷贝清洗池 ", -1)
                                            ]))]))
                                        : createCommentVNode("v-if", true),
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(pools.value, (p) => {
                                        return (openBlock(), createElementBlock("tr", {
                                            key: p.pool_id
                                        }, [
                                            createBaseVNode("td", null, [
                                                createBaseVNode("div", _hoisted_33, [
                                                    createBaseVNode("strong", {
                                                        title: p.name
                                                    }, toDisplayString(p.name), 9, _hoisted_34),
                                                    createBaseVNode("div", _hoisted_35, [
                                                        createBaseVNode("span", {
                                                            title: p.common_dir
                                                        }, toDisplayString(p.pool_id), 9, _hoisted_36)
                                                    ])
                                                ])
                                            ]),
                                            createBaseVNode("td", null, [
                                                createBaseVNode("span", {
                                                    class: normalizeClass(["badge", p.module.toLowerCase()])
                                                }, toDisplayString(p.module), 3)
                                            ]),
                                            createBaseVNode("td", null, [
                                                (p.state === 'running')
                                                    ? (openBlock(), createElementBlock("div", _hoisted_37, [
                                                        _cache[50] || (_cache[50] = createBaseVNode("span", { class: "badge running" }, [
                                                            createBaseVNode("i", { class: "status-lamp running" }),
                                                            createTextVNode("运行中")
                                                        ], -1)),
                                                        createBaseVNode("span", _hoisted_38, toDisplayString(p.frame_count) + "/" + toDisplayString(p.target_frames || "…"), 1)
                                                    ]))
                                                    : (p.state === 'failed')
                                                        ? (openBlock(), createElementBlock("div", _hoisted_39, [
                                                            createBaseVNode("span", {
                                                                class: "badge failed",
                                                                title: p.error
                                                            }, "失败", 8, _hoisted_40)
                                                        ]))
                                                        : (openBlock(), createElementBlock(Fragment, { key: 2 }, [
                                                            createBaseVNode("div", _hoisted_41, toDisplayString(p.frame_count) + " 帧", 1),
                                                            createBaseVNode("div", _hoisted_42, "扫描 " + toDisplayString(p.scanned_count || p.frame_count), 1)
                                                        ], 64))
                                            ]),
                                            createBaseVNode("td", null, [
                                                createBaseVNode("div", _hoisted_43, " 去重 " + toDisplayString(p.dedup_ratio || 0) + "% (-" + toDisplayString(p.dedup_dropped || 0) + ") ", 1),
                                                (p.quality_dropped > 0)
                                                    ? (openBlock(), createElementBlock("div", _hoisted_44, " 质检过滤 -" + toDisplayString(p.quality_dropped), 1))
                                                    : createCommentVNode("v-if", true)
                                            ]),
                                            createBaseVNode("td", _hoisted_45, toDisplayString(formatTime(p.created_at)), 1),
                                            createBaseVNode("td", _hoisted_46, [
                                                createBaseVNode("div", _hoisted_47, [
                                                    createBaseVNode("button", {
                                                        type: "button",
                                                        class: "btn sm secondary",
                                                        onClick: ($event) => (openPoolConfirm(p))
                                                    }, " 质量确认 ", 8, _hoisted_48),
                                                    createBaseVNode("button", {
                                                        type: "button",
                                                        class: "btn sm",
                                                        onClick: ($event) => (sendToWorkbench(p))
                                                    }, " 送入仿真 ", 8, _hoisted_49),
                                                    createBaseVNode("button", {
                                                        type: "button",
                                                        class: "icon-btn",
                                                        title: "删除",
                                                        onClick: ($event) => (deletePool(p))
                                                    }, [
                                                        createVNode(_sfc_main$1, {
                                                            name: "trash",
                                                            size: 13
                                                        })
                                                    ], 8, _hoisted_50)
                                                ])
                                            ])
                                        ]));
                                    }), 128))
                                ])
                            ])
                        ]),
                        createCommentVNode(" 下游交付质量与分布确认单 "),
                        (inspectPool.value)
                            ? (openBlock(), createElementBlock("div", _hoisted_51, [
                                createBaseVNode("div", _hoisted_52, [
                                    createBaseVNode("div", _hoisted_53, [
                                        createBaseVNode("strong", _hoisted_54, "下游交付质量与分布确认：" + toDisplayString(inspectPool.value.name), 1),
                                        createBaseVNode("span", _hoisted_55, "去重率 " + toDisplayString(inspectPool.value.dedup_ratio || 0) + "%", 1),
                                        createBaseVNode("span", _hoisted_56, "可交付 " + toDisplayString(inspectPool.value.frame_count) + " 帧", 1)
                                    ]),
                                    createBaseVNode("div", _hoisted_57, [
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: "btn sm",
                                            onClick: _cache[18] || (_cache[18] = ($event) => (sendToWorkbench(inspectPool.value)))
                                        }, "确认合格 · 送入仿真 →"),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: "btn sm secondary",
                                            onClick: _cache[19] || (_cache[19] = ($event) => (inspectPool.value = null))
                                        }, "收起")
                                    ])
                                ]),
                                (inspectPool.value.quality_summary?.time_dist?.length)
                                    ? (openBlock(), createElementBlock("div", _hoisted_58, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(inspectPool.value.quality_summary.time_dist, (t) => {
                                            return (openBlock(), createElementBlock("span", {
                                                key: t.name,
                                                class: "badge neutral"
                                            }, [
                                                createTextVNode(toDisplayString(t.name) + "：", 1),
                                                createBaseVNode("b", _hoisted_59, toDisplayString(t.count), 1),
                                                _cache[53] || (_cache[53] = createTextVNode(" 帧 ", -1))
                                            ]));
                                        }), 128)),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList((inspectPool.value.quality_summary.res_dist || []), (r) => {
                                            return (openBlock(), createElementBlock("span", {
                                                key: r.name,
                                                class: "badge neutral"
                                            }, [
                                                createTextVNode(" 分辨率 " + toDisplayString(r.name) + "：", 1),
                                                createBaseVNode("b", _hoisted_60, toDisplayString(r.count), 1)
                                            ]));
                                        }), 128))
                                    ]))
                                    : createCommentVNode("v-if", true),
                                createBaseVNode("div", _hoisted_61, [
                                    createBaseVNode("div", _hoisted_62, [
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: inspectTimeFilter.value === '' }),
                                            onClick: _cache[20] || (_cache[20] = ($event) => (setInspectTimeFilter('')))
                                        }, "全部", 2),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: inspectTimeFilter.value === 'day' }),
                                            onClick: _cache[21] || (_cache[21] = ($event) => (setInspectTimeFilter('day')))
                                        }, "仅看白天", 2),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: inspectTimeFilter.value === 'night' }),
                                            onClick: _cache[22] || (_cache[22] = ($event) => (setInspectTimeFilter('night')))
                                        }, "仅看黑夜/暗光", 2)
                                    ]),
                                    createBaseVNode("div", _hoisted_63, [
                                        createBaseVNode("span", _hoisted_64, "共 " + toDisplayString(inspectFilteredTotal.value) + " 帧 · 第 " + toDisplayString(inspectPage.value) + " / " + toDisplayString(inspectTotalPages.value) + " 页", 1),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: "btn sm secondary",
                                            disabled: inspectPage.value <= 1 || inspectLoading.value,
                                            onClick: _cache[23] || (_cache[23] = ($event) => (fetchPoolPage(inspectPool.value.pool_id, inspectPage.value - 1)))
                                        }, "上一页", 8, _hoisted_65),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: "btn sm secondary",
                                            disabled: inspectPage.value >= inspectTotalPages.value || inspectLoading.value,
                                            onClick: _cache[24] || (_cache[24] = ($event) => (fetchPoolPage(inspectPool.value.pool_id, inspectPage.value + 1)))
                                        }, "下一页", 8, _hoisted_66)
                                    ])
                                ]),
                                (inspectLoading.value)
                                    ? (openBlock(), createElementBlock("div", _hoisted_67, "正在加载本页原图与标签…"))
                                    : (inspectSamples.value.length)
                                        ? (openBlock(), createElementBlock("div", _hoisted_68, [
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(inspectSamples.value, (sf) => {
                                                return (openBlock(), createElementBlock("div", {
                                                    key: sf.asset_id,
                                                    style: { "background": "#0D141D", "border": "1px solid var(--border)", "border-radius": "6px", "overflow": "hidden", "cursor": "pointer" },
                                                    onClick: ($event) => (previewFrame.value = sf)
                                                }, [
                                                    createBaseVNode("img", {
                                                        src: thumbUrl(sf.path, 320),
                                                        alt: sf.name,
                                                        loading: "lazy",
                                                        style: { "width": "100%", "height": "78px", "object-fit": "cover", "display": "block" }
                                                    }, null, 8, _hoisted_70),
                                                    createBaseVNode("div", _hoisted_71, [
                                                        createBaseVNode("span", _hoisted_72, toDisplayString(sf.time_tag), 1),
                                                        (tsrBoxCount(sf) > 0)
                                                            ? (openBlock(), createElementBlock("span", _hoisted_73, " TSR " + toDisplayString(tsrBoxCount(sf)) + " 框 ", 1))
                                                            : (openBlock(), createElementBlock("span", _hoisted_74, "无 TSR"))
                                                    ])
                                                ], 8, _hoisted_69));
                                            }), 128))
                                        ]))
                                        : createCommentVNode("v-if", true)
                            ]))
                            : createCommentVNode("v-if", true)
                    ])
                ]),
                createCommentVNode(" 已有 Mining 项目实时分布与样本预览（基于像素亮度 + YOLO 检测） "),
                createBaseVNode("div", _hoisted_75, [
                    createBaseVNode("div", _hoisted_76, [
                        createBaseVNode("div", _hoisted_77, [
                            _cache[55] || (_cache[55] = createBaseVNode("strong", { style: { "font-size": "14px" } }, "Mining 历史项目分布看板（像素亮度昼夜判定 + YOLO 标签）", -1)),
                            withDirectives(createBaseVNode("select", {
                                "onUpdate:modelValue": _cache[25] || (_cache[25] = ($event) => ((selectedProject).value = $event)),
                                style: { "min-width": "220px" }
                            }, [
                                _cache[54] || (_cache[54] = createBaseVNode("option", { value: "" }, "全部项目", -1)),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(projects.value, (p) => {
                                    return (openBlock(), createElementBlock("option", {
                                        key: p.id,
                                        value: p.name
                                    }, toDisplayString(p.display_name) + " (" + toDisplayString(formatNum(p.asset_count)) + " 帧) ", 9, _hoisted_78));
                                }), 128))
                            ], 512), [
                                [vModelSelect, selectedProject.value]
                            ])
                        ]),
                        (stats.value)
                            ? (openBlock(), createElementBlock("span", _hoisted_79, " 总帧 " + toDisplayString(formatNum(stats.value.total_assets)) + " · 抽样 " + toDisplayString(stats.value.sampled) + " 帧 ", 1))
                            : createCommentVNode("v-if", true)
                    ]),
                    (statsLoading.value)
                        ? (openBlock(), createElementBlock("div", _hoisted_80, "正在读取像素亮度与 YOLO 分布…"))
                        : (stats.value)
                            ? (openBlock(), createElementBlock("div", _hoisted_81, [
                                createBaseVNode("div", _hoisted_82, [
                                    _cache[56] || (_cache[56] = createBaseVNode("div", {
                                        class: "muted",
                                        style: { "font-size": "11.5px", "margin-bottom": "8px" }
                                    }, "昼夜光照分布（基于图像真实像素亮度）", -1)),
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(stats.value.time_dist, (item) => {
                                        return (openBlock(), createElementBlock("div", {
                                            key: item.name,
                                            style: { "display": "flex", "align-items": "center", "gap": "8px", "margin-bottom": "6px", "font-size": "12px" }
                                        }, [
                                            createBaseVNode("span", _hoisted_83, toDisplayString(item.name), 1),
                                            createBaseVNode("div", _hoisted_84, [
                                                createBaseVNode("i", {
                                                    style: normalizeStyle({ width: barPct(item.count, stats.value.time_dist) })
                                                }, null, 4)
                                            ]),
                                            createBaseVNode("span", _hoisted_85, toDisplayString(item.count), 1)
                                        ]));
                                    }), 128))
                                ]),
                                createBaseVNode("div", _hoisted_86, [
                                    _cache[57] || (_cache[57] = createBaseVNode("div", {
                                        class: "muted",
                                        style: { "font-size": "11.5px", "margin-bottom": "8px" }
                                    }, "天气标签分布", -1)),
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(stats.value.weather_dist, (item) => {
                                        return (openBlock(), createElementBlock("div", {
                                            key: item.name,
                                            style: { "display": "flex", "align-items": "center", "gap": "8px", "margin-bottom": "6px", "font-size": "12px" }
                                        }, [
                                            createBaseVNode("span", _hoisted_87, toDisplayString(item.name), 1),
                                            createBaseVNode("div", _hoisted_88, [
                                                createBaseVNode("i", {
                                                    style: normalizeStyle({ width: barPct(item.count, stats.value.weather_dist) })
                                                }, null, 4)
                                            ]),
                                            createBaseVNode("span", _hoisted_89, toDisplayString(item.count), 1)
                                        ]));
                                    }), 128))
                                ]),
                                createBaseVNode("div", _hoisted_90, [
                                    _cache[58] || (_cache[58] = createBaseVNode("div", {
                                        class: "muted",
                                        style: { "font-size": "11.5px", "margin-bottom": "8px" }
                                    }, "YOLO 检测标签（点击填入筛选词）", -1)),
                                    createBaseVNode("div", _hoisted_91, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(stats.value.label_dist.slice(0, 10), (item) => {
                                            return (openBlock(), createElementBlock("button", {
                                                key: item.name,
                                                type: "button",
                                                class: "badge neutral",
                                                style: { "cursor": "pointer", "border": "1px solid var(--border)" },
                                                onClick: ($event) => { sourceMode.value = 'mining_project'; keyword.value = item.name; }
                                            }, [
                                                createBaseVNode("span", null, toDisplayString(item.name), 1),
                                                createBaseVNode("b", _hoisted_93, toDisplayString(item.count), 1)
                                            ], 8, _hoisted_92));
                                        }), 128))
                                    ])
                                ])
                            ]))
                            : createCommentVNode("v-if", true),
                    (stats.value && stats.value.samples.length)
                        ? (openBlock(), createElementBlock("div", _hoisted_94, [
                            (openBlock(true), createElementBlock(Fragment, null, renderList(stats.value.samples.slice(0, 8), (sf) => {
                                return (openBlock(), createElementBlock("div", {
                                    key: sf.asset_id,
                                    style: { "background": "#0D141D", "border": "1px solid var(--border)", "border-radius": "6px", "overflow": "hidden", "cursor": "pointer" },
                                    onClick: ($event) => (previewFrame.value = sf)
                                }, [
                                    createBaseVNode("img", {
                                        src: thumbUrl(sf.path, 360),
                                        alt: sf.name,
                                        loading: "lazy",
                                        style: { "width": "100%", "height": "88px", "object-fit": "cover", "display": "block" }
                                    }, null, 8, _hoisted_96),
                                    createBaseVNode("div", _hoisted_97, [
                                        createBaseVNode("span", _hoisted_98, toDisplayString(sf.time_tag), 1),
                                        (tsrBoxCount(sf) > 0)
                                            ? (openBlock(), createElementBlock("span", _hoisted_99, " TSR " + toDisplayString(tsrBoxCount(sf)) + " 框 ", 1))
                                            : (openBlock(), createElementBlock("span", _hoisted_100, "无 TSR"))
                                    ])
                                ], 8, _hoisted_95));
                            }), 128))
                        ]))
                        : createCommentVNode("v-if", true)
                ]),
                createCommentVNode(" 图片与 Label 叠框大图查看弹窗 "),
                (previewFrame.value)
                    ? (openBlock(), createElementBlock("div", {
                        key: 0,
                        style: { "position": "fixed", "inset": "0", "background": "rgba(0,0,0,0.78)", "z-index": "1200", "display": "flex", "align-items": "center", "justify-content": "center", "padding": "24px" },
                        onClick: _cache[31] || (_cache[31] = withModifiers(($event) => (previewFrame.value = null), ["self"]))
                    }, [
                        createBaseVNode("div", _hoisted_101, [
                            createBaseVNode("div", _hoisted_102, [
                                createBaseVNode("div", _hoisted_103, [
                                    createBaseVNode("strong", null, toDisplayString(previewFrame.value.name), 1),
                                    createBaseVNode("span", _hoisted_104, toDisplayString(previewFrame.value.time_tag), 1),
                                    createBaseVNode("span", _hoisted_105, "TSR " + toDisplayString(tsrBoxCount(previewFrame.value)) + " 框", 1),
                                    (!tsrOnlyBoxes.value)
                                        ? (openBlock(), createElementBlock("span", _hoisted_106, "全部 " + toDisplayString(previewFrame.value.boxes.length) + " 框", 1))
                                        : createCommentVNode("v-if", true)
                                ]),
                                createBaseVNode("div", _hoisted_107, [
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm secondary",
                                        onClick: _cache[26] || (_cache[26] = ($event) => (stepPreviewFrame(-1)))
                                    }, "← 上一帧"),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm secondary",
                                        onClick: _cache[27] || (_cache[27] = ($event) => (stepPreviewFrame(1)))
                                    }, "下一帧 →"),
                                    createBaseVNode("label", _hoisted_108, [
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[28] || (_cache[28] = ($event) => ((tsrOnlyBoxes).value = $event)),
                                            type: "checkbox"
                                        }, null, 512), [
                                            [vModelCheckbox, tsrOnlyBoxes.value]
                                        ]),
                                        _cache[59] || (_cache[59] = createBaseVNode("span", null, "仅看 TSR 标牌框", -1))
                                    ]),
                                    createBaseVNode("label", _hoisted_109, [
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[29] || (_cache[29] = ($event) => ((showBoxes).value = $event)),
                                            type: "checkbox"
                                        }, null, 512), [
                                            [vModelCheckbox, showBoxes.value]
                                        ]),
                                        _cache[60] || (_cache[60] = createBaseVNode("span", null, "显示框", -1))
                                    ]),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm secondary",
                                        onClick: _cache[30] || (_cache[30] = ($event) => (previewFrame.value = null))
                                    }, "关闭")
                                ])
                            ]),
                            createBaseVNode("div", _hoisted_110, [
                                createBaseVNode("img", {
                                    src: thumbUrl(previewFrame.value.path, 1280),
                                    alt: previewFrame.value.name,
                                    style: { "width": "100%", "display": "block" }
                                }, null, 8, _hoisted_111),
                                (showBoxes.value && previewFrame.value.width > 0 && previewFrame.value.height > 0)
                                    ? (openBlock(), createElementBlock("svg", {
                                        key: 0,
                                        viewBox: `0 0 ${previewFrame.value.width} ${previewFrame.value.height}`,
                                        style: { "position": "absolute", "inset": "0", "width": "100%", "height": "100%", "pointer-events": "none" }
                                    }, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(visiblePreviewBoxes.value, (b, idx) => {
                                            return (openBlock(), createElementBlock("g", { key: idx }, [
                                                createBaseVNode("rect", {
                                                    x: b.box[0],
                                                    y: b.box[1],
                                                    width: Math.max(2, b.box[2] - b.box[0]),
                                                    height: Math.max(2, b.box[3] - b.box[1]),
                                                    fill: isTsrBox(b) ? 'rgba(251, 191, 36, 0.16)' : 'rgba(34, 197, 139, 0.10)',
                                                    stroke: isTsrBox(b) ? '#FBBF24' : '#22C58B',
                                                    "stroke-width": isTsrBox(b) ? 4 : 2
                                                }, null, 8, _hoisted_113),
                                                createBaseVNode("text", {
                                                    x: b.box[0],
                                                    y: Math.max(22, b.box[1] - 6),
                                                    fill: isTsrBox(b) ? '#FBBF24' : '#22C58B',
                                                    "font-size": "22",
                                                    "font-weight": "700"
                                                }, toDisplayString(isTsrBox(b) ? 'TSR · ' : '') + toDisplayString(b.label) + " " + toDisplayString((b.confidence * 100).toFixed(0)) + "% ", 9, _hoisted_114)
                                            ]));
                                        }), 128))
                                    ], 8, _hoisted_112))
                                    : createCommentVNode("v-if", true)
                            ]),
                            createBaseVNode("div", _hoisted_115, " 原图路径：" + toDisplayString(previewFrame.value.path), 1)
                        ])
                    ]))
                    : createCommentVNode("v-if", true)
            ]));
        };
    }
});

export { _sfc_main as default };
