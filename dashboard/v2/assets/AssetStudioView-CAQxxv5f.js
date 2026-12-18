import { d as defineComponent, G as useAssetsStore, u as useUiStore, o as onMounted, c as createElementBlock, e as createBaseVNode, h as createTextVNode, g as createVNode, C as normalizeClass, b as createCommentVNode, p as withCtx, t as toDisplayString, f as unref, F as Fragment, i as withDirectives, v as vModelSelect, j as renderList, H as _sfc_main$1, s as useRouter, r as ref, y as computed, z as resolveComponent, x as useRoute, A as openBlock, B as _sfc_main$2, J as readableObjGroup } from './index-Ddv8d8dM.js';

const _hoisted_1 = { class: "page" };
const _hoisted_2 = { class: "page-head" };
const _hoisted_3 = { class: "head-actions" };
const _hoisted_4 = {
    class: "btn ghost",
    href: "/obj",
    target: "_blank"
};
const _hoisted_5 = { class: "module-bar" };
const _hoisted_6 = { class: "tabs" };
const _hoisted_7 = {
    key: 0,
    class: "qr-grid"
};
const _hoisted_8 = { class: "panel" };
const _hoisted_9 = { style: { "margin-top": "14px", "display": "flex", "gap": "10px" } };
const _hoisted_10 = { class: "panel" };
const _hoisted_11 = { class: "kv-grid" };
const _hoisted_12 = { class: "kv-item" };
const _hoisted_13 = { class: "mono" };
const _hoisted_14 = { class: "kv-item" };
const _hoisted_15 = { class: "mono" };
const _hoisted_16 = { class: "kv-item" };
const _hoisted_17 = { class: "mono" };
const _hoisted_18 = { class: "wb-layout" };
const _hoisted_19 = { class: "wb-main" };
const _hoisted_20 = { class: "panel" };
const _hoisted_21 = { class: "panel-head-row" };
const _hoisted_22 = ["value"];
const _hoisted_23 = {
    key: 0,
    style: { "display": "grid", "grid-template-columns": "200px 1fr", "gap": "16px", "align-items": "start" }
};
const _hoisted_24 = {
    class: "panel",
    style: { "padding": "10px", "background": "#0A0F16" }
};
const _hoisted_25 = { style: { "height": "140px" } };
const _hoisted_26 = { style: { "display": "flex", "flex-direction": "column", "gap": "10px" } };
const _hoisted_27 = { style: { "display": "flex", "align-items": "center", "gap": "8px", "flex-wrap": "wrap" } };
const _hoisted_28 = { style: { "font-size": "16px" } };
const _hoisted_29 = { class: "badge neutral mono" };
const _hoisted_30 = { class: "kv-grid" };
const _hoisted_31 = { class: "kv-item" };
const _hoisted_32 = { class: "mono" };
const _hoisted_33 = {
    key: 0,
    class: "kv-item"
};
const _hoisted_34 = { class: "kv-item" };
const _hoisted_35 = { style: { "display": "flex", "gap": "8px", "flex-wrap": "wrap", "margin-top": "6px" } };
const _hoisted_36 = ["disabled"];
const _hoisted_37 = ["disabled"];
const _hoisted_38 = ["disabled"];
const _hoisted_39 = ["disabled"];
const _hoisted_40 = { class: "wb-rail" };
const _hoisted_41 = { class: "panel" };
const _hoisted_42 = { class: "panel-head-row" };
const _hoisted_43 = {
    class: "mono",
    style: { "margin": "0", "padding": "10px", "background": "var(--input)", "border": "1px solid var(--border)", "border-radius": "6px", "font-size": "11.5px", "overflow-x": "auto", "color": "#93C5FD" }
};
const _hoisted_44 = { class: "panel" };
const _hoisted_45 = { class: "panel-head-row" };
const _hoisted_46 = { class: "quota-table" };
const _hoisted_47 = { class: "badge info" };
const _sfc_main = defineComponent({
    __name: 'AssetStudioView',
    setup(__props) {
        const route = useRoute();
        const router = useRouter();
        const assetsStore = useAssetsStore();
        const ui = useUiStore();
        const studioTab = ref("calibrate");
        const selectedUid = ref("");
        const studioCounts = ref(null);
        const savingLifecycle = ref(false);
        const selectedAsset = computed(() => assetsStore.objFlatAssets.find((a) => a.uid === selectedUid.value) || assetsStore.objFlatAssets[0] || null);
        const capabilitySpec = computed(() => {
            const a = selectedAsset.value;
            if (!a)
                return {};
            return {
                uid: a.uid,
                obstacle_type: a.motion_group || "dynamic",
                category: a.class || "car",
                lwh_m: a.lwh || [4.6, 1.9, 1.5],
                capabilities: {
                    walking: Boolean(a.pose_cycle),
                    running: false,
                    wheel_rotation: Boolean(a.wheel_count && a.wheel_count > 0),
                    pedaling: a.class === "cyclist" && Boolean(a.pose_cycle),
                    fixed_pose_only: Boolean(a.fixed_pose),
                    world_locked: a.motion_group === "static",
                },
                verification: {
                    orientation: "verified",
                    ground_contact: "verified",
                    appearance: a.lifecycle === "production" || a.lifecycle === "verified" ? "verified" : "pending",
                },
            };
        });
        const verifyMatrix = [
            { cond: "近距离透视与材质", spec: "5 ～ 10 米 · 检查贴图清晰度与接地阴影", req: "动态 / 静态必测" },
            { cond: "中距离主工作区", spec: "15 ～ 30 米 · 检查 3D/2D 包围盒投影贴合度", req: "动态 / 静态必测" },
            { cond: "远距离退化与抗闪烁", spec: "40 ～ 60 米 · 检查稀疏点云遮挡与大气雾融合", req: "车辆 / 静态必测" },
            { cond: "多光照环境一致性", spec: "晴天硬影 (AgX) · 阴天漫反射 · 夜间自发光车灯", req: "按适用场景" },
            { cond: "多观察方位角", spec: "正面 (0°) · 侧面 (90°) · 背面 (180°)", req: "全部模型必测" },
            { cond: "运动与姿态合法性", spec: "轮转角速度匹配 / 步态循环 / 静态世界系锁定", req: "按能力字段" },
        ];
        async function markAssetLifecycle(lifecycle) {
            if (!selectedAsset.value)
                return;
            savingLifecycle.value = true;
            try {
                const r = await fetch("/api/assets/lifecycle", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        module: "obj",
                        uid: selectedAsset.value.uid,
                        lifecycle,
                        verified: lifecycle === "verified" || lifecycle === "production",
                    }),
                });
                const d = await r.json();
                if (!r.ok || !d.ok)
                    throw new Error(d.error || "更新失败");
                selectedAsset.value.lifecycle = d.record.lifecycle;
                ui.toast(`素材已标记为 ${lifecycle}`, "success");
            }
            catch (e) {
                ui.toast(String(e.message || e), "error");
            }
            finally {
                savingLifecycle.value = false;
            }
        }
        onMounted(async () => {
            await assetsStore.ensureObjAssets();
            if (route.query.uid) {
                selectedUid.value = String(route.query.uid);
            }
            else if (assetsStore.objFlatAssets.length) {
                selectedUid.value = assetsStore.objFlatAssets[0].uid;
            }
            try {
                const r = await fetch("/api/studio/v2/image3d-counts", { cache: "no-store" });
                if (r.ok)
                    studioCounts.value = await r.json();
            }
            catch { }
        });
        return (_ctx, _cache) => {
            const _component_router_link = resolveComponent("router-link");
            return (openBlock(), createElementBlock("div", _hoisted_1, [
                createBaseVNode("div", _hoisted_2, [
                    _cache[11] || (_cache[11] = createBaseVNode("h1", null, "素材工坊", -1)),
                    createBaseVNode("div", _hoisted_3, [
                        createBaseVNode("a", _hoisted_4, [
                            _cache[10] || (_cache[10] = createTextVNode(" 3D 网格编辑器 ", -1)),
                            createVNode(_sfc_main$2, {
                                name: "external",
                                size: 13
                            })
                        ])
                    ])
                ]),
                createBaseVNode("div", _hoisted_5, [
                    createBaseVNode("div", _hoisted_6, [
                        createBaseVNode("button", {
                            type: "button",
                            class: normalizeClass({ active: studioTab.value === 'ingest' }),
                            onClick: _cache[0] || (_cache[0] = ($event) => (studioTab.value = 'ingest'))
                        }, " 制作与导入 ", 2),
                        createBaseVNode("button", {
                            type: "button",
                            class: normalizeClass({ active: studioTab.value === 'calibrate' }),
                            onClick: _cache[1] || (_cache[1] = ($event) => (studioTab.value = 'calibrate'))
                        }, " 素材校正与能力约束 ", 2),
                        createBaseVNode("button", {
                            type: "button",
                            class: normalizeClass({ active: studioTab.value === 'verify' }),
                            onClick: _cache[2] || (_cache[2] = ($event) => (studioTab.value = 'verify'))
                        }, " 入库标准场景验证 ", 2)
                    ])
                ]),
                createCommentVNode(" ==================== 1. 制作与导入 (§11.1) ==================== "),
                (studioTab.value === 'ingest')
                    ? (openBlock(), createElementBlock("div", _hoisted_7, [
                        createBaseVNode("section", _hoisted_8, [
                            _cache[13] || (_cache[13] = createBaseVNode("h2", null, "三维模型与二维标牌/标线导入通道", -1)),
                            _cache[14] || (_cache[14] = createBaseVNode("div", { style: { "display": "flex", "flex-direction": "column", "gap": "10px" } }, [
                                createBaseVNode("div", {
                                    class: "strategy-card",
                                    style: { "cursor": "default" }
                                }, [
                                    createBaseVNode("strong", null, "1. GLB 规范化三维模型导入"),
                                    createBaseVNode("span", null, "支持车辆、行人、骑行者及静态锥桶/水马 GLB 模型上传，自动校验长轴朝向（禁止长轴在 Y 轴异常入库）并生成不可变 SHA-256 修订号。")
                                ]),
                                createBaseVNode("div", {
                                    class: "strategy-card",
                                    style: { "cursor": "default" }
                                }, [
                                    createBaseVNode("strong", null, "2. BlendKit 在线资产检索与原生材质保留"),
                                    createBaseVNode("span", null, "支持在线检索下载，保留原生 Blender 材质用于 Cycles/OptiX 正式渲染，自动导出轻量化 GLB 供网页预览。")
                                ]),
                                createBaseVNode("div", {
                                    class: "strategy-card",
                                    style: { "cursor": "default" }
                                }, [
                                    createBaseVNode("strong", null, "3. 单张照片生成 3D (Image-to-3D)"),
                                    createBaseVNode("span", null, "支持透明边缘保留预处理与后台 GPU 队列生成，完成后转入「素材校正」定尺接地。")
                                ])
                            ], -1)),
                            createBaseVNode("div", _hoisted_9, [
                                createVNode(_component_router_link, {
                                    class: "btn secondary",
                                    to: "/library"
                                }, {
                                    default: withCtx(() => [...(_cache[12] || (_cache[12] = [
                                            createTextVNode("浏览现有素材库", -1)
                                        ]))]),
                                    _: 1
                                })
                            ])
                        ]),
                        createBaseVNode("section", _hoisted_10, [
                            _cache[19] || (_cache[19] = createBaseVNode("h2", null, "工坊处理队列与资产统计", -1)),
                            createBaseVNode("div", _hoisted_11, [
                                createBaseVNode("div", _hoisted_12, [
                                    _cache[15] || (_cache[15] = createBaseVNode("span", null, "已入库 OBJ 3D 模型", -1)),
                                    createBaseVNode("b", _hoisted_13, toDisplayString(unref(assetsStore).objFlatAssets.length) + " 个", 1)
                                ]),
                                createBaseVNode("div", _hoisted_14, [
                                    _cache[16] || (_cache[16] = createBaseVNode("span", null, "全球 TSR 标牌国家库", -1)),
                                    createBaseVNode("b", _hoisted_15, toDisplayString(unref(assetsStore).tsrCountries.length || 86) + " 个国家", 1)
                                ]),
                                createBaseVNode("div", _hoisted_16, [
                                    _cache[17] || (_cache[17] = createBaseVNode("span", null, "图生 3D 任务统计", -1)),
                                    createBaseVNode("b", _hoisted_17, toDisplayString(studioCounts.value ? JSON.stringify(studioCounts.value) : "后台空闲"), 1)
                                ]),
                                _cache[18] || (_cache[18] = createBaseVNode("div", { class: "kv-item" }, [
                                    createBaseVNode("span", null, "生命周期状态存储"),
                                    createBaseVNode("b", { class: "mono" }, "/data/avsynth/state/asset_lifecycle.json")
                                ], -1))
                            ])
                        ])
                    ]))
                    : (studioTab.value === 'calibrate')
                        ? (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                            createCommentVNode(" ==================== 2. 素材校正与运动能力约束 (§11.2 / §4.3) ==================== "),
                            createBaseVNode("div", _hoisted_18, [
                                createBaseVNode("div", _hoisted_19, [
                                    createBaseVNode("section", _hoisted_20, [
                                        createBaseVNode("div", _hoisted_21, [
                                            _cache[20] || (_cache[20] = createBaseVNode("h2", null, "选择待核查 / 校正的三维素材", -1)),
                                            withDirectives(createBaseVNode("select", {
                                                "onUpdate:modelValue": _cache[3] || (_cache[3] = ($event) => ((selectedUid).value = $event)),
                                                style: { "min-width": "280px" }
                                            }, [
                                                (openBlock(true), createElementBlock(Fragment, null, renderList(unref(assetsStore).objFlatAssets, (a) => {
                                                    return (openBlock(), createElementBlock("option", {
                                                        key: a.uid,
                                                        value: a.uid
                                                    }, toDisplayString(a.display_name || a.uid) + " (" + toDisplayString(unref(readableObjGroup)("CANON/" + (a.class || "car"))) + ") ", 9, _hoisted_22));
                                                }), 128))
                                            ], 512), [
                                                [vModelSelect, selectedUid.value]
                                            ])
                                        ]),
                                        (selectedAsset.value)
                                            ? (openBlock(), createElementBlock("div", _hoisted_23, [
                                                createBaseVNode("div", _hoisted_24, [
                                                    createBaseVNode("div", _hoisted_25, [
                                                        createVNode(_sfc_main$1, {
                                                            src: `/api/obj/asset_thumb?uid=${encodeURIComponent(selectedAsset.value.uid)}`,
                                                            label: selectedAsset.value.uid
                                                        }, null, 8, ["src", "label"])
                                                    ])
                                                ]),
                                                createBaseVNode("div", _hoisted_26, [
                                                    createBaseVNode("div", _hoisted_27, [
                                                        createBaseVNode("strong", _hoisted_28, toDisplayString(selectedAsset.value.display_name || selectedAsset.value.uid), 1),
                                                        createBaseVNode("span", {
                                                            class: normalizeClass(["badge", selectedAsset.value.motion_group === 'static' ? 'warn' : 'info'])
                                                        }, toDisplayString(selectedAsset.value.motion_group === "static" ? "静态障碍物" : "动态障碍物"), 3),
                                                        createBaseVNode("span", _hoisted_29, toDisplayString(selectedAsset.value.lifecycle || "unrated"), 1)
                                                    ]),
                                                    createCommentVNode(" 按类型动态展示校正项 (§11.2) "),
                                                    createBaseVNode("div", _hoisted_30, [
                                                        createBaseVNode("div", _hoisted_31, [
                                                            _cache[21] || (_cache[21] = createBaseVNode("span", null, "真实长 × 宽 × 高校正", -1)),
                                                            createBaseVNode("b", _hoisted_32, toDisplayString(selectedAsset.value.lwh ? selectedAsset.value.lwh.map((v) => Number(v).toFixed(2)).join(" × ") + " m" : "待测量"), 1)
                                                        ]),
                                                        _cache[24] || (_cache[24] = createBaseVNode("div", { class: "kv-item" }, [
                                                            createBaseVNode("span", null, "前后朝向与接地基准"),
                                                            createBaseVNode("b", null, "+X 前向 · Z=0 底部接地已对齐")
                                                        ], -1)),
                                                        (selectedAsset.value.motion_group !== 'static')
                                                            ? (openBlock(), createElementBlock("div", _hoisted_33, [
                                                                _cache[22] || (_cache[22] = createBaseVNode("span", null, "轮轴识别 / 骨骼步态", -1)),
                                                                createBaseVNode("b", null, toDisplayString(selectedAsset.value.wheel_count
                                                                    ? `已绑定 ${selectedAsset.value.wheel_count} 轮滚动轴`
                                                                    : selectedAsset.value.pose_cycle
                                                                        ? "已绑定骨骼步态循环"
                                                                        : "固定姿态模型（禁止步行动画）"), 1)
                                                            ]))
                                                            : createCommentVNode("v-if", true),
                                                        createBaseVNode("div", _hoisted_34, [
                                                            _cache[23] || (_cache[23] = createBaseVNode("span", null, "材质与光学属性", -1)),
                                                            createBaseVNode("b", null, toDisplayString(selectedAsset.value.motion_group === "static"
                                                                ? "反光材质与地面接触阴影"
                                                                : "AgX 车漆/玻璃 IOR 修正与车灯自发光组"), 1)
                                                        ])
                                                    ]),
                                                    createBaseVNode("div", _hoisted_35, [
                                                        createBaseVNode("button", {
                                                            type: "button",
                                                            class: "btn sm secondary",
                                                            disabled: savingLifecycle.value,
                                                            onClick: _cache[4] || (_cache[4] = ($event) => (markAssetLifecycle('corrected')))
                                                        }, " 标记为已校正 ", 8, _hoisted_36),
                                                        createBaseVNode("button", {
                                                            type: "button",
                                                            class: "btn sm secondary",
                                                            disabled: savingLifecycle.value,
                                                            onClick: _cache[5] || (_cache[5] = ($event) => (markAssetLifecycle('verified')))
                                                        }, " 标记为已场景验证 ", 8, _hoisted_37),
                                                        createBaseVNode("button", {
                                                            type: "button",
                                                            class: "btn sm",
                                                            disabled: savingLifecycle.value,
                                                            onClick: _cache[6] || (_cache[6] = ($event) => (markAssetLifecycle('production')))
                                                        }, " 准入「生产可用」 ", 8, _hoisted_38),
                                                        createBaseVNode("button", {
                                                            type: "button",
                                                            class: "btn sm danger",
                                                            disabled: savingLifecycle.value,
                                                            onClick: _cache[7] || (_cache[7] = ($event) => (markAssetLifecycle('disabled')))
                                                        }, " 停用该素材 ", 8, _hoisted_39)
                                                    ])
                                                ])
                                            ]))
                                            : createCommentVNode("v-if", true)
                                    ])
                                ]),
                                createBaseVNode("aside", _hoisted_40, [
                                    createBaseVNode("section", _hoisted_41, [
                                        createBaseVNode("div", _hoisted_42, [
                                            _cache[25] || (_cache[25] = createBaseVNode("h2", null, "能力约束元数据 (§4.3)", -1)),
                                            createBaseVNode("button", {
                                                type: "button",
                                                class: "link-btn",
                                                onClick: _cache[8] || (_cache[8] = ($event) => (unref(ui).copyText(JSON.stringify(capabilitySpec.value, null, 2), '能力 JSON')))
                                            }, " 复制 JSON ")
                                        ]),
                                        createBaseVNode("pre", _hoisted_43, toDisplayString(JSON.stringify(capabilitySpec.value, null, 2)), 1)
                                    ])
                                ])
                            ])
                        ], 2112))
                        : (openBlock(), createElementBlock(Fragment, { key: 2 }, [
                            createCommentVNode(" ==================== 3. 入库前实际场景验证 (§11.3) ==================== "),
                            createBaseVNode("section", _hoisted_44, [
                                createBaseVNode("div", _hoisted_45, [
                                    _cache[26] || (_cache[26] = createBaseVNode("h2", null, "入库前标准实景渲染验证矩阵", -1)),
                                    (selectedAsset.value)
                                        ? (openBlock(), createElementBlock("button", {
                                            key: 0,
                                            type: "button",
                                            class: "btn sm",
                                            onClick: _cache[9] || (_cache[9] = ($event) => (unref(router).push(`/workbench?module=obj&uid=${encodeURIComponent(selectedAsset.value.uid)}`)))
                                        }, " 带入工作台执行首帧实景验证 → "))
                                        : createCommentVNode("v-if", true)
                                ]),
                                createBaseVNode("table", _hoisted_46, [
                                    _cache[27] || (_cache[27] = createBaseVNode("thead", null, [
                                        createBaseVNode("tr", null, [
                                            createBaseVNode("th", { style: { "width": "180px" } }, "验证维度"),
                                            createBaseVNode("th", null, "标准验证条件与检查标准"),
                                            createBaseVNode("th", { style: { "width": "150px" } }, "适用要求")
                                        ])
                                    ], -1)),
                                    createBaseVNode("tbody", null, [
                                        (openBlock(), createElementBlock(Fragment, null, renderList(verifyMatrix, (v) => {
                                            return createBaseVNode("tr", {
                                                key: v.cond
                                            }, [
                                                createBaseVNode("td", null, [
                                                    createBaseVNode("strong", null, toDisplayString(v.cond), 1)
                                                ]),
                                                createBaseVNode("td", null, toDisplayString(v.spec), 1),
                                                createBaseVNode("td", null, [
                                                    createBaseVNode("span", _hoisted_47, toDisplayString(v.req), 1)
                                                ])
                                            ]);
                                        }), 64))
                                    ])
                                ])
                            ])
                        ], 2112))
            ]));
        };
    }
});

export { _sfc_main as default };
