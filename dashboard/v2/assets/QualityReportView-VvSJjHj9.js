import { d as defineComponent, o as onMounted, c as createElementBlock, e as createBaseVNode, f as createTextVNode, t as toDisplayString, F as Fragment, b as createCommentVNode, g as createVNode, l as withCtx, n as normalizeClass, r as renderList, h as withDirectives, k as vModelCheckbox, J as createBlock, s as computed, q as ref, C as resolveComponent, y as useRoute, z as openBlock, _ as _sfc_main$1, A as normalizeStyle } from './index-CD_AICTz.js';

const _hoisted_1 = { class: "page" };
const _hoisted_2 = { class: "page-head" };
const _hoisted_3 = { class: "sub mono" };
const _hoisted_4 = { class: "head-actions" };
const _hoisted_5 = {
    key: 0,
    class: "panel muted"
};
const _hoisted_6 = {
    key: 1,
    class: "alert-box danger"
};
const _hoisted_7 = { class: "stat-row cols-5" };
const _hoisted_8 = { class: "stat-card" };
const _hoisted_9 = { class: "stat-card" };
const _hoisted_10 = { class: "stat-card" };
const _hoisted_11 = { class: "stat-card" };
const _hoisted_12 = {
    class: "qr-grid",
    style: { "margin-bottom": "14px" }
};
const _hoisted_13 = { class: "panel" };
const _hoisted_14 = {
    class: "kv-grid",
    style: { "grid-template-columns": "repeat(3, minmax(0, 1fr))" }
};
const _hoisted_15 = { class: "kv-item" };
const _hoisted_16 = {
    class: "mono",
    style: { "font-size": "20px", "color": "var(--primary)" }
};
const _hoisted_17 = { class: "kv-item" };
const _hoisted_18 = {
    class: "mono",
    style: { "font-size": "20px", "color": "var(--success)" }
};
const _hoisted_19 = { class: "kv-item" };
const _hoisted_20 = {
    class: "mono",
    style: { "font-size": "20px" }
};
const _hoisted_21 = {
    class: "kv-grid",
    style: { "margin-top": "14px", "padding-top": "12px", "border-top": "1px solid var(--border-subtle)" }
};
const _hoisted_22 = { class: "kv-item" };
const _hoisted_23 = { class: "mono" };
const _hoisted_24 = { class: "kv-item" };
const _hoisted_25 = ["title"];
const _hoisted_26 = { class: "panel" };
const _hoisted_27 = { class: "panel-head-row" };
const _hoisted_28 = ["disabled"];
const _hoisted_29 = { class: "kv-grid" };
const _hoisted_30 = { class: "mono" };
const _hoisted_31 = {
    key: 0,
    class: "kv-item"
};
const _hoisted_32 = { class: "kv-item" };
const _hoisted_33 = {
    class: "mono",
    style: { "color": "var(--success)" }
};
const _hoisted_34 = { class: "kv-item" };
const _hoisted_35 = {
    class: "mono",
    style: { "color": "var(--danger)" }
};
const _hoisted_36 = {
    key: 0,
    class: "panel",
    style: { "margin-bottom": "14px" }
};
const _hoisted_37 = { class: "panel-head-row" };
const _hoisted_38 = { style: { "display": "flex", "align-items": "center", "gap": "10px", "flex-wrap": "wrap" } };
const _hoisted_39 = { style: { "font-size": "12px", "color": "var(--muted)", "display": "inline-flex", "align-items": "center", "gap": "4px" } };
const _hoisted_40 = {
    class: "quota-table-wrap",
    style: { "max-height": "300px" }
};
const _hoisted_41 = { class: "quota-table" };
const _hoisted_42 = {
    key: 0,
    class: "mono muted",
    style: { "margin-left": "8px" }
};
const _hoisted_43 = { class: "mono" };
const _hoisted_44 = { class: "mono" };
const _hoisted_45 = { class: "inline-progress" };
const _hoisted_46 = { class: "panel" };
const _hoisted_47 = { class: "panel-head-row" };
const _hoisted_48 = { class: "seg-mini" };
const _hoisted_49 = {
    key: 0,
    class: "muted",
    style: { "padding": "16px 0" }
};
const _hoisted_50 = {
    key: 1,
    class: "quota-table"
};
const _hoisted_51 = { class: "mono" };
const _sfc_main = defineComponent({
    __name: 'QualityReportView',
    setup(__props) {
        const route = useRoute();
        const job = computed(() => String(route.params.job || ""));
        const detail = ref({});
        const reviews = ref({});
        const counts = ref({ approved: 0, issue: 0, pending: 0 });
        const loading = ref(true);
        const error = ref("");
        const onlyShortfall = ref(false);
        const reviewFilter = ref("ALL");
        const quotaCompletionRate = computed(() => {
            const plan = Number(detail.value.targets_planned || 0);
            const actual = Number(detail.value.targets_actual || 0);
            if (!plan)
                return detail.value.complete ? 1 : null;
            return Math.min(1, actual / plan);
        });
        const replacementRate = computed(() => {
            const ok = Number(detail.value.ok || detail.value.n || 0);
            const total = Number(detail.value.total || detail.value.frames || 0);
            if (!total || !ok)
                return null;
            return Math.min(1, ok / total);
        });
        const quotaBreakdownRows = computed(() => {
            if (Array.isArray(detail.value.quota_breakdown) && detail.value.quota_breakdown.length) {
                const list = detail.value.quota_breakdown;
                return onlyShortfall.value ? list.filter((r) => r.gap > 0) : list;
            }
            const byClass = detail.value.by_class || {};
            const shortfall = detail.value.quota_shortfall || {};
            const keys = Array.from(new Set([...Object.keys(byClass), ...Object.keys(shortfall)]));
            const rows = keys.map((k) => {
                const actual = Number(byClass[k] || 0);
                const gap = Number(shortfall[k] || 0);
                return { class: k, label_zh: k, planned: actual + gap, actual, gap };
            });
            return onlyShortfall.value ? rows.filter((r) => r.gap > 0) : rows;
        });
        const filteredReviews = computed(() => {
            return Object.entries(reviews.value)
                .map(([stem, r]) => ({ ...r, stem }))
                .filter((r) => (reviewFilter.value === "ALL" ? true : r.status === reviewFilter.value))
                .sort((a, b) => (b.updated || 0) - (a.updated || 0));
        });
        function pct(v) {
            return v == null ? "—" : `${(Number(v) * 100).toFixed(1)}%`;
        }
        function xmlStateLabel(k) {
            return {
                source_matched: "原始 XML 完整匹配",
                partial_source: "部分目标匹配",
                synthetic_only: "缺少原始 XML（仅预标注）",
            }[k] || k;
        }
        function stateCn(s) {
            return {
                done: "已完成",
                running: "运行中",
                failed: "失败",
                queued: "排队中",
                satisfied: "配额已满足",
                unmet: "存在缺额",
                none: "无配额约束",
                passed: "质检通过",
                pending_review: "预标注待复核",
                unchecked: "未检查",
                complete: "完整匹配",
                partial: "部分匹配",
                prelabel_only: "仅预标注",
                unknown: "未知",
                not_exported: "未导出",
            }[s || ""] || s || "未知";
        }
        function exportIssues() {
            const rows = Object.values(reviews.value)
                .filter((r) => r.status === "issue" || r.status === "pending")
                .map((r) => ({
                job: job.value,
                stem: r.stem,
                status: r.status,
                issues: r.issues,
                note: r.note,
                updated: r.updated,
            }));
            const blob = new Blob([JSON.stringify(rows, null, 2)], { type: "application/json" });
            const a = document.createElement("a");
            a.href = URL.createObjectURL(blob);
            a.download = `${job.value}_quality_issues.json`;
            a.click();
            setTimeout(() => URL.revokeObjectURL(a.href), 1000);
        }
        onMounted(async () => {
            try {
                const [dr, rr] = await Promise.all([
                    fetch(`/api/tsr/job_detail?job=${encodeURIComponent(job.value)}`, { cache: "no-store" }),
                    fetch(`/api/task_review?job=${encodeURIComponent(job.value)}`, { cache: "no-store" }),
                ]);
                if (!dr.ok)
                    throw new Error("任务详情不可读或尚未生成报告");
                detail.value = await dr.json();
                if (rr.ok) {
                    const rd = await rr.json();
                    reviews.value = rd.reviews || {};
                    counts.value = rd.counts || { approved: 0, issue: 0, pending: 0 };
                }
            }
            catch (e) {
                error.value = String(e.message || e);
            }
            finally {
                loading.value = false;
            }
        });
        return (_ctx, _cache) => {
            const _component_router_link = resolveComponent("router-link");
            return (openBlock(), createElementBlock("div", _hoisted_1, [
                createBaseVNode("div", _hoisted_2, [
                    createBaseVNode("div", null, [
                        _cache[4] || (_cache[4] = createBaseVNode("h1", null, "数据质量报告", -1)),
                        createBaseVNode("p", _hoisted_3, [
                            createTextVNode(toDisplayString(job.value), 1),
                            (detail.value.dataset)
                                ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                    createTextVNode(" · " + toDisplayString(detail.value.dataset), 1)
                                ], 64))
                                : createCommentVNode("v-if", true)
                        ])
                    ]),
                    createBaseVNode("div", _hoisted_4, [
                        createVNode(_component_router_link, {
                            class: "btn ghost",
                            to: "/tasks"
                        }, {
                            default: withCtx(() => [...(_cache[5] || (_cache[5] = [
                                    createTextVNode("← 返回任务中心", -1)
                                ]))]),
                            _: 1
                        }),
                        createVNode(_component_router_link, {
                            class: "btn secondary",
                            to: `/results/${encodeURIComponent(job.value)}`
                        }, {
                            default: withCtx(() => [...(_cache[6] || (_cache[6] = [
                                    createTextVNode(" 打开结果与复核查看器 ", -1)
                                ]))]),
                            _: 1
                        }, 8, ["to"]),
                        createVNode(_component_router_link, {
                            class: "btn",
                            to: `/delivery?job=${encodeURIComponent(job.value)}`
                        }, {
                            default: withCtx(() => [...(_cache[7] || (_cache[7] = [
                                    createTextVNode(" 按条件交付导出 ", -1)
                                ]))]),
                            _: 1
                        }, 8, ["to"])
                    ])
                ]),
                (loading.value)
                    ? (openBlock(), createElementBlock("div", _hoisted_5, "正在汇总数据质量报告…"))
                    : (error.value)
                        ? (openBlock(), createElementBlock("div", _hoisted_6, [
                            createVNode(_sfc_main$1, {
                                name: "alert",
                                size: 16
                            }),
                            createBaseVNode("span", null, toDisplayString(error.value), 1)
                        ]))
                        : (openBlock(), createElementBlock(Fragment, { key: 2 }, [
                            createCommentVNode(" 五个独立生产与交付维度 (§8.1) "),
                            createBaseVNode("div", _hoisted_7, [
                                createBaseVNode("div", _hoisted_8, [
                                    _cache[8] || (_cache[8] = createBaseVNode("span", null, "1. 运行状态", -1)),
                                    createBaseVNode("div", null, [
                                        createBaseVNode("span", {
                                            class: normalizeClass(["badge", detail.value.statuses?.run || 'done'])
                                        }, toDisplayString(stateCn(detail.value.statuses?.run || "done")), 3)
                                    ]),
                                    createBaseVNode("small", null, "生成图片 " + toDisplayString(detail.value.n ?? detail.value.frames ?? "—") + " 张", 1)
                                ]),
                                createBaseVNode("div", _hoisted_9, [
                                    _cache[9] || (_cache[9] = createBaseVNode("span", null, "2. 配额状态", -1)),
                                    createBaseVNode("div", null, [
                                        createBaseVNode("span", {
                                            class: normalizeClass(["badge", detail.value.statuses?.quota || 'neutral'])
                                        }, toDisplayString(stateCn(detail.value.statuses?.quota)), 3)
                                    ]),
                                    createBaseVNode("small", null, [
                                        createTextVNode(" 产出 " + toDisplayString(detail.value.targets_actual ?? detail.value.targets ?? "—") + " ", 1),
                                        (detail.value.targets_planned)
                                            ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                                createTextVNode(" / " + toDisplayString(detail.value.targets_planned), 1)
                                            ], 64))
                                            : createCommentVNode("v-if", true)
                                    ])
                                ]),
                                createBaseVNode("div", _hoisted_10, [
                                    _cache[10] || (_cache[10] = createBaseVNode("span", null, "3. 质量状态", -1)),
                                    createBaseVNode("div", null, [
                                        createBaseVNode("span", {
                                            class: normalizeClass(["badge", detail.value.statuses?.quality || 'neutral'])
                                        }, toDisplayString(stateCn(detail.value.statuses?.quality)), 3)
                                    ]),
                                    createBaseVNode("small", null, "自动质检 " + toDisplayString(pct(detail.value.auto_qc_rate)), 1)
                                ]),
                                createBaseVNode("div", _hoisted_11, [
                                    _cache[11] || (_cache[11] = createBaseVNode("span", null, "4. 标注状态", -1)),
                                    createBaseVNode("div", null, [
                                        createBaseVNode("span", {
                                            class: normalizeClass(["badge", detail.value.statuses?.annotation || 'neutral'])
                                        }, toDisplayString(stateCn(detail.value.statuses?.annotation)), 3)
                                    ]),
                                    _cache[12] || (_cache[12] = createBaseVNode("small", null, "区分完整 XML 与预标注", -1))
                                ]),
                                createBaseVNode("div", {
                                    class: normalizeClass(["stat-card", detail.value.training_eligible ? 'green' : 'warn'])
                                }, [
                                    _cache[13] || (_cache[13] = createBaseVNode("span", null, "5. 正式训练资格", -1)),
                                    createBaseVNode("b", null, toDisplayString(detail.value.training_eligible ? "准入通过" : "训练受限"), 1),
                                    createBaseVNode("small", null, toDisplayString(detail.value.training_eligible ? "可导出正式训练包" : "仅允许预览包 / 预标注送标"), 1)
                                ], 2)
                            ]),
                            createCommentVNode(" 三大质检统计口径拆解 (§8.3) "),
                            createBaseVNode("div", _hoisted_12, [
                                createBaseVNode("section", _hoisted_13, [
                                    _cache[22] || (_cache[22] = createBaseVNode("h2", null, "核心质检统计口径（防高拒绝率虚高）", -1)),
                                    createBaseVNode("div", _hoisted_14, [
                                        createBaseVNode("div", _hoisted_15, [
                                            _cache[14] || (_cache[14] = createBaseVNode("span", null, "配额完成率", -1)),
                                            createBaseVNode("b", _hoisted_16, toDisplayString(pct(quotaCompletionRate.value)), 1),
                                            _cache[15] || (_cache[15] = createBaseVNode("span", { class: "muted" }, "有效产出 ÷ 指定目标总数", -1))
                                        ]),
                                        createBaseVNode("div", _hoisted_17, [
                                            _cache[16] || (_cache[16] = createBaseVNode("span", null, "自动质检通过率", -1)),
                                            createBaseVNode("b", _hoisted_18, toDisplayString(pct(detail.value.auto_qc_rate)), 1),
                                            _cache[17] || (_cache[17] = createBaseVNode("span", { class: "muted" }, "质检通过数 ÷ 参与质检总数", -1))
                                        ]),
                                        createBaseVNode("div", _hoisted_19, [
                                            _cache[18] || (_cache[18] = createBaseVNode("span", null, "底图采纳 / 替换率", -1)),
                                            createBaseVNode("b", _hoisted_20, toDisplayString(pct(replacementRate.value)), 1),
                                            _cache[19] || (_cache[19] = createBaseVNode("span", { class: "muted" }, "有效合成帧 ÷ 扫描总帧数", -1))
                                        ])
                                    ]),
                                    createBaseVNode("div", _hoisted_21, [
                                        createBaseVNode("div", _hoisted_22, [
                                            _cache[20] || (_cache[20] = createBaseVNode("span", null, "算法 / 渲染版本", -1)),
                                            createBaseVNode("b", _hoisted_23, toDisplayString(detail.value.version || detail.value.renderer || "未记录"), 1)
                                        ]),
                                        createBaseVNode("div", _hoisted_24, [
                                            _cache[21] || (_cache[21] = createBaseVNode("span", null, "源数据路径", -1)),
                                            createBaseVNode("b", {
                                                class: "mono truncate",
                                                title: detail.value.source_root || detail.value.source_path
                                            }, toDisplayString(detail.value.source_root || detail.value.source_path || "—"), 9, _hoisted_25)
                                        ])
                                    ])
                                ]),
                                createCommentVNode(" XML 标注匹配与人工复核统计 (§8.2) "),
                                createBaseVNode("section", _hoisted_26, [
                                    createBaseVNode("div", _hoisted_27, [
                                        _cache[23] || (_cache[23] = createBaseVNode("h2", null, "XML 标注完整性与人工复核", -1)),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: "btn sm ghost",
                                            disabled: !Object.keys(reviews.value).length,
                                            onClick: exportIssues
                                        }, " 导出异常清单 JSON ", 8, _hoisted_28)
                                    ]),
                                    createBaseVNode("div", _hoisted_29, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(detail.value.xml_status || {}, (v, k) => {
                                            return (openBlock(), createElementBlock("div", {
                                                key: k,
                                                class: "kv-item"
                                            }, [
                                                createBaseVNode("span", null, toDisplayString(xmlStateLabel(String(k))), 1),
                                                createBaseVNode("b", _hoisted_30, toDisplayString(v) + " 帧", 1)
                                            ]));
                                        }), 128)),
                                        (!detail.value.xml_status || !Object.keys(detail.value.xml_status).length)
                                            ? (openBlock(), createElementBlock("div", _hoisted_31, [...(_cache[24] || (_cache[24] = [
                                                    createBaseVNode("span", null, "XML 统计", -1),
                                                    createBaseVNode("b", null, "当前任务未包含 XML 对照统计", -1)
                                                ]))]))
                                            : createCommentVNode("v-if", true),
                                        createBaseVNode("div", _hoisted_32, [
                                            _cache[25] || (_cache[25] = createBaseVNode("span", null, "人工复核 · 通过", -1)),
                                            createBaseVNode("b", _hoisted_33, toDisplayString(counts.value.approved) + " 帧", 1)
                                        ]),
                                        createBaseVNode("div", _hoisted_34, [
                                            _cache[26] || (_cache[26] = createBaseVNode("span", null, "人工复核 · 存在问题 / 待复核", -1)),
                                            createBaseVNode("b", _hoisted_35, toDisplayString(counts.value.issue) + " 问题 / " + toDisplayString(counts.value.pending) + " 待查", 1)
                                        ])
                                    ])
                                ])
                            ]),
                            createCommentVNode(" 类别分布与缺额补齐明细 (§3.2 / §8.2) "),
                            (quotaBreakdownRows.value.length || detail.value.quota_gap)
                                ? (openBlock(), createElementBlock("section", _hoisted_36, [
                                    createBaseVNode("div", _hoisted_37, [
                                        createBaseVNode("h2", null, "类别分布与配额缺额明细（共 " + toDisplayString(quotaBreakdownRows.value.length) + " 类）", 1),
                                        createBaseVNode("div", _hoisted_38, [
                                            createBaseVNode("label", _hoisted_39, [
                                                withDirectives(createBaseVNode("input", {
                                                    "onUpdate:modelValue": _cache[0] || (_cache[0] = ($event) => ((onlyShortfall).value = $event)),
                                                    type: "checkbox"
                                                }, null, 512), [
                                                    [vModelCheckbox, onlyShortfall.value]
                                                ]),
                                                _cache[27] || (_cache[27] = createTextVNode(" 仅看存在缺额类别 ", -1))
                                            ]),
                                            (detail.value.quota_gap > 0)
                                                ? (openBlock(), createBlock(_component_router_link, {
                                                    key: 0,
                                                    class: "btn sm secondary",
                                                    to: `/workbench?parent=${encodeURIComponent(job.value)}`
                                                }, {
                                                    default: withCtx(() => [
                                                        createTextVNode(" 仅补齐缺额 (差 " + toDisplayString(detail.value.quota_gap) + ") ", 1)
                                                    ]),
                                                    _: 1
                                                }, 8, ["to"]))
                                                : createCommentVNode("v-if", true),
                                            createVNode(_component_router_link, {
                                                class: "btn sm ghost",
                                                to: `/workbench?parent=${encodeURIComponent(job.value)}`
                                            }, {
                                                default: withCtx(() => [...(_cache[28] || (_cache[28] = [
                                                        createTextVNode(" 更换底图继续生成 ", -1)
                                                    ]))]),
                                                _: 1
                                            }, 8, ["to"])
                                        ])
                                    ]),
                                    createBaseVNode("div", _hoisted_40, [
                                        createBaseVNode("table", _hoisted_41, [
                                            _cache[29] || (_cache[29] = createBaseVNode("thead", null, [
                                                createBaseVNode("tr", null, [
                                                    createBaseVNode("th", null, "类别名称"),
                                                    createBaseVNode("th", { style: { "width": "110px" } }, "目标配额"),
                                                    createBaseVNode("th", { style: { "width": "110px" } }, "实际产出"),
                                                    createBaseVNode("th", { style: { "width": "110px" } }, "缺额"),
                                                    createBaseVNode("th", { style: { "width": "200px" } }, "达成进度")
                                                ])
                                            ], -1)),
                                            createBaseVNode("tbody", null, [
                                                (openBlock(true), createElementBlock(Fragment, null, renderList(quotaBreakdownRows.value, (r) => {
                                                    return (openBlock(), createElementBlock("tr", {
                                                        key: r.class
                                                    }, [
                                                        createBaseVNode("td", null, [
                                                            createBaseVNode("strong", null, toDisplayString(r.label_zh), 1),
                                                            (r.label_zh !== r.class)
                                                                ? (openBlock(), createElementBlock("span", _hoisted_42, toDisplayString(r.class), 1))
                                                                : createCommentVNode("v-if", true)
                                                        ]),
                                                        createBaseVNode("td", _hoisted_43, toDisplayString(r.planned || "—"), 1),
                                                        createBaseVNode("td", _hoisted_44, toDisplayString(r.actual), 1),
                                                        createBaseVNode("td", {
                                                            class: "mono",
                                                            style: normalizeStyle({ color: r.gap > 0 ? 'var(--warn)' : 'var(--success)' })
                                                        }, toDisplayString(r.gap > 0 ? `-${r.gap}` : "0"), 5),
                                                        createBaseVNode("td", null, [
                                                            createBaseVNode("div", _hoisted_45, [
                                                                createBaseVNode("div", {
                                                                    class: normalizeClass(["progress-track", r.gap > 0 ? 'warn' : 'done'])
                                                                }, [
                                                                    createBaseVNode("i", {
                                                                        style: normalizeStyle({ width: (r.planned ? Math.min(100, Math.round((r.actual / r.planned) * 100)) : 100) + '%' })
                                                                    }, null, 4)
                                                                ], 2)
                                                            ])
                                                        ])
                                                    ]));
                                                }), 128))
                                            ])
                                        ])
                                    ])
                                ]))
                                : createCommentVNode("v-if", true),
                            createCommentVNode(" 人工复核与异常样本记录表 "),
                            createBaseVNode("section", _hoisted_46, [
                                createBaseVNode("div", _hoisted_47, [
                                    createBaseVNode("h2", null, "人工复核样本记录 (" + toDisplayString(filteredReviews.value.length) + ")", 1),
                                    createBaseVNode("div", _hoisted_48, [
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: reviewFilter.value === 'ALL' }),
                                            onClick: _cache[1] || (_cache[1] = ($event) => (reviewFilter.value = 'ALL'))
                                        }, " 全部 ", 2),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: reviewFilter.value === 'issue' }),
                                            onClick: _cache[2] || (_cache[2] = ($event) => (reviewFilter.value = 'issue'))
                                        }, " 存在问题 (" + toDisplayString(counts.value.issue) + ") ", 3),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: reviewFilter.value === 'pending' }),
                                            onClick: _cache[3] || (_cache[3] = ($event) => (reviewFilter.value = 'pending'))
                                        }, " 待复核 (" + toDisplayString(counts.value.pending) + ") ", 3)
                                    ])
                                ]),
                                (!filteredReviews.value.length)
                                    ? (openBlock(), createElementBlock("div", _hoisted_49, " 暂无符合筛选条件的人工复核记录。可在结果查看器中按快捷键 `1 / 2 / 3` 快速标记帧状态。 "))
                                    : (openBlock(), createElementBlock("table", _hoisted_50, [
                                        _cache[31] || (_cache[31] = createBaseVNode("thead", null, [
                                            createBaseVNode("tr", null, [
                                                createBaseVNode("th", null, "帧标识 (stem)"),
                                                createBaseVNode("th", { style: { "width": "110px" } }, "复核结论"),
                                                createBaseVNode("th", null, "问题标签"),
                                                createBaseVNode("th", null, "备注"),
                                                createBaseVNode("th", { style: { "width": "100px" } }, "操作")
                                            ])
                                        ], -1)),
                                        createBaseVNode("tbody", null, [
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(filteredReviews.value, (r) => {
                                                return (openBlock(), createElementBlock("tr", {
                                                    key: r.stem
                                                }, [
                                                    createBaseVNode("td", _hoisted_51, toDisplayString(r.stem), 1),
                                                    createBaseVNode("td", null, [
                                                        createBaseVNode("span", {
                                                            class: normalizeClass(["badge", r.status === 'approved' ? 'success' : r.status === 'issue' ? 'danger' : 'warn'])
                                                        }, toDisplayString(r.status === "approved" ? "通过" : r.status === "issue" ? "存在问题" : "待复核"), 3)
                                                    ]),
                                                    createBaseVNode("td", null, toDisplayString((r.issues || []).join(" · ") || "—"), 1),
                                                    createBaseVNode("td", null, toDisplayString(r.note || "—"), 1),
                                                    createBaseVNode("td", null, [
                                                        createVNode(_component_router_link, {
                                                            class: "link-btn",
                                                            to: `/results/${encodeURIComponent(job.value)}?stem=${encodeURIComponent(String(r.stem))}`
                                                        }, {
                                                            default: withCtx(() => [...(_cache[30] || (_cache[30] = [
                                                                    createTextVNode(" 定位该帧 → ", -1)
                                                                ]))]),
                                                            _: 1
                                                        }, 8, ["to"])
                                                    ])
                                                ]));
                                            }), 128))
                                        ])
                                    ]))
                            ])
                        ], 64))
            ]));
        };
    }
});

export { _sfc_main as default };
