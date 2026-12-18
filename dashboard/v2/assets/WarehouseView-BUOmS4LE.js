import { d as defineComponent, o as onMounted, c as createElementBlock, e as createBaseVNode, t as toDisplayString, h as createCommentVNode, F as Fragment, f as renderList, D as normalizeStyle, i as createTextVNode, w as withDirectives, v as vModelSelect, q as createStaticVNode, g as vModelText, r as ref, k as computed, A as useRouter, b as openBlock, n as normalizeClass, C as unref } from './index-W3LkN1_E.js';

const _hoisted_1 = { class: "wh" };
const _hoisted_2 = {
    class: "page-head",
    style: { "display": "flex", "justify-content": "space-between", "align-items": "center", "gap": "12px" }
};
const _hoisted_3 = { style: { "display": "flex", "gap": "8px", "align-items": "center" } };
const _hoisted_4 = {
    key: 0,
    class: "tag-pill"
};
const _hoisted_5 = ["disabled"];
const _hoisted_6 = {
    class: "tabs",
    style: { "margin": "18px 0" }
};
const _hoisted_7 = ["onClick"];
const _hoisted_8 = {
    key: 0,
    class: "alert-box danger"
};
const _hoisted_9 = { class: "stat-row wh-stats" };
const _hoisted_10 = { class: "stat-card blue" };
const _hoisted_11 = { class: "stat-card" };
const _hoisted_12 = { class: "stat-card" };
const _hoisted_13 = { class: "stat-card" };
const _hoisted_14 = { class: "stat-card" };
const _hoisted_15 = { class: "dash-grid" };
const _hoisted_16 = { class: "panel wh-chart" };
const _hoisted_17 = { class: "panel-head-row" };
const _hoisted_18 = { class: "muted" };
const _hoisted_19 = { class: "track" };
const _hoisted_20 = {
    key: 0,
    class: "muted",
    style: { "padding": "30px", "text-align": "center" }
};
const _hoisted_21 = { class: "panel wh-chart" };
const _hoisted_22 = { class: "track" };
const _hoisted_23 = {
    key: 0,
    class: "donut-wrap"
};
const _hoisted_24 = { class: "panel wh-chart" };
const _hoisted_25 = { class: "track" };
const _hoisted_26 = {
    class: "muted",
    style: { "margin-top": "10px", "font-size": "12px" }
};
const _hoisted_27 = { class: "panel wh-chart" };
const _hoisted_28 = { class: "panel-head-row" };
const _hoisted_29 = { style: { "display": "flex", "gap": "8px" } };
const _hoisted_30 = ["value"];
const _hoisted_31 = {
    class: "muted",
    style: { "margin-bottom": "8px", "font-size": "12px" }
};
const _hoisted_32 = { style: { "color": "var(--text)" } };
const _hoisted_33 = ["title"];
const _hoisted_34 = { class: "track" };
const _hoisted_35 = {
    key: 0,
    class: "muted",
    style: { "padding": "24px", "text-align": "center" }
};
const _hoisted_36 = {
    key: 2,
    class: "panel"
};
const _hoisted_37 = { style: { "display": "flex", "gap": "8px", "flex-wrap": "wrap", "margin-bottom": "12px" } };
const _hoisted_38 = {
    class: "muted",
    style: { "font-size": "12px", "align-self": "center" }
};
const _hoisted_39 = { style: { "overflow": "auto" } };
const _hoisted_40 = { class: "table" };
const _hoisted_41 = { class: "mono" };
const _hoisted_42 = {
    class: "muted",
    style: { "font-size": "11px" }
};
const _hoisted_43 = ["onClick"];
const _hoisted_44 = { key: 0 };
const _hoisted_45 = {
    key: 3,
    class: "panel"
};
const _hoisted_46 = { style: { "display": "flex", "gap": "8px", "flex-wrap": "wrap", "align-items": "center", "margin-bottom": "12px" } };
const _hoisted_47 = ["value"];
const _hoisted_48 = { class: "tag-pill" };
const _hoisted_49 = {
    key: 0,
    class: "muted",
    style: { "font-size": "12px" }
};
const _hoisted_50 = { style: { "display": "flex", "gap": "8px", "flex-wrap": "wrap" } };
const _hoisted_51 = {
    key: 0,
    style: { "display": "flex", "gap": "8px", "flex-wrap": "wrap", "margin-top": "12px" }
};
const _hoisted_52 = {
    key: 1,
    style: { "margin-top": "16px" }
};
const _hoisted_53 = { style: { "display": "flex", "gap": "8px", "flex-wrap": "wrap" } };
const _hoisted_54 = ["onClick"];
const _hoisted_55 = {
    key: 4,
    class: "grid3"
};
const _hoisted_56 = { class: "panel" };
const _hoisted_57 = { class: "panel" };
const _hoisted_58 = { class: "panel" };
const _hoisted_59 = { class: "panel" };
const _hoisted_60 = { class: "grid3" };
const _hoisted_61 = { class: "panel" };
const _hoisted_62 = { class: "panel" };
const _hoisted_63 = { class: "panel" };
const _hoisted_64 = {
    class: "panel",
    style: { "margin-top": "12px" }
};
const _hoisted_65 = { class: "table" };
const _hoisted_66 = { class: "mono" };
const _hoisted_67 = {
    class: "mono",
    style: { "font-size": "11px" }
};
const _hoisted_68 = { key: 0 };
const _sfc_main = defineComponent({
    __name: 'WarehouseView',
    setup(__props) {
        const router = useRouter();
        const tab = ref("dashboard");
        const loading = ref(false);
        const error = ref("");
        const datasets = ref([]);
        const records = ref([]);
        const assets = ref(null);
        const clips = ref(null);
        const projects = ref([]);
        const project = ref("");
        const clipDim = ref("time");
        const clipData = ref(null);
        const query = ref("");
        const country = ref("");
        const quality = ref("");
        const moduleFilter = ref("");
        const tabs = [
            ["dashboard", "总览仪表盘"], ["datasets", "数据集管理"], ["clips", "Clip 数据分布"],
            ["datasetDist", "数据集分布"], ["tarDist", "Tar 分布"],
        ];
        const projectName = computed(() => project.value || clipData.value?.project || "");
        const datasetsFiltered = computed(() => datasets.value.filter((d) => (!query.value || `${d.job} ${d.dataset} ${d.country}`.toLowerCase().includes(query.value.toLowerCase()))
            && (!country.value || d.country === country.value)
            && (!quality.value || d.quality_status === quality.value)
            && (!moduleFilter.value || (d.module || "TSR") === moduleFilter.value)));
        const countries = computed(() => [...new Set(datasets.value.map((d) => d.country).filter(Boolean))]);
        const distCountry = computed(() => countBy(datasets.value, (d) => d.country || "未知"));
        const distModule = computed(() => countBy(datasets.value, (d) => d.module || "TSR"));
        const distQuality = computed(() => countBy(datasets.value, (d) => d.quality_status || "unchecked"));
        const distAnn = computed(() => countBy(datasets.value, (d) => d.annotation_status || "unknown"));
        const distTarType = computed(() => countBy(records.value, (r) => r.mode || r.type || r.module || "其他"));
        const distTarCountry = computed(() => countBy(records.value, (r) => r.country || countryOf(r.job) || "未知"));
        const distTarState = computed(() => countBy(records.value, (r) => r.status || "done"));
        const totalAssets = computed(() => Number(assets.value?.tsr?.total || 0) + Number(assets.value?.obj?.total || 0) + Number(assets.value?.gnd?.total || 0));
        const clipFacetBars = computed(() => (clipData.value?.facets || []).map((f) => ({ name: f.val, count: f.n })));
        const datasetCountryMax = computed(() => Math.max(1, ...distCountry.value.map(x => x.count)));
        const moduleMax = computed(() => Math.max(1, ...distModule.value.map(x => x.count)));
        const qualityMax = computed(() => Math.max(1, ...distQuality.value.map(x => x.count)));
        const clipMax = computed(() => Math.max(1, ...clipFacetBars.value.map(x => x.count)));
        const palette = ["#3b82f6", "#22c55e", "#f59e0b", "#a855f7", "#ec4899"];
        const donutBg = computed(() => {
            const total = distModule.value.reduce((s, x) => s + x.count, 0) || 1;
            let acc = 0;
            const parts = distModule.value.map((x, i) => {
                const from = acc;
                acc += x.count / total * 100;
                return `${palette[i % palette.length]} ${from}% ${acc}%`;
            });
            return `conic-gradient(${parts.join(",")})`;
        });
        function countBy(list, fn) {
            const m = {};
            for (const x of list) {
                const k = String(fn(x) || "未知");
                m[k] = (m[k] || 0) + 1;
            }
            return Object.entries(m).sort((a, b) => b[1] - a[1]).map(([name, count]) => ({ name, count }));
        }
        function countryOf(job) { return datasets.value.find((d) => d.job === job)?.country || ""; }
        function fmtTime(v) {
            if (!v)
                return "-";
            const n = Number(v);
            if (Number.isFinite(n) && n > 1e9)
                return new Date(n < 1e11 ? n * 1000 : n).toLocaleString();
            return String(v);
        }
        function fmtSize(n) {
            const v = Number(n || 0);
            if (!v)
                return "-";
            if (v < 1024)
                return `${v} B`;
            if (v < 1048576)
                return `${(v / 1024).toFixed(1)} KB`;
            return `${(v / 1048576).toFixed(1)} MB`;
        }
        async function loadClips() {
            if (!project.value)
                return;
            const r = await fetch(`/api/clip-flow?project=${encodeURIComponent(project.value)}&dim=${encodeURIComponent(clipDim.value)}&page=1`);
            if (r.ok)
                clipData.value = await r.json();
        }
        async function load() {
            loading.value = true;
            error.value = "";
            try {
                const [dr, er, ar, cr] = await Promise.all([
                    fetch("/api/delivery/datasets"), fetch("/api/delivery/export_records"),
                    fetch("/api/assets/distribution"), fetch("/api/clip-flow"),
                ]);
                const [dd, ed, ad, cd] = await Promise.all([dr.json(), er.json(), ar.json(), cr.json()]);
                datasets.value = dd.datasets || [];
                records.value = ed.records || [];
                assets.value = ad;
                clips.value = cd;
                projects.value = cd.projects || [];
                if (!project.value)
                    project.value = cd.project || projects.value[0]?.project || "";
                await loadClips();
            }
            catch (e) {
                error.value = e?.message || String(e);
            }
            finally {
                loading.value = false;
            }
        }
        onMounted(load);
        return (_ctx, _cache) => {
            return (openBlock(), createElementBlock("div", _hoisted_1, [
                createBaseVNode("div", _hoisted_2, [
                    _cache[8] || (_cache[8] = createBaseVNode("div", null, [
                        createBaseVNode("h1", null, "数据仓库"),
                        createBaseVNode("p", {
                            class: "muted",
                            style: { "margin": "4px 0 0", "font-size": "12px" }
                        }, "仿真后的数据统一入库：数据集管理、Clip 分布、数据集分布与 Tar 包管理")
                    ], -1)),
                    createBaseVNode("div", _hoisted_3, [
                        (assets.value?.ok)
                            ? (openBlock(), createElementBlock("span", _hoisted_4, "素材 TSR " + toDisplayString(assets.value.tsr?.total) + " · OBJ " + toDisplayString(assets.value.obj?.total) + " · GND " + toDisplayString(assets.value.gnd?.total), 1))
                            : createCommentVNode("v-if", true),
                        createBaseVNode("button", {
                            class: "btn secondary",
                            disabled: loading.value,
                            onClick: load
                        }, toDisplayString(loading.value ? "加载中…" : "刷新"), 9, _hoisted_5)
                    ])
                ]),
                createBaseVNode("div", _hoisted_6, [
                    (openBlock(), createElementBlock(Fragment, null, renderList(tabs, ([k, label]) => {
                        return createBaseVNode("button", {
                            key: k,
                            class: normalizeClass({ active: tab.value === k }),
                            onClick: ($event) => (tab.value = k)
                        }, toDisplayString(label), 11, _hoisted_7);
                    }), 64))
                ]),
                (error.value)
                    ? (openBlock(), createElementBlock("div", _hoisted_8, toDisplayString(error.value), 1))
                    : createCommentVNode("v-if", true),
                (tab.value === 'dashboard')
                    ? (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                        createBaseVNode("div", _hoisted_9, [
                            createBaseVNode("div", _hoisted_10, [
                                _cache[9] || (_cache[9] = createBaseVNode("span", null, "仿真数据集", -1)),
                                createBaseVNode("b", null, toDisplayString(datasets.value.length), 1),
                                _cache[10] || (_cache[10] = createBaseVNode("small", null, "已登记结果任务", -1))
                            ]),
                            createBaseVNode("div", _hoisted_11, [
                                _cache[11] || (_cache[11] = createBaseVNode("span", null, "Clip 数据", -1)),
                                createBaseVNode("b", null, toDisplayString(clipData.value?.total || 0), 1),
                                createBaseVNode("small", null, toDisplayString(projectName.value || "当前项目"), 1)
                            ]),
                            createBaseVNode("div", _hoisted_12, [
                                _cache[12] || (_cache[12] = createBaseVNode("span", null, "素材总数", -1)),
                                createBaseVNode("b", null, toDisplayString(totalAssets.value.toLocaleString()), 1),
                                _cache[13] || (_cache[13] = createBaseVNode("small", null, "TSR / OBJ / GND", -1))
                            ]),
                            createBaseVNode("div", _hoisted_13, [
                                _cache[14] || (_cache[14] = createBaseVNode("span", null, "导出 Tar 包", -1)),
                                createBaseVNode("b", null, toDisplayString(records.value.length), 1),
                                _cache[15] || (_cache[15] = createBaseVNode("small", null, "导出记录", -1))
                            ]),
                            createBaseVNode("div", _hoisted_14, [
                                _cache[16] || (_cache[16] = createBaseVNode("span", null, "覆盖国家", -1)),
                                createBaseVNode("b", null, toDisplayString(countries.value.length), 1),
                                _cache[17] || (_cache[17] = createBaseVNode("small", null, "数据集分布", -1))
                            ])
                        ]),
                        createBaseVNode("div", _hoisted_15, [
                            createBaseVNode("section", _hoisted_16, [
                                createBaseVNode("div", _hoisted_17, [
                                    _cache[18] || (_cache[18] = createBaseVNode("h2", null, "数据集国家分布", -1)),
                                    createBaseVNode("span", _hoisted_18, toDisplayString(datasets.value.length) + " 个数据集", 1)
                                ]),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(distCountry.value, (x) => {
                                    return (openBlock(), createElementBlock("div", {
                                        key: x.name,
                                        class: "hbar"
                                    }, [
                                        createBaseVNode("label", null, toDisplayString(x.name), 1),
                                        createBaseVNode("div", _hoisted_19, [
                                            createBaseVNode("i", {
                                                style: normalizeStyle({ width: (x.count / datasetCountryMax.value * 100) + '%' })
                                            }, null, 4)
                                        ]),
                                        createBaseVNode("b", null, toDisplayString(x.count), 1)
                                    ]));
                                }), 128)),
                                (!distCountry.value.length)
                                    ? (openBlock(), createElementBlock("div", _hoisted_20, "暂无数据"))
                                    : createCommentVNode("v-if", true)
                            ]),
                            createBaseVNode("section", _hoisted_21, [
                                _cache[19] || (_cache[19] = createBaseVNode("div", { class: "panel-head-row" }, [
                                    createBaseVNode("h2", null, "数据集模块分布"),
                                    createBaseVNode("span", { class: "muted" }, "TSR / OBJ / GND")
                                ], -1)),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(distModule.value, (x) => {
                                    return (openBlock(), createElementBlock("div", {
                                        key: x.name,
                                        class: "hbar"
                                    }, [
                                        createBaseVNode("label", null, toDisplayString(x.name), 1),
                                        createBaseVNode("div", _hoisted_22, [
                                            createBaseVNode("i", {
                                                style: normalizeStyle({ width: (x.count / moduleMax.value * 100) + '%' })
                                            }, null, 4)
                                        ]),
                                        createBaseVNode("b", null, toDisplayString(x.count), 1)
                                    ]));
                                }), 128)),
                                (distModule.value.length)
                                    ? (openBlock(), createElementBlock("div", _hoisted_23, [
                                        createBaseVNode("div", {
                                            class: "donut",
                                            style: normalizeStyle({ background: donutBg.value })
                                        }, null, 4),
                                        createBaseVNode("div", null, [
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(distModule.value, (x, i) => {
                                                return (openBlock(), createElementBlock("div", {
                                                    key: x.name,
                                                    class: "legend-row"
                                                }, [
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ background: palette[i % palette.length] })
                                                    }, null, 4),
                                                    createTextVNode(toDisplayString(x.name) + " ", 1),
                                                    createBaseVNode("b", null, toDisplayString(x.count), 1)
                                                ]));
                                            }), 128))
                                        ])
                                    ]))
                                    : createCommentVNode("v-if", true)
                            ]),
                            createBaseVNode("section", _hoisted_24, [
                                _cache[21] || (_cache[21] = createBaseVNode("div", { class: "panel-head-row" }, [
                                    createBaseVNode("h2", null, "数据集质量分布"),
                                    createBaseVNode("span", { class: "muted" }, "QC / 标注")
                                ], -1)),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(distQuality.value, (x) => {
                                    return (openBlock(), createElementBlock("div", {
                                        key: x.name,
                                        class: "hbar"
                                    }, [
                                        createBaseVNode("label", null, toDisplayString(x.name), 1),
                                        createBaseVNode("div", _hoisted_25, [
                                            createBaseVNode("i", {
                                                style: normalizeStyle({ width: (x.count / qualityMax.value * 100) + '%' })
                                            }, null, 4)
                                        ]),
                                        createBaseVNode("b", null, toDisplayString(x.count), 1)
                                    ]));
                                }), 128)),
                                createBaseVNode("div", _hoisted_26, [
                                    _cache[20] || (_cache[20] = createTextVNode("标注状态：", -1)),
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(distAnn.value, (x) => {
                                        return (openBlock(), createElementBlock("span", {
                                            key: x.name,
                                            class: "tag-pill",
                                            style: { "margin": "3px" }
                                        }, toDisplayString(x.name) + " " + toDisplayString(x.count), 1));
                                    }), 128))
                                ])
                            ]),
                            createBaseVNode("section", _hoisted_27, [
                                createBaseVNode("div", _hoisted_28, [
                                    _cache[23] || (_cache[23] = createBaseVNode("h2", null, "项目 Clip 9 维分布", -1)),
                                    createBaseVNode("div", _hoisted_29, [
                                        withDirectives(createBaseVNode("select", {
                                            "onUpdate:modelValue": _cache[0] || (_cache[0] = ($event) => ((project).value = $event)),
                                            style: { "height": "30px" },
                                            onChange: loadClips
                                        }, [
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(projects.value, (p) => {
                                                return (openBlock(), createElementBlock("option", {
                                                    key: p.project,
                                                    value: p.project
                                                }, toDisplayString(p.project), 9, _hoisted_30));
                                            }), 128))
                                        ], 544), [
                                            [vModelSelect, project.value]
                                        ]),
                                        withDirectives(createBaseVNode("select", {
                                            "onUpdate:modelValue": _cache[1] || (_cache[1] = ($event) => ((clipDim).value = $event)),
                                            style: { "height": "30px" },
                                            onChange: loadClips
                                        }, [...(_cache[22] || (_cache[22] = [
                                                createStaticVNode("<option value=\"time\" data-v-11e34867>时段</option><option value=\"weather\" data-v-11e34867>天气</option><option value=\"scene\" data-v-11e34867>场景</option><option value=\"objects\" data-v-11e34867>交通参与者</option><option value=\"events\" data-v-11e34867>事件</option><option value=\"traffic_sign\" data-v-11e34867>交通标志</option><option value=\"road_shape\" data-v-11e34867>道路形态</option><option value=\"road_surface\" data-v-11e34867>路面</option><option value=\"junction\" data-v-11e34867>路口</option>", 9)
                                            ]))], 544), [
                                            [vModelSelect, clipDim.value]
                                        ])
                                    ])
                                ]),
                                createBaseVNode("div", _hoisted_31, [
                                    _cache[24] || (_cache[24] = createTextVNode("当前项目共 ", -1)),
                                    createBaseVNode("b", _hoisted_32, toDisplayString(clipData.value?.total || 0), 1),
                                    _cache[25] || (_cache[25] = createTextVNode(" 段 Clip", -1))
                                ]),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(clipFacetBars.value, (x) => {
                                    return (openBlock(), createElementBlock("div", {
                                        key: x.name,
                                        class: "hbar"
                                    }, [
                                        createBaseVNode("label", {
                                            title: x.name
                                        }, toDisplayString(x.name), 9, _hoisted_33),
                                        createBaseVNode("div", _hoisted_34, [
                                            createBaseVNode("i", {
                                                style: normalizeStyle({ width: (x.count / clipMax.value * 100) + '%' })
                                            }, null, 4)
                                        ]),
                                        createBaseVNode("b", null, toDisplayString(x.count), 1)
                                    ]));
                                }), 128)),
                                (!clipFacetBars.value.length)
                                    ? (openBlock(), createElementBlock("div", _hoisted_35, "当前项目暂无该维度标签"))
                                    : createCommentVNode("v-if", true)
                            ])
                        ])
                    ], 64))
                    : (tab.value === 'datasets')
                        ? (openBlock(), createElementBlock("section", _hoisted_36, [
                            createBaseVNode("div", _hoisted_37, [
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[2] || (_cache[2] = ($event) => ((query).value = $event)),
                                    placeholder: "搜索任务 / 数据集 / 国家…",
                                    style: { "height": "32px", "width": "240px" }
                                }, null, 512), [
                                    [vModelText, query.value]
                                ]),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[3] || (_cache[3] = ($event) => ((country).value = $event)),
                                    style: { "height": "32px" }
                                }, [
                                    _cache[26] || (_cache[26] = createBaseVNode("option", { value: "" }, "全部国家", -1)),
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(countries.value, (c) => {
                                        return (openBlock(), createElementBlock("option", { key: c }, toDisplayString(c), 1));
                                    }), 128))
                                ], 512), [
                                    [vModelSelect, country.value]
                                ]),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[4] || (_cache[4] = ($event) => ((moduleFilter).value = $event)),
                                    style: { "height": "32px" }
                                }, [...(_cache[27] || (_cache[27] = [
                                        createBaseVNode("option", { value: "" }, "全部模块", -1),
                                        createBaseVNode("option", null, "TSR", -1),
                                        createBaseVNode("option", null, "OBJ", -1),
                                        createBaseVNode("option", null, "GND", -1)
                                    ]))], 512), [
                                    [vModelSelect, moduleFilter.value]
                                ]),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[5] || (_cache[5] = ($event) => ((quality).value = $event)),
                                    style: { "height": "32px" }
                                }, [...(_cache[28] || (_cache[28] = [
                                        createBaseVNode("option", { value: "" }, "全部质量状态", -1),
                                        createBaseVNode("option", null, "passed", -1),
                                        createBaseVNode("option", null, "pending_review", -1),
                                        createBaseVNode("option", null, "failed", -1),
                                        createBaseVNode("option", null, "unchecked", -1)
                                    ]))], 512), [
                                    [vModelSelect, quality.value]
                                ]),
                                createBaseVNode("span", _hoisted_38, toDisplayString(datasetsFiltered.value.length) + " 个数据集", 1)
                            ]),
                            createBaseVNode("div", _hoisted_39, [
                                createBaseVNode("table", _hoisted_40, [
                                    _cache[30] || (_cache[30] = createBaseVNode("thead", null, [
                                        createBaseVNode("tr", null, [
                                            createBaseVNode("th", null, "任务 / 数据集"),
                                            createBaseVNode("th", null, "模块"),
                                            createBaseVNode("th", null, "国家"),
                                            createBaseVNode("th", null, "版本"),
                                            createBaseVNode("th", null, "帧数"),
                                            createBaseVNode("th", null, "标注状态"),
                                            createBaseVNode("th", null, "质量状态"),
                                            createBaseVNode("th", null, "训练资格"),
                                            createBaseVNode("th", null, "创建时间"),
                                            createBaseVNode("th", null, "操作")
                                        ])
                                    ], -1)),
                                    createBaseVNode("tbody", null, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(datasetsFiltered.value, (d) => {
                                            return (openBlock(), createElementBlock("tr", {
                                                key: d.job
                                            }, [
                                                createBaseVNode("td", null, [
                                                    createBaseVNode("div", _hoisted_41, toDisplayString(d.job), 1),
                                                    createBaseVNode("div", _hoisted_42, toDisplayString(d.dataset || "-"), 1)
                                                ]),
                                                createBaseVNode("td", null, toDisplayString(d.module || "TSR"), 1),
                                                createBaseVNode("td", null, toDisplayString(d.country || "-"), 1),
                                                createBaseVNode("td", null, toDisplayString(d.version || "-"), 1),
                                                createBaseVNode("td", null, toDisplayString(d.frames), 1),
                                                createBaseVNode("td", null, toDisplayString(d.annotation_status), 1),
                                                createBaseVNode("td", null, toDisplayString(d.quality_status), 1),
                                                createBaseVNode("td", null, toDisplayString(d.training_eligible === true ? "可训练" : d.training_eligible === false ? "受限" : "-"), 1),
                                                createBaseVNode("td", null, toDisplayString(fmtTime(d.created)), 1),
                                                createBaseVNode("td", null, [
                                                    createBaseVNode("button", {
                                                        class: "link-btn",
                                                        onClick: ($event) => (unref(router).push(`/results/${encodeURIComponent(d.job)}`))
                                                    }, "查看结果", 8, _hoisted_43)
                                                ])
                                            ]));
                                        }), 128)),
                                        (!datasetsFiltered.value.length)
                                            ? (openBlock(), createElementBlock("tr", _hoisted_44, [...(_cache[29] || (_cache[29] = [
                                                    createBaseVNode("td", {
                                                        colspan: "10",
                                                        class: "muted",
                                                        style: { "text-align": "center", "padding": "30px" }
                                                    }, "暂无已登记数据集", -1)
                                                ]))]))
                                            : createCommentVNode("v-if", true)
                                    ])
                                ])
                            ])
                        ]))
                        : (tab.value === 'clips')
                            ? (openBlock(), createElementBlock("section", _hoisted_45, [
                                createBaseVNode("div", _hoisted_46, [
                                    withDirectives(createBaseVNode("select", {
                                        "onUpdate:modelValue": _cache[6] || (_cache[6] = ($event) => ((project).value = $event)),
                                        style: { "height": "32px" },
                                        onChange: loadClips
                                    }, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(projects.value, (p) => {
                                            return (openBlock(), createElementBlock("option", {
                                                key: p.project,
                                                value: p.project
                                            }, toDisplayString(p.project), 9, _hoisted_47));
                                        }), 128))
                                    ], 544), [
                                        [vModelSelect, project.value]
                                    ]),
                                    withDirectives(createBaseVNode("select", {
                                        "onUpdate:modelValue": _cache[7] || (_cache[7] = ($event) => ((clipDim).value = $event)),
                                        style: { "height": "32px" },
                                        onChange: loadClips
                                    }, [...(_cache[31] || (_cache[31] = [
                                            createStaticVNode("<option value=\"time\" data-v-11e34867>时段</option><option value=\"weather\" data-v-11e34867>天气</option><option value=\"scene\" data-v-11e34867>场景</option><option value=\"objects\" data-v-11e34867>交通参与者</option><option value=\"events\" data-v-11e34867>事件</option><option value=\"traffic_sign\" data-v-11e34867>交通标志</option><option value=\"road_shape\" data-v-11e34867>道路形态</option><option value=\"road_surface\" data-v-11e34867>路面</option><option value=\"junction\" data-v-11e34867>路口</option>", 9)
                                        ]))], 544), [
                                        [vModelSelect, clipDim.value]
                                    ]),
                                    createBaseVNode("span", _hoisted_48, "当前项目 Clip " + toDisplayString(clipData.value?.total ?? "-"), 1),
                                    (clipData.value?.facets?.length)
                                        ? (openBlock(), createElementBlock("span", _hoisted_49, "9 维标签分布"))
                                        : createCommentVNode("v-if", true)
                                ]),
                                createBaseVNode("div", _hoisted_50, [
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(clipData.value?.facets || [], (f) => {
                                        return (openBlock(), createElementBlock("span", {
                                            key: f.val,
                                            class: "tag-pill"
                                        }, toDisplayString(f.val) + " " + toDisplayString(f.n), 1));
                                    }), 128))
                                ]),
                                (clipData.value?.statuses)
                                    ? (openBlock(), createElementBlock("div", _hoisted_51, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(clipData.value.statuses, (n, k) => {
                                            return (openBlock(), createElementBlock("span", {
                                                key: k,
                                                class: "badge"
                                            }, toDisplayString(k) + " " + toDisplayString(n), 1));
                                        }), 128))
                                    ]))
                                    : createCommentVNode("v-if", true),
                                (clips.value?.projects)
                                    ? (openBlock(), createElementBlock("div", _hoisted_52, [
                                        _cache[32] || (_cache[32] = createBaseVNode("div", {
                                            class: "muted",
                                            style: { "font-size": "12px", "margin-bottom": "8px" }
                                        }, "项目 Clip 分布", -1)),
                                        createBaseVNode("div", _hoisted_53, [
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(projects.value, (p) => {
                                                return (openBlock(), createElementBlock("button", {
                                                    key: p.project,
                                                    class: "tag-pill",
                                                    onClick: ($event) => { project.value = p.project; loadClips(); }
                                                }, toDisplayString(p.project), 9, _hoisted_54));
                                            }), 128))
                                        ])
                                    ]))
                                    : createCommentVNode("v-if", true)
                            ]))
                            : (tab.value === 'datasetDist')
                                ? (openBlock(), createElementBlock("div", _hoisted_55, [
                                    createBaseVNode("section", _hoisted_56, [
                                        _cache[33] || (_cache[33] = createBaseVNode("h2", null, "按国家", -1)),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(distCountry.value, (x) => {
                                            return (openBlock(), createElementBlock("div", {
                                                key: x.name,
                                                class: "barline"
                                            }, [
                                                createBaseVNode("span", null, toDisplayString(x.name), 1),
                                                createBaseVNode("i", {
                                                    style: normalizeStyle({ width: (x.count / Math.max(1, datasets.value.length) * 100) + '%' })
                                                }, null, 4),
                                                createBaseVNode("b", null, toDisplayString(x.count), 1)
                                            ]));
                                        }), 128))
                                    ]),
                                    createBaseVNode("section", _hoisted_57, [
                                        _cache[34] || (_cache[34] = createBaseVNode("h2", null, "按模块", -1)),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(distModule.value, (x) => {
                                            return (openBlock(), createElementBlock("div", {
                                                key: x.name,
                                                class: "barline"
                                            }, [
                                                createBaseVNode("span", null, toDisplayString(x.name), 1),
                                                createBaseVNode("i", {
                                                    style: normalizeStyle({ width: (x.count / Math.max(1, datasets.value.length) * 100) + '%' })
                                                }, null, 4),
                                                createBaseVNode("b", null, toDisplayString(x.count), 1)
                                            ]));
                                        }), 128))
                                    ]),
                                    createBaseVNode("section", _hoisted_58, [
                                        _cache[35] || (_cache[35] = createBaseVNode("h2", null, "按质量状态", -1)),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(distQuality.value, (x) => {
                                            return (openBlock(), createElementBlock("div", {
                                                key: x.name,
                                                class: "barline"
                                            }, [
                                                createBaseVNode("span", null, toDisplayString(x.name), 1),
                                                createBaseVNode("i", {
                                                    style: normalizeStyle({ width: (x.count / Math.max(1, datasets.value.length) * 100) + '%' })
                                                }, null, 4),
                                                createBaseVNode("b", null, toDisplayString(x.count), 1)
                                            ]));
                                        }), 128))
                                    ]),
                                    createBaseVNode("section", _hoisted_59, [
                                        _cache[36] || (_cache[36] = createBaseVNode("h2", null, "按标注状态", -1)),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(distAnn.value, (x) => {
                                            return (openBlock(), createElementBlock("div", {
                                                key: x.name,
                                                class: "barline"
                                            }, [
                                                createBaseVNode("span", null, toDisplayString(x.name), 1),
                                                createBaseVNode("i", {
                                                    style: normalizeStyle({ width: (x.count / Math.max(1, datasets.value.length) * 100) + '%' })
                                                }, null, 4),
                                                createBaseVNode("b", null, toDisplayString(x.count), 1)
                                            ]));
                                        }), 128))
                                    ])
                                ]))
                                : (openBlock(), createElementBlock(Fragment, { key: 5 }, [
                                    createBaseVNode("div", _hoisted_60, [
                                        createBaseVNode("section", _hoisted_61, [
                                            _cache[37] || (_cache[37] = createBaseVNode("h2", null, "按 Tar 类型", -1)),
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(distTarType.value, (x) => {
                                                return (openBlock(), createElementBlock("div", {
                                                    key: x.name,
                                                    class: "barline"
                                                }, [
                                                    createBaseVNode("span", null, toDisplayString(x.name), 1),
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ width: (x.count / Math.max(1, records.value.length) * 100) + '%' })
                                                    }, null, 4),
                                                    createBaseVNode("b", null, toDisplayString(x.count), 1)
                                                ]));
                                            }), 128))
                                        ]),
                                        createBaseVNode("section", _hoisted_62, [
                                            _cache[38] || (_cache[38] = createBaseVNode("h2", null, "按国家", -1)),
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(distTarCountry.value, (x) => {
                                                return (openBlock(), createElementBlock("div", {
                                                    key: x.name,
                                                    class: "barline"
                                                }, [
                                                    createBaseVNode("span", null, toDisplayString(x.name), 1),
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ width: (x.count / Math.max(1, records.value.length) * 100) + '%' })
                                                    }, null, 4),
                                                    createBaseVNode("b", null, toDisplayString(x.count), 1)
                                                ]));
                                            }), 128))
                                        ]),
                                        createBaseVNode("section", _hoisted_63, [
                                            _cache[39] || (_cache[39] = createBaseVNode("h2", null, "按状态", -1)),
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(distTarState.value, (x) => {
                                                return (openBlock(), createElementBlock("div", {
                                                    key: x.name,
                                                    class: "barline"
                                                }, [
                                                    createBaseVNode("span", null, toDisplayString(x.name), 1),
                                                    createBaseVNode("i", {
                                                        style: normalizeStyle({ width: (x.count / Math.max(1, records.value.length) * 100) + '%' })
                                                    }, null, 4),
                                                    createBaseVNode("b", null, toDisplayString(x.count), 1)
                                                ]));
                                            }), 128))
                                        ])
                                    ]),
                                    createBaseVNode("section", _hoisted_64, [
                                        createBaseVNode("h2", null, "Tar 包列表（" + toDisplayString(records.value.length) + "）", 1),
                                        createBaseVNode("table", _hoisted_65, [
                                            _cache[41] || (_cache[41] = createBaseVNode("thead", null, [
                                                createBaseVNode("tr", null, [
                                                    createBaseVNode("th", null, "任务"),
                                                    createBaseVNode("th", null, "类型"),
                                                    createBaseVNode("th", null, "模式"),
                                                    createBaseVNode("th", null, "文件 / 包"),
                                                    createBaseVNode("th", null, "大小"),
                                                    createBaseVNode("th", null, "时间")
                                                ])
                                            ], -1)),
                                            createBaseVNode("tbody", null, [
                                                (openBlock(true), createElementBlock(Fragment, null, renderList(records.value, (r, i) => {
                                                    return (openBlock(), createElementBlock("tr", { key: i }, [
                                                        createBaseVNode("td", _hoisted_66, toDisplayString(r.job || "-"), 1),
                                                        createBaseVNode("td", null, toDisplayString(r.module || r.type || "-"), 1),
                                                        createBaseVNode("td", null, toDisplayString(r.mode || "-"), 1),
                                                        createBaseVNode("td", _hoisted_67, toDisplayString(r.tar || r.path || r.out || "-"), 1),
                                                        createBaseVNode("td", null, toDisplayString(fmtSize(r.size || r.bytes)), 1),
                                                        createBaseVNode("td", null, toDisplayString(fmtTime(r.created || r.at)), 1)
                                                    ]));
                                                }), 128)),
                                                (!records.value.length)
                                                    ? (openBlock(), createElementBlock("tr", _hoisted_68, [...(_cache[40] || (_cache[40] = [
                                                            createBaseVNode("td", {
                                                                colspan: "6",
                                                                class: "muted",
                                                                style: { "text-align": "center", "padding": "30px" }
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
