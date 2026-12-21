import { d as defineComponent, s as ref, E as lastProject, w as watch, o as onMounted, a as onUnmounted, c as createElementBlock, b as createCommentVNode, e as createBaseVNode, n as normalizeClass, g as createVNode, t as toDisplayString, F as Fragment, G as withKeys, f as unref, h as withDirectives, v as vModelSelect, r as renderList, D as normalizeStyle, i as vModelText, m as withModifiers, p as createBlock, H as defineAsyncComponent, z as useRoute, q as useRouter, x as computed, I as snapshot, J as dimsUrl, K as rememberProject, L as projects, M as pools, A as openBlock, B as _sfc_main$1, N as vShow, C as createTextVNode } from './index-BpGkDOLH.js';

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
const _hoisted_12 = { class: "wh-kpi-val" };
const _hoisted_13 = { class: "wh-kpi-sub" };
const _hoisted_14 = { class: "wh-kpi-val" };
const _hoisted_15 = { class: "wh-kpi-sub" };
const _hoisted_16 = { class: "wh-kpi purple" };
const _hoisted_17 = { class: "wh-kpi-val" };
const _hoisted_18 = { class: "wh-proj-strip" };
const _hoisted_19 = ["value"];
const _hoisted_20 = {
    class: "muted mono",
    style: { "margin-left": "auto", "font-size": "12px" }
};
const _hoisted_21 = {
    key: 0,
    class: "panel muted",
    style: { "padding": "24px" }
};
const _hoisted_22 = {
    key: 1,
    class: "wh-charts-grid"
};
const _hoisted_23 = { class: "wh-sec-head" };
const _hoisted_24 = { class: "muted mono" };
const _hoisted_25 = {
    key: 0,
    style: { "display": "flex", "flex-wrap": "wrap", "gap": "4px", "padding": "6px" }
};
const _hoisted_26 = ["onClick"];
const _hoisted_27 = {
    key: 1,
    class: "wh-real-chart"
};
const _hoisted_28 = { class: "wh-real-ring" };
const _hoisted_29 = {
    viewBox: "0 0 120 120",
    "aria-label": "标签 Clip 数分布"
};
const _hoisted_30 = ["stroke", "stroke-dasharray", "stroke-dashoffset", "aria-label", "onClick", "onKeydown"];
const _hoisted_31 = { class: "wh-real-ring-label" };
const _hoisted_32 = { class: "wh-real-legend" };
const _hoisted_33 = ["title", "onClick"];
const _hoisted_34 = {
    key: 2,
    class: "muted",
    style: { "padding": "28px", "text-align": "center", "font-size": "12px" }
};
const _hoisted_35 = { class: "wh-proj-strip" };
const _hoisted_36 = { value: "" };
const _hoisted_37 = ["value"];
const _hoisted_38 = {
    class: "muted",
    style: { "margin-left": "auto" }
};
const _hoisted_39 = {
    class: "wh-kpi-grid",
    style: { "grid-template-columns": "repeat(4,minmax(0,1fr))" }
};
const _hoisted_40 = { class: "wh-kpi-val" };
const _hoisted_41 = { class: "wh-kpi-sub" };
const _hoisted_42 = { class: "wh-kpi-val" };
const _hoisted_43 = { class: "wh-kpi emerald" };
const _hoisted_44 = { class: "wh-kpi-val" };
const _hoisted_45 = { class: "wh-kpi amber" };
const _hoisted_46 = { class: "wh-kpi-val" };
const _hoisted_47 = { class: "wh-kpi-sub" };
const _hoisted_48 = { class: "wh-charts-grid" };
const _hoisted_49 = { class: "wh-sec-head" };
const _hoisted_50 = ["onClick"];
const _hoisted_51 = { class: "sim-module-summary" };
const _hoisted_52 = {
    key: 0,
    class: "wh-donut-body"
};
const _hoisted_53 = { class: "wh-conic-hole" };
const _hoisted_54 = { class: "wh-conic-hole" };
const _hoisted_55 = { class: "wh-leg-col sim-scroll" };
const _hoisted_56 = ["onClick"];
const _hoisted_57 = ["title"];
const _hoisted_58 = {
    key: 1,
    class: "muted",
    style: { "padding": "32px", "text-align": "center" }
};
const _hoisted_59 = {
    key: 2,
    class: "muted"
};
const _hoisted_60 = { class: "panel wh-card" };
const _hoisted_61 = { class: "wh-donut-body" };
const _hoisted_62 = { class: "wh-conic-hole" };
const _hoisted_63 = { class: "wh-leg-col sim-scroll" };
const _hoisted_64 = ["onClick"];
const _hoisted_65 = { class: "wh-sec-head" };
const _hoisted_66 = { class: "tsr-detail-tools" };
const _hoisted_67 = { class: "muted" };
const _hoisted_68 = {
    key: 0,
    class: "wh-cls-grid sim-classes"
};
const _hoisted_69 = ["onClick"];
const _hoisted_70 = { class: "wh-cls-top" };
const _hoisted_71 = ["title"];
const _hoisted_72 = { class: "wh-hbar-track" };
const _hoisted_73 = {
    key: 1,
    class: "muted",
    style: { "padding": "32px", "text-align": "center" }
};
const _sfc_main = defineComponent({
    __name: 'WarehouseView',
    setup(__props) {
        const ClipFlow = defineAsyncComponent(() => import('./ClipFlow-DQYHZF_M.js'));
        const route = useRoute();
        const router = useRouter();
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
        const clipProject = ref(String(route.query.project || lastProject));
        const clipTotal = ref(0);
        const clipDimMap = ref({});
        const clipCoverage = ref({});
        const clipQuality = ref({});
        const qualityNames = { verified: "已验证", weak: "弱证据", none: "无", confident: "校准高置信", pending: "待确认", conflict: "冲突", unknown: "未知" };
        const clipEvidence = ref({});
        const clipScope = ref("accepted");
        let clipSeq = 0, simSeq = 0, loadSeq = 0;
        const dimsReady = ref(false), projectsReady = ref(false), poolsReady = ref(false);
        let shownProject = "";
        const clipLoading = ref(false);
        const simCountry = ref("");
        const simStats = ref(null);
        const simLoading = ref(false);
        const palette = ["#3b82f6", "#10b981", "#f59e0b", "#a855f7", "#ec4899", "#06b6d4", "#f97316", "#84cc16"];
        function makeConicDonut(items) {
            const total = items.reduce((s, x) => s + x.count, 0);
            let acc = 0;
            const parts = items.map((x, i) => {
                const from = acc;
                acc += (x.count / Math.max(1, total)) * 100;
                return `${palette[i % palette.length]} ${from.toFixed(2)}% ${acc.toFixed(2)}%`;
            });
            return {
                total,
                bg: items.length ? `conic-gradient(${parts.join(",")})` : "rgba(255,255,255,0.06)",
                legend: items.map((x, i) => ({
                    ...x,
                    pct: Math.round((x.count / Math.max(1, total)) * 100),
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
        const moduleCharts = computed(() => [
            { module: "TSR", title: "TSR 标牌产出", unit: "标牌实例", donut: makeConicDonut(simStats.value?.tsr_categories || []) },
            { module: "OBJ", title: "OBJ 合成目标", unit: "目标实例", donut: makeConicDonut(simStats.value?.obj_classes || []) },
            { module: "GND", title: "GND 标线产出", unit: "标线帧", donut: makeConicDonut(simStats.value?.gnd_classes || []) },
        ].map(x => ({ ...x, stats: (simStats.value?.modules || []).find((m) => m.name === x.module) || { frames: 0, jobs: 0, targets: 0, synthetic_frames: 0 } })));
        const simCountryDonut = computed(() => makeConicDonut((simStats.value?.countries || []).map((x) => ({ name: x.name, count: x.frames }))));
        const simTsrClasses = computed(() => {
            const list = simStats.value?.tsr_classes || [];
            const max = Math.max(1, ...list.map((x) => x.count));
            return list.map((x) => ({ ...x, pct: Math.round(x.count / max * 100) }));
        });
        const tsrDialog = ref(null);
        const tsrSearch = ref("");
        const visibleTsrClasses = computed(() => simTsrClasses.value.filter((x) => x.name.toLowerCase().includes(tsrSearch.value.trim().toLowerCase())));
        function openTsrDetails() {
            tsrSearch.value = "";
            tsrDialog.value?.showModal();
        }
        const displayClass = (name) => ({ car: "小车", truck: "卡车", pedestrian: "行人", motorcycle: "摩托车", bicycle: "自行车",
            van: "厢式车", suv: "SUV", pickup: "皮卡", forklift: "叉车", rider: "骑行者", lane_solid_white: "白色实线",
            lane_dashed_white: "白色虚线", lane_solid_yellow: "黄色实线", lane_dashed_yellow: "黄色虚线" }[name] || name);
        function fmtCompact(n) { return n >= 10000 ? (n / 10000).toFixed(1) + "w" : n.toLocaleString(); }
        function openSimTasks(module = "ALL", country = simCountry.value, cls = "") {
            tsrDialog.value?.close();
            router.push({ path: "/tasks", query: { output: "1", module, ...(country ? { country } : {}), ...(cls ? { class: cls } : {}) } });
        }
        async function loadClipDims(force = false) {
            const seq = ++clipSeq;
            const project = clipProject.value;
            if (project !== shownProject)
                dimsReady.value = false;
            clipLoading.value = true;
            try {
                await snapshot(dimsUrl(project, clipScope.value), result => {
                    if (seq !== clipSeq)
                        return;
                    clipProjects.value = result.projects || [];
                    clipProject.value = shownProject = result.project;
                    rememberProject(result.project);
                    clipTotal.value = result.total;
                    clipDimMap.value = result.dimensions || {};
                    clipCoverage.value = result.coverage || {};
                    clipQuality.value = result.quality || {};
                    clipEvidence.value = result.evidence_status || {};
                    dimsReady.value = true;
                }, force);
            }
            catch (e) {
                if (seq === clipSeq)
                    error.value = e.message;
            }
            finally {
                if (seq === clipSeq)
                    clipLoading.value = false;
            }
        }
        async function loadSimStats(force = false) {
            const seq = ++simSeq;
            simLoading.value = true;
            try {
                const q = simCountry.value ? "?country=" + encodeURIComponent(simCountry.value) : "";
                await snapshot("/api/warehouse/sim_stats" + q, data => {
                    if (seq === simSeq)
                        simStats.value = data;
                }, force);
            }
            catch (e) {
                if (seq === simSeq)
                    error.value = e.message;
            }
            finally {
                if (seq === simSeq)
                    simLoading.value = false;
            }
        }
        async function load(force = false) {
            const seq = ++loadSeq;
            loading.value = true;
            error.value = "";
            try {
                if (tab.value === "real") {
                    const results = await Promise.allSettled([
                        snapshot(projects, md => {
                            miningTotalFrames.value = Number(md.total_assets || 0);
                            miningProjectCount.value = (md.projects || []).length;
                            projectsReady.value = true;
                        }, force),
                        snapshot(pools, pd => {
                            const done = (pd.pools || []).filter((p) => p.state === "done");
                            cleanPoolsCount.value = done.length;
                            cleanPoolsFrames.value = done.reduce((sum, p) => sum + Number(p.frame_count || 0), 0);
                            poolsReady.value = true;
                        }, force),
                        loadClipDims(force)
                    ]);
                    for (const r of results)
                        if (seq === loadSeq && r.status === "rejected")
                            error.value = r.reason.message;
                }
                else if (tab.value === "sim")
                    await loadSimStats(force);
            }
            finally {
                if (seq === loadSeq)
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
        watch(() => route.query.tab, (value) => {
            if (value === "datasets") {
                router.replace({ path: "/tasks", query: { output: "1" } });
                return;
            }
            if (value === "real" || value === "clips" || value === "sim")
                tab.value = value;
        });
        onMounted(() => {
            const qt = String(route.query.tab || "");
            if (qt === "datasets") {
                router.replace({ path: "/tasks", query: { output: "1" } });
                return;
            }
            if (qt === "sim" || qt === "clips") {
                tab.value = qt;
                return;
            }
            load();
        });
        onUnmounted(() => { clipSeq++; simSeq++; loadSeq++; });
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
                                class: normalizeClass({ active: tab.value === 'clips' }),
                                onClick: _cache[1] || (_cache[1] = ($event) => (tab.value = 'clips'))
                            }, " Clip 检索与判定 ", 2),
                            createBaseVNode("button", {
                                type: "button",
                                class: normalizeClass({ active: tab.value === 'sim' }),
                                onClick: _cache[2] || (_cache[2] = ($event) => (tab.value = 'sim'))
                            }, " 仿真产出 ", 2)
                        ])
                    ]),
                    createBaseVNode("div", _hoisted_5, [
                        createBaseVNode("button", {
                            type: "button",
                            class: "btn secondary",
                            disabled: loading.value,
                            onClick: _cache[3] || (_cache[3] = ($event) => (load(true)))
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
                                _cache[19] || (_cache[19] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "全平台已索引原始帧", -1)),
                                createBaseVNode("strong", _hoisted_10, toDisplayString(projectsReady.value ? fmtCompact(miningTotalFrames.value) : "—"), 1),
                                createBaseVNode("span", _hoisted_11, toDisplayString(projectsReady.value ? miningProjectCount.value : "—") + " 个区域项目", 1)
                            ]),
                            createBaseVNode("div", {
                                class: "wh-kpi cyan wh-kpi-link",
                                role: "button",
                                tabindex: "0",
                                onClick: _cache[4] || (_cache[4] = ($event) => (unref(router).push({ path: '/warehouse', query: { tab: 'clips', project: clipProject.value } }))),
                                onKeydown: _cache[5] || (_cache[5] = withKeys(($event) => (unref(router).push({ path: '/warehouse', query: { tab: 'clips', project: clipProject.value } })), ["enter"]))
                            }, [
                                _cache[20] || (_cache[20] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "当前项目 Clip", -1)),
                                createBaseVNode("strong", _hoisted_12, toDisplayString(dimsReady.value ? clipTotal.value.toLocaleString() : "—"), 1),
                                createBaseVNode("span", _hoisted_13, toDisplayString(clipProject.value || "—"), 1)
                            ], 32),
                            createBaseVNode("div", {
                                class: "wh-kpi emerald wh-kpi-link",
                                role: "button",
                                tabindex: "0",
                                onClick: _cache[6] || (_cache[6] = ($event) => (unref(router).push('/cleaning'))),
                                onKeydown: _cache[7] || (_cache[7] = withKeys(($event) => (unref(router).push('/cleaning')), ["enter"]))
                            }, [
                                _cache[21] || (_cache[21] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "全平台已完成清洗帧", -1)),
                                createBaseVNode("strong", _hoisted_14, toDisplayString(poolsReady.value ? cleanPoolsFrames.value.toLocaleString() : "—"), 1),
                                createBaseVNode("span", _hoisted_15, toDisplayString(poolsReady.value ? cleanPoolsCount.value : "—") + " 个清洗池", 1)
                            ], 32),
                            createBaseVNode("div", _hoisted_16, [
                                _cache[22] || (_cache[22] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "已接入 Clip 项目", -1)),
                                createBaseVNode("strong", _hoisted_17, toDisplayString(dimsReady.value ? clipProjects.value.length : "—"), 1),
                                _cache[23] || (_cache[23] = createBaseVNode("span", { class: "wh-kpi-sub" }, "十维数据分布", -1))
                            ])
                        ]),
                        createCommentVNode(" 简洁下拉筛选条 "),
                        createBaseVNode("div", _hoisted_18, [
                            _cache[24] || (_cache[24] = createBaseVNode("span", { class: "wh-strip-lbl" }, "项目 / 区域", -1)),
                            withDirectives(createBaseVNode("select", {
                                "onUpdate:modelValue": _cache[8] || (_cache[8] = ($event) => ((clipProject).value = $event)),
                                class: "wh-select",
                                onChange: _cache[9] || (_cache[9] = ($event) => (loadClipDims()))
                            }, [
                                (openBlock(true), createElementBlock(Fragment, null, renderList(realClipProjects.value, (p) => {
                                    return (openBlock(), createElementBlock("option", {
                                        key: p.project,
                                        value: p.project
                                    }, toDisplayString(p.project), 9, _hoisted_19));
                                }), 128))
                            ], 544), [
                                [vModelSelect, clipProject.value]
                            ]),
                            createBaseVNode("span", _hoisted_20, toDisplayString(clipLoading.value ? "同步中…" : !dimsReady.value ? "—" : `${clipTotal.value.toLocaleString()} 段 Clip · 检测 ${(clipEvidence.value.detection?.done || 0).toLocaleString()} 段 · 上下文 ${(clipEvidence.value.context?.done || 0).toLocaleString()} 段`), 1)
                        ]),
                        (!dimsReady.value)
                            ? (openBlock(), createElementBlock("div", _hoisted_21, toDisplayString(clipLoading.value ? "正在加载项目分布…" : "项目分布暂不可用"), 1))
                            : (openBlock(), createElementBlock("div", _hoisted_22, [
                                (openBlock(true), createElementBlock(Fragment, null, renderList(clipCards.value, (card) => {
                                    return (openBlock(), createElementBlock("section", {
                                        key: card.key,
                                        class: "panel wh-card"
                                    }, [
                                        createBaseVNode("div", _hoisted_23, [
                                            createBaseVNode("strong", null, toDisplayString(card.label), 1),
                                            createBaseVNode("span", _hoisted_24, "有标签 " + toDisplayString((clipCoverage.value[card.key] || 0).toLocaleString() + "/" + clipTotal.value.toLocaleString()), 1)
                                        ]),
                                        (clipQuality.value[card.key])
                                            ? (openBlock(), createElementBlock("div", _hoisted_25, [
                                                (openBlock(), createElementBlock(Fragment, null, renderList(qualityNames, (label, key) => {
                                                    return withDirectives(createBaseVNode("button", {
                                                        key: key,
                                                        class: "btn sm secondary",
                                                        onClick: ($event) => (unref(router).push({ path: '/warehouse', query: { tab: 'clips', project: clipProject.value, dim: card.key, quality: key, scope: clipScope.value } }))
                                                    }, toDisplayString(label) + " " + toDisplayString(clipQuality.value[card.key][key]), 9, _hoisted_26), [
                                                        [vShow, clipQuality.value[card.key][key] > 0]
                                                    ]);
                                                }), 64))
                                            ]))
                                            : createCommentVNode("v-if", true),
                                        (card.slices.length)
                                            ? (openBlock(), createElementBlock("div", _hoisted_27, [
                                                createBaseVNode("div", _hoisted_28, [
                                                    (openBlock(), createElementBlock("svg", _hoisted_29, [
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
                                                            ], 40, _hoisted_30));
                                                        }), 128))
                                                    ])),
                                                    createBaseVNode("div", _hoisted_31, [
                                                        createBaseVNode("b", null, toDisplayString((clipCoverage.value[card.key] || 0).toLocaleString()), 1),
                                                        _cache[25] || (_cache[25] = createBaseVNode("small", null, "Clip数", -1))
                                                    ])
                                                ]),
                                                createBaseVNode("div", _hoisted_32, [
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
                                                        ], 8, _hoisted_33));
                                                    }), 128))
                                                ])
                                            ]))
                                            : (openBlock(), createElementBlock("div", _hoisted_34, "暂无标签"))
                                    ]));
                                }), 128))
                            ]))
                    ], 64))
                    : (tab.value === 'sim')
                        ? (openBlock(), createElementBlock(Fragment, { key: 2 }, [
                            createBaseVNode("div", _hoisted_35, [
                                _cache[26] || (_cache[26] = createBaseVNode("span", { class: "wh-strip-lbl" }, "国家 / 区域", -1)),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[10] || (_cache[10] = ($event) => ((simCountry).value = $event)),
                                    class: "wh-select",
                                    onChange: _cache[11] || (_cache[11] = ($event) => (loadSimStats()))
                                }, [
                                    createBaseVNode("option", _hoisted_36, "全部国家（" + toDisplayString((simStats.value?.countries || []).length) + "）", 1),
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(simStats.value?.countries || [], (c) => {
                                        return (openBlock(), createElementBlock("option", {
                                            key: c.name,
                                            value: c.name
                                        }, toDisplayString(c.name) + " · " + toDisplayString(c.frames.toLocaleString()) + " 帧", 9, _hoisted_37));
                                    }), 128))
                                ], 544), [
                                    [vModelSelect, simCountry.value]
                                ]),
                                createBaseVNode("span", _hoisted_38, toDisplayString(simLoading.value ? '汇总中…' : '实际仿真产出 · 图像与标注配对'), 1),
                                createBaseVNode("button", {
                                    class: "btn secondary",
                                    onClick: _cache[12] || (_cache[12] = ($event) => (openSimTasks()))
                                }, "查看产出任务 →")
                            ]),
                            createBaseVNode("div", _hoisted_39, [
                                createBaseVNode("button", {
                                    class: "wh-kpi blue wh-kpi-link",
                                    onClick: _cache[13] || (_cache[13] = ($event) => (openSimTasks()))
                                }, [
                                    _cache[27] || (_cache[27] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "仿真数据集", -1)),
                                    createBaseVNode("strong", _hoisted_40, toDisplayString((simStats.value?.total_jobs || 0).toLocaleString()), 1),
                                    createBaseVNode("span", _hoisted_41, toDisplayString(simCountry.value || '全部国家'), 1)
                                ]),
                                createBaseVNode("button", {
                                    class: "wh-kpi cyan wh-kpi-link",
                                    onClick: _cache[14] || (_cache[14] = ($event) => (openSimTasks()))
                                }, [
                                    _cache[28] || (_cache[28] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "仿真总帧数", -1)),
                                    createBaseVNode("strong", _hoisted_42, toDisplayString((simStats.value?.total_frames || 0).toLocaleString()), 1),
                                    _cache[29] || (_cache[29] = createBaseVNode("span", { class: "wh-kpi-sub" }, "实际输出帧", -1))
                                ]),
                                createBaseVNode("div", _hoisted_43, [
                                    _cache[30] || (_cache[30] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "TSR / OBJ 合成实例", -1)),
                                    createBaseVNode("strong", _hoisted_44, toDisplayString((simStats.value?.total_targets || 0).toLocaleString()), 1),
                                    _cache[31] || (_cache[31] = createBaseVNode("span", { class: "wh-kpi-sub" }, "逐帧合成标牌与障碍物", -1))
                                ]),
                                createBaseVNode("div", _hoisted_45, [
                                    _cache[32] || (_cache[32] = createBaseVNode("span", { class: "wh-kpi-lbl" }, "TSR 配额达成率", -1)),
                                    createBaseVNode("strong", _hoisted_46, toDisplayString(simQuotaRate.value), 1),
                                    createBaseVNode("span", _hoisted_47, "实产 " + toDisplayString((simStats.value?.targets_actual || 0).toLocaleString()) + " / 计划 " + toDisplayString((simStats.value?.targets_planned || 0).toLocaleString()), 1)
                                ])
                            ]),
                            createBaseVNode("div", _hoisted_48, [
                                (openBlock(true), createElementBlock(Fragment, null, renderList(moduleCharts.value, (card) => {
                                    return (openBlock(), createElementBlock("section", {
                                        key: card.module,
                                        class: "panel wh-card"
                                    }, [
                                        createBaseVNode("div", _hoisted_49, [
                                            createBaseVNode("strong", null, toDisplayString(card.title), 1),
                                            createBaseVNode("button", {
                                                class: "btn sm secondary",
                                                onClick: ($event) => (openSimTasks(card.module))
                                            }, "任务 " + toDisplayString(card.stats.jobs) + " →", 9, _hoisted_50)
                                        ]),
                                        createBaseVNode("div", _hoisted_51, [
                                            createBaseVNode("span", null, [
                                                createBaseVNode("b", null, toDisplayString(card.stats.frames.toLocaleString()), 1),
                                                _cache[33] || (_cache[33] = createTextVNode(" 输出帧", -1))
                                            ]),
                                            createBaseVNode("span", null, [
                                                createBaseVNode("b", null, toDisplayString(card.donut.total.toLocaleString()), 1),
                                                createTextVNode(" " + toDisplayString(card.unit), 1)
                                            ])
                                        ]),
                                        (card.donut.legend.length)
                                            ? (openBlock(), createElementBlock("div", _hoisted_52, [
                                                (card.module === 'TSR')
                                                    ? (openBlock(), createElementBlock("button", {
                                                        key: 0,
                                                        type: "button",
                                                        class: "wh-conic-lg sim-ring-button",
                                                        style: normalizeStyle({ background: card.donut.bg }),
                                                        title: "查看 TSR 标牌细类分布",
                                                        onClick: openTsrDetails
                                                    }, [
                                                        createBaseVNode("span", _hoisted_53, [
                                                            createBaseVNode("b", null, toDisplayString(card.donut.total.toLocaleString()), 1),
                                                            _cache[34] || (_cache[34] = createBaseVNode("span", null, "查看细类 ↗", -1))
                                                        ])
                                                    ], 4))
                                                    : (openBlock(), createElementBlock("div", {
                                                        key: 1,
                                                        class: "wh-conic-lg",
                                                        style: normalizeStyle({ background: card.donut.bg })
                                                    }, [
                                                        createBaseVNode("div", _hoisted_54, [
                                                            createBaseVNode("b", null, toDisplayString(card.donut.total.toLocaleString()), 1),
                                                            createBaseVNode("span", null, toDisplayString(card.unit), 1)
                                                        ])
                                                    ], 4)),
                                                createBaseVNode("div", _hoisted_55, [
                                                    (openBlock(true), createElementBlock(Fragment, null, renderList(card.donut.legend, (x) => {
                                                        return (openBlock(), createElementBlock("button", {
                                                            key: x.name,
                                                            class: "wh-leg-row sim-legend-btn",
                                                            onClick: ($event) => (openSimTasks(card.module, simCountry.value, x.name))
                                                        }, [
                                                            createBaseVNode("i", {
                                                                style: normalizeStyle({ background: x.color })
                                                            }, null, 4),
                                                            createBaseVNode("span", {
                                                                title: x.name
                                                            }, toDisplayString(displayClass(x.name)), 9, _hoisted_57),
                                                            createBaseVNode("b", null, [
                                                                createTextVNode(toDisplayString(x.count.toLocaleString()) + " ", 1),
                                                                createBaseVNode("small", null, toDisplayString(x.pct) + "%", 1)
                                                            ])
                                                        ], 8, _hoisted_56));
                                                    }), 128))
                                                ])
                                            ]))
                                            : (openBlock(), createElementBlock("div", _hoisted_58, "暂无实际产出")),
                                        (card.module === 'GND')
                                            ? (openBlock(), createElementBlock("small", _hoisted_59, toDisplayString((card.stats.frames - card.stats.synthetic_frames).toLocaleString()) + " 帧无新增标线像素 / 未具备标线证据", 1))
                                            : createCommentVNode("v-if", true)
                                    ]));
                                }), 128)),
                                createBaseVNode("section", _hoisted_60, [
                                    _cache[36] || (_cache[36] = createBaseVNode("div", { class: "wh-sec-head" }, [
                                        createBaseVNode("strong", null, "全部国家 / 区域 · 仿真帧分布")
                                    ], -1)),
                                    createBaseVNode("div", _hoisted_61, [
                                        createBaseVNode("div", {
                                            class: "wh-conic-lg",
                                            style: normalizeStyle({ background: simCountryDonut.value.bg })
                                        }, [
                                            createBaseVNode("div", _hoisted_62, [
                                                createBaseVNode("b", null, toDisplayString(simCountryDonut.value.total.toLocaleString()), 1),
                                                _cache[35] || (_cache[35] = createBaseVNode("span", null, "帧", -1))
                                            ])
                                        ], 4),
                                        createBaseVNode("div", _hoisted_63, [
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(simCountryDonut.value.legend, (x) => {
                                                return (openBlock(), createElementBlock("button", {
                                                    key: x.name,
                                                    class: "wh-leg-row sim-legend-btn",
                                                    onClick: ($event) => (openSimTasks('ALL', x.name))
                                                }, [
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ background: x.color })
                                                    }, null, 4),
                                                    createBaseVNode("span", null, toDisplayString(x.name), 1),
                                                    createBaseVNode("b", null, [
                                                        createTextVNode(toDisplayString(x.count.toLocaleString()) + " ", 1),
                                                        createBaseVNode("small", null, toDisplayString(x.pct) + "%", 1)
                                                    ])
                                                ], 8, _hoisted_64));
                                            }), 128))
                                        ])
                                    ])
                                ])
                            ]),
                            createBaseVNode("dialog", {
                                ref_key: "tsrDialog",
                                ref: tsrDialog,
                                class: "panel tsr-detail-dialog",
                                onClick: _cache[17] || (_cache[17] = withModifiers(($event) => (tsrDialog.value?.close()), ["self"]))
                            }, [
                                createBaseVNode("div", _hoisted_65, [
                                    createBaseVNode("strong", null, "TSR 标牌细类实际产出 · " + toDisplayString(simCountry.value || '全部国家'), 1),
                                    createBaseVNode("button", {
                                        class: "btn secondary",
                                        onClick: _cache[15] || (_cache[15] = ($event) => (tsrDialog.value?.close()))
                                    }, "关闭")
                                ]),
                                createBaseVNode("div", _hoisted_66, [
                                    withDirectives(createBaseVNode("input", {
                                        "onUpdate:modelValue": _cache[16] || (_cache[16] = ($event) => ((tsrSearch).value = $event)),
                                        placeholder: "搜索标牌类别",
                                        "aria-label": "搜索标牌类别"
                                    }, null, 512), [
                                        [vModelText, tsrSearch.value]
                                    ]),
                                    createBaseVNode("span", _hoisted_67, toDisplayString(visibleTsrClasses.value.length) + " / " + toDisplayString(simTsrClasses.value.length) + " 类", 1)
                                ]),
                                (visibleTsrClasses.value.length)
                                    ? (openBlock(), createElementBlock("div", _hoisted_68, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(visibleTsrClasses.value, (c) => {
                                            return (openBlock(), createElementBlock("button", {
                                                key: c.name,
                                                class: "wh-cls-item sim-legend-btn",
                                                onClick: ($event) => (openSimTasks('TSR', simCountry.value, c.name))
                                            }, [
                                                createBaseVNode("div", _hoisted_70, [
                                                    createBaseVNode("span", {
                                                        class: "mono",
                                                        title: c.name
                                                    }, toDisplayString(c.name), 9, _hoisted_71),
                                                    createBaseVNode("b", null, toDisplayString(c.count.toLocaleString()), 1)
                                                ]),
                                                createBaseVNode("div", _hoisted_72, [
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ width: c.pct + '%' })
                                                    }, null, 4)
                                                ])
                                            ], 8, _hoisted_69));
                                        }), 128))
                                    ]))
                                    : (openBlock(), createElementBlock("div", _hoisted_73, "暂无匹配类别"))
                            ], 512)
                        ], 64))
                        : (openBlock(), createElementBlock(Fragment, { key: 3 }, [
                            createCommentVNode(" ==================== TAB 4: Clip 分布与判定 ==================== "),
                            (openBlock(), createBlock(unref(ClipFlow), {
                                key: String(unref(route).fullPath),
                                onPool: sendSelection
                            }))
                        ], 64))
            ]));
        };
    }
});

export { _sfc_main as default };
