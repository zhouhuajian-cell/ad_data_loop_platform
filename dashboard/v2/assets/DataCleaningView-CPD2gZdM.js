import { d as defineComponent, u as useUiStore, o as onMounted, c as createElementBlock, a as createBaseVNode, b as createTextVNode, e as createVNode, t as toDisplayString, f as createCommentVNode, w as withDirectives, v as vModelSelect, F as Fragment, r as renderList, g as createStaticVNode, h as vModelText, i as vModelCheckbox, j as ref, k as computed, l as useRouter, m as openBlock, _ as _sfc_main$1, n as normalizeClass } from './index-BlVfTEmV.js';

const _hoisted_1 = { class: "page" };
const _hoisted_2 = { class: "page-head" };
const _hoisted_3 = { class: "head-actions" };
const _hoisted_4 = ["disabled"];
const _hoisted_5 = { class: "stat-row" };
const _hoisted_6 = { class: "stat-card blue" };
const _hoisted_7 = { class: "stat-card" };
const _hoisted_8 = { class: "stat-card green" };
const _hoisted_9 = { class: "stat-card warn" };
const _hoisted_10 = { style: { "display": "grid", "grid-template-columns": "380px minmax(0, 1fr)", "gap": "16px", "align-items": "start" } };
const _hoisted_11 = {
    class: "panel",
    style: { "padding": "16px", "display": "flex", "flex-direction": "column", "gap": "12px" }
};
const _hoisted_12 = { class: "field" };
const _hoisted_13 = ["value"];
const _hoisted_14 = { style: { "display": "grid", "grid-template-columns": "1fr 1fr", "gap": "10px" } };
const _hoisted_15 = { class: "field" };
const _hoisted_16 = { class: "field" };
const _hoisted_17 = { class: "field" };
const _hoisted_18 = { style: { "display": "grid", "grid-template-columns": "1fr 1fr", "gap": "10px" } };
const _hoisted_19 = { class: "field" };
const _hoisted_20 = { class: "field" };
const _hoisted_21 = { style: { "display": "grid", "grid-template-columns": "1fr 1fr", "gap": "10px" } };
const _hoisted_22 = { class: "field" };
const _hoisted_23 = {
    class: "field",
    style: { "justify-content": "flex-end" }
};
const _hoisted_24 = { style: { "display": "flex", "align-items": "center", "gap": "6px", "cursor": "pointer", "padding-top": "18px" } };
const _hoisted_25 = { class: "field" };
const _hoisted_26 = { style: { "display": "flex", "gap": "8px", "margin-top": "4px" } };
const _hoisted_27 = ["disabled"];
const _hoisted_28 = ["disabled"];
const _hoisted_29 = { class: "table-wrap" };
const _hoisted_30 = { class: "data-table" };
const _hoisted_31 = { key: 0 };
const _hoisted_32 = { class: "task-title-cell" };
const _hoisted_33 = ["title"];
const _hoisted_34 = { class: "task-id-sub mono" };
const _hoisted_35 = ["title"];
const _hoisted_36 = ["title"];
const _hoisted_37 = {
    class: "num",
    style: { "font-weight": "600" }
};
const _hoisted_38 = {
    key: 0,
    class: "muted mono",
    style: { "font-size": "11px" }
};
const _hoisted_39 = { class: "mono muted" };
const _hoisted_40 = { class: "col-sticky-right" };
const _hoisted_41 = { class: "row-actions" };
const _hoisted_42 = ["onClick"];
const _hoisted_43 = ["onClick"];
const _sfc_main = defineComponent({
    __name: 'DataCleaningView',
    setup(__props) {
        const router = useRouter();
        const ui = useUiStore();
        const loading = ref(false);
        const cleaning = ref(false);
        const available = ref(true);
        const totalAssets = ref(0);
        const projects = ref([]);
        const pools = ref([]);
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
        async function fetchAll(force = false) {
            loading.value = true;
            try {
                const [pr, pl] = await Promise.all([
                    fetch(`/api/mining/projects${force ? "?force=1" : ""}`).then((r) => r.json()),
                    fetch("/api/mining/pools").then((r) => r.json()),
                ]);
                available.value = Boolean(pr.available);
                totalAssets.value = Number(pr.total_assets || 0);
                projects.value = Array.isArray(pr.projects) ? pr.projects : [];
                if (!selectedProject.value && projects.value.length > 0) {
                    const eu = projects.value.find((p) => p.name.includes("欧洲")) || projects.value[0];
                    selectedProject.value = eu.name;
                }
                pools.value = Array.isArray(pl.pools) ? pl.pools : [];
            }
            catch (e) {
                ui.toast(`加载 Mining 索引失败：${String(e.message || e)}`, "error");
            }
            finally {
                loading.value = false;
            }
        }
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
                    _cache[12] || (_cache[12] = createBaseVNode("div", { style: { "display": "flex", "align-items": "center", "gap": "10px" } }, [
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
                createBaseVNode("div", _hoisted_5, [
                    createBaseVNode("div", _hoisted_6, [
                        _cache[13] || (_cache[13] = createBaseVNode("span", null, "Mining 索引总帧数", -1)),
                        createBaseVNode("b", null, toDisplayString(formatNum(totalAssets.value)), 1)
                    ]),
                    createBaseVNode("div", _hoisted_7, [
                        _cache[14] || (_cache[14] = createBaseVNode("span", null, "已接入数据项目", -1)),
                        createBaseVNode("b", null, toDisplayString(projects.value.length), 1)
                    ]),
                    createBaseVNode("div", _hoisted_8, [
                        _cache[15] || (_cache[15] = createBaseVNode("span", null, "可用清洗底图池", -1)),
                        createBaseVNode("b", null, toDisplayString(pools.value.length), 1)
                    ]),
                    createBaseVNode("div", _hoisted_9, [
                        _cache[16] || (_cache[16] = createBaseVNode("span", null, "已沉淀清洗帧索引", -1)),
                        createBaseVNode("b", null, toDisplayString(formatNum(totalPoolFrames.value)), 1)
                    ])
                ]),
                createBaseVNode("div", _hoisted_10, [
                    createCommentVNode(" 左侧：新建零拷贝清洗任务 "),
                    createBaseVNode("div", _hoisted_11, [
                        _cache[29] || (_cache[29] = createBaseVNode("div", { style: { "display": "flex", "align-items": "center", "justify-content": "space-between" } }, [
                            createBaseVNode("strong", { style: { "font-size": "14px" } }, "新建零拷贝清洗任务"),
                            createBaseVNode("span", {
                                class: "muted",
                                style: { "font-size": "11px" }
                            }, "不复制原图 · 仅生成索引")
                        ], -1)),
                        createBaseVNode("label", _hoisted_12, [
                            _cache[18] || (_cache[18] = createBaseVNode("span", null, "Mining 数据项目", -1)),
                            withDirectives(createBaseVNode("select", {
                                "onUpdate:modelValue": _cache[1] || (_cache[1] = ($event) => ((selectedProject).value = $event))
                            }, [
                                _cache[17] || (_cache[17] = createBaseVNode("option", { value: "" }, "全部项目（跨库检索）", -1)),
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
                        createBaseVNode("div", _hoisted_14, [
                            createBaseVNode("label", _hoisted_15, [
                                _cache[20] || (_cache[20] = createBaseVNode("span", null, "目标仿真模块", -1)),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[2] || (_cache[2] = ($event) => ((targetModule).value = $event))
                                }, [...(_cache[19] || (_cache[19] = [
                                        createBaseVNode("option", { value: "TSR" }, "交通标牌 TSR", -1),
                                        createBaseVNode("option", { value: "OBJ" }, "目标障碍物 OBJ", -1),
                                        createBaseVNode("option", { value: "GND" }, "道路标线 GND", -1)
                                    ]))], 512), [
                                    [vModelSelect, targetModule.value]
                                ])
                            ]),
                            createBaseVNode("label", _hoisted_16, [
                                _cache[22] || (_cache[22] = createBaseVNode("span", null, "国家 / 区域", -1)),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[3] || (_cache[3] = ($event) => ((country).value = $event))
                                }, [...(_cache[21] || (_cache[21] = [
                                        createStaticVNode("<option value=\"FI\">芬兰 FI</option><option value=\"DE\">德国 DE</option><option value=\"EU\">欧洲 EU</option><option value=\"CN\">中国 CN</option><option value=\"RU\">俄罗斯 RU</option><option value=\"BR\">巴西 BR</option><option value=\"TH\">泰国 TH</option>", 7)
                                    ]))], 512), [
                                    [vModelSelect, country.value]
                                ])
                            ])
                        ]),
                        createBaseVNode("label", _hoisted_17, [
                            _cache[23] || (_cache[23] = createBaseVNode("span", null, "标签 / 路径关键词（可选）", -1)),
                            withDirectives(createBaseVNode("input", {
                                "onUpdate:modelValue": _cache[4] || (_cache[4] = ($event) => ((keyword).value = $event)),
                                placeholder: "如：sign / speed / fi / 欧洲…"
                            }, null, 512), [
                                [vModelText, keyword.value]
                            ])
                        ]),
                        createBaseVNode("div", _hoisted_18, [
                            createBaseVNode("label", _hoisted_19, [
                                _cache[24] || (_cache[24] = createBaseVNode("span", null, "最小宽度 (px)", -1)),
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
                            createBaseVNode("label", _hoisted_20, [
                                _cache[25] || (_cache[25] = createBaseVNode("span", null, "抽帧步长 (Stride)", -1)),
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
                        createBaseVNode("div", _hoisted_21, [
                            createBaseVNode("label", _hoisted_22, [
                                _cache[26] || (_cache[26] = createBaseVNode("span", null, "最大产出帧数", -1)),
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
                            createBaseVNode("label", _hoisted_23, [
                                createBaseVNode("span", _hoisted_24, [
                                    withDirectives(createBaseVNode("input", {
                                        "onUpdate:modelValue": _cache[8] || (_cache[8] = ($event) => ((dedup).value = $event)),
                                        type: "checkbox"
                                    }, null, 512), [
                                        [vModelCheckbox, dedup.value]
                                    ]),
                                    _cache[27] || (_cache[27] = createBaseVNode("span", null, "启用帧去重", -1))
                                ])
                            ])
                        ]),
                        createBaseVNode("label", _hoisted_25, [
                            _cache[28] || (_cache[28] = createBaseVNode("span", null, "清洗池名称（留空自动生成）", -1)),
                            withDirectives(createBaseVNode("input", {
                                "onUpdate:modelValue": _cache[9] || (_cache[9] = ($event) => ((poolName).value = $event)),
                                placeholder: "例如：欧洲高质标牌底图池"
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
                                onClick: _cache[10] || (_cache[10] = ($event) => (runClean(false)))
                            }, [
                                createBaseVNode("span", null, toDisplayString(cleaning.value ? "清洗中…" : "仅生成清洗池"), 1)
                            ], 8, _hoisted_27),
                            createBaseVNode("button", {
                                type: "button",
                                class: "btn",
                                style: { "flex": "1" },
                                disabled: cleaning.value,
                                onClick: _cache[11] || (_cache[11] = ($event) => (runClean(true)))
                            }, [
                                createBaseVNode("span", null, toDisplayString(cleaning.value ? "处理中…" : "清洗并进入仿真 →"), 1)
                            ], 8, _hoisted_28)
                        ])
                    ]),
                    createCommentVNode(" 右侧：已建零拷贝清洗池列表 "),
                    createBaseVNode("div", _hoisted_29, [
                        createBaseVNode("table", _hoisted_30, [
                            _cache[31] || (_cache[31] = createBaseVNode("colgroup", null, [
                                createBaseVNode("col", { style: { "width": "30%" } }),
                                createBaseVNode("col", { style: { "width": "64px" } }),
                                createBaseVNode("col", { style: { "width": "16%" } }),
                                createBaseVNode("col", { style: { "width": "112px" } }),
                                createBaseVNode("col", { style: { "width": "96px" } }),
                                createBaseVNode("col", { style: { "width": "138px" } })
                            ], -1)),
                            _cache[32] || (_cache[32] = createBaseVNode("thead", null, [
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
                                    ? (openBlock(), createElementBlock("tr", _hoisted_31, [...(_cache[30] || (_cache[30] = [
                                            createBaseVNode("td", {
                                                colspan: "6",
                                                class: "muted",
                                                style: { "text-align": "center", "height": "96px" }
                                            }, " 暂无清洗池，在左侧选择 Mining 项目即可秒级生成零拷贝仿真底图池 ", -1)
                                        ]))]))
                                    : createCommentVNode("v-if", true),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(pools.value, (p) => {
                                    return (openBlock(), createElementBlock("tr", {
                                        key: p.pool_id
                                    }, [
                                        createBaseVNode("td", null, [
                                            createBaseVNode("div", _hoisted_32, [
                                                createBaseVNode("strong", {
                                                    title: p.name
                                                }, toDisplayString(p.name), 9, _hoisted_33),
                                                createBaseVNode("div", _hoisted_34, [
                                                    createBaseVNode("span", {
                                                        title: p.manifest_path
                                                    }, toDisplayString(p.pool_id), 9, _hoisted_35)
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
                                        }, toDisplayString(p.project), 9, _hoisted_36),
                                        createBaseVNode("td", null, [
                                            createBaseVNode("div", _hoisted_37, toDisplayString(p.frame_count) + " 帧", 1),
                                            (p.dedup_dropped > 0)
                                                ? (openBlock(), createElementBlock("div", _hoisted_38, " 去重 -" + toDisplayString(p.dedup_dropped), 1))
                                                : createCommentVNode("v-if", true)
                                        ]),
                                        createBaseVNode("td", _hoisted_39, toDisplayString(formatTime(p.created_at)), 1),
                                        createBaseVNode("td", _hoisted_40, [
                                            createBaseVNode("div", _hoisted_41, [
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "btn sm",
                                                    onClick: ($event) => (sendToWorkbench(p))
                                                }, " 送入仿真 ", 8, _hoisted_42),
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
                                                ], 8, _hoisted_43)
                                            ])
                                        ])
                                    ]));
                                }), 128))
                            ])
                        ])
                    ])
                ])
            ]));
        };
    }
});

export { _sfc_main as default };
