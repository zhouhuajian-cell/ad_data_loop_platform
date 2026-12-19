import { d as defineComponent, u as useUiStore, o as onMounted, c as createElementBlock, e as createBaseVNode, g as createVNode, t as toDisplayString, b as createCommentVNode, f as unref, C as normalizeClass, h as createTextVNode, F as Fragment, j as renderList, r as ref, A as openBlock, B as _sfc_main$1 } from './index-CMmKgrE0-tsr4.js';

const _hoisted_1 = { class: "page" };
const _hoisted_2 = { class: "page-head" };
const _hoisted_3 = { class: "head-actions" };
const _hoisted_4 = ["disabled"];
const _hoisted_5 = { class: "stat-row" };
const _hoisted_6 = { class: "stat-card blue" };
const _hoisted_7 = { class: "stat-card" };
const _hoisted_8 = { class: "stat-card" };
const _hoisted_9 = { class: "stat-card" };
const _hoisted_10 = {
    class: "qr-grid",
    style: { "margin-bottom": "14px" }
};
const _hoisted_11 = { class: "panel" };
const _hoisted_12 = { class: "kv-grid" };
const _hoisted_13 = { class: "kv-item" };
const _hoisted_14 = { class: "kv-item" };
const _hoisted_15 = { class: "kv-item" };
const _hoisted_16 = { class: "mono" };
const _hoisted_17 = { class: "kv-item" };
const _hoisted_18 = { class: "mono" };
const _hoisted_19 = { class: "kv-item" };
const _hoisted_20 = { class: "mono" };
const _hoisted_21 = { class: "panel" };
const _hoisted_22 = { class: "kv-grid" };
const _hoisted_23 = { class: "kv-item" };
const _hoisted_24 = { class: "mono" };
const _hoisted_25 = { class: "kv-item" };
const _hoisted_26 = { class: "mono" };
const _hoisted_27 = {
    class: "panel",
    style: { "margin-bottom": "14px" }
};
const _hoisted_28 = { class: "quota-table" };
const _hoisted_29 = { class: "mono" };
const _hoisted_30 = {
    key: 0,
    class: "panel"
};
const _hoisted_31 = {
    class: "quota-table-wrap",
    style: { "max-height": "280px" }
};
const _hoisted_32 = { class: "quota-table" };
const _hoisted_33 = { class: "mono muted" };
const _hoisted_34 = { class: "badge neutral mono" };
const _hoisted_35 = { class: "mono" };
const _sfc_main = defineComponent({
    __name: 'SystemSettingsView',
    setup(__props) {
        const ui = useUiStore();
        const statusInfo = ref(null);
        const loading = ref(false);
        const storageMounts = [
            { path: "/data/render/tsr_v3_10", usage: "TSR 标牌合成任务产出与逐帧标注" },
            { path: "/data/render_hybrid", usage: "OBJ 三维目标与 GND 道路标线任务产出及全局 GPU 队列锁" },
            { path: "/data/tsr_library_v2", usage: "TSR 全球标牌素材库（86 国 / 34,770+ 素材）" },
            { path: "/data/assets_global/OBJ_3D", usage: "规范化三维车辆、行人及静态障碍物 GLB 库" },
            { path: "/data/delivery/v2", usage: "V2 四模式标准交付包（硬链接 + SHA-256 manifest + 导出台账）" },
            { path: "/mnt/done_data_new", usage: "只读挂载实拍数据源网盘（兼容 Windows V:\\ 映射）" },
            { path: "/mnt/Data_Platform/zhj_datasim", usage: "共享数据交付网盘（兼容 Windows W:\\ / Z:\\ 映射）" },
        ];
        async function refreshStatus() {
            loading.value = true;
            await Promise.all([
                ui.fetchSysInfo(),
                ui.fetchVersions(),
                fetch("/api/status", { cache: "no-store" })
                    .then((r) => (r.ok ? r.json() : null))
                    .then((d) => {
                    statusInfo.value = d;
                })
                    .catch(() => { }),
            ]);
            loading.value = false;
        }
        function clearLocalPrefs() {
            localStorage.removeItem("psim_v2_recent_paths");
            localStorage.removeItem("psim_v2_tsr_param_preset");
            ui.toast("已清理本地最近路径与自定义参数缓存", "info");
        }
        onMounted(() => {
            refreshStatus();
        });
        return (_ctx, _cache) => {
            return (openBlock(), createElementBlock("div", _hoisted_1, [
                createBaseVNode("div", _hoisted_2, [
                    _cache[0] || (_cache[0] = createBaseVNode("h1", null, "系统配置", -1)),
                    createBaseVNode("div", _hoisted_3, [
                        createBaseVNode("button", {
                            type: "button",
                            class: "btn secondary",
                            disabled: loading.value,
                            onClick: refreshStatus
                        }, [
                            createVNode(_sfc_main$1, {
                                name: "refresh",
                                size: 14
                            }),
                            createBaseVNode("span", null, toDisplayString(loading.value ? "检测中…" : "刷新"), 1)
                        ], 8, _hoisted_4)
                    ])
                ]),
                createCommentVNode(" 平台与三大算法独立版本矩阵 (§15) "),
                createBaseVNode("div", _hoisted_5, [
                    createBaseVNode("div", _hoisted_6, [
                        _cache[1] || (_cache[1] = createBaseVNode("span", null, "平台版本 (Platform)", -1)),
                        createBaseVNode("b", null, "v" + toDisplayString(unref(ui).versions.platform), 1),
                        _cache[2] || (_cache[2] = createBaseVNode("small", null, "PerceptionSim 统一感知仿真平台", -1))
                    ]),
                    createBaseVNode("div", _hoisted_7, [
                        _cache[3] || (_cache[3] = createBaseVNode("span", null, "交通标牌引擎 (TSR)", -1)),
                        createBaseVNode("b", null, "v" + toDisplayString(unref(ui).versions.tsr), 1),
                        _cache[4] || (_cache[4] = createBaseVNode("small", null, "Qwen2-VL 形状判别 + Pipeline6 渲染", -1))
                    ]),
                    createBaseVNode("div", _hoisted_8, [
                        _cache[5] || (_cache[5] = createBaseVNode("span", null, "三维目标引擎 (OBJ)", -1)),
                        createBaseVNode("b", null, "v" + toDisplayString(unref(ui).versions.obj), 1),
                        _cache[6] || (_cache[6] = createBaseVNode("small", null, "Blender Cycles/OptiX + 点云遮挡融合", -1))
                    ]),
                    createBaseVNode("div", _hoisted_9, [
                        _cache[7] || (_cache[7] = createBaseVNode("span", null, "道路标线引擎 (GND)", -1)),
                        createBaseVNode("b", null, "v" + toDisplayString(unref(ui).versions.gnd), 1),
                        _cache[8] || (_cache[8] = createBaseVNode("small", null, "KISS-ICP 世界系轨迹 + 引擎盖掩码保护", -1))
                    ])
                ]),
                createBaseVNode("div", _hoisted_10, [
                    createCommentVNode(" 服务器与渲染硬件状态 "),
                    createBaseVNode("section", _hoisted_11, [
                        _cache[15] || (_cache[15] = createBaseVNode("h2", null, "服务器与 GPU 渲染节点", -1)),
                        createBaseVNode("div", _hoisted_12, [
                            createBaseVNode("div", _hoisted_13, [
                                _cache[9] || (_cache[9] = createBaseVNode("span", null, "API 服务连通性", -1)),
                                createBaseVNode("div", null, [
                                    createBaseVNode("span", {
                                        class: normalizeClass(["badge", unref(ui).serviceOk ? 'success' : 'danger'])
                                    }, toDisplayString(unref(ui).serviceOk ? "● 在线运行正常" : "● 服务连接异常"), 3)
                                ])
                            ]),
                            createBaseVNode("div", _hoisted_14, [
                                _cache[10] || (_cache[10] = createBaseVNode("span", null, "GPU 加速卡", -1)),
                                createBaseVNode("b", null, toDisplayString(unref(ui).gpu?.name || "NVIDIA RTX 渲染节点"), 1)
                            ]),
                            createBaseVNode("div", _hoisted_15, [
                                _cache[11] || (_cache[11] = createBaseVNode("span", null, "GPU 利用率 / 温度", -1)),
                                createBaseVNode("b", _hoisted_16, [
                                    createTextVNode(toDisplayString(unref(ui).gpu ? `${unref(ui).gpu.utilization}%` : "—") + " ", 1),
                                    (unref(ui).gpu?.temp)
                                        ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                            createTextVNode(" · " + toDisplayString(unref(ui).gpu.temp) + "°C", 1)
                                        ], 64))
                                        : createCommentVNode("v-if", true)
                                ])
                            ]),
                            createBaseVNode("div", _hoisted_17, [
                                _cache[12] || (_cache[12] = createBaseVNode("span", null, "显存已用 / 总量", -1)),
                                createBaseVNode("b", _hoisted_18, toDisplayString(unref(ui).gpu ? `${(unref(ui).gpu.used_mb / 1024).toFixed(2)} / ${(unref(ui).gpu.total_mb / 1024).toFixed(1)} GB` : "—"), 1)
                            ]),
                            createBaseVNode("div", _hoisted_19, [
                                _cache[13] || (_cache[13] = createBaseVNode("span", null, "系统内存可用", -1)),
                                createBaseVNode("b", _hoisted_20, toDisplayString(unref(ui).mem?.total_mb ? `${((unref(ui).mem.avail_mb || 0) / 1024).toFixed(1)} / ${(unref(ui).mem.total_mb / 1024).toFixed(0)} GB` : "—"), 1)
                            ]),
                            _cache[14] || (_cache[14] = createBaseVNode("div", { class: "kv-item" }, [
                                createBaseVNode("span", null, "全局任务队列调度"),
                                createBaseVNode("b", null, "fcntl 排他锁串行防显存争抢")
                            ], -1))
                        ])
                    ]),
                    createCommentVNode(" 本地偏好管理 "),
                    createBaseVNode("section", _hoisted_21, [
                        _cache[19] || (_cache[19] = createBaseVNode("h2", null, "本地偏好与缓存", -1)),
                        createBaseVNode("div", _hoisted_22, [
                            createBaseVNode("div", _hoisted_23, [
                                _cache[16] || (_cache[16] = createBaseVNode("span", null, "当前版本", -1)),
                                createBaseVNode("b", _hoisted_24, "PerceptionSim v" + toDisplayString(unref(ui).versions.platform), 1)
                            ]),
                            createBaseVNode("div", _hoisted_25, [
                                _cache[17] || (_cache[17] = createBaseVNode("span", null, "算法版本", -1)),
                                createBaseVNode("b", _hoisted_26, "TSR " + toDisplayString(unref(ui).versions.tsr) + " · OBJ " + toDisplayString(unref(ui).versions.obj) + " · GND " + toDisplayString(unref(ui).versions.gnd), 1)
                            ]),
                            createBaseVNode("div", { class: "kv-item wide" }, [
                                _cache[18] || (_cache[18] = createBaseVNode("span", null, "浏览器本地缓存", -1)),
                                createBaseVNode("div", { style: { "display": "flex", "align-items": "center", "gap": "10px", "margin-top": "4px", "flex-wrap": "wrap" } }, [
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm ghost",
                                        onClick: clearLocalPrefs
                                    }, " 重置最近路径与自定义参数 ")
                                ])
                            ])
                        ])
                    ])
                ]),
                createCommentVNode(" 存储与网盘挂载映射表 "),
                createBaseVNode("section", _hoisted_27, [
                    _cache[21] || (_cache[21] = createBaseVNode("h2", null, "生产存储与只读数据源挂载规范", -1)),
                    createBaseVNode("table", _hoisted_28, [
                        _cache[20] || (_cache[20] = createBaseVNode("thead", null, [
                            createBaseVNode("tr", null, [
                                createBaseVNode("th", { style: { "width": "300px" } }, "服务器标准路径"),
                                createBaseVNode("th", null, "生产用途与读写策略")
                            ])
                        ], -1)),
                        createBaseVNode("tbody", null, [
                            (openBlock(), createElementBlock(Fragment, null, renderList(storageMounts, (m) => {
                                return createBaseVNode("tr", {
                                    key: m.path
                                }, [
                                    createBaseVNode("td", _hoisted_29, toDisplayString(m.path), 1),
                                    createBaseVNode("td", null, toDisplayString(m.usage), 1)
                                ]);
                            }), 64))
                        ])
                    ])
                ]),
                createCommentVNode(" 版本演进日志 "),
                (unref(ui).versionHistory.length)
                    ? (openBlock(), createElementBlock("section", _hoisted_30, [
                        _cache[23] || (_cache[23] = createBaseVNode("h2", null, "最近版本更新记录 (release_versions.json)", -1)),
                        createBaseVNode("div", _hoisted_31, [
                            createBaseVNode("table", _hoisted_32, [
                                _cache[22] || (_cache[22] = createBaseVNode("thead", null, [
                                    createBaseVNode("tr", null, [
                                        createBaseVNode("th", { style: { "width": "170px" } }, "日期"),
                                        createBaseVNode("th", { style: { "width": "100px" } }, "组件"),
                                        createBaseVNode("th", { style: { "width": "90px" } }, "版本号"),
                                        createBaseVNode("th", null, "更新摘要")
                                    ])
                                ], -1)),
                                createBaseVNode("tbody", null, [
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(unref(ui).versionHistory, (ch, i) => {
                                        return (openBlock(), createElementBlock("tr", { key: i }, [
                                            createBaseVNode("td", _hoisted_33, toDisplayString(String(ch.date).slice(0, 19).replace("T", " ")), 1),
                                            createBaseVNode("td", null, [
                                                createBaseVNode("span", _hoisted_34, toDisplayString(ch.component), 1)
                                            ]),
                                            createBaseVNode("td", _hoisted_35, toDisplayString(ch.version), 1),
                                            createBaseVNode("td", null, toDisplayString(ch.summary), 1)
                                        ]));
                                    }), 128))
                                ])
                            ])
                        ])
                    ]))
                    : createCommentVNode("v-if", true)
            ]));
        };
    }
});

export { _sfc_main as default };
