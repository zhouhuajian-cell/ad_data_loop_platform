import { d as defineComponent, E as useAssetsStore, u as useUiStore, o as onMounted, w as watch, a as onUnmounted, c as createElementBlock, e as createBaseVNode, g as createVNode, p as withCtx, C as normalizeClass, t as toDisplayString, F as Fragment, j as renderList, b as createCommentVNode, f as unref, i as withDirectives, v as vModelSelect, k as createStaticVNode, l as vModelText, h as createTextVNode, r as ref, y as computed, z as resolveComponent, s as useRouter, A as openBlock, B as _sfc_main$1, G as _sfc_main$2, H as readableTsrCategory, q as withModifiers, I as readableObjGroup, J as vShow } from './index-CMmKgrE0-tsr4.js';

const _hoisted_1 = { class: "page" };
const _hoisted_2 = { class: "page-head" };
const _hoisted_3 = { style: { "display": "flex", "align-items": "center", "gap": "12px" } };
const _hoisted_4 = { class: "tabs" };
const _hoisted_5 = { class: "module-bar" };
const _hoisted_6 = { class: "tabs" };
const _hoisted_7 = {
    key: 0,
    class: "panel",
    style: { "margin-bottom": "12px" }
};
const _hoisted_8 = {
    key: 0,
    style: { "display": "flex", "gap": "8px", "flex-wrap": "wrap", "font-size": "12px" }
};
const _hoisted_9 = { class: "badge info" };
const _hoisted_10 = {
    key: 1,
    style: { "display": "flex", "gap": "8px", "flex-wrap": "wrap", "font-size": "12px" }
};
const _hoisted_11 = { class: "badge info" };
const _hoisted_12 = { class: "tag-pill" };
const _hoisted_13 = { class: "tag-pill" };
const _hoisted_14 = {
    key: 2,
    style: { "display": "flex", "gap": "8px", "flex-wrap": "wrap", "font-size": "12px" }
};
const _hoisted_15 = { class: "badge info" };
const _hoisted_16 = { class: "stat-row" };
const _hoisted_17 = { class: "stat-card" };
const _hoisted_18 = { class: "stat-card blue" };
const _hoisted_19 = { class: "stat-card green" };
const _hoisted_20 = { class: "stat-card" };
const _hoisted_21 = { class: "filters" };
const _hoisted_22 = { style: { "display": "flex", "align-items": "center", "gap": "8px", "flex-wrap": "wrap" } };
const _hoisted_23 = { class: "tabs" };
const _hoisted_24 = ["onClick"];
const _hoisted_25 = ["value"];
const _hoisted_26 = { class: "filter-right" };
const _hoisted_27 = ["value"];
const _hoisted_28 = { class: "search-box" };
const _hoisted_29 = {
    key: 0,
    class: "panel muted"
};
const _hoisted_30 = {
    key: 1,
    class: "asset-grid"
};
const _hoisted_31 = { class: "asset-thumb" };
const _hoisted_32 = { class: "asset-body" };
const _hoisted_33 = ["title"];
const _hoisted_34 = { class: "muted" };
const _hoisted_35 = { class: "asset-tags" };
const _hoisted_36 = {
    key: 0,
    class: "tag-pill"
};
const _hoisted_37 = { class: "asset-foot" };
const _hoisted_38 = ["onClick"];
const _hoisted_39 = ["onClick"];
const _hoisted_40 = {
    key: 0,
    class: "dropdown-menu",
    style: { "bottom": "34px", "top": "auto" }
};
const _hoisted_41 = ["onClick"];
const _hoisted_42 = ["onClick"];
const _hoisted_43 = { class: "pager" };
const _hoisted_44 = { class: "pager-btns" };
const _hoisted_45 = ["disabled"];
const _hoisted_46 = ["disabled"];
const _hoisted_47 = { class: "stat-row" };
const _hoisted_48 = { class: "stat-card" };
const _hoisted_49 = { class: "stat-card blue" };
const _hoisted_50 = { class: "stat-card green" };
const _hoisted_51 = { class: "stat-card" };
const _hoisted_52 = { class: "filters" };
const _hoisted_53 = { style: { "display": "flex", "gap": "8px", "flex-wrap": "wrap" } };
const _hoisted_54 = { class: "tabs" };
const _hoisted_55 = ["value"];
const _hoisted_56 = { class: "filter-right" };
const _hoisted_57 = { class: "search-box" };
const _hoisted_58 = {
    key: 0,
    class: "panel muted"
};
const _hoisted_59 = {
    key: 1,
    class: "asset-grid"
};
const _hoisted_60 = { class: "asset-thumb" };
const _hoisted_61 = { class: "asset-body" };
const _hoisted_62 = ["title"];
const _hoisted_63 = { class: "muted" };
const _hoisted_64 = {
    key: 0,
    class: "mono muted",
    style: { "font-size": "11px" }
};
const _hoisted_65 = { class: "asset-tags" };
const _hoisted_66 = {
    key: 0,
    class: "tag-pill verified"
};
const _hoisted_67 = {
    key: 1,
    class: "tag-pill verified"
};
const _hoisted_68 = {
    key: 2,
    class: "tag-pill"
};
const _hoisted_69 = {
    key: 3,
    class: "tag-pill"
};
const _hoisted_70 = { class: "tag-pill" };
const _hoisted_71 = { class: "asset-foot" };
const _hoisted_72 = ["onClick"];
const _hoisted_73 = ["onClick"];
const _hoisted_74 = {
    key: 0,
    class: "dropdown-menu",
    style: { "bottom": "34px", "top": "auto" }
};
const _hoisted_75 = ["onClick"];
const _hoisted_76 = ["onClick"];
const _hoisted_77 = { class: "pager" };
const _hoisted_78 = { class: "pager-btns" };
const _hoisted_79 = ["disabled"];
const _hoisted_80 = ["disabled"];
const _hoisted_81 = { class: "filters" };
const _hoisted_82 = { class: "tabs" };
const _hoisted_83 = { class: "filter-right" };
const _hoisted_84 = { class: "asset-grid" };
const _hoisted_85 = { class: "asset-thumb" };
const _hoisted_86 = { class: "asset-body" };
const _hoisted_87 = { class: "mono muted" };
const _hoisted_88 = { class: "asset-tags" };
const _hoisted_89 = { class: "tag-pill" };
const _hoisted_90 = { class: "tag-pill" };
const _hoisted_91 = { class: "asset-foot" };
const _hoisted_92 = ["disabled", "onClick"];
const PAGE_SIZE = 36;
const _sfc_main = defineComponent({
    __name: 'AssetLibraryView',
    setup(__props) {
        const router = useRouter();
        const assetsStore = useAssetsStore();
        const ui = useUiStore();
        const activeTab = ref("tsr");
        const activeCountry = ref("FI");
        const tsrQuery = ref("");
        const shapeFilter = ref("ALL");
        const catFilter = ref("ALL");
        const lifecycleFilter = ref("ALL");
        const tsrPage = ref(1);
        const selectedObjGroup = ref("ALL");
        const motionFilter = ref("ALL");
        const capFilter = ref("ALL");
        const objQuery = ref("");
        const objPage = ref(1);
        const gndColorFilter = ref("ALL");
        const gndPatternFilter = ref("ALL");
        const openCardMenu = ref("");
        const assetDist = ref(null);
        onMounted(async () => {
            try {
                const r = await fetch("/api/assets/distribution", { cache: "no-store" });
                if (r.ok)
                    assetDist.value = await r.json();
            }
            catch { }
        });
        const LIFECYCLE_LABEL = {
            unrated: "未评级",
            pending: "待处理",
            corrected: "已校正",
            verified: "已验证",
            production: "生产可用",
            disabled: "已停用",
        };
        const lifecycleOptions = ["unrated", "pending", "corrected", "verified", "production", "disabled"];
        const SHAPE_LABEL = {
            circle: "圆形",
            triangle: "三角形",
            rect: "矩形",
            square: "方形",
            octagon: "八角形",
            diamond: "菱形",
            hexagon: "六角形",
        };
        const topCountries = computed(() => {
            const preferred = ["FI", "CN", "TH", "RU", "DE", "FR", "US", "SE"];
            const map = new Map(assetsStore.tsrCountries.map((c) => [c.country, c]));
            const pinned = preferred.map((k) => map.get(k)).filter(Boolean);
            if (pinned.length >= 6)
                return pinned;
            return assetsStore.tsrCountries.slice(0, 8);
        });
        const currentCountryObj = computed(() => assetsStore.tsrCountries.find((c) => c.country === activeCountry.value) || null);
        const tsrRawClasses = computed(() => {
            const cc = activeCountry.value;
            const meta = assetsStore.tsrMetaByCountry[cc];
            if (meta && meta.length)
                return meta;
            return (currentCountryObj.value?.classes || []).map((c) => ({
                class: c,
                count: 1,
                shape: "unknown",
                color_type: "unknown",
                source: "platform",
                lifecycle: "unrated",
                verified: false,
            }));
        });
        const filteredTsr = computed(() => {
            const q = tsrQuery.value.trim().toLowerCase();
            return tsrRawClasses.value.filter((c) => {
                if (q && !c.class.toLowerCase().includes(q))
                    return false;
                if (shapeFilter.value !== "ALL" && c.shape !== shapeFilter.value)
                    return false;
                if (catFilter.value !== "ALL" && readableTsrCategory(c.class) !== catFilter.value)
                    return false;
                if (lifecycleFilter.value !== "ALL" && (c.lifecycle || "unrated") !== lifecycleFilter.value)
                    return false;
                return true;
            });
        });
        const tsrPageCount = computed(() => Math.max(1, Math.ceil(filteredTsr.value.length / PAGE_SIZE)));
        const pagedTsr = computed(() => {
            const start = (tsrPage.value - 1) * PAGE_SIZE;
            return filteredTsr.value.slice(start, start + PAGE_SIZE);
        });
        watch([activeCountry, tsrQuery, shapeFilter, catFilter, lifecycleFilter], () => {
            tsrPage.value = 1;
        });
        function objThumb(a) {
            const cls = a.class || String(a.groupKey || "").split("/").pop() || "car";
            const key = String(a.uid || "").startsWith("OBS/") ? a.uid : `CANON/${cls}`;
            return `/api/assets/image?module=obj&kind=canon3d&key=${encodeURIComponent(key)}&file=${encodeURIComponent(String(a.uid || "") + ".glb")}`;
        }
        const filteredObjGroups = computed(() => assetsStore.objGroups.filter((g) => motionFilter.value === "ALL" ? true : g.motion_group === motionFilter.value));
        const filteredObjAssets = computed(() => {
            const q = objQuery.value.trim().toLowerCase();
            const list = [];
            for (const g of filteredObjGroups.value) {
                if (selectedObjGroup.value !== "ALL" && g.key !== selectedObjGroup.value)
                    continue;
                for (const a of g.assets || []) {
                    if (capFilter.value === "wheel" && !(a.wheel_count && a.wheel_count > 0))
                        continue;
                    if (capFilter.value === "gait" && !a.pose_cycle)
                        continue;
                    if (capFilter.value === "fixed" && !a.fixed_pose)
                        continue;
                    const gLabel = readableObjGroup(g.key);
                    if (q && !`${a.display_name || ""} ${a.uid} ${gLabel} ${g.key}`.toLowerCase().includes(q))
                        continue;
                    list.push({ ...a, groupKey: g.key, groupLabel: gLabel });
                }
            }
            return list;
        });
        const objPageCount = computed(() => Math.max(1, Math.ceil(filteredObjAssets.value.length / PAGE_SIZE)));
        const pagedObj = computed(() => {
            const start = (objPage.value - 1) * PAGE_SIZE;
            return filteredObjAssets.value.slice(start, start + PAGE_SIZE);
        });
        watch([selectedObjGroup, motionFilter, capFilter, objQuery], () => {
            objPage.value = 1;
        });
        const filteredGnd = computed(() => assetsStore.gndAssets.filter((m) => {
            if (gndColorFilter.value !== "ALL" && m.color !== gndColorFilter.value)
                return false;
            if (gndPatternFilter.value !== "ALL" && m.pattern !== gndPatternFilter.value)
                return false;
            return true;
        }));
        async function updateTsrLifecycle(item, lifecycle) {
            openCardMenu.value = "";
            try {
                const r = await fetch("/api/assets/lifecycle", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        module: "tsr",
                        country: activeCountry.value,
                        class: item.class,
                        lifecycle,
                        verified: lifecycle === "verified" || lifecycle === "production",
                    }),
                });
                const d = await r.json();
                if (r.ok && d.ok) {
                    item.lifecycle = d.record.lifecycle;
                    item.verified = d.record.verified;
                    ui.toast(`已更新为「${LIFECYCLE_LABEL[lifecycle]}」`, "success");
                }
            }
            catch (e) {
                ui.toast(String(e), "error");
            }
        }
        async function updateObjLifecycle(item, lifecycle) {
            openCardMenu.value = "";
            try {
                const r = await fetch("/api/assets/lifecycle", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        module: "obj",
                        uid: item.uid,
                        lifecycle,
                        verified: lifecycle === "verified" || lifecycle === "production",
                    }),
                });
                const d = await r.json();
                if (r.ok && d.ok) {
                    item.lifecycle = d.record.lifecycle;
                    ui.toast(`素材生命周期已设为「${LIFECYCLE_LABEL[lifecycle]}」`, "success");
                }
            }
            catch (e) {
                ui.toast(String(e), "error");
            }
        }
        watch(activeTab, async (tab) => {
            if (tab === "obj")
                await assetsStore.ensureObjAssets();
            else if (tab === "gnd")
                await assetsStore.ensureGndAssets(true);
        });
        watch(activeCountry, (cc) => {
            if (cc)
                assetsStore.loadTsrCountryMeta(cc);
        });
        function closeMenus() {
            openCardMenu.value = "";
        }
        onMounted(async () => {
            window.addEventListener("click", closeMenus);
            await assetsStore.ensureTsrLibrary();
            if (assetsStore.tsrCountries.length) {
                const hasFi = assetsStore.tsrCountries.some((c) => c.country === "FI");
                activeCountry.value = hasFi ? "FI" : assetsStore.tsrCountries[0].country;
                assetsStore.loadTsrCountryMeta(activeCountry.value);
            }
        });
        onUnmounted(() => {
            window.removeEventListener("click", closeMenus);
        });
        return (_ctx, _cache) => {
            const _component_router_link = resolveComponent("router-link");
            return (openBlock(), createElementBlock("div", _hoisted_1, [
                createBaseVNode("div", _hoisted_2, [
                    createBaseVNode("div", _hoisted_3, [
                        _cache[26] || (_cache[26] = createBaseVNode("h1", null, "素材管理", -1)),
                        createBaseVNode("div", _hoisted_4, [
                            createVNode(_component_router_link, {
                                class: "btn secondary",
                                "aria-current": "page",
                                to: "/library"
                            }, {
                                default: withCtx(() => [...(_cache[24] || (_cache[24] = [
                                        createTextVNode("素材库", -1)
                                    ]))]),
                                _: 1
                            }),
                            createVNode(_component_router_link, {
                                class: "btn secondary",
                                to: "/studio"
                            }, {
                                default: withCtx(() => [...(_cache[25] || (_cache[25] = [
                                        createTextVNode("素材工坊", -1)
                                    ]))]),
                                _: 1
                            })
                        ])
                    ])
                ]),
                createBaseVNode("div", _hoisted_5, [
                    createBaseVNode("div", _hoisted_6, [
                        createBaseVNode("button", {
                            type: "button",
                            class: normalizeClass({ active: activeTab.value === 'tsr' }),
                            onClick: _cache[0] || (_cache[0] = ($event) => (activeTab.value = 'tsr'))
                        }, " 交通标牌 TSR ", 2),
                        createBaseVNode("button", {
                            type: "button",
                            class: normalizeClass({ active: activeTab.value === 'obj' }),
                            onClick: _cache[1] || (_cache[1] = ($event) => (activeTab.value = 'obj'))
                        }, " 目标障碍物 OBJ ", 2),
                        createBaseVNode("button", {
                            type: "button",
                            class: normalizeClass({ active: activeTab.value === 'gnd' }),
                            onClick: _cache[2] || (_cache[2] = ($event) => (activeTab.value = 'gnd'))
                        }, " 道路标线 GND ", 2)
                    ])
                ]),
                (assetDist.value?.ok)
                    ? (openBlock(), createElementBlock("section", _hoisted_7, [
                        _cache[27] || (_cache[27] = createBaseVNode("div", { class: "panel-head-row" }, [
                            createBaseVNode("h2", { style: { "margin": "0" } }, "资产分布"),
                            createBaseVNode("span", {
                                class: "muted",
                                style: { "font-size": "11px" }
                            }, "按当前库数据实时统计")
                        ], -1)),
                        (activeTab.value === 'tsr')
                            ? (openBlock(), createElementBlock("div", _hoisted_8, [
                                createBaseVNode("span", _hoisted_9, "TSR " + toDisplayString(assetDist.value.tsr.total) + " 个素材", 1),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(assetDist.value.tsr.shapes, (n, k) => {
                                    return (openBlock(), createElementBlock("span", {
                                        key: 'sh' + k,
                                        class: "tag-pill"
                                    }, toDisplayString(SHAPE_LABEL[k] || k) + " " + toDisplayString(n), 1));
                                }), 128)),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(assetDist.value.tsr.countries, (n, k) => {
                                    return withDirectives((openBlock(), createElementBlock("span", {
                                        key: 'cc' + k,
                                        class: "tag-pill"
                                    }, toDisplayString(k) + " " + toDisplayString(n), 1)), [
                                        [vShow, Number(n) >= 50]
                                    ]);
                                }), 128)),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(assetDist.value.lifecycle, (n, k) => {
                                    return (openBlock(), createElementBlock("span", {
                                        key: 'lc' + k,
                                        class: "tag-pill"
                                    }, toDisplayString(LIFECYCLE_LABEL[k] || k) + " " + toDisplayString(n), 1));
                                }), 128))
                            ]))
                            : (activeTab.value === 'obj')
                                ? (openBlock(), createElementBlock("div", _hoisted_10, [
                                    createBaseVNode("span", _hoisted_11, "OBJ " + toDisplayString(assetDist.value.obj.total) + " 个模型", 1),
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(assetDist.value.obj.motion, (n, k) => {
                                        return (openBlock(), createElementBlock("span", {
                                            key: 'm' + k,
                                            class: "tag-pill"
                                        }, toDisplayString(k === 'static' ? '静态' : '动态') + " " + toDisplayString(n), 1));
                                    }), 128)),
                                    createBaseVNode("span", _hoisted_12, "轮转 " + toDisplayString(assetDist.value.obj.wheel), 1),
                                    createBaseVNode("span", _hoisted_13, "步态 " + toDisplayString(assetDist.value.obj.gait), 1),
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(assetDist.value.obj.classes, (n, k) => {
                                        return (openBlock(), createElementBlock("span", {
                                            key: 'cls' + k,
                                            class: "tag-pill"
                                        }, toDisplayString(k) + " " + toDisplayString(n), 1));
                                    }), 128))
                                ]))
                                : (openBlock(), createElementBlock("div", _hoisted_14, [
                                    createBaseVNode("span", _hoisted_15, "GND " + toDisplayString(assetDist.value.gnd.total) + " 个标线素材", 1)
                                ]))
                    ]))
                    : createCommentVNode("v-if", true),
                createCommentVNode(" ==================== TSR 素材库 (§10.2 / §10.3) ==================== "),
                (activeTab.value === 'tsr')
                    ? (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                        createBaseVNode("div", _hoisted_16, [
                            createBaseVNode("div", _hoisted_17, [
                                _cache[28] || (_cache[28] = createBaseVNode("span", null, "覆盖国家 / 地区", -1)),
                                createBaseVNode("b", null, toDisplayString(unref(assetsStore).tsrCountries.length), 1)
                            ]),
                            createBaseVNode("div", _hoisted_18, [
                                _cache[29] || (_cache[29] = createBaseVNode("span", null, "全球标牌文件总数", -1)),
                                createBaseVNode("b", null, toDisplayString(unref(assetsStore).tsrTotalAssets.toLocaleString()), 1)
                            ]),
                            createBaseVNode("div", _hoisted_19, [
                                createBaseVNode("span", null, toDisplayString(activeCountry.value) + " 标牌类别数", 1),
                                createBaseVNode("b", null, toDisplayString(currentCountryObj.value?.class_count || tsrRawClasses.value.length), 1)
                            ]),
                            createBaseVNode("div", _hoisted_20, [
                                _cache[30] || (_cache[30] = createBaseVNode("span", null, "当前筛选命中", -1)),
                                createBaseVNode("b", null, toDisplayString(filteredTsr.value.length), 1)
                            ])
                        ]),
                        createBaseVNode("div", _hoisted_21, [
                            createBaseVNode("div", _hoisted_22, [
                                createBaseVNode("div", _hoisted_23, [
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(topCountries.value, (c) => {
                                        return (openBlock(), createElementBlock("button", {
                                            key: c.country,
                                            type: "button",
                                            class: normalizeClass({ active: activeCountry.value === c.country }),
                                            onClick: ($event) => (activeCountry.value = c.country)
                                        }, [
                                            createTextVNode(toDisplayString(c.country) + " ", 1),
                                            createBaseVNode("small", null, toDisplayString(c.class_count), 1)
                                        ], 10, _hoisted_24));
                                    }), 128))
                                ]),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[3] || (_cache[3] = ($event) => ((activeCountry).value = $event)),
                                    title: "切换全部国家/地区"
                                }, [
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(unref(assetsStore).tsrCountries, (c) => {
                                        return (openBlock(), createElementBlock("option", {
                                            key: c.country,
                                            value: c.country
                                        }, toDisplayString(c.country) + " (" + toDisplayString(c.class_count) + " 类 / " + toDisplayString(c.count) + " 张) ", 9, _hoisted_25));
                                    }), 128))
                                ], 512), [
                                    [vModelSelect, activeCountry.value]
                                ])
                            ]),
                            createBaseVNode("div", _hoisted_26, [
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[4] || (_cache[4] = ($event) => ((catFilter).value = $event))
                                }, [...(_cache[31] || (_cache[31] = [
                                        createStaticVNode("<option value=\"ALL\">全部功能分类</option><option value=\"限速标牌\">限速标牌</option><option value=\"禁令标牌\">禁令标牌</option><option value=\"警告标牌\">警告标牌</option><option value=\"指示标牌\">指示标牌</option><option value=\"通用标牌\">通用标牌</option>", 6)
                                    ]))], 512), [
                                    [vModelSelect, catFilter.value]
                                ]),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[5] || (_cache[5] = ($event) => ((shapeFilter).value = $event))
                                }, [...(_cache[32] || (_cache[32] = [
                                        createStaticVNode("<option value=\"ALL\">全部几何形状</option><option value=\"circle\">圆形</option><option value=\"triangle\">三角形</option><option value=\"rect\">矩形</option><option value=\"square\">方形</option><option value=\"octagon\">八角形</option>", 6)
                                    ]))], 512), [
                                    [vModelSelect, shapeFilter.value]
                                ]),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[6] || (_cache[6] = ($event) => ((lifecycleFilter).value = $event))
                                }, [
                                    _cache[33] || (_cache[33] = createBaseVNode("option", { value: "ALL" }, "全部质量分级", -1)),
                                    (openBlock(), createElementBlock(Fragment, null, renderList(lifecycleOptions, (lc) => {
                                        return createBaseVNode("option", {
                                            key: lc,
                                            value: lc
                                        }, toDisplayString(LIFECYCLE_LABEL[lc]), 9, _hoisted_27);
                                    }), 64))
                                ], 512), [
                                    [vModelSelect, lifecycleFilter.value]
                                ]),
                                createBaseVNode("div", _hoisted_28, [
                                    createVNode(_sfc_main$1, {
                                        name: "search",
                                        size: 14
                                    }),
                                    withDirectives(createBaseVNode("input", {
                                        "onUpdate:modelValue": _cache[7] || (_cache[7] = ($event) => ((tsrQuery).value = $event)),
                                        placeholder: "搜索标牌类别名…"
                                    }, null, 512), [
                                        [vModelText, tsrQuery.value]
                                    ])
                                ])
                            ])
                        ]),
                        (unref(assetsStore).tsrLoading && !pagedTsr.value.length)
                            ? (openBlock(), createElementBlock("div", _hoisted_29, "正在加载素材索引…"))
                            : (openBlock(), createElementBlock("div", _hoisted_30, [
                                (openBlock(true), createElementBlock(Fragment, null, renderList(pagedTsr.value, (item) => {
                                    return (openBlock(), createElementBlock("article", {
                                        key: item.class,
                                        class: "asset-card"
                                    }, [
                                        createBaseVNode("div", _hoisted_31, [
                                            createVNode(_sfc_main$2, {
                                                src: `/api/tsr/library/thumb?country=${encodeURIComponent(activeCountry.value)}&class=${encodeURIComponent(item.class)}`,
                                                label: item.class
                                            }, null, 8, ["src", "label"])
                                        ]),
                                        createBaseVNode("div", _hoisted_32, [
                                            createBaseVNode("strong", {
                                                title: item.class
                                            }, toDisplayString(item.class), 9, _hoisted_33),
                                            createBaseVNode("span", _hoisted_34, [
                                                createTextVNode(toDisplayString(activeCountry.value) + " · " + toDisplayString(unref(readableTsrCategory)(item.class)) + " ", 1),
                                                (item.count)
                                                    ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                                        createTextVNode(" · " + toDisplayString(item.count) + " 变体", 1)
                                                    ], 64))
                                                    : createCommentVNode("v-if", true)
                                            ]),
                                            createBaseVNode("div", _hoisted_35, [
                                                createBaseVNode("span", {
                                                    class: normalizeClass(["tag-pill", { verified: item.lifecycle === 'verified' || item.lifecycle === 'production' }])
                                                }, toDisplayString(LIFECYCLE_LABEL[item.lifecycle || "unrated"]), 3),
                                                (item.shape && item.shape !== 'unknown')
                                                    ? (openBlock(), createElementBlock("span", _hoisted_36, toDisplayString(SHAPE_LABEL[item.shape] || item.shape), 1))
                                                    : createCommentVNode("v-if", true)
                                            ]),
                                            createBaseVNode("div", _hoisted_37, [
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "btn sm secondary",
                                                    onClick: ($event) => (unref(router).push(`/workbench?module=tsr&country=${encodeURIComponent(activeCountry.value)}&pin=${encodeURIComponent(item.class)}`))
                                                }, " 使用素材 ", 8, _hoisted_38),
                                                createBaseVNode("div", {
                                                    style: { "position": "relative" },
                                                    onClick: _cache[8] || (_cache[8] = withModifiers(() => { }, ["stop"]))
                                                }, [
                                                    createBaseVNode("button", {
                                                        type: "button",
                                                        class: "icon-btn",
                                                        title: "生命周期评级与更多操作",
                                                        onClick: ($event) => (openCardMenu.value = openCardMenu.value === item.class ? '' : item.class)
                                                    }, [
                                                        createVNode(_sfc_main$1, {
                                                            name: "more",
                                                            size: 15
                                                        })
                                                    ], 8, _hoisted_39),
                                                    (openCardMenu.value === item.class)
                                                        ? (openBlock(), createElementBlock("div", _hoisted_40, [
                                                            (openBlock(), createElementBlock(Fragment, null, renderList(lifecycleOptions, (lc) => {
                                                                return createBaseVNode("button", {
                                                                    key: lc,
                                                                    type: "button",
                                                                    onClick: ($event) => (updateTsrLifecycle(item, lc))
                                                                }, " 设为：" + toDisplayString(LIFECYCLE_LABEL[lc]), 9, _hoisted_41);
                                                            }), 64)),
                                                            _cache[34] || (_cache[34] = createBaseVNode("div", { class: "menu-sep" }, null, -1)),
                                                            createBaseVNode("button", {
                                                                type: "button",
                                                                onClick: ($event) => { unref(ui).copyText(item.class, '标牌类别'); openCardMenu.value = ''; }
                                                            }, " 复制类别标识 ", 8, _hoisted_42)
                                                        ]))
                                                        : createCommentVNode("v-if", true)
                                                ])
                                            ])
                                        ])
                                    ]));
                                }), 128))
                            ])),
                        createBaseVNode("div", _hoisted_43, [
                            createBaseVNode("span", null, [
                                _cache[35] || (_cache[35] = createTextVNode(" 当前国家共 ", -1)),
                                createBaseVNode("b", null, toDisplayString(filteredTsr.value.length), 1),
                                createTextVNode(" 类匹配 · 第 " + toDisplayString(tsrPage.value) + " / " + toDisplayString(tsrPageCount.value) + " 页（分页渲染保障零卡顿） ", 1)
                            ]),
                            createBaseVNode("div", _hoisted_44, [
                                createBaseVNode("button", {
                                    type: "button",
                                    class: "btn sm ghost",
                                    disabled: tsrPage.value <= 1,
                                    onClick: _cache[9] || (_cache[9] = ($event) => (tsrPage.value--))
                                }, "上一页", 8, _hoisted_45),
                                createBaseVNode("button", {
                                    type: "button",
                                    class: "btn sm ghost",
                                    disabled: tsrPage.value >= tsrPageCount.value,
                                    onClick: _cache[10] || (_cache[10] = ($event) => (tsrPage.value++))
                                }, "下一页", 8, _hoisted_46)
                            ])
                        ])
                    ], 64))
                    : (activeTab.value === 'obj')
                        ? (openBlock(), createElementBlock(Fragment, { key: 2 }, [
                            createCommentVNode(" ==================== OBJ 三维模型库 (§10.1 / §10.2) ==================== "),
                            createBaseVNode("div", _hoisted_47, [
                                createBaseVNode("div", _hoisted_48, [
                                    _cache[36] || (_cache[36] = createBaseVNode("span", null, "三维类别分组", -1)),
                                    createBaseVNode("b", null, toDisplayString(unref(assetsStore).objGroups.length), 1)
                                ]),
                                createBaseVNode("div", _hoisted_49, [
                                    _cache[37] || (_cache[37] = createBaseVNode("span", null, "筛选命中模型", -1)),
                                    createBaseVNode("b", null, toDisplayString(filteredObjAssets.value.length), 1)
                                ]),
                                createBaseVNode("div", _hoisted_50, [
                                    _cache[38] || (_cache[38] = createBaseVNode("span", null, "动态目标组", -1)),
                                    createBaseVNode("b", null, toDisplayString(unref(assetsStore).objGroups.filter((g) => g.motion_group === "dynamic").length), 1)
                                ]),
                                createBaseVNode("div", _hoisted_51, [
                                    _cache[39] || (_cache[39] = createBaseVNode("span", null, "静态障碍物组", -1)),
                                    createBaseVNode("b", null, toDisplayString(unref(assetsStore).objGroups.filter((g) => g.motion_group === "static").length), 1)
                                ])
                            ]),
                            createBaseVNode("div", _hoisted_52, [
                                createBaseVNode("div", _hoisted_53, [
                                    createBaseVNode("div", _hoisted_54, [
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: motionFilter.value === 'ALL' }),
                                            onClick: _cache[11] || (_cache[11] = ($event) => (motionFilter.value = 'ALL'))
                                        }, " 全部类型 ", 2),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: motionFilter.value === 'dynamic' }),
                                            onClick: _cache[12] || (_cache[12] = ($event) => (motionFilter.value = 'dynamic'))
                                        }, " 动态目标 ", 2),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: motionFilter.value === 'static' }),
                                            onClick: _cache[13] || (_cache[13] = ($event) => (motionFilter.value = 'static'))
                                        }, " 静态障碍物 ", 2)
                                    ]),
                                    withDirectives(createBaseVNode("select", {
                                        "onUpdate:modelValue": _cache[14] || (_cache[14] = ($event) => ((selectedObjGroup).value = $event))
                                    }, [
                                        _cache[40] || (_cache[40] = createBaseVNode("option", { value: "ALL" }, "全部障碍物类别", -1)),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(filteredObjGroups.value, (g) => {
                                            return (openBlock(), createElementBlock("option", {
                                                key: g.key,
                                                value: g.key
                                            }, toDisplayString(unref(readableObjGroup)(g.key)) + " (" + toDisplayString(g.n) + ") ", 9, _hoisted_55));
                                        }), 128))
                                    ], 512), [
                                        [vModelSelect, selectedObjGroup.value]
                                    ])
                                ]),
                                createBaseVNode("div", _hoisted_56, [
                                    withDirectives(createBaseVNode("select", {
                                        "onUpdate:modelValue": _cache[15] || (_cache[15] = ($event) => ((capFilter).value = $event))
                                    }, [...(_cache[41] || (_cache[41] = [
                                            createBaseVNode("option", { value: "ALL" }, "全部运动能力", -1),
                                            createBaseVNode("option", { value: "wheel" }, "支持车轮转动", -1),
                                            createBaseVNode("option", { value: "gait" }, "支持骨骼步态", -1),
                                            createBaseVNode("option", { value: "fixed" }, "真人扫描固定姿态", -1)
                                        ]))], 512), [
                                        [vModelSelect, capFilter.value]
                                    ]),
                                    createBaseVNode("div", _hoisted_57, [
                                        createVNode(_sfc_main$1, {
                                            name: "search",
                                            size: 14
                                        }),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[16] || (_cache[16] = ($event) => ((objQuery).value = $event)),
                                            placeholder: "搜索模型名称 / UID…"
                                        }, null, 512), [
                                            [vModelText, objQuery.value]
                                        ])
                                    ])
                                ])
                            ]),
                            (unref(assetsStore).objLoading)
                                ? (openBlock(), createElementBlock("div", _hoisted_58, "正在加载三维模型库…"))
                                : (openBlock(), createElementBlock("div", _hoisted_59, [
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(pagedObj.value, (a) => {
                                        return (openBlock(), createElementBlock("article", {
                                            key: a.uid,
                                            class: "asset-card"
                                        }, [
                                            createBaseVNode("div", _hoisted_60, [
                                                createVNode(_sfc_main$2, {
                                                    src: objThumb(a),
                                                    label: a.display_name || a.uid
                                                }, null, 8, ["src", "label"])
                                            ]),
                                            createBaseVNode("div", _hoisted_61, [
                                                createBaseVNode("strong", {
                                                    title: a.display_name || a.uid
                                                }, toDisplayString(a.display_name || a.groupLabel), 9, _hoisted_62),
                                                createBaseVNode("span", _hoisted_63, toDisplayString(a.groupLabel) + " · " + toDisplayString(a.motion_group === "static" ? "静态固定" : "动态障碍物"), 1),
                                                (a.lwh)
                                                    ? (openBlock(), createElementBlock("span", _hoisted_64, toDisplayString(a.lwh.map((v) => Number(v).toFixed(2)).join(" × ")) + " m ", 1))
                                                    : createCommentVNode("v-if", true),
                                                createBaseVNode("div", _hoisted_65, [
                                                    (a.wheel_count)
                                                        ? (openBlock(), createElementBlock("span", _hoisted_66, "轮组可转 (" + toDisplayString(a.wheel_count) + ")", 1))
                                                        : createCommentVNode("v-if", true),
                                                    (a.pose_cycle)
                                                        ? (openBlock(), createElementBlock("span", _hoisted_67, "支持步态"))
                                                        : createCommentVNode("v-if", true),
                                                    (a.fixed_pose)
                                                        ? (openBlock(), createElementBlock("span", _hoisted_68, "固定姿态"))
                                                        : createCommentVNode("v-if", true),
                                                    (a.motion_group === 'static')
                                                        ? (openBlock(), createElementBlock("span", _hoisted_69, "世界坐标固定"))
                                                        : createCommentVNode("v-if", true),
                                                    createBaseVNode("span", _hoisted_70, toDisplayString(LIFECYCLE_LABEL[a.lifecycle || "unrated"]), 1)
                                                ]),
                                                createBaseVNode("div", _hoisted_71, [
                                                    createBaseVNode("button", {
                                                        type: "button",
                                                        class: "btn sm secondary",
                                                        onClick: ($event) => (unref(router).push(`/workbench?module=obj&uid=${encodeURIComponent(a.uid)}`))
                                                    }, " 使用素材 ", 8, _hoisted_72),
                                                    createBaseVNode("div", {
                                                        style: { "position": "relative" },
                                                        onClick: _cache[17] || (_cache[17] = withModifiers(() => { }, ["stop"]))
                                                    }, [
                                                        createBaseVNode("button", {
                                                            type: "button",
                                                            class: "icon-btn",
                                                            title: "管理操作",
                                                            onClick: ($event) => (openCardMenu.value = openCardMenu.value === a.uid ? '' : a.uid)
                                                        }, [
                                                            createVNode(_sfc_main$1, {
                                                                name: "more",
                                                                size: 15
                                                            })
                                                        ], 8, _hoisted_73),
                                                        (openCardMenu.value === a.uid)
                                                            ? (openBlock(), createElementBlock("div", _hoisted_74, [
                                                                createVNode(_component_router_link, {
                                                                    to: `/studio?uid=${encodeURIComponent(a.uid)}`
                                                                }, {
                                                                    default: withCtx(() => [...(_cache[42] || (_cache[42] = [
                                                                            createTextVNode("在素材工坊中校正", -1)
                                                                        ]))]),
                                                                    _: 1
                                                                }, 8, ["to"]),
                                                                _cache[43] || (_cache[43] = createBaseVNode("div", { class: "menu-sep" }, null, -1)),
                                                                (openBlock(), createElementBlock(Fragment, null, renderList(['corrected', 'verified', 'production', 'disabled'], (lc) => {
                                                                    return createBaseVNode("button", {
                                                                        key: lc,
                                                                        type: "button",
                                                                        onClick: ($event) => (updateObjLifecycle(a, lc))
                                                                    }, " 设为：" + toDisplayString(LIFECYCLE_LABEL[lc]), 9, _hoisted_75);
                                                                }), 64)),
                                                                _cache[44] || (_cache[44] = createBaseVNode("div", { class: "menu-sep" }, null, -1)),
                                                                createBaseVNode("button", {
                                                                    type: "button",
                                                                    onClick: ($event) => { unref(ui).copyText(a.uid, '模型 UID'); openCardMenu.value = ''; }
                                                                }, " 复制 UID (" + toDisplayString(a.uid.slice(0, 10)) + ") ", 9, _hoisted_76)
                                                            ]))
                                                            : createCommentVNode("v-if", true)
                                                    ])
                                                ])
                                            ])
                                        ]));
                                    }), 128))
                                ])),
                            createBaseVNode("div", _hoisted_77, [
                                createBaseVNode("span", null, [
                                    _cache[45] || (_cache[45] = createTextVNode("共 ", -1)),
                                    createBaseVNode("b", null, toDisplayString(filteredObjAssets.value.length), 1),
                                    createTextVNode(" 个三维模型 · 第 " + toDisplayString(objPage.value) + " / " + toDisplayString(objPageCount.value) + " 页", 1)
                                ]),
                                createBaseVNode("div", _hoisted_78, [
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm ghost",
                                        disabled: objPage.value <= 1,
                                        onClick: _cache[18] || (_cache[18] = ($event) => (objPage.value--))
                                    }, "上一页", 8, _hoisted_79),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm ghost",
                                        disabled: objPage.value >= objPageCount.value,
                                        onClick: _cache[19] || (_cache[19] = ($event) => (objPage.value++))
                                    }, "下一页", 8, _hoisted_80)
                                ])
                            ])
                        ], 64))
                        : (openBlock(), createElementBlock(Fragment, { key: 3 }, [
                            createCommentVNode(" ==================== GND 道路标线库 (§10.2) ==================== "),
                            createBaseVNode("div", _hoisted_81, [
                                createBaseVNode("div", _hoisted_82, [
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: normalizeClass({ active: gndColorFilter.value === 'ALL' }),
                                        onClick: _cache[20] || (_cache[20] = ($event) => (gndColorFilter.value = 'ALL'))
                                    }, " 全部颜色 ", 2),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: normalizeClass({ active: gndColorFilter.value === '白色' }),
                                        onClick: _cache[21] || (_cache[21] = ($event) => (gndColorFilter.value = '白色'))
                                    }, " 白色标线 ", 2),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: normalizeClass({ active: gndColorFilter.value === '黄色' }),
                                        onClick: _cache[22] || (_cache[22] = ($event) => (gndColorFilter.value = '黄色'))
                                    }, " 黄色标线 ", 2)
                                ]),
                                createBaseVNode("div", _hoisted_83, [
                                    withDirectives(createBaseVNode("select", {
                                        "onUpdate:modelValue": _cache[23] || (_cache[23] = ($event) => ((gndPatternFilter).value = $event))
                                    }, [...(_cache[46] || (_cache[46] = [
                                            createBaseVNode("option", { value: "ALL" }, "全部线型", -1),
                                            createBaseVNode("option", { value: "实线" }, "实线", -1),
                                            createBaseVNode("option", { value: "虚线" }, "虚线", -1)
                                        ]))], 512), [
                                        [vModelSelect, gndPatternFilter.value]
                                    ])
                                ])
                            ]),
                            createBaseVNode("div", _hoisted_84, [
                                (openBlock(true), createElementBlock(Fragment, null, renderList(filteredGnd.value, (m) => {
                                    return (openBlock(), createElementBlock("article", {
                                        key: m.key,
                                        class: "asset-card"
                                    }, [
                                        createBaseVNode("div", _hoisted_85, [
                                            createVNode(_sfc_main$2, {
                                                src: m.thumb,
                                                label: m.label_zh
                                            }, null, 8, ["src", "label"])
                                        ]),
                                        createBaseVNode("div", _hoisted_86, [
                                            createBaseVNode("strong", null, toDisplayString(m.label_zh), 1),
                                            createBaseVNode("span", _hoisted_87, toDisplayString(m.key), 1),
                                            createBaseVNode("div", _hoisted_88, [
                                                createBaseVNode("span", _hoisted_89, toDisplayString(m.color), 1),
                                                createBaseVNode("span", _hoisted_90, toDisplayString(m.pattern), 1),
                                                createBaseVNode("span", {
                                                    class: normalizeClass(["tag-pill", { verified: m.supported_clip }])
                                                }, toDisplayString(m.supported_clip ? "生产可用" : "规划中"), 3)
                                            ]),
                                            createBaseVNode("div", _hoisted_91, [
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "btn sm secondary",
                                                    disabled: !m.supported_clip,
                                                    onClick: ($event) => (unref(router).push(`/workbench?module=gnd&mat=${encodeURIComponent(m.key)}`))
                                                }, " 使用素材 ", 8, _hoisted_92)
                                            ])
                                        ])
                                    ]));
                                }), 128))
                            ])
                        ], 64))
            ]));
        };
    }
});

export { _sfc_main as default };
