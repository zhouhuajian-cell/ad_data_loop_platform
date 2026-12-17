import { d as defineComponent, u as useUiStore, w as watch, o as onMounted, c as createElementBlock, a as createBaseVNode, b as createTextVNode, e as createVNode, t as toDisplayString, f as createCommentVNode, g as createStaticVNode, h as withDirectives, v as vModelSelect, F as Fragment, r as renderList, i as vModelText, j as vModelCheckbox, k as withModifiers, l as ref, m as computed, n as useRouter, p as openBlock, _ as _sfc_main$1, q as normalizeStyle, s as normalizeClass } from './index-f_Ukf15R.js';

const _hoisted_1 = { class: "page" };
const _hoisted_2 = { class: "page-head" };
const _hoisted_3 = { class: "head-actions" };
const _hoisted_4 = ["disabled"];
const _hoisted_5 = { class: "stat-row" };
const _hoisted_6 = { class: "stat-card blue" };
const _hoisted_7 = { class: "stat-card" };
const _hoisted_8 = { class: "stat-card green" };
const _hoisted_9 = { class: "stat-card warn" };
const _hoisted_10 = {
    class: "panel",
    style: { "padding": "14px 16px", "display": "flex", "flex-direction": "column", "gap": "12px" }
};
const _hoisted_11 = { style: { "display": "flex", "align-items": "center", "justify-content": "space-between", "gap": "10px", "flex-wrap": "wrap" } };
const _hoisted_12 = { style: { "display": "flex", "align-items": "center", "gap": "10px" } };
const _hoisted_13 = ["value"];
const _hoisted_14 = {
    key: 0,
    class: "muted mono",
    style: { "font-size": "11.5px" }
};
const _hoisted_15 = {
    key: 0,
    class: "muted",
    style: { "padding": "16px 0", "font-size": "12.5px" }
};
const _hoisted_16 = {
    key: 1,
    style: { "display": "grid", "grid-template-columns": "repeat(3, minmax(0, 1fr))", "gap": "14px" }
};
const _hoisted_17 = { style: { "background": "rgba(13, 20, 29, 0.7)", "border": "1px solid var(--border)", "border-radius": "8px", "padding": "10px 12px" } };
const _hoisted_18 = { style: { "width": "66px", "flex-shrink": "0" } };
const _hoisted_19 = {
    class: "progress-track",
    style: { "flex": "1" }
};
const _hoisted_20 = {
    class: "mono muted",
    style: { "width": "40px", "text-align": "right" }
};
const _hoisted_21 = { style: { "background": "rgba(13, 20, 29, 0.7)", "border": "1px solid var(--border)", "border-radius": "8px", "padding": "10px 12px" } };
const _hoisted_22 = { style: { "width": "66px", "flex-shrink": "0" } };
const _hoisted_23 = {
    class: "progress-track done",
    style: { "flex": "1" }
};
const _hoisted_24 = {
    class: "mono muted",
    style: { "width": "40px", "text-align": "right" }
};
const _hoisted_25 = { style: { "background": "rgba(13, 20, 29, 0.7)", "border": "1px solid var(--border)", "border-radius": "8px", "padding": "10px 12px" } };
const _hoisted_26 = { style: { "display": "flex", "flex-wrap": "wrap", "gap": "6px" } };
const _hoisted_27 = ["onClick"];
const _hoisted_28 = {
    class: "mono",
    style: { "margin-left": "4px", "color": "#6EA8FE" }
};
const _hoisted_29 = {
    key: 0,
    class: "muted",
    style: { "font-size": "12px" }
};
const _hoisted_30 = {
    key: 2,
    style: { "margin-top": "2px" }
};
const _hoisted_31 = { style: { "display": "flex", "align-items": "center", "justify-content": "space-between", "margin-bottom": "8px" } };
const _hoisted_32 = {
    class: "muted mono",
    style: { "font-size": "11px" }
};
const _hoisted_33 = { style: { "display": "grid", "grid-template-columns": "repeat(auto-fill, minmax(150px, 1fr))", "gap": "8px" } };
const _hoisted_34 = ["onClick"];
const _hoisted_35 = ["src", "alt"];
const _hoisted_36 = { style: { "padding": "5px 7px", "display": "flex", "align-items": "center", "justify-content": "space-between", "font-size": "11px" } };
const _hoisted_37 = { class: "muted" };
const _hoisted_38 = {
    class: "mono",
    style: { "color": "#6EA8FE" }
};
const _hoisted_39 = { style: { "display": "grid", "grid-template-columns": "360px minmax(0, 1fr)", "gap": "16px", "align-items": "start" } };
const _hoisted_40 = {
    class: "panel",
    style: { "padding": "16px", "display": "flex", "flex-direction": "column", "gap": "12px" }
};
const _hoisted_41 = { style: { "display": "grid", "grid-template-columns": "1fr 1fr", "gap": "10px" } };
const _hoisted_42 = { class: "field" };
const _hoisted_43 = { class: "field" };
const _hoisted_44 = { class: "field" };
const _hoisted_45 = { style: { "display": "grid", "grid-template-columns": "1fr 1fr", "gap": "10px" } };
const _hoisted_46 = { class: "field" };
const _hoisted_47 = { class: "field" };
const _hoisted_48 = { style: { "display": "grid", "grid-template-columns": "1fr 1fr", "gap": "10px" } };
const _hoisted_49 = { class: "field" };
const _hoisted_50 = {
    class: "field",
    style: { "justify-content": "flex-end" }
};
const _hoisted_51 = { style: { "display": "flex", "align-items": "center", "gap": "6px", "cursor": "pointer", "padding-top": "18px" } };
const _hoisted_52 = { class: "field" };
const _hoisted_53 = { style: { "display": "flex", "gap": "8px", "margin-top": "4px" } };
const _hoisted_54 = ["disabled"];
const _hoisted_55 = ["disabled"];
const _hoisted_56 = { class: "table-wrap" };
const _hoisted_57 = { class: "data-table" };
const _hoisted_58 = { key: 0 };
const _hoisted_59 = { class: "task-title-cell" };
const _hoisted_60 = ["title"];
const _hoisted_61 = { class: "task-id-sub mono" };
const _hoisted_62 = ["title"];
const _hoisted_63 = ["title"];
const _hoisted_64 = {
    class: "num",
    style: { "font-weight": "600" }
};
const _hoisted_65 = {
    key: 0,
    class: "muted mono",
    style: { "font-size": "11px" }
};
const _hoisted_66 = { class: "mono muted" };
const _hoisted_67 = { class: "col-sticky-right" };
const _hoisted_68 = { class: "row-actions" };
const _hoisted_69 = ["onClick"];
const _hoisted_70 = ["onClick"];
const _hoisted_71 = {
    class: "panel",
    style: { "width": "min(1080px, 95vw)", "max-height": "92vh", "overflow": "auto", "padding": "16px", "display": "flex", "flex-direction": "column", "gap": "12px" }
};
const _hoisted_72 = { style: { "display": "flex", "align-items": "center", "justify-content": "space-between", "gap": "10px" } };
const _hoisted_73 = { style: { "display": "flex", "align-items": "center", "gap": "8px" } };
const _hoisted_74 = { class: "badge neutral" };
const _hoisted_75 = { class: "badge neutral" };
const _hoisted_76 = { class: "badge running" };
const _hoisted_77 = { style: { "display": "flex", "align-items": "center", "gap": "10px" } };
const _hoisted_78 = { style: { "display": "flex", "align-items": "center", "gap": "5px", "font-size": "12px", "cursor": "pointer" } };
const _hoisted_79 = { style: { "position": "relative", "width": "100%", "background": "#000", "border-radius": "6px", "overflow": "hidden" } };
const _hoisted_80 = ["src", "alt"];
const _hoisted_81 = ["viewBox"];
const _hoisted_82 = ["x", "y", "width", "height"];
const _hoisted_83 = ["x", "y"];
const _hoisted_84 = {
    class: "mono muted",
    style: { "font-size": "11.5px", "word-break": "break-all" }
};
const _sfc_main = defineComponent({
    __name: 'DataCleaningView',
    setup(__props) {
        const router = useRouter();
        const ui = useUiStore();
        const loading = ref(false);
        const statsLoading = ref(false);
        const cleaning = ref(false);
        const totalAssets = ref(0);
        const projects = ref([]);
        const pools = ref([]);
        const stats = ref(null);
        const previewFrame = ref(null);
        const showBoxes = ref(true);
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
        const totalPoolFrames = computed(() => pools.value.reduce((acc, p) => acc + (p.frame_count || 0), 0));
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
                if (selectedProject.value) {
                    fetchStats(selectedProject.value);
                }
            }
            catch (e) {
                ui.toast(`加载 Mining 索引失败：${String(e.message || e)}`, "error");
            }
            finally {
                loading.value = false;
            }
        }
        watch(selectedProject, (val) => {
            if (val !== undefined)
                fetchStats(val);
        });
        async function runClean(autoSendToWorkbench = false) {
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
                    }),
                });
                const d = await r.json();
                if (!r.ok || !d.ok)
                    throw new Error(d.error || "清洗失败");
                const pool = d.pool;
                ui.toast(`零拷贝清洗完成：产出 ${pool.frame_count} 帧索引池`, "success");
                poolName.value = "";
                await fetchAll(false);
                if (autoSendToWorkbench) {
                    sendToWorkbench(pool);
                }
            }
            catch (e) {
                ui.toast(String(e.message || e), "error");
            }
            finally {
                cleaning.value = false;
            }
        }
        function sendToWorkbench(pool) {
            ui.activeModule = pool.module || "TSR";
            router.push({
                path: "/workbench",
                query: {
                    module: pool.module || "TSR",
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
                    _cache[15] || (_cache[15] = createBaseVNode("div", { style: { "display": "flex", "align-items": "center", "gap": "10px" } }, [
                        createBaseVNode("h1", null, "数据清洗中心"),
                        createBaseVNode("span", { class: "badge done" }, [
                            createBaseVNode("i", { class: "status-lamp done" }),
                            createTextVNode(" ad_mining 零拷贝索引 · 按需读帧 ")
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
                createCommentVNode(" 数据闭环 4 步 Pipeline 流程条 "),
                _cache[41] || (_cache[41] = createStaticVNode("<div class=\"panel\" style=\"padding:10px 16px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;\"><div style=\"display:flex;align-items:center;gap:8px;font-size:12.5px;\"><span class=\"badge running\">① 原始数据抽帧</span><span class=\"muted\">→</span><span class=\"badge running\">② YOLO / VLM 标牌·时间·天气分析</span><span class=\"muted\">→</span><span class=\"badge done\">③ 零拷贝筛选建池</span><span class=\"muted\">→</span><span class=\"badge warn\">④ 一键送入仿真工作台</span></div><span class=\"muted\" style=\"font-size:11.5px;\">不另存抽帧副本 · 全程按索引指针直读原图</span></div>", 1)),
                createBaseVNode("div", _hoisted_5, [
                    createBaseVNode("div", _hoisted_6, [
                        _cache[16] || (_cache[16] = createBaseVNode("span", null, "Mining 索引总帧数", -1)),
                        createBaseVNode("b", null, toDisplayString(formatNum(totalAssets.value)), 1)
                    ]),
                    createBaseVNode("div", _hoisted_7, [
                        _cache[17] || (_cache[17] = createBaseVNode("span", null, "已接入数据项目", -1)),
                        createBaseVNode("b", null, toDisplayString(projects.value.length), 1)
                    ]),
                    createBaseVNode("div", _hoisted_8, [
                        _cache[18] || (_cache[18] = createBaseVNode("span", null, "可用清洗底图池", -1)),
                        createBaseVNode("b", null, toDisplayString(pools.value.length), 1)
                    ]),
                    createBaseVNode("div", _hoisted_9, [
                        _cache[19] || (_cache[19] = createBaseVNode("span", null, "已沉淀清洗帧索引", -1)),
                        createBaseVNode("b", null, toDisplayString(formatNum(totalPoolFrames.value)), 1)
                    ])
                ]),
                createCommentVNode(" 项目数据分布分析（时间 / 天气 / YOLO 标牌与目标标签） "),
                createBaseVNode("div", _hoisted_10, [
                    createBaseVNode("div", _hoisted_11, [
                        createBaseVNode("div", _hoisted_12, [
                            _cache[21] || (_cache[21] = createBaseVNode("strong", { style: { "font-size": "14px" } }, "项目数据分布分析（YOLO / 标签统计）", -1)),
                            withDirectives(createBaseVNode("select", {
                                "onUpdate:modelValue": _cache[1] || (_cache[1] = ($event) => ((selectedProject).value = $event)),
                                style: { "min-width": "220px" }
                            }, [
                                _cache[20] || (_cache[20] = createBaseVNode("option", { value: "" }, "全部项目（跨库统计）", -1)),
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
                        (stats.value)
                            ? (openBlock(), createElementBlock("span", _hoisted_14, " 项目总帧 " + toDisplayString(formatNum(stats.value.total_assets)) + " · 抽样分析 " + toDisplayString(stats.value.sampled) + " 帧 ", 1))
                            : createCommentVNode("v-if", true)
                    ]),
                    (statsLoading.value)
                        ? (openBlock(), createElementBlock("div", _hoisted_15, "正在读取 YOLO 与场景标签分布…"))
                        : (stats.value)
                            ? (openBlock(), createElementBlock("div", _hoisted_16, [
                                createCommentVNode(" 时间分布 "),
                                createBaseVNode("div", _hoisted_17, [
                                    _cache[22] || (_cache[22] = createBaseVNode("div", {
                                        class: "muted",
                                        style: { "font-size": "11.5px", "margin-bottom": "8px" }
                                    }, "时间 / 光照分布", -1)),
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(stats.value.time_dist, (item) => {
                                        return (openBlock(), createElementBlock("div", {
                                            key: item.name,
                                            style: { "display": "flex", "align-items": "center", "gap": "8px", "margin-bottom": "6px", "font-size": "12px" }
                                        }, [
                                            createBaseVNode("span", _hoisted_18, toDisplayString(item.name), 1),
                                            createBaseVNode("div", _hoisted_19, [
                                                createBaseVNode("i", {
                                                    style: normalizeStyle({ width: barPct(item.count, stats.value.time_dist) })
                                                }, null, 4)
                                            ]),
                                            createBaseVNode("span", _hoisted_20, toDisplayString(item.count), 1)
                                        ]));
                                    }), 128))
                                ]),
                                createCommentVNode(" 天气分布 "),
                                createBaseVNode("div", _hoisted_21, [
                                    _cache[23] || (_cache[23] = createBaseVNode("div", {
                                        class: "muted",
                                        style: { "font-size": "11.5px", "margin-bottom": "8px" }
                                    }, "天气场景分布", -1)),
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(stats.value.weather_dist, (item) => {
                                        return (openBlock(), createElementBlock("div", {
                                            key: item.name,
                                            style: { "display": "flex", "align-items": "center", "gap": "8px", "margin-bottom": "6px", "font-size": "12px" }
                                        }, [
                                            createBaseVNode("span", _hoisted_22, toDisplayString(item.name), 1),
                                            createBaseVNode("div", _hoisted_23, [
                                                createBaseVNode("i", {
                                                    style: normalizeStyle({ width: barPct(item.count, stats.value.weather_dist) })
                                                }, null, 4)
                                            ]),
                                            createBaseVNode("span", _hoisted_24, toDisplayString(item.count), 1)
                                        ]));
                                    }), 128))
                                ]),
                                createCommentVNode(" YOLO 检测目标与标牌分布 "),
                                createBaseVNode("div", _hoisted_25, [
                                    _cache[24] || (_cache[24] = createBaseVNode("div", {
                                        class: "muted",
                                        style: { "font-size": "11.5px", "margin-bottom": "8px" }
                                    }, "YOLO 检测目标 / 标牌分布（点击可快速筛选）", -1)),
                                    createBaseVNode("div", _hoisted_26, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(stats.value.label_dist.slice(0, 10), (item) => {
                                            return (openBlock(), createElementBlock("button", {
                                                key: item.name,
                                                type: "button",
                                                class: "badge neutral",
                                                style: { "cursor": "pointer", "border": "1px solid var(--border)" },
                                                onClick: ($event) => (keyword.value = item.name)
                                            }, [
                                                createBaseVNode("span", null, toDisplayString(item.name), 1),
                                                createBaseVNode("b", _hoisted_28, toDisplayString(item.count), 1)
                                            ], 8, _hoisted_27));
                                        }), 128)),
                                        (!stats.value.label_dist.length)
                                            ? (openBlock(), createElementBlock("span", _hoisted_29, "当前抽样暂无 YOLO 检测框"))
                                            : createCommentVNode("v-if", true)
                                    ])
                                ])
                            ]))
                            : createCommentVNode("v-if", true),
                    createCommentVNode(" 抽样图片与 Label 预览条 "),
                    (stats.value && stats.value.samples.length)
                        ? (openBlock(), createElementBlock("div", _hoisted_30, [
                            createBaseVNode("div", _hoisted_31, [
                                _cache[25] || (_cache[25] = createBaseVNode("span", {
                                    class: "muted",
                                    style: { "font-size": "12px" }
                                }, "抽样原图与 Label 预览（点击查看大图与检测框）", -1)),
                                createBaseVNode("span", _hoisted_32, toDisplayString(stats.value.samples.length) + " 张样本", 1)
                            ]),
                            createBaseVNode("div", _hoisted_33, [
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
                                        }, null, 8, _hoisted_35),
                                        createBaseVNode("div", _hoisted_36, [
                                            createBaseVNode("span", _hoisted_37, toDisplayString(sf.time_tag) + " · " + toDisplayString(sf.weather_tag), 1),
                                            createBaseVNode("span", _hoisted_38, toDisplayString(sf.boxes.length) + " 框", 1)
                                        ])
                                    ], 8, _hoisted_34));
                                }), 128))
                            ])
                        ]))
                        : createCommentVNode("v-if", true)
                ]),
                createBaseVNode("div", _hoisted_39, [
                    createCommentVNode(" 左侧：新建零拷贝清洗任务 "),
                    createBaseVNode("div", _hoisted_40, [
                        _cache[36] || (_cache[36] = createBaseVNode("div", { style: { "display": "flex", "align-items": "center", "justify-content": "space-between" } }, [
                            createBaseVNode("strong", { style: { "font-size": "14px" } }, "新建零拷贝清洗池"),
                            createBaseVNode("span", {
                                class: "muted",
                                style: { "font-size": "11px" }
                            }, "筛选 → 建池 → 仿真")
                        ], -1)),
                        createBaseVNode("div", _hoisted_41, [
                            createBaseVNode("label", _hoisted_42, [
                                _cache[27] || (_cache[27] = createBaseVNode("span", null, "目标仿真模块", -1)),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[2] || (_cache[2] = ($event) => ((targetModule).value = $event))
                                }, [...(_cache[26] || (_cache[26] = [
                                        createBaseVNode("option", { value: "TSR" }, "交通标牌 TSR", -1),
                                        createBaseVNode("option", { value: "OBJ" }, "目标障碍物 OBJ", -1),
                                        createBaseVNode("option", { value: "GND" }, "道路标线 GND", -1)
                                    ]))], 512), [
                                    [vModelSelect, targetModule.value]
                                ])
                            ]),
                            createBaseVNode("label", _hoisted_43, [
                                _cache[29] || (_cache[29] = createBaseVNode("span", null, "国家 / 区域", -1)),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[3] || (_cache[3] = ($event) => ((country).value = $event))
                                }, [...(_cache[28] || (_cache[28] = [
                                        createStaticVNode("<option value=\"FI\">芬兰 FI</option><option value=\"DE\">德国 DE</option><option value=\"EU\">欧洲 EU</option><option value=\"CN\">中国 CN</option><option value=\"RU\">俄罗斯 RU</option><option value=\"BR\">巴西 BR</option><option value=\"TH\">泰国 TH</option>", 7)
                                    ]))], 512), [
                                    [vModelSelect, country.value]
                                ])
                            ])
                        ]),
                        createBaseVNode("label", _hoisted_44, [
                            _cache[30] || (_cache[30] = createBaseVNode("span", null, "标签 / 路径关键词（如 traffic_sign / car）", -1)),
                            withDirectives(createBaseVNode("input", {
                                "onUpdate:modelValue": _cache[4] || (_cache[4] = ($event) => ((keyword).value = $event)),
                                placeholder: "点击上方 YOLO 标签可自动填入…"
                            }, null, 512), [
                                [vModelText, keyword.value]
                            ])
                        ]),
                        createBaseVNode("div", _hoisted_45, [
                            createBaseVNode("label", _hoisted_46, [
                                _cache[31] || (_cache[31] = createBaseVNode("span", null, "最小宽度 (px)", -1)),
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[5] || (_cache[5] = ($event) => ((minWidth).value = $event)),
                                    type: "number",
                                    min: "0",
                                    step: "160"
                                }, null, 512), [
                                    [
                                        vModelText,
                                        minWidth.value,
                                        void 0,
                                        { number: true }
                                    ]
                                ])
                            ]),
                            createBaseVNode("label", _hoisted_47, [
                                _cache[32] || (_cache[32] = createBaseVNode("span", null, "抽帧步长 (Stride)", -1)),
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[6] || (_cache[6] = ($event) => ((stride).value = $event)),
                                    type: "number",
                                    min: "1",
                                    max: "50"
                                }, null, 512), [
                                    [
                                        vModelText,
                                        stride.value,
                                        void 0,
                                        { number: true }
                                    ]
                                ])
                            ])
                        ]),
                        createBaseVNode("div", _hoisted_48, [
                            createBaseVNode("label", _hoisted_49, [
                                _cache[33] || (_cache[33] = createBaseVNode("span", null, "最大产出帧数", -1)),
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[7] || (_cache[7] = ($event) => ((maxFrames).value = $event)),
                                    type: "number",
                                    min: "10",
                                    max: "10000",
                                    step: "100"
                                }, null, 512), [
                                    [
                                        vModelText,
                                        maxFrames.value,
                                        void 0,
                                        { number: true }
                                    ]
                                ])
                            ]),
                            createBaseVNode("label", _hoisted_50, [
                                createBaseVNode("span", _hoisted_51, [
                                    withDirectives(createBaseVNode("input", {
                                        "onUpdate:modelValue": _cache[8] || (_cache[8] = ($event) => ((dedup).value = $event)),
                                        type: "checkbox"
                                    }, null, 512), [
                                        [vModelCheckbox, dedup.value]
                                    ]),
                                    _cache[34] || (_cache[34] = createBaseVNode("span", null, "启用帧去重", -1))
                                ])
                            ])
                        ]),
                        createBaseVNode("label", _hoisted_52, [
                            _cache[35] || (_cache[35] = createBaseVNode("span", null, "清洗池名称（留空自动生成）", -1)),
                            withDirectives(createBaseVNode("input", {
                                "onUpdate:modelValue": _cache[9] || (_cache[9] = ($event) => ((poolName).value = $event)),
                                placeholder: "例如：欧洲高质标牌底图池"
                            }, null, 512), [
                                [vModelText, poolName.value]
                            ])
                        ]),
                        createBaseVNode("div", _hoisted_53, [
                            createBaseVNode("button", {
                                type: "button",
                                class: "btn secondary",
                                style: { "flex": "1" },
                                disabled: cleaning.value,
                                onClick: _cache[10] || (_cache[10] = ($event) => (runClean(false)))
                            }, [
                                createBaseVNode("span", null, toDisplayString(cleaning.value ? "清洗中…" : "仅生成清洗池"), 1)
                            ], 8, _hoisted_54),
                            createBaseVNode("button", {
                                type: "button",
                                class: "btn",
                                style: { "flex": "1" },
                                disabled: cleaning.value,
                                onClick: _cache[11] || (_cache[11] = ($event) => (runClean(true)))
                            }, [
                                createBaseVNode("span", null, toDisplayString(cleaning.value ? "处理中…" : "清洗并进入仿真 →"), 1)
                            ], 8, _hoisted_55)
                        ])
                    ]),
                    createCommentVNode(" 右侧：已建零拷贝清洗池列表 "),
                    createBaseVNode("div", _hoisted_56, [
                        createBaseVNode("table", _hoisted_57, [
                            _cache[38] || (_cache[38] = createBaseVNode("colgroup", null, [
                                createBaseVNode("col", { style: { "width": "30%" } }),
                                createBaseVNode("col", { style: { "width": "64px" } }),
                                createBaseVNode("col", { style: { "width": "16%" } }),
                                createBaseVNode("col", { style: { "width": "112px" } }),
                                createBaseVNode("col", { style: { "width": "96px" } }),
                                createBaseVNode("col", { style: { "width": "138px" } })
                            ], -1)),
                            _cache[39] || (_cache[39] = createBaseVNode("thead", null, [
                                createBaseVNode("tr", null, [
                                    createBaseVNode("th", null, "清洗池名称 / 索引 ID"),
                                    createBaseVNode("th", null, "模块"),
                                    createBaseVNode("th", null, "来源项目"),
                                    createBaseVNode("th", null, "有效帧 / 去重"),
                                    createBaseVNode("th", null, "创建时间"),
                                    createBaseVNode("th", { class: "col-sticky-right" }, "操作")
                                ])
                            ], -1)),
                            createBaseVNode("tbody", null, [
                                (!pools.value.length)
                                    ? (openBlock(), createElementBlock("tr", _hoisted_58, [...(_cache[37] || (_cache[37] = [
                                            createBaseVNode("td", {
                                                colspan: "6",
                                                class: "muted",
                                                style: { "text-align": "center", "height": "96px" }
                                            }, " 暂无清洗池，在左侧选择筛选条件即可秒级生成零拷贝仿真底图池 ", -1)
                                        ]))]))
                                    : createCommentVNode("v-if", true),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(pools.value, (p) => {
                                    return (openBlock(), createElementBlock("tr", {
                                        key: p.pool_id
                                    }, [
                                        createBaseVNode("td", null, [
                                            createBaseVNode("div", _hoisted_59, [
                                                createBaseVNode("strong", {
                                                    title: p.name
                                                }, toDisplayString(p.name), 9, _hoisted_60),
                                                createBaseVNode("div", _hoisted_61, [
                                                    createBaseVNode("span", {
                                                        title: p.manifest_path
                                                    }, toDisplayString(p.pool_id), 9, _hoisted_62)
                                                ])
                                            ])
                                        ]),
                                        createBaseVNode("td", null, [
                                            createBaseVNode("span", {
                                                class: normalizeClass(["badge", p.module.toLowerCase()])
                                            }, toDisplayString(p.module), 3)
                                        ]),
                                        createBaseVNode("td", {
                                            title: p.project
                                        }, toDisplayString(p.project), 9, _hoisted_63),
                                        createBaseVNode("td", null, [
                                            createBaseVNode("div", _hoisted_64, toDisplayString(p.frame_count) + " 帧", 1),
                                            (p.dedup_dropped > 0)
                                                ? (openBlock(), createElementBlock("div", _hoisted_65, " 去重 -" + toDisplayString(p.dedup_dropped), 1))
                                                : createCommentVNode("v-if", true)
                                        ]),
                                        createBaseVNode("td", _hoisted_66, toDisplayString(formatTime(p.created_at)), 1),
                                        createBaseVNode("td", _hoisted_67, [
                                            createBaseVNode("div", _hoisted_68, [
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "btn sm",
                                                    onClick: ($event) => (sendToWorkbench(p))
                                                }, " 送入仿真 ", 8, _hoisted_69),
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "icon-btn",
                                                    title: "删除清洗池索引",
                                                    onClick: ($event) => (deletePool(p))
                                                }, [
                                                    createVNode(_sfc_main$1, {
                                                        name: "trash",
                                                        size: 13
                                                    })
                                                ], 8, _hoisted_70)
                                            ])
                                        ])
                                    ]));
                                }), 128))
                            ])
                        ])
                    ])
                ]),
                createCommentVNode(" 图片与 Label 叠框大图查看弹窗 "),
                (previewFrame.value)
                    ? (openBlock(), createElementBlock("div", {
                        key: 0,
                        style: { "position": "fixed", "inset": "0", "background": "rgba(0,0,0,0.78)", "z-index": "1200", "display": "flex", "align-items": "center", "justify-content": "center", "padding": "24px" },
                        onClick: _cache[14] || (_cache[14] = withModifiers(($event) => (previewFrame.value = null), ["self"]))
                    }, [
                        createBaseVNode("div", _hoisted_71, [
                            createBaseVNode("div", _hoisted_72, [
                                createBaseVNode("div", _hoisted_73, [
                                    createBaseVNode("strong", null, toDisplayString(previewFrame.value.name), 1),
                                    createBaseVNode("span", _hoisted_74, toDisplayString(previewFrame.value.time_tag), 1),
                                    createBaseVNode("span", _hoisted_75, toDisplayString(previewFrame.value.weather_tag), 1),
                                    createBaseVNode("span", _hoisted_76, toDisplayString(previewFrame.value.boxes.length) + " 个检测框", 1)
                                ]),
                                createBaseVNode("div", _hoisted_77, [
                                    createBaseVNode("label", _hoisted_78, [
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[12] || (_cache[12] = ($event) => ((showBoxes).value = $event)),
                                            type: "checkbox"
                                        }, null, 512), [
                                            [vModelCheckbox, showBoxes.value]
                                        ]),
                                        _cache[40] || (_cache[40] = createBaseVNode("span", null, "显示 YOLO/Label 框", -1))
                                    ]),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm secondary",
                                        onClick: _cache[13] || (_cache[13] = ($event) => (previewFrame.value = null))
                                    }, "关闭")
                                ])
                            ]),
                            createBaseVNode("div", _hoisted_79, [
                                createBaseVNode("img", {
                                    src: thumbUrl(previewFrame.value.path, 1280),
                                    alt: previewFrame.value.name,
                                    style: { "width": "100%", "display": "block" }
                                }, null, 8, _hoisted_80),
                                (showBoxes.value && previewFrame.value.width > 0 && previewFrame.value.height > 0)
                                    ? (openBlock(), createElementBlock("svg", {
                                        key: 0,
                                        viewBox: `0 0 ${previewFrame.value.width} ${previewFrame.value.height}`,
                                        style: { "position": "absolute", "inset": "0", "width": "100%", "height": "100%", "pointer-events": "none" }
                                    }, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(previewFrame.value.boxes, (b, idx) => {
                                            return (openBlock(), createElementBlock("g", { key: idx }, [
                                                createBaseVNode("rect", {
                                                    x: b.box[0],
                                                    y: b.box[1],
                                                    width: Math.max(2, b.box[2] - b.box[0]),
                                                    height: Math.max(2, b.box[3] - b.box[1]),
                                                    fill: "rgba(34, 197, 139, 0.12)",
                                                    stroke: "#22C58B",
                                                    "stroke-width": "3"
                                                }, null, 8, _hoisted_82),
                                                createBaseVNode("text", {
                                                    x: b.box[0],
                                                    y: Math.max(20, b.box[1] - 6),
                                                    fill: "#22C58B",
                                                    "font-size": "22",
                                                    "font-weight": "700"
                                                }, toDisplayString(b.label) + " " + toDisplayString((b.confidence * 100).toFixed(0)) + "% ", 9, _hoisted_83)
                                            ]));
                                        }), 128))
                                    ], 8, _hoisted_81))
                                    : createCommentVNode("v-if", true)
                            ]),
                            createBaseVNode("div", _hoisted_84, " 原图路径：" + toDisplayString(previewFrame.value.path), 1)
                        ])
                    ]))
                    : createCommentVNode("v-if", true)
            ]));
        };
    }
});

export { _sfc_main as default };
