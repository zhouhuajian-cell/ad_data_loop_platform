import { d as defineComponent, u as useRouter, a as useRoute, j as useUiStore, w as watch, r as ref, k as onMounted, l as onUnmounted, o as openBlock, c as createElementBlock, f as createCommentVNode, b as createBaseVNode, e as unref, t as toDisplayString, m as createVNode, _ as _sfc_main$1, F as Fragment, p as renderList, n as normalizeClass, q as withDirectives, v as vModelSelect, s as vModelText, x as createStaticVNode, y as vModelCheckbox, z as withCtx, A as _sfc_main$2, B as withModifiers, g as createBlock, i as computed, C as resolveComponent, D as createTextVNode, E as normalizeStyle } from './index-ewQRynnI.js';

const _hoisted_1 = { class: "page" };
const _hoisted_2 = { class: "page-head" };
const _hoisted_3 = { style: { "display": "flex", "align-items": "center", "gap": "14px" } };
const _hoisted_4 = { class: "tabs" };
const _hoisted_5 = { class: "tag-pill" };
const _hoisted_6 = { class: "head-actions" };
const _hoisted_7 = ["disabled"];
const _hoisted_8 = {
    key: 0,
    class: "panel",
    style: { "padding": "18px 20px", "display": "flex", "flex-direction": "column", "gap": "14px", "border-color": "rgba(50, 125, 245, 0.4)" }
};
const _hoisted_9 = { style: { "display": "flex", "align-items": "center", "justify-content": "space-between", "gap": "12px" } };
const _hoisted_10 = { class: "clean-module-grid" };
const _hoisted_11 = ["onClick"];
const _hoisted_12 = { class: "clean-source-tabs" };
const _hoisted_13 = { style: { "display": "grid", "grid-template-columns": "repeat(4, minmax(0, 1fr))", "gap": "14px" } };
const _hoisted_14 = {
    key: 0,
    class: "clean-source-field",
    style: { "grid-column": "span 3" }
};
const _hoisted_15 = { class: "clean-source-line" };
const _hoisted_16 = ["disabled"];
const _hoisted_17 = ["value"];
const _hoisted_18 = {
    key: 1,
    class: "muted"
};
const _hoisted_19 = {
    key: 1,
    class: "clean-source-field",
    style: { "grid-column": "span 3" }
};
const _hoisted_20 = { value: "" };
const _hoisted_21 = ["value"];
const _hoisted_22 = {
    key: 2,
    class: "clean-source-field",
    style: { "grid-column": "span 3" }
};
const _hoisted_23 = { class: "muted" };
const _hoisted_24 = { style: { "display": "flex", "flex-direction": "column", "gap": "6px" } };
const _hoisted_25 = ["value"];
const _hoisted_26 = {
    key: 3,
    class: "clean-source-field",
    style: { "grid-column": "1/-1" }
};
const _hoisted_27 = {
    class: "clean-source-line",
    style: { "flex-wrap": "wrap" }
};
const _hoisted_28 = ["onClick"];
const _hoisted_29 = {
    class: "clean-source-line",
    style: { "flex-wrap": "wrap", "max-height": "150px", "overflow": "auto" }
};
const _hoisted_30 = ["onClick"];
const _hoisted_31 = {
    key: 0,
    class: "muted"
};
const _hoisted_32 = {
    class: "clean-source-line",
    style: { "flex-wrap": "wrap" }
};
const _hoisted_33 = ["onClick"];
const _hoisted_34 = { class: "muted" };
const _hoisted_35 = { style: { "display": "flex", "flex-direction": "column", "gap": "6px" } };
const _hoisted_36 = { style: { "display": "flex", "flex-direction": "column", "gap": "6px" } };
const _hoisted_37 = {
    key: 0,
    class: "clean-source-field"
};
const _hoisted_38 = {
    key: 1,
    style: { "display": "flex", "flex-direction": "column", "gap": "6px" }
};
const _hoisted_39 = {
    key: 2,
    style: { "display": "flex", "flex-direction": "column", "gap": "6px" }
};
const _hoisted_40 = { class: "clean-source-field" };
const _hoisted_41 = { class: "clean-source-field" };
const _hoisted_42 = {
    key: 0,
    class: "clean-source-field"
};
const _hoisted_43 = {
    key: 0,
    style: { "display": "flex", "align-items": "center", "justify-content": "space-between", "gap": "16px", "flex-wrap": "wrap", "padding-top": "4px", "border-top": "1px solid var(--border-subtle)" }
};
const _hoisted_44 = { style: { "display": "flex", "align-items": "center", "gap": "14px", "flex-wrap": "wrap" } };
const _hoisted_45 = {
    key: 0,
    style: { "display": "flex", "align-items": "center", "gap": "6px", "font-size": "13px", "cursor": "pointer" },
    title: "开启后自动从上次扫描断点向后遍历，并跳过历史清洗池已入库图片"
};
const _hoisted_46 = {
    key: 1,
    style: { "display": "flex", "align-items": "center", "gap": "6px", "font-size": "13px", "cursor": "pointer" }
};
const _hoisted_47 = ["disabled"];
const _hoisted_48 = {
    key: 1,
    class: "clean-source-line",
    style: { "justify-content": "space-between" }
};
const _hoisted_49 = { class: "muted" };
const _hoisted_50 = ["disabled"];
const _hoisted_51 = ["disabled"];
const _hoisted_52 = { class: "stat-row" };
const _hoisted_53 = { class: "stat-card" };
const _hoisted_54 = { class: "stat-card warn" };
const _hoisted_55 = { class: "stat-card green" };
const _hoisted_56 = { class: "pool-list" };
const _hoisted_57 = { class: "filters" };
const _hoisted_58 = { class: "filter-right" };
const _hoisted_59 = { class: "search-box" };
const _hoisted_60 = { class: "table-wrap" };
const _hoisted_61 = { class: "data-table" };
const _hoisted_62 = { key: 0 };
const _hoisted_63 = ["onClick"];
const _hoisted_64 = { class: "task-title-cell" };
const _hoisted_65 = ["title"];
const _hoisted_66 = { class: "task-id-sub mono" };
const _hoisted_67 = ["title"];
const _hoisted_68 = { class: "progress-cell" };
const _hoisted_69 = { class: "progress-meta-row mono" };
const _hoisted_70 = { class: "progress-tags" };
const _hoisted_71 = { class: "pm-valid" };
const _hoisted_72 = { key: 0 };
const _hoisted_73 = { key: 1 };
const _hoisted_74 = { class: "pm-scan" };
const _hoisted_75 = {
    key: 1,
    class: "muted"
};
const _hoisted_76 = {
    class: "mono",
    style: { "color": "#F5B84B", "font-weight": "600" }
};
const _hoisted_77 = { class: "mono muted" };
const _hoisted_78 = { class: "row-actions" };
const _hoisted_79 = ["onClick"];
const _hoisted_80 = ["disabled", "onClick"];
const _hoisted_81 = ["disabled", "onClick"];
const _hoisted_82 = {
    key: 0,
    style: { "display": "flex", "flex-direction": "column", "gap": "14px" }
};
const _hoisted_83 = { style: { "display": "flex", "align-items": "center", "justify-content": "space-between", "flex-wrap": "wrap", "gap": "8px" } };
const _hoisted_84 = { style: { "display": "flex", "gap": "6px", "flex-wrap": "wrap" } };
const _hoisted_85 = { key: 0 };
const _hoisted_86 = {
    class: "mono",
    style: { "margin-left": "4px" }
};
const _hoisted_87 = ["disabled"];
const _hoisted_88 = { style: { "display": "flex", "align-items": "center", "justify-content": "space-between", "flex-wrap": "wrap", "gap": "8px" } };
const _hoisted_89 = { class: "tabs" };
const _hoisted_90 = { style: { "display": "flex", "align-items": "center", "gap": "8px", "font-size": "12px" } };
const _hoisted_91 = { class: "muted mono" };
const _hoisted_92 = ["disabled"];
const _hoisted_93 = ["disabled"];
const _hoisted_94 = {
    key: 0,
    class: "muted",
    style: { "padding": "40px 0", "text-align": "center" }
};
const _hoisted_95 = {
    key: 1,
    style: { "display": "grid", "grid-template-columns": "repeat(4, minmax(0, 1fr))", "gap": "8px" }
};
const _hoisted_96 = ["onClick"];
const _hoisted_97 = ["src", "alt"];
const _hoisted_98 = { style: { "padding": "5px 7px", "font-size": "11px", "display": "flex", "justify-content": "space-between", "align-items": "center" } };
const _hoisted_99 = { class: "muted" };
const _hoisted_100 = {
    key: 0,
    class: "mono",
    style: { "color": "#FBBF24", "font-weight": "700" }
};
const _hoisted_101 = {
    key: 1,
    class: "mono muted"
};
const _hoisted_102 = {
    class: "panel",
    style: { "width": "min(1100px, 95vw)", "max-height": "92vh", "overflow": "auto", "padding": "16px", "display": "flex", "flex-direction": "column", "gap": "12px" }
};
const _hoisted_103 = { style: { "display": "flex", "align-items": "center", "justify-content": "space-between", "gap": "10px" } };
const _hoisted_104 = { style: { "display": "flex", "align-items": "center", "gap": "8px" } };
const _hoisted_105 = { class: "badge neutral" };
const _hoisted_106 = { class: "badge warn" };
const _hoisted_107 = { style: { "display": "flex", "align-items": "center", "gap": "10px" } };
const _hoisted_108 = { style: { "display": "flex", "align-items": "center", "gap": "5px", "font-size": "12px", "cursor": "pointer" } };
const _hoisted_109 = { style: { "display": "flex", "align-items": "center", "gap": "5px", "font-size": "12px", "cursor": "pointer" } };
const _hoisted_110 = { style: { "position": "relative", "width": "100%", "background": "#000", "border-radius": "8px", "overflow": "hidden" } };
const _hoisted_111 = ["src", "alt"];
const _hoisted_112 = ["viewBox"];
const _hoisted_113 = ["x", "y", "width", "height", "fill", "stroke", "stroke-width"];
const _hoisted_114 = ["x", "y", "fill"];
const inspectPageSize = 48;
const _sfc_main = defineComponent({
    __name: 'ProductionPreparation',
    setup(__props) {
        const router = useRouter();
        const route = useRoute();
        const ui = useUiStore();
        const createDrawerOpen = ref(false);
        function openRawImport() {
            createDrawerOpen.value = true;
        }
        const poolQuery = ref("");
        const sourceMode = ref("clip");
        const clipProjects = ref([]);
        const clipProject = ref("");
        const dimensions = ref({});
        const tagFilters = ref([]);
        const dimensionNames = { time: "时段", weather: "天气", scene: "道路场景", objects: "交通参与者", events: "事件", traffic_sign: "交通标志", road_shape: "道路形态", road_surface: "路面", junction: "路口", static_obstacles: "静态障碍物" };
        const filterDim = ref("time");
        const candidateCount = ref(null);
        const filterError = ref("");
        let filterRequest = 0;
        watch(clipProject, async (project) => {
            tagFilters.value = [];
            dimensions.value = {};
            if (!project)
                return;
            const region = project.split(/[_-]/)[0].toUpperCase();
            if (availableCountries.value.includes(region))
                country.value = region;
            try {
                const d = await fetch("/api/clip-flow?" + new URLSearchParams({ project, all_dims: "1", scope: "accepted" })).then(r => r.json());
                if (project === clipProject.value && d.ok)
                    dimensions.value = d.dimensions || {};
            }
            catch { }
        });
        watch([clipProject, tagFilters], async ([project]) => {
            const request = ++filterRequest;
            candidateCount.value = null;
            filterError.value = "";
            if (!project)
                return;
            try {
                const d = await fetch("/api/clip-flow/production-count?" + new URLSearchParams({ project, tag_filters: JSON.stringify(tagFilters.value) })).then(r => r.json());
                if (request !== filterRequest)
                    return;
                if (!d.ok)
                    throw new Error(d.error);
                candidateCount.value = d.count;
            }
            catch (e) {
                if (request === filterRequest)
                    filterError.value = String(e.message || e);
            }
        }, { deep: true });
        function toggleTag(dim, val) {
            const found = tagFilters.value.findIndex(x => x[0] === dim && x[1] === val);
            if (found >= 0)
                tagFilters.value = tagFilters.value.filter((_, i) => i !== found);
            else if (tagFilters.value.length < 30)
                tagFilters.value = [...tagFilters.value, [dim, val]];
        }
        const maxClips = ref(10);
        const clipDayQuota = ref(0), clipNightQuota = ref(0);
        const advancedOpen = ref(false);
        const loading = ref(false);
        const submitting = ref(false);
        const totalAssets = ref(0);
        const projects = ref([]);
        const pools = ref([]);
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
        const moduleName = computed(() => ({ TSR: "交通标牌", OBJ: "三维目标", GND: "道路标线" }[targetModule.value]));
        function chooseModule(module) {
            if (targetModule.value === module)
                return;
            targetModule.value = module;
            ui.setActiveModule(module === "OBJ" ? "obj" : module === "GND" ? "gnd" : "tsr");
            if (module !== "TSR") {
                sourceMode.value = "clip";
                clipSelection.value = null;
            }
        }
        function chooseSource(mode) {
            if (sourceMode.value === mode)
                return;
            sourceMode.value = mode;
            clipSelection.value = null;
            if (mode === "clip") {
                stride.value = 1;
                incremental.value = false;
                dayQuota.value = 0;
                nightQuota.value = 0;
            }
            else {
                stride.value = 2;
                incremental.value = true;
                dayQuota.value = 500;
                nightQuota.value = 500;
            }
        }
        function chooseClips() {
            router.push({ path: "/cleaning", query: { tab: "clips", project: clipProject.value, production: targetModule.value } });
        }
        function openSensorPath() {
            if (!rawDir.value.trim())
                return;
            router.push({ path: "/workbench", query: { module: targetModule.value.toLowerCase(), source: rawDir.value.trim(), country: country.value } });
        }
        const country = ref("FI");
        const poolName = ref("");
        const keyword = ref("");
        const stride = ref(1);
        const dedupThreshold = ref(3);
        const qualityPreset = ref("balanced");
        watch(qualityPreset, preset => {
            dedupThreshold.value = { balanced: 3, high_yield: 2, strict: 5 }[preset];
        });
        const availableCountries = ref([]);
        const regionNames = new Intl.DisplayNames(["zh-CN"], { type: "region" });
        async function loadCountries() {
            const res = await fetch("/api/tsr/library");
            if (!res.ok)
                throw new Error("素材库不可用");
            const body = await res.json();
            availableCountries.value = body.countries
                .filter((entry) => /^[A-Z]{2}$/.test(entry.country) && entry.count > 0)
                .map((entry) => entry.country);
        }
        async function validCountry(code) {
            if (!availableCountries.value.includes(code)) {
                try {
                    await loadCountries();
                }
                catch {
                    ui.toast("读取素材库失败，请重试", "warn");
                    return false;
                }
            }
            if (availableCountries.value.includes(code))
                return true;
            ui.toast("目标国家没有可用素材，请选择已有素材的国家重新建池", "warn");
            return false;
        }
        const maxFrames = ref(500);
        const dayQuota = ref(0);
        const nightQuota = ref(0);
        const requireTsr = ref(true);
        const dedup = ref(true);
        const incremental = ref(false);
        let pollTimer = null;
        const hasRunningPool = computed(() => pools.value.some((p) => p.state === "running" || p.state === "paused"));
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
        function thumbUrl(path, max = 400) {
            return `/api/mining/thumb?path=${encodeURIComponent(path)}&max=${max}`;
        }
        function poolProgressPct(p) {
            if (p.state === "done")
                return 100;
            if (p.state === "failed")
                return 100;
            const t = Math.max(1, p.target_clips || p.target_frames || 1);
            return Math.max(2, Math.min(99.99, Number((((p.target_clips ? p.clip_count || 0 : p.frame_count) / t) * 100).toFixed(2))));
        }
        function quotaGap(p) {
            return p.state === "done" ? Math.max(0, (p.target_clips || p.target_frames || 0) - (p.target_clips ? p.clip_count || 0 : p.frame_count)) : 0;
        }
        function poolProgressLabel(p) {
            if (p.state === "done")
                return "100.00%";
            const t = Math.max(1, p.target_clips || p.target_frames || 1);
            const pct = Math.min(99.99, Math.max(0, ((p.target_clips ? p.clip_count || 0 : p.frame_count) / t) * 100));
            return `${pct.toFixed(2)}%`;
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
                const [pr, pl, cp] = await Promise.all([
                    fetch(`/api/mining/projects${force ? "?force=1" : ""}`).then((r) => r.json()),
                    fetch("/api/mining/pools").then((r) => r.json()),
                    fetch("/api/clip-flow?page=1").then(r => r.json()).catch(() => ({ projects: [] })),
                ]);
                totalAssets.value = Number(pr.total_assets || 0);
                projects.value = Array.isArray(pr.projects) ? pr.projects.filter((p) => p.asset_count > 0 && !/^E2E_SI_/i.test(p.name)) : [];
                clipProjects.value = Array.isArray(cp.projects) ? cp.projects : [];
                if (!clipProject.value)
                    clipProject.value = clipProjects.value.find(p => p.project === cp.project)?.project || clipProjects.value[0]?.project || "";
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
        const clipSelection = ref(null);
        function useClips(project, ids) {
            sourceMode.value = "clip";
            clipProject.value = project;
            const region = project.split(/[_-]/)[0].toUpperCase();
            if (/^[A-Z]{2}$/.test(region) && availableCountries.value.includes(region))
                country.value = region;
            clipSelection.value = { project, ids };
            targetModule.value = "TSR";
            dayQuota.value = 0;
            nightQuota.value = 0;
            requireTsr.value = true;
            stride.value = 1;
            incremental.value = false;
            createDrawerOpen.value = true;
        }
        async function submitClean() {
            if (sourceMode.value === "clip" && !clipProject.value) {
                ui.toast("请选择 Clip 项目", "warn");
                return;
            }
            if (targetModule.value === "TSR" && !(await validCountry(country.value)))
                return;
            if (submitting.value)
                return;
            const isCustomDir = sourceMode.value === "raw_dir";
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
                        night_quota: nightQuota.value,
                        max_frames: maxFrames.value,
                        require_tsr: requireTsr.value,
                        incremental: incremental.value,
                        quality_preset: qualityPreset.value,
                    }
                    : {
                        project: sourceMode.value === "clip" ? clipProject.value : selectedProject.value,
                        clip_ids: clipSelection.value?.ids,
                        project_selection: sourceMode.value === "clip" && !clipSelection.value,
                        tag_filters: sourceMode.value === "clip" && !clipSelection.value ? tagFilters.value : undefined,
                        module: targetModule.value,
                        country: country.value,
                        name: poolName.value.trim(),
                        keyword: keyword.value.trim(),
                        stride: stride.value,
                        max_frames: targetModule.value === "TSR" ? maxFrames.value : maxClips.value,
                        day_quota: targetModule.value === "TSR" ? dayQuota.value : clipDayQuota.value,
                        night_quota: targetModule.value === "TSR" ? nightQuota.value : clipNightQuota.value,
                        require_tsr: requireTsr.value,
                        dedup: dedup.value,
                        dedup_threshold: dedup.value ? dedupThreshold.value : 0,
                        incremental: incremental.value,
                        quality_preset: qualityPreset.value,
                    };
                const r = await fetch(url, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(body),
                });
                const d = await r.json();
                if (!r.ok || !d.ok)
                    throw new Error(d.error || "提交失败");
                ui.toast(`清洗任务已启动（${d.pool_id}）`, "success");
                poolName.value = "";
                clipSelection.value = null;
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
            const list = inspectSamples.value;
            const idx = list.findIndex((x) => x.path === previewFrame.value?.path);
            if (idx < 0)
                return;
            const next = list[idx + delta];
            if (next)
                previewFrame.value = next;
        }
        async function sendToWorkbench(pool) {
            const mod = (pool.module || "TSR").toLowerCase();
            if (mod === "tsr" && !(await validCountry(pool.country)))
                return;
            ui.setActiveModule(mod);
            router.push({
                path: "/workbench",
                query: {
                    module: mod,
                    source: pool.common_dir || pool.manifest_path,
                    country: pool.country || "FI",
                    pool_id: pool.pool_id,
                    clip_uid: pool.reference_clip_uid,
                    sensor_pool_id: pool.target_clips ? pool.pool_id : undefined,
                    sensor_clip_count: pool.clip_count,
                },
            });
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
            const mod = String(route.query.module || ui.activeModule).toUpperCase();
            chooseModule(route.query.selection || route.query.project ? "TSR" : mod === "OBJ" ? "OBJ" : mod === "GND" ? "GND" : "TSR");
            createDrawerOpen.value = !route.query.pool_id && !route.query.pools;
            void loadCountries().catch(() => ui.toast("素材库加载失败，提交时将重试", "warn"));
            await fetchAll(false);
            const poolId = String(route.query.pool_id || "");
            if (poolId) {
                const pool = pools.value.find((item) => item.pool_id === poolId);
                if (pool)
                    await openPoolConfirm(pool);
                else
                    ui.toast("未找到该清洗池，可能已被删除", "warn");
            }
            if (route.query.selection === "warehouse") {
                try {
                    const selection = JSON.parse(sessionStorage.getItem("warehouse-clip-selection") || "null");
                    if (selection?.project && Array.isArray(selection.ids) && selection.ids.length) {
                        useClips(selection.project, selection.ids);
                        sessionStorage.removeItem("warehouse-clip-selection");
                    }
                }
                catch (e) {
                    ui.toast("选段读取失败，请返回场景清洗重新选择", "warn");
                }
            }
            const qProj = String(route.query.project || "");
            if (qProj) {
                selectedProject.value = qProj;
                sourceMode.value = "mining_project";
                if (String(route.query.create || "") === "1") {
                    createDrawerOpen.value = true;
                }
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
            const _component_router_link = resolveComponent("router-link");
            return (openBlock(), createElementBlock("div", _hoisted_1, [
                createCommentVNode(" 简洁高级顶栏 "),
                createBaseVNode("div", _hoisted_2, [
                    createBaseVNode("div", _hoisted_3, [
                        _cache[41] || (_cache[41] = createBaseVNode("h1", null, "仿真工作台", -1)),
                        createBaseVNode("div", _hoisted_4, [
                            _cache[40] || (_cache[40] = createBaseVNode("button", { class: "active" }, "准备数据", -1)),
                            createBaseVNode("button", {
                                onClick: _cache[0] || (_cache[0] = ($event) => (unref(router).push({ path: '/workbench', query: { module: targetModule.value.toLowerCase() } })))
                            }, "新建仿真")
                        ]),
                        createBaseVNode("span", _hoisted_5, toDisplayString(pools.value.length) + " 个清洗池", 1)
                    ]),
                    createBaseVNode("div", _hoisted_6, [
                        createBaseVNode("button", {
                            type: "button",
                            class: "btn secondary",
                            disabled: loading.value,
                            onClick: _cache[1] || (_cache[1] = ($event) => (fetchAll(true)))
                        }, [
                            createVNode(_sfc_main$1, {
                                name: "refresh",
                                size: 14
                            }),
                            createBaseVNode("span", null, toDisplayString(loading.value ? "同步中…" : "刷新"), 1)
                        ], 8, _hoisted_7),
                        (!createDrawerOpen.value)
                            ? (openBlock(), createElementBlock("button", {
                                key: 0,
                                type: "button",
                                class: "btn",
                                onClick: openRawImport
                            }, [
                                createVNode(_sfc_main$1, {
                                    name: "plus",
                                    size: 15
                                }),
                                _cache[42] || (_cache[42] = createBaseVNode("span", null, "准备生产数据", -1))
                            ]))
                            : createCommentVNode("v-if", true)
                    ])
                ]),
                createCommentVNode(" 点击全展开：全宽新建清洗池面板 "),
                (createDrawerOpen.value)
                    ? (openBlock(), createElementBlock("div", _hoisted_8, [
                        createBaseVNode("div", _hoisted_9, [
                            _cache[43] || (_cache[43] = createBaseVNode("div", null, [
                                createBaseVNode("strong", { style: { "font-size": "15px" } }, "准备生产数据"),
                                createBaseVNode("span", {
                                    class: "muted",
                                    style: { "font-size": "12px", "margin-left": "10px" }
                                }, "统一生产感知 · 先选生产用途，再选数据")
                            ], -1)),
                            createBaseVNode("button", {
                                type: "button",
                                class: "btn sm secondary",
                                onClick: _cache[2] || (_cache[2] = ($event) => (createDrawerOpen.value = false))
                            }, "收起")
                        ]),
                        createBaseVNode("div", _hoisted_10, [
                            (openBlock(), createElementBlock(Fragment, null, renderList(['TSR', 'OBJ', 'GND'], (m) => {
                                return createBaseVNode("button", {
                                    key: m,
                                    type: "button",
                                    class: normalizeClass(["clean-module-choice", { active: targetModule.value === m }]),
                                    onClick: ($event) => (chooseModule(m))
                                }, [
                                    createBaseVNode("strong", null, toDisplayString(m) + " · " + toDisplayString({ TSR: '交通标牌', OBJ: '三维目标', GND: '道路标线' }[m]), 1),
                                    createBaseVNode("small", null, toDisplayString({ TSR: '筛选可替换标牌帧，建立清洗池', OBJ: '选完整片段，校验相机标定与点云', GND: '选完整片段，校验道路、标定与点云' }[m]), 1)
                                ], 10, _hoisted_11);
                            }), 64))
                        ]),
                        createBaseVNode("div", _hoisted_12, [
                            createBaseVNode("button", {
                                class: normalizeClass(["btn secondary", { active: sourceMode.value === 'clip' }]),
                                onClick: _cache[3] || (_cache[3] = ($event) => (chooseSource('clip')))
                            }, "Clip 数据", 2),
                            (targetModule.value === 'TSR')
                                ? (openBlock(), createElementBlock("button", {
                                    key: 0,
                                    class: normalizeClass(["btn secondary", { active: sourceMode.value === 'mining_project' }]),
                                    onClick: _cache[4] || (_cache[4] = ($event) => (chooseSource('mining_project')))
                                }, "原始索引", 2))
                                : createCommentVNode("v-if", true),
                            createBaseVNode("button", {
                                class: normalizeClass(["btn secondary", { active: sourceMode.value === 'raw_dir' }]),
                                onClick: _cache[5] || (_cache[5] = ($event) => (chooseSource('raw_dir')))
                            }, "指定目录", 2)
                        ]),
                        createBaseVNode("div", _hoisted_13, [
                            (sourceMode.value === 'clip')
                                ? (openBlock(), createElementBlock("div", _hoisted_14, [
                                    _cache[44] || (_cache[44] = createBaseVNode("span", { class: "muted" }, "Clip 项目", -1)),
                                    createBaseVNode("div", _hoisted_15, [
                                        withDirectives(createBaseVNode("select", {
                                            "onUpdate:modelValue": _cache[6] || (_cache[6] = ($event) => ((clipProject).value = $event)),
                                            disabled: !!clipSelection.value,
                                            "aria-label": "Clip 项目"
                                        }, [
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(clipProjects.value, (p) => {
                                                return (openBlock(), createElementBlock("option", {
                                                    key: p.project,
                                                    value: p.project
                                                }, toDisplayString(p.project), 9, _hoisted_17));
                                            }), 128))
                                        ], 8, _hoisted_16), [
                                            [vModelSelect, clipProject.value]
                                        ]),
                                        (targetModule.value === 'TSR')
                                            ? (openBlock(), createElementBlock("button", {
                                                key: 0,
                                                class: "btn secondary",
                                                onClick: chooseClips
                                            }, "手动选片（可选）"))
                                            : createCommentVNode("v-if", true),
                                        (clipSelection.value)
                                            ? (openBlock(), createElementBlock("span", _hoisted_18, "已选 " + toDisplayString(clipSelection.value.ids.length) + " 段", 1))
                                            : createCommentVNode("v-if", true),
                                        (clipSelection.value)
                                            ? (openBlock(), createElementBlock("button", {
                                                key: 2,
                                                class: "btn sm ghost",
                                                onClick: _cache[7] || (_cache[7] = ($event) => (clipSelection.value = null))
                                            }, "清除"))
                                            : createCommentVNode("v-if", true)
                                    ])
                                ]))
                                : (sourceMode.value === 'mining_project')
                                    ? (openBlock(), createElementBlock("div", _hoisted_19, [
                                        _cache[45] || (_cache[45] = createBaseVNode("span", { class: "muted" }, "原始索引项目", -1)),
                                        withDirectives(createBaseVNode("select", {
                                            "onUpdate:modelValue": _cache[8] || (_cache[8] = ($event) => ((selectedProject).value = $event)),
                                            style: { "width": "100%", "height": "36px" }
                                        }, [
                                            createBaseVNode("option", _hoisted_20, "全部项目（跨库 " + toDisplayString(formatNum(totalAssets.value)) + " 帧）", 1),
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(projects.value, (p) => {
                                                return (openBlock(), createElementBlock("option", {
                                                    key: p.id,
                                                    value: p.name
                                                }, toDisplayString(p.display_name) + " (" + toDisplayString(formatNum(p.asset_count)) + " 帧) ", 9, _hoisted_21));
                                            }), 128))
                                        ], 512), [
                                            [vModelSelect, selectedProject.value]
                                        ])
                                    ]))
                                    : (openBlock(), createElementBlock("div", _hoisted_22, [
                                        createBaseVNode("span", _hoisted_23, toDisplayString(targetModule.value === 'TSR' ? '原始图片目录' : '完整多传感器片段目录'), 1),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[9] || (_cache[9] = ($event) => ((rawDir).value = $event)),
                                            placeholder: "/mnt/... 或网盘路径"
                                        }, null, 512), [
                                            [vModelText, rawDir.value]
                                        ])
                                    ])),
                            createBaseVNode("div", _hoisted_24, [
                                _cache[47] || (_cache[47] = createBaseVNode("span", {
                                    class: "muted",
                                    style: { "font-size": "12px" }
                                }, "国家 / 区域", -1)),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[10] || (_cache[10] = ($event) => ((country).value = $event)),
                                    style: { "width": "100%", "height": "36px" }
                                }, [
                                    (targetModule.value === 'TSR')
                                        ? (openBlock(true), createElementBlock(Fragment, { key: 0 }, renderList(availableCountries.value, (cc) => {
                                            return (openBlock(), createElementBlock("option", {
                                                key: cc,
                                                value: cc
                                            }, toDisplayString(unref(regionNames).of(cc)) + " " + toDisplayString(cc), 9, _hoisted_25));
                                        }), 128))
                                        : (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                                            _cache[46] || (_cache[46] = createStaticVNode("<option value=\"FI\">芬兰 FI</option><option value=\"DE\">德国 DE</option><option value=\"EU\">欧洲 EU</option><option value=\"CN\">中国 CN</option><option value=\"BR\">巴西 BR</option><option value=\"TH\">泰国 TH</option><option value=\"RU\">俄罗斯 RU</option>", 7))
                                        ], 64))
                                ], 512), [
                                    [vModelSelect, country.value]
                                ])
                            ]),
                            (sourceMode.value === 'clip' && !clipSelection.value)
                                ? (openBlock(), createElementBlock("div", _hoisted_26, [
                                    _cache[48] || (_cache[48] = createBaseVNode("span", { class: "muted" }, "标签筛选 · 跨维度同时满足，同一维度任选其一", -1)),
                                    createBaseVNode("div", _hoisted_27, [
                                        (openBlock(), createElementBlock(Fragment, null, renderList(dimensionNames, (label, dim) => {
                                            return createBaseVNode("button", {
                                                key: dim,
                                                class: normalizeClass(["btn sm secondary", { active: filterDim.value === dim }]),
                                                onClick: ($event) => (filterDim.value = dim)
                                            }, toDisplayString(label), 11, _hoisted_28);
                                        }), 64))
                                    ]),
                                    createBaseVNode("div", _hoisted_29, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(dimensions.value[filterDim.value] || [], (item) => {
                                            return (openBlock(), createElementBlock("button", {
                                                key: item.val,
                                                class: normalizeClass(["btn sm secondary", { active: tagFilters.value.some(x => x[0] === filterDim.value && x[1] === item.val) }]),
                                                onClick: ($event) => (toggleTag(filterDim.value, item.val))
                                            }, toDisplayString(item.val) + " · " + toDisplayString(item.n), 11, _hoisted_30));
                                        }), 128)),
                                        (!dimensions.value[filterDim.value]?.length)
                                            ? (openBlock(), createElementBlock("span", _hoisted_31, "此维度暂无已入库标签"))
                                            : createCommentVNode("v-if", true)
                                    ]),
                                    createBaseVNode("div", _hoisted_32, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(tagFilters.value, (pair) => {
                                            return (openBlock(), createElementBlock("button", {
                                                key: pair.join(':'),
                                                class: "btn sm",
                                                onClick: ($event) => (toggleTag(...pair))
                                            }, toDisplayString(dimensionNames[pair[0]]) + " · " + toDisplayString(pair[1]) + " ×", 9, _hoisted_33));
                                        }), 128)),
                                        (tagFilters.value.length)
                                            ? (openBlock(), createElementBlock("button", {
                                                key: 0,
                                                class: "btn sm ghost",
                                                onClick: _cache[11] || (_cache[11] = ($event) => (tagFilters.value = []))
                                            }, "清空"))
                                            : createCommentVNode("v-if", true),
                                        createBaseVNode("span", _hoisted_34, toDisplayString(filterError.value || (candidateCount.value === null ? '正在统计…' : `匹配 ${candidateCount.value} 段已完成判定的 Clip`)) + " · " + toDisplayString(targetModule.value === 'TSR' ? '按实际合格帧建池' : '建池时校验完整传感器序列'), 1)
                                    ])
                                ]))
                                : createCommentVNode("v-if", true),
                            (targetModule.value === 'TSR')
                                ? (openBlock(), createElementBlock(Fragment, { key: 4 }, [
                                    createBaseVNode("div", _hoisted_35, [
                                        _cache[49] || (_cache[49] = createBaseVNode("span", {
                                            class: "muted",
                                            style: { "font-size": "12px" }
                                        }, "白天配额 (帧)", -1)),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[12] || (_cache[12] = ($event) => ((dayQuota).value = $event)),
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
                                    createBaseVNode("div", _hoisted_36, [
                                        _cache[50] || (_cache[50] = createBaseVNode("span", {
                                            class: "muted",
                                            style: { "font-size": "12px" }
                                        }, "夜晚配额 (帧)", -1)),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[13] || (_cache[13] = ($event) => ((nightQuota).value = $event)),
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
                                    (dayQuota.value + nightQuota.value === 0)
                                        ? (openBlock(), createElementBlock("div", _hoisted_37, [
                                            _cache[51] || (_cache[51] = createBaseVNode("span", { class: "muted" }, "最多合格帧", -1)),
                                            withDirectives(createBaseVNode("input", {
                                                "onUpdate:modelValue": _cache[14] || (_cache[14] = ($event) => ((maxFrames).value = $event)),
                                                type: "number",
                                                min: "1",
                                                max: "10000"
                                            }, null, 512), [
                                                [
                                                    vModelText,
                                                    maxFrames.value,
                                                    void 0,
                                                    { number: true }
                                                ]
                                            ])
                                        ]))
                                        : createCommentVNode("v-if", true),
                                    (advancedOpen.value)
                                        ? (openBlock(), createElementBlock("div", _hoisted_38, [
                                            _cache[52] || (_cache[52] = createBaseVNode("span", {
                                                class: "muted",
                                                style: { "font-size": "12px" }
                                            }, "抽帧步长 (Stride)", -1)),
                                            withDirectives(createBaseVNode("input", {
                                                "onUpdate:modelValue": _cache[15] || (_cache[15] = ($event) => ((stride).value = $event)),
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
                                        ]))
                                        : createCommentVNode("v-if", true),
                                    (advancedOpen.value)
                                        ? (openBlock(), createElementBlock("div", _hoisted_39, [
                                            _cache[53] || (_cache[53] = createBaseVNode("span", {
                                                class: "muted",
                                                style: { "font-size": "12px" }
                                            }, "去重阈值 (dHash 0-20)", -1)),
                                            withDirectives(createBaseVNode("input", {
                                                "onUpdate:modelValue": _cache[16] || (_cache[16] = ($event) => ((dedupThreshold).value = $event)),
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
                                        ]))
                                        : createCommentVNode("v-if", true)
                                ], 64))
                                : (sourceMode.value === 'clip')
                                    ? (openBlock(), createElementBlock(Fragment, { key: 5 }, [
                                        createBaseVNode("label", _hoisted_40, [
                                            _cache[54] || (_cache[54] = createBaseVNode("span", { class: "muted" }, "白天配额（段）", -1)),
                                            withDirectives(createBaseVNode("input", {
                                                "onUpdate:modelValue": _cache[17] || (_cache[17] = ($event) => ((clipDayQuota).value = $event)),
                                                type: "number",
                                                min: "0",
                                                max: "1000"
                                            }, null, 512), [
                                                [
                                                    vModelText,
                                                    clipDayQuota.value,
                                                    void 0,
                                                    { number: true }
                                                ]
                                            ])
                                        ]),
                                        createBaseVNode("label", _hoisted_41, [
                                            _cache[55] || (_cache[55] = createBaseVNode("span", { class: "muted" }, "夜晚配额（段）", -1)),
                                            withDirectives(createBaseVNode("input", {
                                                "onUpdate:modelValue": _cache[18] || (_cache[18] = ($event) => ((clipNightQuota).value = $event)),
                                                type: "number",
                                                min: "0",
                                                max: "1000"
                                            }, null, 512), [
                                                [
                                                    vModelText,
                                                    clipNightQuota.value,
                                                    void 0,
                                                    { number: true }
                                                ]
                                            ])
                                        ]),
                                        (clipDayQuota.value + clipNightQuota.value === 0)
                                            ? (openBlock(), createElementBlock("label", _hoisted_42, [
                                                _cache[56] || (_cache[56] = createBaseVNode("span", { class: "muted" }, "目标片段数", -1)),
                                                withDirectives(createBaseVNode("input", {
                                                    "onUpdate:modelValue": _cache[19] || (_cache[19] = ($event) => ((maxClips).value = $event)),
                                                    type: "number",
                                                    min: "1",
                                                    max: "1000"
                                                }, null, 512), [
                                                    [
                                                        vModelText,
                                                        maxClips.value,
                                                        void 0,
                                                        { number: true }
                                                    ]
                                                ])
                                            ]))
                                            : createCommentVNode("v-if", true)
                                    ], 64))
                                    : createCommentVNode("v-if", true)
                        ]),
                        (targetModule.value === 'TSR')
                            ? (openBlock(), createElementBlock("div", _hoisted_43, [
                                createBaseVNode("div", _hoisted_44, [
                                    withDirectives(createBaseVNode("input", {
                                        "onUpdate:modelValue": _cache[20] || (_cache[20] = ($event) => ((poolName).value = $event)),
                                        style: { "width": "220px", "height": "34px" },
                                        placeholder: "清洗池名称（可选，留空自动命名）"
                                    }, null, 512), [
                                        [vModelText, poolName.value]
                                    ]),
                                    withDirectives(createBaseVNode("select", {
                                        "onUpdate:modelValue": _cache[21] || (_cache[21] = ($event) => ((qualityPreset).value = $event)),
                                        style: { "height": "34px" },
                                        title: "准入质量与产量平衡档位"
                                    }, [...(_cache[57] || (_cache[57] = [
                                            createBaseVNode("option", { value: "balanced" }, "生产均衡", -1),
                                            createBaseVNode("option", { value: "high_yield" }, "高产召回", -1),
                                            createBaseVNode("option", { value: "strict" }, "严苛特写", -1)
                                        ]))], 512), [
                                        [vModelSelect, qualityPreset.value]
                                    ]),
                                    createBaseVNode("button", {
                                        class: "btn sm ghost",
                                        onClick: _cache[22] || (_cache[22] = ($event) => (advancedOpen.value = !advancedOpen.value))
                                    }, toDisplayString(advancedOpen.value ? '收起高级设置' : '高级设置'), 1),
                                    (advancedOpen.value && sourceMode.value !== 'clip')
                                        ? (openBlock(), createElementBlock("label", _hoisted_45, [
                                            withDirectives(createBaseVNode("input", {
                                                "onUpdate:modelValue": _cache[23] || (_cache[23] = ($event) => ((incremental).value = $event)),
                                                type: "checkbox"
                                            }, null, 512), [
                                                [vModelCheckbox, incremental.value]
                                            ]),
                                            _cache[58] || (_cache[58] = createBaseVNode("span", null, "增量遍历", -1))
                                        ]))
                                        : createCommentVNode("v-if", true),
                                    (advancedOpen.value)
                                        ? (openBlock(), createElementBlock("label", _hoisted_46, [
                                            withDirectives(createBaseVNode("input", {
                                                "onUpdate:modelValue": _cache[24] || (_cache[24] = ($event) => ((dedup).value = $event)),
                                                type: "checkbox"
                                            }, null, 512), [
                                                [vModelCheckbox, dedup.value]
                                            ]),
                                            _cache[59] || (_cache[59] = createBaseVNode("span", null, "感知去重", -1))
                                        ]))
                                        : createCommentVNode("v-if", true)
                                ]),
                                createBaseVNode("button", {
                                    type: "button",
                                    class: "btn",
                                    style: { "min-width": "180px", "height": "36px" },
                                    disabled: submitting.value || (sourceMode.value === 'clip' && !clipSelection.value && (!candidateCount.value || !!filterError.value)) || (sourceMode.value === 'raw_dir' && !rawDir.value.trim()),
                                    onClick: submitClean
                                }, [
                                    createBaseVNode("span", null, toDisplayString(submitting.value ? "提交中…" : "创建清洗池"), 1)
                                ], 8, _hoisted_47)
                            ]))
                            : (openBlock(), createElementBlock("div", _hoisted_48, [
                                createBaseVNode("span", _hoisted_49, toDisplayString(moduleName.value) + "仿真需完整片段，按原始时间戳校验图像、标定和点云。", 1),
                                (sourceMode.value === 'raw_dir')
                                    ? (openBlock(), createElementBlock("button", {
                                        key: 0,
                                        class: "btn",
                                        disabled: !rawDir.value.trim(),
                                        onClick: openSensorPath
                                    }, "进入仿真工作台", 8, _hoisted_50))
                                    : (openBlock(), createElementBlock("button", {
                                        key: 1,
                                        class: "btn",
                                        disabled: submitting.value || !candidateCount.value || !!filterError.value,
                                        onClick: submitClean
                                    }, "自动筛选建池", 8, _hoisted_51))
                            ]))
                    ]))
                    : createCommentVNode("v-if", true),
                createCommentVNode(" 顶部 4 格 KPI 概览卡（与任务中心视觉统一） "),
                createBaseVNode("div", _hoisted_52, [
                    createBaseVNode("div", _hoisted_53, [
                        _cache[60] || (_cache[60] = createBaseVNode("span", null, "已建清洗池", -1)),
                        createBaseVNode("b", null, toDisplayString(pools.value.length), 1)
                    ]),
                    createBaseVNode("div", _hoisted_54, [
                        _cache[61] || (_cache[61] = createBaseVNode("span", null, "运行中清洗任务", -1)),
                        createBaseVNode("b", null, toDisplayString(runningPoolCount.value), 1)
                    ]),
                    createBaseVNode("div", _hoisted_55, [
                        _cache[62] || (_cache[62] = createBaseVNode("span", null, "清洗合格帧", -1)),
                        createBaseVNode("b", null, toDisplayString(formatNum(totalDeliveredFrames.value)), 1)
                    ])
                ]),
                createCommentVNode(" TAB 1: 全宽清洗池列表（无左右挤压、无下方留白） "),
                createBaseVNode("section", _hoisted_56, [
                    createBaseVNode("div", _hoisted_57, [
                        _cache[63] || (_cache[63] = createBaseVNode("div", {
                            class: "muted",
                            style: { "font-size": "12.5px" }
                        }, " 选择清洗池，质检后送入仿真 ", -1)),
                        createBaseVNode("div", _hoisted_58, [
                            createBaseVNode("div", _hoisted_59, [
                                createVNode(_sfc_main$1, {
                                    name: "search",
                                    size: 14
                                }),
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[25] || (_cache[25] = ($event) => ((poolQuery).value = $event)),
                                    placeholder: "搜索清洗池名称 / ID / 项目…"
                                }, null, 512), [
                                    [vModelText, poolQuery.value]
                                ])
                            ])
                        ])
                    ]),
                    createBaseVNode("div", _hoisted_60, [
                        createBaseVNode("table", _hoisted_61, [
                            _cache[68] || (_cache[68] = createBaseVNode("colgroup", null, [
                                createBaseVNode("col", { style: { "width": "18%" } }),
                                createBaseVNode("col", { style: { "width": "8.5%" } }),
                                createBaseVNode("col", { style: { "width": "11%" } }),
                                createBaseVNode("col", { style: { "width": "10%" } }),
                                createBaseVNode("col", { style: { "width": "20.5%" } }),
                                createBaseVNode("col", { style: { "width": "8%" } }),
                                createBaseVNode("col", { style: { "width": "10.5%" } }),
                                createBaseVNode("col", { style: { "width": "13.5%" } })
                            ], -1)),
                            _cache[69] || (_cache[69] = createBaseVNode("thead", null, [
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
                                    ? (openBlock(), createElementBlock("tr", _hoisted_62, [...(_cache[64] || (_cache[64] = [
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
                                            createBaseVNode("div", _hoisted_64, [
                                                createBaseVNode("strong", {
                                                    title: p.name
                                                }, toDisplayString(p.name), 9, _hoisted_65),
                                                createBaseVNode("div", _hoisted_66, toDisplayString(p.pool_id), 1)
                                            ])
                                        ]),
                                        createBaseVNode("td", null, [
                                            createBaseVNode("span", {
                                                class: normalizeClass(["badge", p.module.toLowerCase()])
                                            }, toDisplayString(p.module), 3)
                                        ]),
                                        createBaseVNode("td", {
                                            title: p.project
                                        }, toDisplayString(p.project), 9, _hoisted_67),
                                        createBaseVNode("td", null, [
                                            createBaseVNode("span", {
                                                class: normalizeClass(["badge", p.state === 'running' ? 'running' : p.state === 'paused' ? 'warn' : p.state === 'failed' ? 'failed' : 'done'])
                                            }, [
                                                createBaseVNode("i", {
                                                    class: normalizeClass(["status-lamp", p.state === 'running' ? 'running' : p.state === 'paused' ? 'warn' : p.state === 'failed' ? 'failed' : 'done'])
                                                }, null, 2),
                                                createTextVNode(" " + toDisplayString(p.state === "running" ? "运行中" : p.state === "paused" ? "已暂停" : p.state === "failed" ? "失败" : quotaGap(p) ? "配额不足" : "已完成"), 1)
                                            ], 2)
                                        ]),
                                        createBaseVNode("td", null, [
                                            createBaseVNode("div", _hoisted_68, [
                                                createBaseVNode("div", _hoisted_69, [
                                                    createBaseVNode("div", _hoisted_70, [
                                                        createBaseVNode("span", _hoisted_71, [
                                                            _cache[65] || (_cache[65] = createTextVNode("有效 ", -1)),
                                                            (p.target_clips)
                                                                ? (openBlock(), createElementBlock("b", _hoisted_72, toDisplayString(p.clip_count || 0) + "/" + toDisplayString(p.target_clips) + " 段", 1))
                                                                : (openBlock(), createElementBlock("b", _hoisted_73, [
                                                                    createTextVNode(toDisplayString(p.frame_count), 1),
                                                                    (p.target_frames)
                                                                        ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                                                            createTextVNode("/" + toDisplayString(p.target_frames), 1)
                                                                        ], 64))
                                                                        : createCommentVNode("v-if", true)
                                                                ]))
                                                        ]),
                                                        (p.scanned_count)
                                                            ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                                                _cache[67] || (_cache[67] = createBaseVNode("span", { class: "pm-sep" }, "·", -1)),
                                                                createBaseVNode("span", _hoisted_74, [
                                                                    _cache[66] || (_cache[66] = createTextVNode("已扫 ", -1)),
                                                                    createBaseVNode("b", null, toDisplayString(formatNum(p.scanned_count)), 1)
                                                                ])
                                                            ], 64))
                                                            : createCommentVNode("v-if", true),
                                                        (quotaGap(p))
                                                            ? (openBlock(), createElementBlock("span", _hoisted_75, "缺 " + toDisplayString(quotaGap(p)) + " " + toDisplayString(p.target_clips ? '段' : '帧'), 1))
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
                                        createBaseVNode("td", _hoisted_76, toDisplayString(p.dedup_ratio || 0) + "% ", 1),
                                        createBaseVNode("td", _hoisted_77, toDisplayString(formatTime(p.created_at)), 1),
                                        createBaseVNode("td", {
                                            class: "col-sticky-right",
                                            onClick: _cache[26] || (_cache[26] = withModifiers(() => { }, ["stop"]))
                                        }, [
                                            createBaseVNode("div", _hoisted_78, [
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "btn sm secondary",
                                                    onClick: ($event) => (openPoolConfirm(p))
                                                }, "质检", 8, _hoisted_79),
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "btn sm",
                                                    disabled: p.state !== 'done',
                                                    onClick: ($event) => (sendToWorkbench(p))
                                                }, "送入仿真", 8, _hoisted_80),
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "icon-btn",
                                                    title: "删除",
                                                    disabled: p.state === 'running' || p.state === 'paused',
                                                    onClick: ($event) => (deletePool(p))
                                                }, [
                                                    createVNode(_sfc_main$1, {
                                                        name: "trash",
                                                        size: 13
                                                    })
                                                ], 8, _hoisted_81)
                                            ])
                                        ])
                                    ], 8, _hoisted_63));
                                }), 128))
                            ])
                        ])
                    ])
                ]),
                createCommentVNode(" 右侧滑出：全量分页质量确认抽屉（不挤占主表格） "),
                createVNode(_sfc_main$2, {
                    open: Boolean(inspectPool.value),
                    title: inspectPool.value?.name || '清洗池质检',
                    subtitle: inspectPool.value ? `${inspectPool.value.pool_id} · 共 ${inspectPool.value.frame_count} 帧 · 去重 ${inspectPool.value.dedup_ratio || 0}%` : '',
                    width: "860px",
                    onClose: _cache[33] || (_cache[33] = ($event) => (inspectPool.value = null))
                }, {
                    default: withCtx(() => [
                        (inspectPool.value)
                            ? (openBlock(), createElementBlock("div", _hoisted_82, [
                                createCommentVNode(" 分布概览 + 快捷操作 "),
                                createBaseVNode("div", _hoisted_83, [
                                    createBaseVNode("div", _hoisted_84, [
                                        (inspectPool.value.module === 'TSR' && inspectPool.value.quality_summary?.detection_stats)
                                            ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                                createBaseVNode("span", null, "夜间低亮度（<48）" + toDisplayString(inspectPool.value.quality_summary.deep_night) + " 帧", 1),
                                                createBaseVNode("span", null, "缓存复筛 " + toDisplayString(inspectPool.value.quality_summary.detection_stats.cache_hits || 0) + " 帧", 1),
                                                (inspectPool.value.quality_summary.day_missing || inspectPool.value.quality_summary.night_missing)
                                                    ? (openBlock(), createElementBlock("span", _hoisted_85, " 配额缺口 日 " + toDisplayString(inspectPool.value.quality_summary.day_missing) + " / 夜 " + toDisplayString(inspectPool.value.quality_summary.night_missing), 1))
                                                    : createCommentVNode("v-if", true)
                                            ], 64))
                                            : createCommentVNode("v-if", true),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList((inspectPool.value.quality_summary?.time_dist || []), (t) => {
                                            return (openBlock(), createElementBlock("span", {
                                                key: t.name,
                                                class: "badge neutral"
                                            }, [
                                                createTextVNode(toDisplayString(t.name) + " ", 1),
                                                createBaseVNode("b", _hoisted_86, toDisplayString(t.count), 1)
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
                                        onClick: _cache[27] || (_cache[27] = ($event) => (sendToWorkbench(inspectPool.value)))
                                    }, " 确认合格 · 送入仿真 → ", 8, _hoisted_87)
                                ]),
                                createCommentVNode(" 昼夜筛选 + 分页 "),
                                createBaseVNode("div", _hoisted_88, [
                                    createBaseVNode("div", _hoisted_89, [
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: inspectTimeFilter.value === '' }),
                                            onClick: _cache[28] || (_cache[28] = ($event) => (setInspectTimeFilter('')))
                                        }, "全部", 2),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: inspectTimeFilter.value === 'day' }),
                                            onClick: _cache[29] || (_cache[29] = ($event) => (setInspectTimeFilter('day')))
                                        }, "白天", 2),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: inspectTimeFilter.value === 'night' }),
                                            onClick: _cache[30] || (_cache[30] = ($event) => (setInspectTimeFilter('night')))
                                        }, "夜晚", 2)
                                    ]),
                                    createBaseVNode("div", _hoisted_90, [
                                        createBaseVNode("span", _hoisted_91, toDisplayString(inspectFilteredTotal.value) + " 帧 · " + toDisplayString(inspectPage.value) + "/" + toDisplayString(inspectTotalPages.value) + " 页", 1),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: "btn sm secondary",
                                            disabled: inspectPage.value <= 1 || inspectLoading.value,
                                            onClick: _cache[31] || (_cache[31] = ($event) => (fetchPoolPage(inspectPool.value.pool_id, inspectPage.value - 1)))
                                        }, "上一页", 8, _hoisted_92),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: "btn sm secondary",
                                            disabled: inspectPage.value >= inspectTotalPages.value || inspectLoading.value,
                                            onClick: _cache[32] || (_cache[32] = ($event) => (fetchPoolPage(inspectPool.value.pool_id, inspectPage.value + 1)))
                                        }, "下一页", 8, _hoisted_93)
                                    ])
                                ]),
                                (inspectLoading.value)
                                    ? (openBlock(), createElementBlock("div", _hoisted_94, "正在加载本页原图与 TSR 标牌框…"))
                                    : (openBlock(), createElementBlock("div", _hoisted_95, [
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
                                                }, null, 8, _hoisted_97),
                                                createBaseVNode("div", _hoisted_98, [
                                                    createBaseVNode("span", _hoisted_99, toDisplayString(sf.time_tag), 1),
                                                    (tsrBoxCount(sf) > 0)
                                                        ? (openBlock(), createElementBlock("span", _hoisted_100, "TSR " + toDisplayString(tsrBoxCount(sf)), 1))
                                                        : (openBlock(), createElementBlock("span", _hoisted_101, "无 TSR"))
                                                ])
                                            ], 8, _hoisted_96));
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
                        key: 1,
                        style: { "position": "fixed", "inset": "0", "background": "rgba(0,0,0,0.82)", "backdrop-filter": "blur(4px)", "z-index": "1400", "display": "flex", "align-items": "center", "justify-content": "center", "padding": "24px" },
                        onClick: _cache[39] || (_cache[39] = withModifiers(($event) => (previewFrame.value = null), ["self"]))
                    }, [
                        createBaseVNode("div", _hoisted_102, [
                            createBaseVNode("div", _hoisted_103, [
                                createBaseVNode("div", _hoisted_104, [
                                    createBaseVNode("strong", null, toDisplayString(previewFrame.value.name), 1),
                                    (previewFrame.value.clip_uid)
                                        ? (openBlock(), createBlock(_component_router_link, {
                                            key: 0,
                                            class: "btn secondary",
                                            target: "_blank",
                                            title: previewFrame.value.source_video,
                                            to: { path: '/cleaning', query: { tab: 'clips', project: inspectPool.value?.project, id: previewFrame.value.clip_uid, frame: previewFrame.value.clip_frame } }
                                        }, {
                                            default: withCtx(() => [
                                                createTextVNode(" 来源片段 · 第 " + toDisplayString((previewFrame.value.clip_frame || 0) + 1) + " 帧 ", 1)
                                            ]),
                                            _: 1
                                        }, 8, ["title", "to"]))
                                        : createCommentVNode("v-if", true),
                                    createBaseVNode("span", _hoisted_105, toDisplayString(previewFrame.value.time_tag), 1),
                                    createBaseVNode("span", _hoisted_106, "TSR " + toDisplayString(tsrBoxCount(previewFrame.value)) + " 框", 1)
                                ]),
                                createBaseVNode("div", _hoisted_107, [
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm secondary",
                                        onClick: _cache[34] || (_cache[34] = ($event) => (stepPreviewFrame(-1)))
                                    }, "← 上一帧"),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm secondary",
                                        onClick: _cache[35] || (_cache[35] = ($event) => (stepPreviewFrame(1)))
                                    }, "下一帧 →"),
                                    createBaseVNode("label", _hoisted_108, [
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[36] || (_cache[36] = ($event) => ((tsrOnlyBoxes).value = $event)),
                                            type: "checkbox"
                                        }, null, 512), [
                                            [vModelCheckbox, tsrOnlyBoxes.value]
                                        ]),
                                        _cache[70] || (_cache[70] = createBaseVNode("span", null, "仅 TSR", -1))
                                    ]),
                                    createBaseVNode("label", _hoisted_109, [
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[37] || (_cache[37] = ($event) => ((showBoxes).value = $event)),
                                            type: "checkbox"
                                        }, null, 512), [
                                            [vModelCheckbox, showBoxes.value]
                                        ]),
                                        _cache[71] || (_cache[71] = createBaseVNode("span", null, "显示框", -1))
                                    ]),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm secondary",
                                        onClick: _cache[38] || (_cache[38] = ($event) => (previewFrame.value = null))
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
                                                }, toDisplayString(isTsrBox(b) ? "TSR · " : "") + toDisplayString(b.label) + " " + toDisplayString((b.confidence * 100).toFixed(0)) + "% ", 9, _hoisted_114)
                                            ]));
                                        }), 128))
                                    ], 8, _hoisted_112))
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
