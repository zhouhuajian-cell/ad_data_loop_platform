import { d as defineComponent, u as useUiStore, w as watch, o as onMounted, a as onUnmounted, c as createElementBlock, b as createCommentVNode, e as createBaseVNode, n as normalizeClass, f as createTextVNode, t as toDisplayString, g as createVNode, _ as _sfc_main$1, h as withDirectives, v as vModelSelect, F as Fragment, r as renderList, i as createStaticVNode, j as vModelText, k as vModelCheckbox, l as withCtx, m as _sfc_main$2, p as withModifiers, q as ref, s as computed, x as useRouter, y as useRoute, z as openBlock, A as normalizeStyle } from './index-Cbz-8TDP.js';

const _hoisted_1 = { class: "page" };
const _hoisted_2 = { class: "page-head" };
const _hoisted_3 = { style: { "display": "flex", "align-items": "center", "gap": "14px" } };
const _hoisted_4 = { class: "tabs" };
const _hoisted_5 = { class: "head-actions" };
const _hoisted_6 = ["disabled"];
const _hoisted_7 = {
    key: 0,
    class: "panel",
    style: { "padding": "18px 20px", "display": "flex", "flex-direction": "column", "gap": "14px", "border-color": "rgba(50, 125, 245, 0.4)" }
};
const _hoisted_8 = { style: { "display": "flex", "align-items": "center", "justify-content": "space-between", "gap": "12px" } };
const _hoisted_9 = { style: { "display": "grid", "grid-template-columns": "repeat(4, minmax(0, 1fr))", "gap": "14px" } };
const _hoisted_10 = { style: { "display": "flex", "flex-direction": "column", "gap": "6px", "grid-column": "span 2" } };
const _hoisted_11 = { value: "" };
const _hoisted_12 = ["value"];
const _hoisted_13 = { style: { "display": "flex", "flex-direction": "column", "gap": "6px" } };
const _hoisted_14 = { style: { "display": "flex", "flex-direction": "column", "gap": "6px" } };
const _hoisted_15 = {
    key: 0,
    style: { "display": "flex", "flex-direction": "column", "gap": "6px", "grid-column": "span 4" }
};
const _hoisted_16 = { style: { "display": "flex", "flex-direction": "column", "gap": "6px" } };
const _hoisted_17 = { style: { "display": "flex", "flex-direction": "column", "gap": "6px" } };
const _hoisted_18 = { style: { "display": "flex", "flex-direction": "column", "gap": "6px" } };
const _hoisted_19 = { style: { "display": "grid", "grid-template-columns": "1fr 1fr", "gap": "8px" } };
const _hoisted_20 = { style: { "display": "flex", "flex-direction": "column", "gap": "6px" } };
const _hoisted_21 = { style: { "display": "flex", "flex-direction": "column", "gap": "6px" } };
const _hoisted_22 = { style: { "display": "flex", "align-items": "center", "justify-content": "space-between", "gap": "16px", "flex-wrap": "wrap", "padding-top": "4px", "border-top": "1px solid var(--border-subtle)" } };
const _hoisted_23 = { style: { "display": "flex", "align-items": "center", "gap": "18px", "flex-wrap": "wrap" } };
const _hoisted_24 = {
    style: { "display": "flex", "align-items": "center", "gap": "6px", "font-size": "13px", "cursor": "pointer" },
    title: "开启后自动从上次扫描断点向后遍历，并跳过历史清洗池已入库图片"
};
const _hoisted_25 = { style: { "display": "flex", "align-items": "center", "gap": "6px", "font-size": "13px", "cursor": "pointer" } };
const _hoisted_26 = { style: { "display": "flex", "align-items": "center", "gap": "6px", "font-size": "13px", "cursor": "pointer" } };
const _hoisted_27 = ["disabled"];
const _hoisted_28 = { class: "stat-row" };
const _hoisted_29 = { class: "stat-card blue" };
const _hoisted_30 = { class: "stat-card" };
const _hoisted_31 = { class: "stat-card warn" };
const _hoisted_32 = { class: "stat-card green" };
const _hoisted_33 = { class: "filters" };
const _hoisted_34 = { class: "filter-right" };
const _hoisted_35 = { class: "search-box" };
const _hoisted_36 = { class: "table-wrap" };
const _hoisted_37 = { class: "data-table" };
const _hoisted_38 = { key: 0 };
const _hoisted_39 = ["onClick"];
const _hoisted_40 = { class: "task-title-cell" };
const _hoisted_41 = ["title"];
const _hoisted_42 = { class: "task-id-sub mono" };
const _hoisted_43 = ["title"];
const _hoisted_44 = { class: "progress-cell" };
const _hoisted_45 = { class: "progress-meta-row mono" };
const _hoisted_46 = { class: "progress-tags" };
const _hoisted_47 = { class: "pm-valid" };
const _hoisted_48 = { class: "pm-scan" };
const _hoisted_49 = {
    class: "mono",
    style: { "color": "#F5B84B", "font-weight": "600" }
};
const _hoisted_50 = { class: "mono muted" };
const _hoisted_51 = { class: "row-actions" };
const _hoisted_52 = ["onClick"];
const _hoisted_53 = ["onClick"];
const _hoisted_54 = ["disabled", "onClick"];
const _hoisted_55 = ["onClick"];
const _hoisted_56 = { style: { "display": "flex", "flex-direction": "column", "gap": "14px" } };
const _hoisted_57 = {
    class: "panel",
    style: { "padding": "14px 16px", "display": "flex", "align-items": "center", "justify-content": "space-between", "gap": "12px", "flex-wrap": "wrap" }
};
const _hoisted_58 = { style: { "display": "flex", "align-items": "center", "gap": "10px" } };
const _hoisted_59 = ["value"];
const _hoisted_60 = {
    key: 0,
    class: "muted mono",
    style: { "font-size": "12px" }
};
const _hoisted_61 = {
    key: 0,
    class: "panel muted",
    style: { "padding": "36px", "text-align": "center" }
};
const _hoisted_62 = { style: { "display": "grid", "grid-template-columns": "repeat(3, minmax(0, 1fr))", "gap": "14px" } };
const _hoisted_63 = {
    class: "panel",
    style: { "padding": "14px 16px" }
};
const _hoisted_64 = { style: { "width": "72px", "flex-shrink": "0" } };
const _hoisted_65 = {
    class: "progress-track",
    style: { "flex": "1" }
};
const _hoisted_66 = {
    class: "mono muted",
    style: { "width": "42px", "text-align": "right" }
};
const _hoisted_67 = {
    class: "panel",
    style: { "padding": "14px 16px" }
};
const _hoisted_68 = { style: { "width": "96px", "flex-shrink": "0" } };
const _hoisted_69 = {
    class: "progress-track done",
    style: { "flex": "1" }
};
const _hoisted_70 = {
    class: "mono muted",
    style: { "width": "42px", "text-align": "right" }
};
const _hoisted_71 = {
    class: "panel",
    style: { "padding": "14px 16px" }
};
const _hoisted_72 = { style: { "display": "flex", "flex-wrap": "wrap", "gap": "6px" } };
const _hoisted_73 = ["onClick"];
const _hoisted_74 = {
    class: "mono",
    style: { "margin-left": "4px", "color": "#6EA8FE" }
};
const _hoisted_75 = {
    key: 0,
    style: { "display": "grid", "grid-template-columns": "repeat(auto-fill, minmax(170px, 1fr))", "gap": "10px" }
};
const _hoisted_76 = ["onClick"];
const _hoisted_77 = ["src", "alt"];
const _hoisted_78 = { style: { "padding": "6px 8px", "display": "flex", "justify-content": "space-between", "font-size": "11.5px" } };
const _hoisted_79 = { class: "muted" };
const _hoisted_80 = {
    key: 0,
    class: "mono",
    style: { "color": "#FBBF24", "font-weight": "700" }
};
const _hoisted_81 = {
    key: 1,
    class: "mono muted"
};
const _hoisted_82 = {
    key: 0,
    style: { "display": "flex", "flex-direction": "column", "gap": "14px" }
};
const _hoisted_83 = { style: { "display": "flex", "align-items": "center", "justify-content": "space-between", "flex-wrap": "wrap", "gap": "8px" } };
const _hoisted_84 = { style: { "display": "flex", "gap": "6px", "flex-wrap": "wrap" } };
const _hoisted_85 = {
    class: "mono",
    style: { "margin-left": "4px" }
};
const _hoisted_86 = ["disabled"];
const _hoisted_87 = { style: { "display": "flex", "align-items": "center", "justify-content": "space-between", "flex-wrap": "wrap", "gap": "8px" } };
const _hoisted_88 = { class: "tabs" };
const _hoisted_89 = { style: { "display": "flex", "align-items": "center", "gap": "8px", "font-size": "12px" } };
const _hoisted_90 = { class: "muted mono" };
const _hoisted_91 = ["disabled"];
const _hoisted_92 = ["disabled"];
const _hoisted_93 = {
    key: 0,
    class: "muted",
    style: { "padding": "40px 0", "text-align": "center" }
};
const _hoisted_94 = {
    key: 1,
    style: { "display": "grid", "grid-template-columns": "repeat(4, minmax(0, 1fr))", "gap": "8px" }
};
const _hoisted_95 = ["onClick"];
const _hoisted_96 = ["src", "alt"];
const _hoisted_97 = { style: { "padding": "5px 7px", "font-size": "11px", "display": "flex", "justify-content": "space-between", "align-items": "center" } };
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
    style: { "width": "min(1100px, 95vw)", "max-height": "92vh", "overflow": "auto", "padding": "16px", "display": "flex", "flex-direction": "column", "gap": "12px" }
};
const _hoisted_102 = { style: { "display": "flex", "align-items": "center", "justify-content": "space-between", "gap": "10px" } };
const _hoisted_103 = { style: { "display": "flex", "align-items": "center", "gap": "8px" } };
const _hoisted_104 = { class: "badge neutral" };
const _hoisted_105 = { class: "badge warn" };
const _hoisted_106 = { style: { "display": "flex", "align-items": "center", "gap": "10px" } };
const _hoisted_107 = { style: { "display": "flex", "align-items": "center", "gap": "5px", "font-size": "12px", "cursor": "pointer" } };
const _hoisted_108 = { style: { "display": "flex", "align-items": "center", "gap": "5px", "font-size": "12px", "cursor": "pointer" } };
const _hoisted_109 = { style: { "position": "relative", "width": "100%", "background": "#000", "border-radius": "8px", "overflow": "hidden" } };
const _hoisted_110 = ["src", "alt"];
const _hoisted_111 = ["viewBox"];
const _hoisted_112 = ["x", "y", "width", "height", "fill", "stroke", "stroke-width"];
const _hoisted_113 = ["x", "y", "fill"];
const inspectPageSize = 48;
const _sfc_main = defineComponent({
    __name: 'DataCleaningView',
    setup(__props) {
        const router = useRouter();
        const route = useRoute();
        const ui = useUiStore();
        const activeTab = ref("workspace");
        const createDrawerOpen = ref(false);
        const poolQuery = ref("");
        const sourceMode = ref("mining_project");
        const loading = ref(false);
        const statsLoading = ref(false);
        const submitting = ref(false);
        const totalAssets = ref(0);
        const projects = ref([]);
        const pools = ref([]);
        const stats = ref(null);
        const inspectPool = ref(null);
        const inspectSamples = ref([]);
        const inspectPage = ref(1);
        const inspectTotalPages = ref(1);
        const inspectFilteredTotal = ref(0);
        const inspectTimeFilter = ref("");
        const inspectLoading = ref(false);
        const previewFrame = ref(null);
        const showBoxes = ref(true);
        const tsrOnlyBoxes = ref(true);
        const selectedProject = ref("");
        const rawDir = ref("");
        const targetModule = ref("TSR");
        const country = ref("FI");
        const poolName = ref("");
        const keyword = ref("");
        const stride = ref(2);
        const dedupThreshold = ref(6);
        const maxFrames = ref(500);
        const dayQuota = ref(500);
        const duskQuota = ref(0);
        const nightQuota = ref(500);
        const requireTsr = ref(true);
        const dedup = ref(true);
        const incremental = ref(true);
        let pollTimer = null;
        const hasRunningPool = computed(() => pools.value.some((p) => p.state === "running"));
        const runningPoolCount = computed(() => pools.value.filter((p) => p.state === "running").length);
        const totalDeliveredFrames = computed(() => pools.value.reduce((acc, p) => acc + (p.state === "done" ? p.frame_count || 0 : 0), 0));
        const filteredPools = computed(() => {
            const q = poolQuery.value.trim().toLowerCase();
            if (!q)
                return pools.value;
            return pools.value.filter((p) => `${p.name} ${p.pool_id} ${p.project} ${p.module} ${p.country}`.toLowerCase().includes(q));
        });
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
        function thumbUrl(path, max = 400) {
            return `/api/mining/thumb?path=${encodeURIComponent(path)}&max=${max}`;
        }
        function poolProgressPct(p) {
            if (p.state === "done")
                return 100;
            if (p.state === "failed")
                return 100;
            const t = Math.max(1, p.target_frames || 1);
            return Math.max(2, Math.min(99.99, Number(((p.frame_count / t) * 100).toFixed(2))));
        }
        function poolProgressLabel(p) {
            if (p.state === "done")
                return "100.00%";
            const t = Math.max(1, p.target_frames || 1);
            const pct = Math.min(99.99, Math.max(0, (p.frame_count / t) * 100));
            return `${pct.toFixed(2)}%`;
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
        async function fetchPoolsOnly() {
            try {
                const pl = await fetch("/api/mining/pools").then((r) => r.json());
                pools.value = Array.isArray(pl.pools) ? pl.pools : [];
            }
            catch {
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
            if (activeTab.value === "analytics" && val !== undefined)
                fetchStats(val);
        });
        watch(activeTab, (tab) => {
            if (tab === "analytics" && !stats.value && selectedProject.value) {
                fetchStats(selectedProject.value);
            }
        });
        async function submitClean() {
            if (submitting.value)
                return;
            const isCustomDir = selectedProject.value === "__CUSTOM_DIR__";
            if (isCustomDir && !rawDir.value.trim()) {
                ui.toast("请输入自定义目录路径", "warn");
                return;
            }
            submitting.value = true;
            try {
                const url = isCustomDir ? "/api/mining/analyze_dir" : "/api/mining/clean";
                const body = isCustomDir
                    ? {
                        source_dir: rawDir.value.trim(),
                        module: targetModule.value,
                        country: country.value,
                        name: poolName.value.trim(),
                        stride: stride.value,
                        dedup_threshold: dedup.value ? dedupThreshold.value : 0,
                        day_quota: dayQuota.value,
                        dusk_quota: duskQuota.value,
                        night_quota: nightQuota.value,
                        max_frames: maxFrames.value,
                        require_tsr: requireTsr.value,
                        incremental: incremental.value,
                    }
                    : {
                        project: selectedProject.value,
                        module: targetModule.value,
                        country: country.value,
                        name: poolName.value.trim(),
                        keyword: keyword.value.trim(),
                        stride: stride.value,
                        max_frames: maxFrames.value,
                        day_quota: dayQuota.value,
                        dusk_quota: duskQuota.value,
                        night_quota: nightQuota.value,
                        require_tsr: requireTsr.value,
                        dedup: dedup.value,
                        incremental: incremental.value,
                    };
                const r = await fetch(url, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(body),
                });
                const d = await r.json();
                if (!r.ok || !d.ok)
                    throw new Error(d.error || "提交失败");
                ui.toast(`清洗任务已启动（${d.pool_id}），自动执行 TSR 标牌检测`, "success");
                poolName.value = "";
                createDrawerOpen.value = false;
                await fetchPoolsOnly();
            }
            catch (e) {
                ui.toast(String(e.message || e), "error");
            }
            finally {
                submitting.value = false;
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
        async function stopPool(pool) {
            if (!window.confirm(`确认截停「${pool.name}」并保留当前已产出的 ${pool.frame_count} 帧作为可用清洗池？`))
                return;
            try {
                const r = await fetch("/api/mining/pool/stop", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ pool_id: pool.pool_id }),
                });
                const d = await r.json();
                if (!r.ok || !d.ok)
                    throw new Error(d.error || "截停失败");
                ui.toast(`已截停并保存 ${d.frame_count} 帧有效清洗数据`, "success");
                await fetchPoolsOnly();
            }
            catch (e) {
                ui.toast(String(e.message || e), "error");
            }
        }
        async function deletePool(pool) {
            if (!window.confirm(`删除清洗池「${pool.name}」？（仅删除索引，不删原图）`))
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
                ui.toast("已删除清洗池", "info");
                await fetchPoolsOnly();
            }
            catch (e) {
                ui.toast(String(e.message || e), "error");
            }
        }
        function onKeyDown(e) {
            if (!previewFrame.value)
                return;
            if (e.key === "Escape")
                previewFrame.value = null;
            else if (e.key === "ArrowLeft")
                stepPreviewFrame(-1);
            else if (e.key === "ArrowRight")
                stepPreviewFrame(1);
        }
        onMounted(async () => {
            await fetchAll(false);
            const poolId = String(route.query.pool_id || "");
            if (poolId) {
                const pool = pools.value.find((item) => item.pool_id === poolId);
                if (pool)
                    await openPoolConfirm(pool);
                else
                    ui.toast("未找到该清洗池，可能已被删除", "warn");
            }
            window.addEventListener("keydown", onKeyDown);
            pollTimer = window.setInterval(() => {
                if (!document.hidden && hasRunningPool.value) {
                    fetchPoolsOnly();
                }
            }, 3000);
        });
        onUnmounted(() => {
            window.removeEventListener("keydown", onKeyDown);
            if (pollTimer)
                window.clearInterval(pollTimer);
        });
        return (_ctx, _cache) => {
            return (openBlock(), createElementBlock("div", _hoisted_1, [
                createCommentVNode(" 简洁高级顶栏 "),
                createBaseVNode("div", _hoisted_2, [
                    createBaseVNode("div", _hoisted_3, [
                        _cache[37] || (_cache[37] = createBaseVNode("h1", null, "数据清洗", -1)),
                        createBaseVNode("div", _hoisted_4, [
                            createBaseVNode("button", {
                                type: "button",
                                class: normalizeClass({ active: activeTab.value === 'workspace' }),
                                onClick: _cache[0] || (_cache[0] = ($event) => (activeTab.value = 'workspace'))
                            }, [
                                _cache[35] || (_cache[35] = createTextVNode(" 清洗工作台 ", -1)),
                                createBaseVNode("small", null, toDisplayString(pools.value.length), 1)
                            ], 2),
                            createBaseVNode("button", {
                                type: "button",
                                class: normalizeClass({ active: activeTab.value === 'analytics' }),
                                onClick: _cache[1] || (_cache[1] = ($event) => (activeTab.value = 'analytics'))
                            }, [
                                _cache[36] || (_cache[36] = createTextVNode(" 项目数据分布 ", -1)),
                                createBaseVNode("small", null, toDisplayString(formatNum(totalAssets.value)), 1)
                            ], 2)
                        ])
                    ]),
                    createBaseVNode("div", _hoisted_5, [
                        createBaseVNode("button", {
                            type: "button",
                            class: "btn secondary",
                            disabled: loading.value,
                            onClick: _cache[2] || (_cache[2] = ($event) => (fetchAll(true)))
                        }, [
                            createVNode(_sfc_main$1, {
                                name: "refresh",
                                size: 14
                            }),
                            createBaseVNode("span", null, toDisplayString(loading.value ? "同步中…" : "刷新"), 1)
                        ], 8, _hoisted_6),
                        createBaseVNode("button", {
                            type: "button",
                            class: "btn",
                            onClick: _cache[3] || (_cache[3] = ($event) => (createDrawerOpen.value = !createDrawerOpen.value))
                        }, [
                            createVNode(_sfc_main$1, {
                                name: createDrawerOpen.value ? 'close' : 'plus',
                                size: 15
                            }, null, 8, ["name"]),
                            createBaseVNode("span", null, toDisplayString(createDrawerOpen.value ? "收起新建面板" : "新建清洗任务"), 1)
                        ])
                    ])
                ]),
                createCommentVNode(" 点击全展开：全宽新建零拷贝清洗任务面板 "),
                (createDrawerOpen.value)
                    ? (openBlock(), createElementBlock("div", _hoisted_7, [
                        createBaseVNode("div", _hoisted_8, [
                            _cache[38] || (_cache[38] = createBaseVNode("div", null, [
                                createBaseVNode("strong", { style: { "font-size": "15px" } }, "新建零拷贝清洗任务"),
                                createBaseVNode("span", {
                                    class: "muted",
                                    style: { "font-size": "12px", "margin-left": "10px" }
                                }, "自动执行昼夜亮度判定、感知去重与 tsr_sign.pt 标牌检测")
                            ], -1)),
                            createBaseVNode("button", {
                                type: "button",
                                class: "btn sm secondary",
                                onClick: _cache[4] || (_cache[4] = ($event) => (createDrawerOpen.value = false))
                            }, "收起")
                        ]),
                        createBaseVNode("div", _hoisted_9, [
                            createBaseVNode("div", _hoisted_10, [
                                _cache[40] || (_cache[40] = createBaseVNode("span", {
                                    class: "muted",
                                    style: { "font-size": "12px" }
                                }, "数据仓来源（已有项目或自定义目录）", -1)),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[5] || (_cache[5] = ($event) => ((selectedProject).value = $event)),
                                    style: { "width": "100%", "height": "36px" }
                                }, [
                                    createBaseVNode("option", _hoisted_11, "全部项目（跨库 " + toDisplayString(formatNum(totalAssets.value)) + " 帧）", 1),
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(projects.value, (p) => {
                                        return (openBlock(), createElementBlock("option", {
                                            key: p.id,
                                            value: p.name
                                        }, toDisplayString(p.display_name) + " (" + toDisplayString(formatNum(p.asset_count)) + " 帧) ", 9, _hoisted_12));
                                    }), 128)),
                                    _cache[39] || (_cache[39] = createBaseVNode("option", { value: "__CUSTOM_DIR__" }, "+ 指定自定义目录路径…", -1))
                                ], 512), [
                                    [vModelSelect, selectedProject.value]
                                ])
                            ]),
                            createBaseVNode("div", _hoisted_13, [
                                _cache[42] || (_cache[42] = createBaseVNode("span", {
                                    class: "muted",
                                    style: { "font-size": "12px" }
                                }, "下游仿真模块", -1)),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[6] || (_cache[6] = ($event) => ((targetModule).value = $event)),
                                    style: { "width": "100%", "height": "36px" }
                                }, [...(_cache[41] || (_cache[41] = [
                                        createBaseVNode("option", { value: "TSR" }, "TSR 标牌", -1),
                                        createBaseVNode("option", { value: "OBJ" }, "OBJ 目标", -1),
                                        createBaseVNode("option", { value: "GND" }, "GND 标线", -1)
                                    ]))], 512), [
                                    [vModelSelect, targetModule.value]
                                ])
                            ]),
                            createBaseVNode("div", _hoisted_14, [
                                _cache[44] || (_cache[44] = createBaseVNode("span", {
                                    class: "muted",
                                    style: { "font-size": "12px" }
                                }, "国家 / 区域", -1)),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[7] || (_cache[7] = ($event) => ((country).value = $event)),
                                    style: { "width": "100%", "height": "36px" }
                                }, [...(_cache[43] || (_cache[43] = [
                                        createStaticVNode("<option value=\"FI\">芬兰 FI</option><option value=\"DE\">德国 DE</option><option value=\"EU\">欧洲 EU</option><option value=\"CN\">中国 CN</option><option value=\"BR\">巴西 BR</option><option value=\"TH\">泰国 TH</option>", 6)
                                    ]))], 512), [
                                    [vModelSelect, country.value]
                                ])
                            ]),
                            (selectedProject.value === '__CUSTOM_DIR__')
                                ? (openBlock(), createElementBlock("div", _hoisted_15, [
                                    _cache[45] || (_cache[45] = createBaseVNode("span", {
                                        class: "muted",
                                        style: { "font-size": "12px" }
                                    }, "自定义原始目录路径（支持 Linux / W:\\ 网盘路径）", -1)),
                                    withDirectives(createBaseVNode("input", {
                                        "onUpdate:modelValue": _cache[8] || (_cache[8] = ($event) => ((rawDir).value = $event)),
                                        style: { "width": "100%", "height": "36px" },
                                        placeholder: "/mnt/Data_Platform/... 或 W:\\..."
                                    }, null, 512), [
                                        [vModelText, rawDir.value]
                                    ])
                                ]))
                                : createCommentVNode("v-if", true),
                            createBaseVNode("div", _hoisted_16, [
                                _cache[46] || (_cache[46] = createBaseVNode("span", {
                                    class: "muted",
                                    style: { "font-size": "12px" }
                                }, "白天配额 (帧)", -1)),
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[9] || (_cache[9] = ($event) => ((dayQuota).value = $event)),
                                    type: "number",
                                    min: "0",
                                    max: "10000",
                                    step: "100",
                                    style: { "width": "100%", "height": "36px" }
                                }, null, 512), [
                                    [
                                        vModelText,
                                        dayQuota.value,
                                        void 0,
                                        { number: true }
                                    ]
                                ])
                            ]),
                            createBaseVNode("div", _hoisted_17, [
                                _cache[47] || (_cache[47] = createBaseVNode("span", {
                                    class: "muted",
                                    style: { "font-size": "12px" }
                                }, "黄昏配额 (帧)", -1)),
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[10] || (_cache[10] = ($event) => ((duskQuota).value = $event)),
                                    type: "number",
                                    min: "0",
                                    max: "10000",
                                    step: "100",
                                    style: { "width": "100%", "height": "36px" }
                                }, null, 512), [
                                    [
                                        vModelText,
                                        duskQuota.value,
                                        void 0,
                                        { number: true }
                                    ]
                                ])
                            ]),
                            createBaseVNode("div", _hoisted_18, [
                                _cache[48] || (_cache[48] = createBaseVNode("span", {
                                    class: "muted",
                                    style: { "font-size": "12px" }
                                }, "夜晚配额 (帧)", -1)),
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[11] || (_cache[11] = ($event) => ((nightQuota).value = $event)),
                                    type: "number",
                                    min: "0",
                                    max: "10000",
                                    step: "100",
                                    style: { "width": "100%", "height": "36px" }
                                }, null, 512), [
                                    [
                                        vModelText,
                                        nightQuota.value,
                                        void 0,
                                        { number: true }
                                    ]
                                ])
                            ]),
                            createBaseVNode("div", _hoisted_19, [
                                createBaseVNode("div", _hoisted_20, [
                                    _cache[49] || (_cache[49] = createBaseVNode("span", {
                                        class: "muted",
                                        style: { "font-size": "12px" }
                                    }, "步长", -1)),
                                    withDirectives(createBaseVNode("input", {
                                        "onUpdate:modelValue": _cache[12] || (_cache[12] = ($event) => ((stride).value = $event)),
                                        type: "number",
                                        min: "1",
                                        max: "100",
                                        style: { "width": "100%", "height": "36px" }
                                    }, null, 512), [
                                        [
                                            vModelText,
                                            stride.value,
                                            void 0,
                                            { number: true }
                                        ]
                                    ])
                                ]),
                                createBaseVNode("div", _hoisted_21, [
                                    _cache[50] || (_cache[50] = createBaseVNode("span", {
                                        class: "muted",
                                        style: { "font-size": "12px" }
                                    }, "去重阈值", -1)),
                                    withDirectives(createBaseVNode("input", {
                                        "onUpdate:modelValue": _cache[13] || (_cache[13] = ($event) => ((dedupThreshold).value = $event)),
                                        type: "number",
                                        min: "0",
                                        max: "20",
                                        style: { "width": "100%", "height": "36px" }
                                    }, null, 512), [
                                        [
                                            vModelText,
                                            dedupThreshold.value,
                                            void 0,
                                            { number: true }
                                        ]
                                    ])
                                ])
                            ])
                        ]),
                        createBaseVNode("div", _hoisted_22, [
                            createBaseVNode("div", _hoisted_23, [
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[14] || (_cache[14] = ($event) => ((poolName).value = $event)),
                                    style: { "width": "260px", "height": "34px" },
                                    placeholder: "清洗池名称（可选，留空自动命名）"
                                }, null, 512), [
                                    [vModelText, poolName.value]
                                ]),
                                createBaseVNode("label", _hoisted_24, [
                                    withDirectives(createBaseVNode("input", {
                                        "onUpdate:modelValue": _cache[15] || (_cache[15] = ($event) => ((incremental).value = $event)),
                                        type: "checkbox"
                                    }, null, 512), [
                                        [vModelCheckbox, incremental.value]
                                    ]),
                                    _cache[51] || (_cache[51] = createBaseVNode("span", null, "增量遍历", -1))
                                ]),
                                createBaseVNode("label", _hoisted_25, [
                                    withDirectives(createBaseVNode("input", {
                                        "onUpdate:modelValue": _cache[16] || (_cache[16] = ($event) => ((requireTsr).value = $event)),
                                        type: "checkbox"
                                    }, null, 512), [
                                        [vModelCheckbox, requireTsr.value]
                                    ]),
                                    _cache[52] || (_cache[52] = createBaseVNode("span", null, "必含 TSR 标牌", -1))
                                ]),
                                createBaseVNode("label", _hoisted_26, [
                                    withDirectives(createBaseVNode("input", {
                                        "onUpdate:modelValue": _cache[17] || (_cache[17] = ($event) => ((dedup).value = $event)),
                                        type: "checkbox"
                                    }, null, 512), [
                                        [vModelCheckbox, dedup.value]
                                    ]),
                                    _cache[53] || (_cache[53] = createBaseVNode("span", null, "感知去重", -1))
                                ])
                            ]),
                            createBaseVNode("button", {
                                type: "button",
                                class: "btn",
                                style: { "min-width": "180px", "height": "36px" },
                                disabled: submitting.value,
                                onClick: submitClean
                            }, [
                                createBaseVNode("span", null, toDisplayString(submitting.value ? "提交中…" : "启动零拷贝清洗任务"), 1)
                            ], 8, _hoisted_27)
                        ])
                    ]))
                    : createCommentVNode("v-if", true),
                createCommentVNode(" 顶部 4 格 KPI 概览卡（与任务中心视觉统一） "),
                createBaseVNode("div", _hoisted_28, [
                    createBaseVNode("div", _hoisted_29, [
                        _cache[54] || (_cache[54] = createBaseVNode("span", null, "Mining 索引总帧数", -1)),
                        createBaseVNode("b", null, toDisplayString(formatNum(totalAssets.value)), 1)
                    ]),
                    createBaseVNode("div", _hoisted_30, [
                        _cache[55] || (_cache[55] = createBaseVNode("span", null, "已建清洗池", -1)),
                        createBaseVNode("b", null, toDisplayString(pools.value.length), 1)
                    ]),
                    createBaseVNode("div", _hoisted_31, [
                        _cache[56] || (_cache[56] = createBaseVNode("span", null, "运行中清洗任务", -1)),
                        createBaseVNode("b", null, toDisplayString(runningPoolCount.value), 1)
                    ]),
                    createBaseVNode("div", _hoisted_32, [
                        _cache[57] || (_cache[57] = createBaseVNode("span", null, "已验证可交付帧", -1)),
                        createBaseVNode("b", null, toDisplayString(formatNum(totalDeliveredFrames.value)), 1)
                    ])
                ]),
                createCommentVNode(" TAB 1: 全宽清洗池列表（无左右挤压、无下方留白） "),
                (activeTab.value === 'workspace')
                    ? (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                        createBaseVNode("div", _hoisted_33, [
                            _cache[58] || (_cache[58] = createBaseVNode("div", {
                                class: "muted",
                                style: { "font-size": "12.5px" }
                            }, " 点击任意行或「质检」可侧滑分页查看全部帧与 TSR 标牌框 ", -1)),
                            createBaseVNode("div", _hoisted_34, [
                                createBaseVNode("div", _hoisted_35, [
                                    createVNode(_sfc_main$1, {
                                        name: "search",
                                        size: 14
                                    }),
                                    withDirectives(createBaseVNode("input", {
                                        "onUpdate:modelValue": _cache[18] || (_cache[18] = ($event) => ((poolQuery).value = $event)),
                                        placeholder: "搜索清洗池名称 / ID / 项目…"
                                    }, null, 512), [
                                        [vModelText, poolQuery.value]
                                    ])
                                ])
                            ])
                        ]),
                        createBaseVNode("div", _hoisted_36, [
                            createBaseVNode("table", _hoisted_37, [
                                _cache[63] || (_cache[63] = createBaseVNode("colgroup", null, [
                                    createBaseVNode("col", { style: { "width": "25%" } }),
                                    createBaseVNode("col", { style: { "width": "58px" } }),
                                    createBaseVNode("col", { style: { "width": "13%" } }),
                                    createBaseVNode("col", { style: { "width": "92px" } }),
                                    createBaseVNode("col", { style: { "width": "224px" } }),
                                    createBaseVNode("col", { style: { "width": "76px" } }),
                                    createBaseVNode("col", { style: { "width": "92px" } }),
                                    createBaseVNode("col", { style: { "width": "166px" } })
                                ], -1)),
                                _cache[64] || (_cache[64] = createBaseVNode("thead", null, [
                                    createBaseVNode("tr", null, [
                                        createBaseVNode("th", null, "清洗池名称 / ID"),
                                        createBaseVNode("th", null, "模块"),
                                        createBaseVNode("th", null, "来源项目"),
                                        createBaseVNode("th", null, "状态"),
                                        createBaseVNode("th", null, "进度"),
                                        createBaseVNode("th", null, "去重率"),
                                        createBaseVNode("th", null, "创建时间"),
                                        createBaseVNode("th", { class: "col-sticky-right" }, "操作")
                                    ])
                                ], -1)),
                                createBaseVNode("tbody", null, [
                                    (!filteredPools.value.length)
                                        ? (openBlock(), createElementBlock("tr", _hoisted_38, [...(_cache[59] || (_cache[59] = [
                                                createBaseVNode("td", {
                                                    colspan: "8",
                                                    class: "muted",
                                                    style: { "text-align": "center", "height": "110px" }
                                                }, " 暂无清洗池，点击右上角「+ 新建清洗任务」即可发起零拷贝清洗与 TSR 标牌检测 ", -1)
                                            ]))]))
                                        : createCommentVNode("v-if", true),
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(filteredPools.value, (p) => {
                                        return (openBlock(), createElementBlock("tr", {
                                            key: p.pool_id,
                                            style: { "cursor": "pointer" },
                                            onClick: ($event) => (openPoolConfirm(p))
                                        }, [
                                            createBaseVNode("td", null, [
                                                createBaseVNode("div", _hoisted_40, [
                                                    createBaseVNode("strong", {
                                                        title: p.name
                                                    }, toDisplayString(p.name), 9, _hoisted_41),
                                                    createBaseVNode("div", _hoisted_42, toDisplayString(p.pool_id), 1)
                                                ])
                                            ]),
                                            createBaseVNode("td", null, [
                                                createBaseVNode("span", {
                                                    class: normalizeClass(["badge", p.module.toLowerCase()])
                                                }, toDisplayString(p.module), 3)
                                            ]),
                                            createBaseVNode("td", {
                                                title: p.project
                                            }, toDisplayString(p.project), 9, _hoisted_43),
                                            createBaseVNode("td", null, [
                                                createBaseVNode("span", {
                                                    class: normalizeClass(["badge", p.state === 'running' ? 'running' : p.state === 'failed' ? 'failed' : 'done'])
                                                }, [
                                                    createBaseVNode("i", {
                                                        class: normalizeClass(["status-lamp", p.state === 'running' ? 'running' : p.state === 'failed' ? 'failed' : 'done'])
                                                    }, null, 2),
                                                    createTextVNode(" " + toDisplayString(p.state === "running" ? "运行中" : p.state === "failed" ? "失败" : "已完成"), 1)
                                                ], 2)
                                            ]),
                                            createBaseVNode("td", null, [
                                                createBaseVNode("div", _hoisted_44, [
                                                    createBaseVNode("div", _hoisted_45, [
                                                        createBaseVNode("div", _hoisted_46, [
                                                            createBaseVNode("span", _hoisted_47, [
                                                                _cache[60] || (_cache[60] = createTextVNode("有效 ", -1)),
                                                                createBaseVNode("b", null, [
                                                                    createTextVNode(toDisplayString(p.frame_count), 1),
                                                                    (p.target_frames)
                                                                        ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                                                            createTextVNode("/" + toDisplayString(p.target_frames), 1)
                                                                        ], 64))
                                                                        : createCommentVNode("v-if", true)
                                                                ])
                                                            ]),
                                                            (p.scanned_count)
                                                                ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                                                    _cache[62] || (_cache[62] = createBaseVNode("span", { class: "pm-sep" }, "·", -1)),
                                                                    createBaseVNode("span", _hoisted_48, [
                                                                        _cache[61] || (_cache[61] = createTextVNode("已扫 ", -1)),
                                                                        createBaseVNode("b", null, toDisplayString(formatNum(p.scanned_count)), 1)
                                                                    ])
                                                                ], 64))
                                                                : createCommentVNode("v-if", true)
                                                        ]),
                                                        createBaseVNode("span", {
                                                            class: normalizeClass(["pm-pct", p.state === 'running' ? 'running' : p.state === 'failed' ? 'failed' : 'done'])
                                                        }, toDisplayString(poolProgressLabel(p)), 3)
                                                    ]),
                                                    createBaseVNode("div", {
                                                        class: normalizeClass(["progress-track", p.state === 'running' ? 'running' : p.state === 'failed' ? 'failed' : 'done'])
                                                    }, [
                                                        createBaseVNode("span", {
                                                            class: "progress-fill",
                                                            style: normalizeStyle({ width: poolProgressPct(p) + '%' })
                                                        }, null, 4)
                                                    ], 2)
                                                ])
                                            ]),
                                            createBaseVNode("td", _hoisted_49, toDisplayString(p.dedup_ratio || 0) + "% ", 1),
                                            createBaseVNode("td", _hoisted_50, toDisplayString(formatTime(p.created_at)), 1),
                                            createBaseVNode("td", {
                                                class: "col-sticky-right",
                                                onClick: _cache[19] || (_cache[19] = withModifiers(() => { }, ["stop"]))
                                            }, [
                                                createBaseVNode("div", _hoisted_51, [
                                                    createBaseVNode("button", {
                                                        type: "button",
                                                        class: "btn sm secondary",
                                                        onClick: ($event) => (openPoolConfirm(p))
                                                    }, "质检", 8, _hoisted_52),
                                                    (p.state === 'running')
                                                        ? (openBlock(), createElementBlock("button", {
                                                            key: 0,
                                                            type: "button",
                                                            class: "btn sm secondary",
                                                            style: { "color": "#F5B84B", "border-color": "rgba(245, 184, 75, 0.45)" },
                                                            title: "提前结束扫描并保留当前已产出的全部有效帧",
                                                            onClick: ($event) => (stopPool(p))
                                                        }, " 截停 ", 8, _hoisted_53))
                                                        : (openBlock(), createElementBlock("button", {
                                                            key: 1,
                                                            type: "button",
                                                            class: "btn sm",
                                                            disabled: p.state !== 'done',
                                                            onClick: ($event) => (sendToWorkbench(p))
                                                        }, "送入仿真", 8, _hoisted_54)),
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
                                                    ], 8, _hoisted_55)
                                                ])
                                            ])
                                        ], 8, _hoisted_39));
                                    }), 128))
                                ])
                            ])
                        ])
                    ], 64))
                    : (openBlock(), createElementBlock(Fragment, { key: 2 }, [
                        createCommentVNode(" TAB 2: 项目数据分布（独立清爽看板） "),
                        createBaseVNode("div", _hoisted_56, [
                            createBaseVNode("div", _hoisted_57, [
                                createBaseVNode("div", _hoisted_58, [
                                    _cache[66] || (_cache[66] = createBaseVNode("strong", { style: { "font-size": "13.5px" } }, "切换项目", -1)),
                                    withDirectives(createBaseVNode("select", {
                                        "onUpdate:modelValue": _cache[20] || (_cache[20] = ($event) => ((selectedProject).value = $event)),
                                        style: { "min-width": "240px" }
                                    }, [
                                        _cache[65] || (_cache[65] = createBaseVNode("option", { value: "" }, "全部项目", -1)),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(projects.value, (p) => {
                                            return (openBlock(), createElementBlock("option", {
                                                key: p.id,
                                                value: p.name
                                            }, toDisplayString(p.display_name) + " (" + toDisplayString(formatNum(p.asset_count)) + " 帧) ", 9, _hoisted_59));
                                        }), 128))
                                    ], 512), [
                                        [vModelSelect, selectedProject.value]
                                    ])
                                ]),
                                (stats.value)
                                    ? (openBlock(), createElementBlock("span", _hoisted_60, " 总帧 " + toDisplayString(formatNum(stats.value.total_assets)) + " · 抽样 " + toDisplayString(stats.value.sampled) + " 帧 ", 1))
                                    : createCommentVNode("v-if", true)
                            ]),
                            (statsLoading.value)
                                ? (openBlock(), createElementBlock("div", _hoisted_61, "正在分析项目像素亮度与标签分布…"))
                                : (stats.value)
                                    ? (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                                        createBaseVNode("div", _hoisted_62, [
                                            createBaseVNode("div", _hoisted_63, [
                                                _cache[67] || (_cache[67] = createBaseVNode("div", {
                                                    class: "muted",
                                                    style: { "font-size": "12px", "margin-bottom": "10px" }
                                                }, "昼夜光照分布", -1)),
                                                (openBlock(true), createElementBlock(Fragment, null, renderList(stats.value.time_dist, (item) => {
                                                    return (openBlock(), createElementBlock("div", {
                                                        key: item.name,
                                                        style: { "display": "flex", "align-items": "center", "gap": "8px", "margin-bottom": "8px", "font-size": "12.5px" }
                                                    }, [
                                                        createBaseVNode("span", _hoisted_64, toDisplayString(item.name), 1),
                                                        createBaseVNode("div", _hoisted_65, [
                                                            createBaseVNode("i", {
                                                                style: normalizeStyle({ width: barPct(item.count, stats.value.time_dist) })
                                                            }, null, 4)
                                                        ]),
                                                        createBaseVNode("span", _hoisted_66, toDisplayString(item.count), 1)
                                                    ]));
                                                }), 128))
                                            ]),
                                            createBaseVNode("div", _hoisted_67, [
                                                _cache[68] || (_cache[68] = createBaseVNode("div", {
                                                    class: "muted",
                                                    style: { "font-size": "12px", "margin-bottom": "10px" }
                                                }, "天气场景分布", -1)),
                                                (openBlock(true), createElementBlock(Fragment, null, renderList(stats.value.weather_dist, (item) => {
                                                    return (openBlock(), createElementBlock("div", {
                                                        key: item.name,
                                                        style: { "display": "flex", "align-items": "center", "gap": "8px", "margin-bottom": "8px", "font-size": "12.5px" }
                                                    }, [
                                                        createBaseVNode("span", _hoisted_68, toDisplayString(item.name), 1),
                                                        createBaseVNode("div", _hoisted_69, [
                                                            createBaseVNode("i", {
                                                                style: normalizeStyle({ width: barPct(item.count, stats.value.weather_dist) })
                                                            }, null, 4)
                                                        ]),
                                                        createBaseVNode("span", _hoisted_70, toDisplayString(item.count), 1)
                                                    ]));
                                                }), 128))
                                            ]),
                                            createBaseVNode("div", _hoisted_71, [
                                                _cache[69] || (_cache[69] = createBaseVNode("div", {
                                                    class: "muted",
                                                    style: { "font-size": "12px", "margin-bottom": "10px" }
                                                }, "热门检测标签", -1)),
                                                createBaseVNode("div", _hoisted_72, [
                                                    (openBlock(true), createElementBlock(Fragment, null, renderList(stats.value.label_dist.slice(0, 12), (item) => {
                                                        return (openBlock(), createElementBlock("button", {
                                                            key: item.name,
                                                            type: "button",
                                                            class: "badge neutral",
                                                            style: { "cursor": "pointer", "border": "1px solid var(--border)" },
                                                            onClick: ($event) => { keyword.value = item.name; activeTab.value = 'workspace'; sourceMode.value = 'mining_project'; }
                                                        }, [
                                                            createBaseVNode("span", null, toDisplayString(item.name), 1),
                                                            createBaseVNode("b", _hoisted_74, toDisplayString(item.count), 1)
                                                        ], 8, _hoisted_73));
                                                    }), 128))
                                                ])
                                            ])
                                        ]),
                                        (stats.value.samples.length)
                                            ? (openBlock(), createElementBlock("div", _hoisted_75, [
                                                (openBlock(true), createElementBlock(Fragment, null, renderList(stats.value.samples.slice(0, 12), (sf) => {
                                                    return (openBlock(), createElementBlock("div", {
                                                        key: sf.asset_id,
                                                        class: "panel",
                                                        style: { "overflow": "hidden", "cursor": "pointer" },
                                                        onClick: ($event) => (previewFrame.value = sf)
                                                    }, [
                                                        createBaseVNode("img", {
                                                            src: thumbUrl(sf.path, 360),
                                                            alt: sf.name,
                                                            loading: "lazy",
                                                            style: { "width": "100%", "height": "96px", "object-fit": "cover", "display": "block" }
                                                        }, null, 8, _hoisted_77),
                                                        createBaseVNode("div", _hoisted_78, [
                                                            createBaseVNode("span", _hoisted_79, toDisplayString(sf.time_tag), 1),
                                                            (tsrBoxCount(sf) > 0)
                                                                ? (openBlock(), createElementBlock("span", _hoisted_80, "TSR " + toDisplayString(tsrBoxCount(sf)) + " 框", 1))
                                                                : (openBlock(), createElementBlock("span", _hoisted_81, "无 TSR"))
                                                        ])
                                                    ], 8, _hoisted_76));
                                                }), 128))
                                            ]))
                                            : createCommentVNode("v-if", true)
                                    ], 64))
                                    : createCommentVNode("v-if", true)
                        ])
                    ], 2112)),
                createCommentVNode(" 右侧滑出：全量分页质量确认抽屉（不挤占主表格） "),
                createVNode(_sfc_main$2, {
                    open: Boolean(inspectPool.value),
                    title: inspectPool.value?.name || '清洗池质检',
                    subtitle: inspectPool.value ? `${inspectPool.value.pool_id} · 共 ${inspectPool.value.frame_count} 帧 · 去重 ${inspectPool.value.dedup_ratio || 0}%` : '',
                    width: "860px",
                    onClose: _cache[28] || (_cache[28] = ($event) => (inspectPool.value = null))
                }, {
                    default: withCtx(() => [
                        (inspectPool.value)
                            ? (openBlock(), createElementBlock("div", _hoisted_82, [
                                createCommentVNode(" 分布概览 + 快捷操作 "),
                                createBaseVNode("div", _hoisted_83, [
                                    createBaseVNode("div", _hoisted_84, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList((inspectPool.value.quality_summary?.time_dist || []), (t) => {
                                            return (openBlock(), createElementBlock("span", {
                                                key: t.name,
                                                class: "badge neutral"
                                            }, [
                                                createTextVNode(toDisplayString(t.name) + " ", 1),
                                                createBaseVNode("b", _hoisted_85, toDisplayString(t.count), 1)
                                            ]));
                                        }), 128)),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList((inspectPool.value.quality_summary?.res_dist || []), (r) => {
                                            return (openBlock(), createElementBlock("span", {
                                                key: r.name,
                                                class: "badge neutral"
                                            }, toDisplayString(r.name), 1));
                                        }), 128))
                                    ]),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm",
                                        disabled: inspectPool.value.state !== 'done',
                                        onClick: _cache[21] || (_cache[21] = ($event) => (sendToWorkbench(inspectPool.value)))
                                    }, " 确认合格 · 送入仿真 → ", 8, _hoisted_86)
                                ]),
                                createCommentVNode(" 昼夜筛选 + 分页 "),
                                createBaseVNode("div", _hoisted_87, [
                                    createBaseVNode("div", _hoisted_88, [
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: inspectTimeFilter.value === '' }),
                                            onClick: _cache[22] || (_cache[22] = ($event) => (setInspectTimeFilter('')))
                                        }, "全部", 2),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: inspectTimeFilter.value === 'day' }),
                                            onClick: _cache[23] || (_cache[23] = ($event) => (setInspectTimeFilter('day')))
                                        }, "白天", 2),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: inspectTimeFilter.value === 'dusk' }),
                                            onClick: _cache[24] || (_cache[24] = ($event) => (setInspectTimeFilter('dusk')))
                                        }, "黄昏", 2),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: inspectTimeFilter.value === 'night' }),
                                            onClick: _cache[25] || (_cache[25] = ($event) => (setInspectTimeFilter('night')))
                                        }, "夜晚", 2)
                                    ]),
                                    createBaseVNode("div", _hoisted_89, [
                                        createBaseVNode("span", _hoisted_90, toDisplayString(inspectFilteredTotal.value) + " 帧 · " + toDisplayString(inspectPage.value) + "/" + toDisplayString(inspectTotalPages.value) + " 页", 1),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: "btn sm secondary",
                                            disabled: inspectPage.value <= 1 || inspectLoading.value,
                                            onClick: _cache[26] || (_cache[26] = ($event) => (fetchPoolPage(inspectPool.value.pool_id, inspectPage.value - 1)))
                                        }, "上一页", 8, _hoisted_91),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: "btn sm secondary",
                                            disabled: inspectPage.value >= inspectTotalPages.value || inspectLoading.value,
                                            onClick: _cache[27] || (_cache[27] = ($event) => (fetchPoolPage(inspectPool.value.pool_id, inspectPage.value + 1)))
                                        }, "下一页", 8, _hoisted_92)
                                    ])
                                ]),
                                (inspectLoading.value)
                                    ? (openBlock(), createElementBlock("div", _hoisted_93, "正在加载本页原图与 TSR 标牌框…"))
                                    : (openBlock(), createElementBlock("div", _hoisted_94, [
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
                                                    style: { "width": "100%", "height": "92px", "object-fit": "cover", "display": "block" }
                                                }, null, 8, _hoisted_96),
                                                createBaseVNode("div", _hoisted_97, [
                                                    createBaseVNode("span", _hoisted_98, toDisplayString(sf.time_tag), 1),
                                                    (tsrBoxCount(sf) > 0)
                                                        ? (openBlock(), createElementBlock("span", _hoisted_99, "TSR " + toDisplayString(tsrBoxCount(sf)), 1))
                                                        : (openBlock(), createElementBlock("span", _hoisted_100, "无 TSR"))
                                                ])
                                            ], 8, _hoisted_95));
                                        }), 128))
                                    ]))
                            ]))
                            : createCommentVNode("v-if", true)
                    ]),
                    _: 1
                }, 8, ["open", "title", "subtitle"]),
                createCommentVNode(" 高清大图 + TSR 标牌叠框弹窗（支持键盘 ← → / Esc） "),
                (previewFrame.value)
                    ? (openBlock(), createElementBlock("div", {
                        key: 3,
                        style: { "position": "fixed", "inset": "0", "background": "rgba(0,0,0,0.82)", "backdrop-filter": "blur(4px)", "z-index": "1400", "display": "flex", "align-items": "center", "justify-content": "center", "padding": "24px" },
                        onClick: _cache[34] || (_cache[34] = withModifiers(($event) => (previewFrame.value = null), ["self"]))
                    }, [
                        createBaseVNode("div", _hoisted_101, [
                            createBaseVNode("div", _hoisted_102, [
                                createBaseVNode("div", _hoisted_103, [
                                    createBaseVNode("strong", null, toDisplayString(previewFrame.value.name), 1),
                                    createBaseVNode("span", _hoisted_104, toDisplayString(previewFrame.value.time_tag), 1),
                                    createBaseVNode("span", _hoisted_105, "TSR " + toDisplayString(tsrBoxCount(previewFrame.value)) + " 框", 1)
                                ]),
                                createBaseVNode("div", _hoisted_106, [
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm secondary",
                                        onClick: _cache[29] || (_cache[29] = ($event) => (stepPreviewFrame(-1)))
                                    }, "← 上一帧"),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm secondary",
                                        onClick: _cache[30] || (_cache[30] = ($event) => (stepPreviewFrame(1)))
                                    }, "下一帧 →"),
                                    createBaseVNode("label", _hoisted_107, [
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[31] || (_cache[31] = ($event) => ((tsrOnlyBoxes).value = $event)),
                                            type: "checkbox"
                                        }, null, 512), [
                                            [vModelCheckbox, tsrOnlyBoxes.value]
                                        ]),
                                        _cache[70] || (_cache[70] = createBaseVNode("span", null, "仅 TSR", -1))
                                    ]),
                                    createBaseVNode("label", _hoisted_108, [
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[32] || (_cache[32] = ($event) => ((showBoxes).value = $event)),
                                            type: "checkbox"
                                        }, null, 512), [
                                            [vModelCheckbox, showBoxes.value]
                                        ]),
                                        _cache[71] || (_cache[71] = createBaseVNode("span", null, "显示框", -1))
                                    ]),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm secondary",
                                        onClick: _cache[33] || (_cache[33] = ($event) => (previewFrame.value = null))
                                    }, "关闭")
                                ])
                            ]),
                            createBaseVNode("div", _hoisted_109, [
                                createBaseVNode("img", {
                                    src: thumbUrl(previewFrame.value.path, 1280),
                                    alt: previewFrame.value.name,
                                    style: { "width": "100%", "display": "block" }
                                }, null, 8, _hoisted_110),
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
                                                }, null, 8, _hoisted_112),
                                                createBaseVNode("text", {
                                                    x: b.box[0],
                                                    y: Math.max(22, b.box[1] - 6),
                                                    fill: isTsrBox(b) ? '#FBBF24' : '#22C58B',
                                                    "font-size": "22",
                                                    "font-weight": "700"
                                                }, toDisplayString(isTsrBox(b) ? "TSR · " : "") + toDisplayString(b.label) + " " + toDisplayString((b.confidence * 100).toFixed(0)) + "% ", 9, _hoisted_113)
                                            ]));
                                        }), 128))
                                    ], 8, _hoisted_111))
                                    : createCommentVNode("v-if", true)
                            ])
                        ])
                    ]))
                    : createCommentVNode("v-if", true)
            ]));
        };
    }
});

export { _sfc_main as default };
