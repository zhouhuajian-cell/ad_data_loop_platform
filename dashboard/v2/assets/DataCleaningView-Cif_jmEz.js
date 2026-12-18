import { d as defineComponent, r as ref, o as onMounted, a as onUnmounted, b as openBlock, c as createElementBlock, e as createBaseVNode, w as withDirectives, v as vModelSelect, F as Fragment, f as renderList, t as toDisplayString, g as vModelText, h as createCommentVNode, n as normalizeClass, i as createTextVNode, j as withModifiers, u as useRoute, k as computed, l as useUiStore, m as watch, p as createVNode, q as createStaticVNode, s as vModelCheckbox, x as createBlock, y as withCtx, _ as _sfc_main$2, z as resolveComponent, A as useRouter, B as _sfc_main$3, C as unref, D as normalizeStyle } from './index-W3LkN1_E.js';

const _hoisted_1$1 = { class: "flow" };
const _hoisted_2$1 = { class: "panel" };
const _hoisted_3$1 = { class: "bar" };
const _hoisted_4$1 = ["value"];
const _hoisted_5$1 = ["value"];
const _hoisted_6$1 = ["value"];
const _hoisted_7$1 = ["disabled"];
const _hoisted_8$1 = ["value"];
const _hoisted_9$1 = {
    key: 0,
    class: "facets"
};
const _hoisted_10$1 = ["onClick"];
const _hoisted_11$1 = { key: 0 };
const _hoisted_12$1 = {
    key: 0,
    role: "alert"
};
const _hoisted_13$1 = { class: "bar" };
const _hoisted_14$1 = ["disabled"];
const _hoisted_15$1 = ["disabled"];
const _hoisted_16$1 = ["disabled"];
const _hoisted_17$1 = {
    key: 3,
    class: "muted"
};
const _hoisted_18$1 = ["disabled"];
const _hoisted_19$1 = ["disabled"];
const _hoisted_20$1 = {
    key: 1,
    class: "panel"
};
const _hoisted_21$1 = { class: "cards" };
const _hoisted_22$1 = { class: "bar" };
const _hoisted_23$1 = ["aria-label", "checked", "onChange"];
const _hoisted_24$1 = { class: "muted" };
const _hoisted_25$1 = ["onClick"];
const _hoisted_26$1 = ["src", "onClick"];
const _hoisted_27$1 = ["title"];
const _hoisted_28$1 = { class: "muted" };
const _hoisted_29$1 = {
    key: 0,
    class: "muted"
};
const _hoisted_30$1 = {
    class: "panel review",
    role: "dialog",
    "aria-label": "片段复核"
};
const _hoisted_31$1 = { class: "bar" };
const _hoisted_32$1 = ["src"];
const _hoisted_33$1 = { class: "bar" };
const _hoisted_34$1 = ["disabled"];
const _hoisted_35$1 = ["max"];
const _hoisted_36$1 = { key: 0 };
const _hoisted_37$1 = { class: "bar" };
const _hoisted_38$1 = ["disabled", "onClick"];
const _hoisted_39$1 = { class: "facets" };
const _sfc_main$1 = defineComponent({
    __name: 'ClipFlow',
    emits: ["pool", "project"],
    setup(__props, { emit: __emit }) {
        const emit = __emit;
        const labels = { PENDING: "待判定", REVIEW: "待复核", APPROVED: "人工通过", AUTO_PASS: "自动通过", REJECTED: "已驳回", failed: "判定失败", running: "判定中", queued: "排队中" };
        const dims = { time: "时段", weather: "天气", scene: "场景", objects: "交通参与者", events: "事件", traffic_sign: "交通标志", road_shape: "道路形态", road_surface: "路面", junction: "路口" };
        const route = useRoute();
        const job = ref(String(route.query.job || ""));
        const project = ref(String(route.query.project || "")), dim = ref("time"), val = ref(""), status = ref(""), q = ref("");
        const page = ref(1), data = ref(null), selected = ref({});
        const detail = ref(null), frame = ref(0), note = ref(""), error = ref(""), busy = ref(false), loading = ref(false);
        const playing = ref(false), playSpeed = ref(6), buffering = ref(false), bufferDone = ref(0), playMode = ref(false);
        let playTimer = 0;
        let playToken = 0;
        const ids = computed(() => Object.keys(selected.value));
        const ready = computed(() => ids.value.length > 0 && Object.values(selected.value).every(x => ["AUTO_PASS", "APPROVED"].includes(x.status)));
        let controller, record;
        let timer = 0, debounce = 0;
        function image(id, i = -1, play = false) { return "/api/clip-flow/frame?id=" + id + "&frame=" + i + (play ? "&play=1" : ""); }
        async function load(n = 1) {
            controller?.abort();
            const current = controller = new AbortController();
            loading.value = true;
            window.clearTimeout(timer);
            try {
                const query = new URLSearchParams({ job: job.value, project: project.value, dim: dim.value, val: val.value, status: status.value, q: q.value.trim(), page: String(n) });
                const r = await fetch("/api/clip-flow?" + query, { signal: current.signal });
                const x = await r.json();
                if (current.signal.aborted)
                    return;
                if (!x.ok)
                    throw new Error(x.error);
                data.value = x;
                project.value = x.project;
                emit("project", x.project);
                page.value = x.page;
                error.value = "";
                if (x.syncing || x.jobs.running || x.jobs.queued)
                    timer = window.setTimeout(() => load(page.value), 3500);
            }
            catch (e) {
                if (!current.signal.aborted)
                    error.value = e.message;
            }
            finally {
                if (!current.signal.aborted)
                    loading.value = false;
            }
        }
        function search() { window.clearTimeout(debounce); debounce = window.setTimeout(() => load(), 300); }
        function reset() { job.value = ""; selected.value = {}; val.value = ""; status.value = ""; q.value = ""; data.value = null; load(); }
        function pick(x) {
            if (selected.value[x.id])
                delete selected.value[x.id];
            else if (ids.value.length < 100)
                selected.value[x.id] = x;
            else
                error.value = "每批最多 100 段";
        }
        async function inspect(x, initial = 0) {
            stopPlay();
            playMode.value = false;
            record?.abort();
            const current = record = new AbortController();
            note.value = "";
            frame.value = initial;
            detail.value = { ...x };
            try {
                const d = await (await fetch("/api/clip-flow?id=" + x.id, { signal: current.signal })).json();
                if (!d.ok)
                    throw new Error(d.error);
                if (!current.signal.aborted)
                    detail.value = { ...x, ...d };
            }
            catch (e) {
                if (!current.signal.aborted) {
                    error.value = e.message;
                    detail.value = null;
                }
            }
        }
        function stopPlay() {
            playToken++;
            playing.value = false;
            buffering.value = false;
            if (playTimer) {
                window.clearInterval(playTimer);
                playTimer = 0;
            }
        }
        async function togglePlay() {
            if (!detail.value)
                return;
            if (playing.value) {
                stopPlay();
                return;
            }
            const n = Math.max(1, Number(detail.value.n) || 1);
            if (n <= 1)
                return;
            if (frame.value >= n - 1)
                frame.value = 0;
            const token = ++playToken, id = detail.value.id;
            playMode.value = true;
            buffering.value = true;
            bufferDone.value = 0;
            for (let i = 0; i < n; i++) {
                if (token !== playToken)
                    return;
                try {
                    const im = new Image();
                    im.decoding = "async";
                    im.src = image(id, i, true);
                    await im.decode();
                }
                catch { }
                bufferDone.value = i + 1;
            }
            if (token !== playToken)
                return;
            buffering.value = false;
            playing.value = true;
            playTimer = window.setInterval(() => {
                if (!detail.value) {
                    stopPlay();
                    return;
                }
                const total = Math.max(1, Number(detail.value.n) || 1);
                frame.value = frame.value + 1 >= total ? 0 : frame.value + 1;
            }, Math.max(60, Math.round(1000 / playSpeed.value)));
        }
        function close() { stopPlay(); playMode.value = false; record?.abort(); detail.value = null; }
        async function act(action, keys) {
            if (busy.value)
                return;
            busy.value = true;
            try {
                const d = await (await fetch("/api/clip-flow", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action, ids: keys, note: note.value }) })).json();
                if (!d.ok)
                    throw new Error(d.error);
                close();
                selected.value = {};
                await load(page.value);
            }
            catch (e) {
                error.value = e.message;
                close();
            }
            finally {
                busy.value = false;
            }
        }
        function escape(e) { if (e.key === "Escape")
            close(); }
        onMounted(async () => {
            window.addEventListener("keydown", escape);
            await load();
            if (route.query.id) {
                const uid = String(route.query.id);
                const index = Math.max(0, Number(route.query.frame) || 0);
                await inspect({ id: uid, n: index + 1, name: "来源片段", tags: {} }, index);
            }
        });
        onUnmounted(() => { stopPlay(); window.removeEventListener("keydown", escape); controller?.abort(); record?.abort(); window.clearTimeout(timer); window.clearTimeout(debounce); });
        return (_ctx, _cache) => {
            return (openBlock(), createElementBlock("div", _hoisted_1$1, [
                createBaseVNode("div", _hoisted_2$1, [
                    createBaseVNode("div", _hoisted_3$1, [
                        withDirectives(createBaseVNode("select", {
                            "onUpdate:modelValue": _cache[0] || (_cache[0] = ($event) => ((project).value = $event)),
                            "aria-label": "项目",
                            onChange: reset
                        }, [
                            (openBlock(true), createElementBlock(Fragment, null, renderList(data.value?.projects, (p) => {
                                return (openBlock(), createElementBlock("option", {
                                    key: p.project,
                                    value: p.project
                                }, toDisplayString(p.project), 9, _hoisted_4$1));
                            }), 128))
                        ], 544), [
                            [vModelSelect, project.value]
                        ]),
                        withDirectives(createBaseVNode("select", {
                            "onUpdate:modelValue": _cache[1] || (_cache[1] = ($event) => ((dim).value = $event)),
                            "aria-label": "分布维度",
                            onChange: _cache[2] || (_cache[2] = ($event) => { val.value = ''; load(); })
                        }, [
                            (openBlock(), createElementBlock(Fragment, null, renderList(dims, (label, k) => {
                                return createBaseVNode("option", {
                                    key: k,
                                    value: k
                                }, toDisplayString(label), 9, _hoisted_5$1);
                            }), 64))
                        ], 544), [
                            [vModelSelect, dim.value]
                        ]),
                        withDirectives(createBaseVNode("select", {
                            "onUpdate:modelValue": _cache[3] || (_cache[3] = ($event) => ((status).value = $event)),
                            "aria-label": "判定状态",
                            onChange: _cache[4] || (_cache[4] = ($event) => (load()))
                        }, [
                            _cache[20] || (_cache[20] = createBaseVNode("option", { value: "" }, "全部状态", -1)),
                            (openBlock(true), createElementBlock(Fragment, null, renderList(data.value?.statuses, (count, key) => {
                                return (openBlock(), createElementBlock("option", {
                                    key: key,
                                    value: key
                                }, toDisplayString(labels[key] || key) + " · " + toDisplayString(count), 9, _hoisted_6$1));
                            }), 128))
                        ], 544), [
                            [vModelSelect, status.value]
                        ]),
                        withDirectives(createBaseVNode("input", {
                            "onUpdate:modelValue": _cache[5] || (_cache[5] = ($event) => ((q).value = $event)),
                            placeholder: "搜索视频路径或 Clip ID",
                            onInput: search
                        }, null, 544), [
                            [vModelText, q.value]
                        ]),
                        createBaseVNode("button", {
                            class: "btn secondary",
                            disabled: busy.value || data.value?.syncing,
                            title: "每 15 分钟自动同步一次",
                            onClick: _cache[6] || (_cache[6] = ($event) => (act('sync', [])))
                        }, toDisplayString(data.value?.syncing ? '同步中…' : '同步索引'), 9, _hoisted_7$1),
                        (job.value || Object.keys(data.value?.jobs || {}).length)
                            ? withDirectives((openBlock(), createElementBlock("select", {
                                key: 0,
                                "onUpdate:modelValue": _cache[7] || (_cache[7] = ($event) => ((job).value = $event)),
                                onChange: _cache[8] || (_cache[8] = ($event) => (load())),
                                "aria-label": "模型任务"
                            }, [
                                _cache[21] || (_cache[21] = createBaseVNode("option", { value: "" }, "全部判定任务", -1)),
                                (openBlock(), createElementBlock(Fragment, null, renderList(['queued', 'running', 'failed', 'done'], (state) => {
                                    return createBaseVNode("option", {
                                        key: state,
                                        value: state
                                    }, toDisplayString(labels[state] || '已判定') + " " + toDisplayString(data.value?.jobs?.[state] || 0), 9, _hoisted_8$1);
                                }), 64))
                            ], 544)), [
                                [vModelSelect, job.value]
                            ])
                            : createCommentVNode("v-if", true)
                    ]),
                    (data.value)
                        ? (openBlock(), createElementBlock("div", _hoisted_9$1, [
                            createBaseVNode("button", {
                                class: normalizeClass({ chosen: !val.value }),
                                onClick: _cache[9] || (_cache[9] = ($event) => { val.value = ''; load(); })
                            }, "全项目分布", 2),
                            (openBlock(true), createElementBlock(Fragment, null, renderList(data.value.facets, (f) => {
                                return (openBlock(), createElementBlock("button", {
                                    key: f.val,
                                    class: normalizeClass({ chosen: val.value === f.val }),
                                    onClick: ($event) => { val.value = val.value === f.val ? '' : f.val; load(); }
                                }, [
                                    createTextVNode(toDisplayString(f.val) + " ", 1),
                                    createBaseVNode("b", null, toDisplayString(f.n.toLocaleString()), 1)
                                ], 10, _hoisted_10$1));
                            }), 128)),
                            (!data.value.facets.length)
                                ? (openBlock(), createElementBlock("small", _hoisted_11$1, "当前维度尚无标签"))
                                : createCommentVNode("v-if", true)
                        ]))
                        : createCommentVNode("v-if", true),
                    _cache[22] || (_cache[22] = createBaseVNode("small", { class: "muted" }, "全项目标签分布 · 同一片段可有多个标签，未标注片段不计入标签数", -1))
                ]),
                (error.value || data.value?.sync_error)
                    ? (openBlock(), createElementBlock("div", _hoisted_12$1, [
                        createTextVNode(toDisplayString(error.value || '索引更新失败，仍使用上次快照') + " ", 1),
                        createBaseVNode("button", {
                            class: "btn secondary",
                            onClick: _cache[10] || (_cache[10] = ($event) => (load(page.value)))
                        }, "刷新")
                    ]))
                    : createCommentVNode("v-if", true),
                createBaseVNode("div", _hoisted_13$1, [
                    createBaseVNode("strong", null, toDisplayString(loading.value ? '加载中…' : (data.value?.total || 0).toLocaleString() + ' 段'), 1),
                    createBaseVNode("button", {
                        class: "btn secondary",
                        onClick: _cache[11] || (_cache[11] = ($event) => (data.value.items.forEach((x) => { if (!selected.value[x.id])
                            pick(x); }))),
                        disabled: !data.value || loading.value
                    }, "选本页", 8, _hoisted_14$1),
                    (ids.value.length)
                        ? (openBlock(), createElementBlock("button", {
                            key: 0,
                            class: "btn secondary",
                            onClick: _cache[12] || (_cache[12] = ($event) => (selected.value = {}))
                        }, "清空已选 " + toDisplayString(ids.value.length), 1))
                        : createCommentVNode("v-if", true),
                    (ids.value.length)
                        ? (openBlock(), createElementBlock("button", {
                            key: 1,
                            class: "btn secondary",
                            disabled: busy.value || !ids.value.length,
                            onClick: _cache[13] || (_cache[13] = ($event) => (act('judge', ids.value)))
                        }, "7B 判定", 8, _hoisted_15$1))
                        : createCommentVNode("v-if", true),
                    (ids.value.length)
                        ? (openBlock(), createElementBlock("button", {
                            key: 2,
                            class: "btn",
                            disabled: !ready.value,
                            title: "仅通过的片段可建池",
                            onClick: _cache[14] || (_cache[14] = ($event) => (emit('pool', project.value, ids.value)))
                        }, "按选段建池", 8, _hoisted_16$1))
                        : createCommentVNode("v-if", true),
                    (ids.value.length && !ready.value)
                        ? (openBlock(), createElementBlock("span", _hoisted_17$1, "仅自动或人工通过可建池"))
                        : createCommentVNode("v-if", true),
                    createBaseVNode("button", {
                        class: "btn secondary prev",
                        disabled: page.value <= 1 || loading.value,
                        onClick: _cache[15] || (_cache[15] = ($event) => (load(page.value - 1)))
                    }, "上一页", 8, _hoisted_18$1),
                    createBaseVNode("span", null, toDisplayString(page.value) + " / " + toDisplayString(Math.max(1, Math.ceil((data.value?.total || 0) / 12))), 1),
                    createBaseVNode("button", {
                        class: "btn secondary",
                        disabled: !data.value || page.value * 12 >= data.value.total || loading.value,
                        onClick: _cache[16] || (_cache[16] = ($event) => (load(page.value + 1)))
                    }, "下一页", 8, _hoisted_19$1)
                ]),
                (data.value && !data.value.total && !loading.value)
                    ? (openBlock(), createElementBlock("div", _hoisted_20$1, [
                        _cache[23] || (_cache[23] = createTextVNode("当前条件没有匹配片段 ", -1)),
                        createBaseVNode("button", {
                            class: "btn secondary",
                            onClick: reset
                        }, "清除筛选")
                    ]))
                    : createCommentVNode("v-if", true),
                createBaseVNode("div", _hoisted_21$1, [
                    (openBlock(true), createElementBlock(Fragment, null, renderList(data.value?.items, (x) => {
                        return (openBlock(), createElementBlock("article", {
                            key: x.id,
                            class: normalizeClass(["panel", { chosen: selected.value[x.id] }])
                        }, [
                            createBaseVNode("div", _hoisted_22$1, [
                                createBaseVNode("input", {
                                    type: "checkbox",
                                    "aria-label": x.name,
                                    checked: !!selected.value[x.id],
                                    onChange: ($event) => (pick(x))
                                }, null, 40, _hoisted_23$1),
                                createBaseVNode("span", null, toDisplayString(labels[x.state] || labels[x.status] || x.status), 1),
                                createBaseVNode("small", _hoisted_24$1, toDisplayString(x.n) + " 帧", 1),
                                createBaseVNode("button", {
                                    class: "btn secondary prev",
                                    onClick: ($event) => (inspect(x))
                                }, "查看 / 复核", 8, _hoisted_25$1)
                            ]),
                            createBaseVNode("img", {
                                loading: "lazy",
                                decoding: "async",
                                src: image(x.id),
                                alt: "预览不可用",
                                onClick: ($event) => (inspect(x))
                            }, null, 8, _hoisted_26$1),
                            createBaseVNode("div", {
                                title: x.video
                            }, toDisplayString(x.name), 9, _hoisted_27$1),
                            createBaseVNode("small", _hoisted_28$1, toDisplayString([...(x.tags.time || []), ...(x.tags.weather || []), ...(x.tags[dim.value] || [])].filter((v, i, a) => a.indexOf(v) === i).join(' · ') || '暂无标签'), 1),
                            (x.sim?.length)
                                ? (openBlock(), createElementBlock("small", _hoisted_29$1, "仿真：" + toDisplayString(x.sim[0].job) + " · " + toDisplayString(x.sim[0].status), 1))
                                : createCommentVNode("v-if", true)
                        ], 2));
                    }), 128))
                ]),
                (detail.value)
                    ? (openBlock(), createElementBlock("div", {
                        key: 2,
                        class: "shade",
                        onClick: withModifiers(close, ["self"])
                    }, [
                        createBaseVNode("section", _hoisted_30$1, [
                            createBaseVNode("div", _hoisted_31$1, [
                                createBaseVNode("strong", null, toDisplayString(detail.value.name), 1),
                                createBaseVNode("button", {
                                    class: "btn secondary prev",
                                    onClick: close
                                }, "关闭")
                            ]),
                            createBaseVNode("small", null, toDisplayString(detail.value.video) + " · " + toDisplayString(detail.value.start) + " – " + toDisplayString(detail.value.end) + " 秒", 1),
                            createBaseVNode("img", {
                                src: image(detail.value.id, frame.value, playMode.value),
                                alt: "源帧不可用"
                            }, null, 8, _hoisted_32$1),
                            createBaseVNode("div", _hoisted_33$1, [
                                createBaseVNode("button", {
                                    class: "btn",
                                    disabled: (detail.value.n || 1) <= 1,
                                    onClick: togglePlay
                                }, toDisplayString(buffering.value ? `缓冲中 ${bufferDone.value}/${detail.value.n}` : playing.value ? "暂停" : "播放"), 9, _hoisted_34$1),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[17] || (_cache[17] = ($event) => ((playSpeed).value = $event)),
                                    "aria-label": "播放帧率"
                                }, [...(_cache[24] || (_cache[24] = [
                                        createBaseVNode("option", { value: 2 }, "2 fps", -1),
                                        createBaseVNode("option", { value: 6 }, "6 fps", -1),
                                        createBaseVNode("option", { value: 10 }, "10 fps", -1)
                                    ]))], 512), [
                                    [
                                        vModelSelect,
                                        playSpeed.value,
                                        void 0,
                                        { number: true }
                                    ]
                                ]),
                                withDirectives(createBaseVNode("input", {
                                    type: "range",
                                    min: "0",
                                    max: Math.max(0, detail.value.n - 1),
                                    "onUpdate:modelValue": _cache[18] || (_cache[18] = ($event) => ((frame).value = $event)),
                                    style: { "flex": "1" },
                                    onInput: stopPlay
                                }, null, 40, _hoisted_35$1), [
                                    [
                                        vModelText,
                                        frame.value,
                                        void 0,
                                        {
                                            lazy: true,
                                            number: true
                                        }
                                    ]
                                ]),
                                createTextVNode(" " + toDisplayString(frame.value + 1) + " / " + toDisplayString(detail.value.n), 1)
                            ]),
                            (detail.value.error)
                                ? (openBlock(), createElementBlock("p", _hoisted_36$1, toDisplayString(detail.value.error), 1))
                                : createCommentVNode("v-if", true),
                            createBaseVNode("div", _hoisted_37$1, [
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[19] || (_cache[19] = ($event) => ((note).value = $event)),
                                    placeholder: "复核意见（可选）",
                                    maxlength: "500"
                                }, null, 512), [
                                    [vModelText, note.value]
                                ]),
                                (openBlock(), createElementBlock(Fragment, null, renderList(['APPROVED', 'REJECTED', 'REVIEW', 'judge'], (a) => {
                                    return createBaseVNode("button", {
                                        key: a,
                                        disabled: busy.value,
                                        class: "btn secondary",
                                        onClick: ($event) => (act(a, [detail.value.id]))
                                    }, toDisplayString(labels[a] || '7B 判定'), 9, _hoisted_38$1);
                                }), 64))
                            ]),
                            createBaseVNode("div", _hoisted_39$1, [
                                (openBlock(true), createElementBlock(Fragment, null, renderList(detail.value.tags, (vs, k) => {
                                    return (openBlock(), createElementBlock("span", { key: k }, toDisplayString(dims[k] || k) + "　" + toDisplayString(vs.join(' · ')), 1));
                                }), 128))
                            ]),
                            (openBlock(true), createElementBlock(Fragment, null, renderList(detail.value.history, (h) => {
                                return (openBlock(), createElementBlock("p", {
                                    key: h.at
                                }, toDisplayString(new Date(h.at * 1000).toLocaleString()) + " · " + toDisplayString(labels[h.action]) + " · " + toDisplayString(h.note), 1));
                            }), 128)),
                            createBaseVNode("details", null, [
                                createBaseVNode("summary", null, toDisplayString(detail.value.model) + " · 判定证据与历史标签", 1),
                                createBaseVNode("pre", null, toDisplayString(JSON.stringify({ result: detail.value.result, human: detail.value.human, final: detail.value.final }, null, 2)), 1)
                            ])
                        ])
                    ]))
                    : createCommentVNode("v-if", true)
            ]));
        };
    }
});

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
const _hoisted_11 = { key: 0 };
const _hoisted_12 = { value: "" };
const _hoisted_13 = ["value"];
const _hoisted_14 = { style: { "display": "flex", "flex-direction": "column", "gap": "6px" } };
const _hoisted_15 = ["disabled"];
const _hoisted_16 = { style: { "display": "flex", "flex-direction": "column", "gap": "6px" } };
const _hoisted_17 = ["value"];
const _hoisted_18 = {
    key: 0,
    style: { "display": "flex", "flex-direction": "column", "gap": "6px", "grid-column": "span 4" }
};
const _hoisted_19 = { style: { "display": "flex", "flex-direction": "column", "gap": "6px" } };
const _hoisted_20 = { style: { "display": "flex", "flex-direction": "column", "gap": "6px" } };
const _hoisted_21 = { style: { "display": "flex", "flex-direction": "column", "gap": "6px" } };
const _hoisted_22 = { style: { "display": "flex", "flex-direction": "column", "gap": "6px" } };
const _hoisted_23 = { style: { "display": "flex", "align-items": "center", "justify-content": "space-between", "gap": "16px", "flex-wrap": "wrap", "padding-top": "4px", "border-top": "1px solid var(--border-subtle)" } };
const _hoisted_24 = { style: { "display": "flex", "align-items": "center", "gap": "14px", "flex-wrap": "wrap" } };
const _hoisted_25 = {
    style: { "display": "flex", "align-items": "center", "gap": "6px", "font-size": "13px", "cursor": "pointer" },
    title: "开启后自动从上次扫描断点向后遍历，并跳过历史清洗池已入库图片"
};
const _hoisted_26 = { style: { "display": "flex", "align-items": "center", "gap": "6px", "font-size": "13px", "cursor": "pointer" } };
const _hoisted_27 = { style: { "display": "flex", "align-items": "center", "gap": "6px", "font-size": "13px", "cursor": "pointer" } };
const _hoisted_28 = ["disabled"];
const _hoisted_29 = {
    key: 1,
    class: "stat-row"
};
const _hoisted_30 = { class: "stat-card blue" };
const _hoisted_31 = { class: "stat-card" };
const _hoisted_32 = { class: "stat-card warn" };
const _hoisted_33 = { class: "stat-card green" };
const _hoisted_34 = { class: "filters" };
const _hoisted_35 = { class: "filter-right" };
const _hoisted_36 = { class: "search-box" };
const _hoisted_37 = { class: "table-wrap" };
const _hoisted_38 = { class: "data-table" };
const _hoisted_39 = { key: 0 };
const _hoisted_40 = ["onClick"];
const _hoisted_41 = { class: "task-title-cell" };
const _hoisted_42 = ["title"];
const _hoisted_43 = { class: "task-id-sub mono" };
const _hoisted_44 = ["title"];
const _hoisted_45 = { class: "progress-cell" };
const _hoisted_46 = { class: "progress-meta-row mono" };
const _hoisted_47 = { class: "progress-tags" };
const _hoisted_48 = { class: "pm-valid" };
const _hoisted_49 = { class: "pm-scan" };
const _hoisted_50 = {
    class: "mono",
    style: { "color": "#F5B84B", "font-weight": "600" }
};
const _hoisted_51 = { class: "mono muted" };
const _hoisted_52 = { class: "row-actions" };
const _hoisted_53 = ["onClick"];
const _hoisted_54 = ["disabled", "onClick"];
const _hoisted_55 = ["disabled", "onClick"];
const _hoisted_56 = { class: "wh-dashboard" };
const _hoisted_57 = { class: "wh-kpi-grid" };
const _hoisted_58 = { class: "wh-kpi accent-blue" };
const _hoisted_59 = { class: "wh-kpi-val mono" };
const _hoisted_60 = { class: "wh-kpi-sub" };
const _hoisted_61 = { class: "wh-kpi accent-cyan" };
const _hoisted_62 = { class: "wh-kpi-val mono" };
const _hoisted_63 = { class: "wh-kpi accent-emerald" };
const _hoisted_64 = { class: "wh-kpi-val mono" };
const _hoisted_65 = { class: "wh-kpi-sub" };
const _hoisted_66 = { class: "wh-kpi accent-amber" };
const _hoisted_67 = { class: "wh-kpi-val mono" };
const _hoisted_68 = { class: "panel wh-section" };
const _hoisted_69 = { class: "wh-sec-head" };
const _hoisted_70 = { class: "wh-proj-grid" };
const _hoisted_71 = ["onClick"];
const _hoisted_72 = { class: "wh-proj-top" };
const _hoisted_73 = ["title"];
const _hoisted_74 = { class: "mono wh-proj-share" };
const _hoisted_75 = { class: "wh-proj-num mono" };
const _hoisted_76 = {
    class: "progress-track",
    style: { "margin-top": "6px" }
};
const _hoisted_77 = {
    key: 0,
    class: "panel muted",
    style: { "padding": "42px", "text-align": "center" }
};
const _hoisted_78 = { class: "wh-charts-grid" };
const _hoisted_79 = { class: "panel wh-chart-card" };
const _hoisted_80 = { class: "wh-chart-head" };
const _hoisted_81 = {
    class: "muted mono",
    style: { "font-size": "11px" }
};
const _hoisted_82 = { class: "wh-donut-wrap" };
const _hoisted_83 = {
    viewBox: "0 0 120 120",
    class: "wh-donut-svg"
};
const _hoisted_84 = ["stroke-dasharray"];
const _hoisted_85 = ["stroke-dasharray", "stroke-dashoffset"];
const _hoisted_86 = {
    x: "60",
    y: "57",
    "text-anchor": "middle",
    fill: "#E6EDF5",
    "font-size": "16",
    "font-weight": "700"
};
const _hoisted_87 = { class: "wh-donut-legend" };
const _hoisted_88 = { class: "wh-leg-row" };
const _hoisted_89 = {
    class: "mono",
    style: { "margin-left": "auto", "color": "#38BDF8" }
};
const _hoisted_90 = { class: "wh-leg-row" };
const _hoisted_91 = {
    class: "mono",
    style: { "margin-left": "auto", "color": "#A5B4FC" }
};
const _hoisted_92 = { class: "panel wh-chart-card" };
const _hoisted_93 = { class: "wh-chart-head" };
const _hoisted_94 = {
    class: "muted mono",
    style: { "font-size": "11px" }
};
const _hoisted_95 = { style: { "display": "flex", "flex-direction": "column", "gap": "10px", "margin-top": "6px" } };
const _hoisted_96 = { class: "wh-bar-meta mono" };
const _hoisted_97 = { style: { "color": "#34D399" } };
const _hoisted_98 = { class: "progress-track done" };
const _hoisted_99 = {
    key: 0,
    class: "muted",
    style: { "font-size": "12px" }
};
const _hoisted_100 = { class: "panel wh-chart-card" };
const _hoisted_101 = { style: { "display": "flex", "flex-direction": "column", "gap": "7px", "margin-top": "4px", "max-height": "185px", "overflow-y": "auto" } };
const _hoisted_102 = ["onClick"];
const _hoisted_103 = { class: "wh-rank-name" };
const _hoisted_104 = {
    class: "progress-track",
    style: { "flex": "1" }
};
const _hoisted_105 = { class: "mono wh-rank-cnt" };
const _hoisted_106 = {
    key: 0,
    class: "muted",
    style: { "font-size": "12px" }
};
const _hoisted_107 = {
    key: 0,
    class: "panel wh-section"
};
const _hoisted_108 = { class: "wh-sec-head" };
const _hoisted_109 = { style: { "display": "grid", "grid-template-columns": "repeat(auto-fill, minmax(175px, 1fr))", "gap": "10px" } };
const _hoisted_110 = ["onClick"];
const _hoisted_111 = ["src", "alt"];
const _hoisted_112 = { class: "wh-thumb-foot" };
const _hoisted_113 = {
    class: "badge neutral",
    style: { "padding": "1px 6px", "font-size": "10.5px" }
};
const _hoisted_114 = {
    key: 0,
    class: "mono",
    style: { "color": "#FBBF24", "font-weight": "700" }
};
const _hoisted_115 = {
    key: 1,
    class: "mono muted"
};
const _hoisted_116 = {
    key: 0,
    style: { "display": "flex", "flex-direction": "column", "gap": "14px" }
};
const _hoisted_117 = { style: { "display": "flex", "align-items": "center", "justify-content": "space-between", "flex-wrap": "wrap", "gap": "8px" } };
const _hoisted_118 = { style: { "display": "flex", "gap": "6px", "flex-wrap": "wrap" } };
const _hoisted_119 = { key: 0 };
const _hoisted_120 = {
    class: "mono",
    style: { "margin-left": "4px" }
};
const _hoisted_121 = ["disabled"];
const _hoisted_122 = { style: { "display": "flex", "align-items": "center", "justify-content": "space-between", "flex-wrap": "wrap", "gap": "8px" } };
const _hoisted_123 = { class: "tabs" };
const _hoisted_124 = { style: { "display": "flex", "align-items": "center", "gap": "8px", "font-size": "12px" } };
const _hoisted_125 = { class: "muted mono" };
const _hoisted_126 = ["disabled"];
const _hoisted_127 = ["disabled"];
const _hoisted_128 = {
    key: 0,
    class: "muted",
    style: { "padding": "40px 0", "text-align": "center" }
};
const _hoisted_129 = {
    key: 1,
    style: { "display": "grid", "grid-template-columns": "repeat(4, minmax(0, 1fr))", "gap": "8px" }
};
const _hoisted_130 = ["onClick"];
const _hoisted_131 = ["src", "alt"];
const _hoisted_132 = { style: { "padding": "5px 7px", "font-size": "11px", "display": "flex", "justify-content": "space-between", "align-items": "center" } };
const _hoisted_133 = { class: "muted" };
const _hoisted_134 = {
    key: 0,
    class: "mono",
    style: { "color": "#FBBF24", "font-weight": "700" }
};
const _hoisted_135 = {
    key: 1,
    class: "mono muted"
};
const _hoisted_136 = {
    class: "panel",
    style: { "width": "min(1100px, 95vw)", "max-height": "92vh", "overflow": "auto", "padding": "16px", "display": "flex", "flex-direction": "column", "gap": "12px" }
};
const _hoisted_137 = { style: { "display": "flex", "align-items": "center", "justify-content": "space-between", "gap": "10px" } };
const _hoisted_138 = { style: { "display": "flex", "align-items": "center", "gap": "8px" } };
const _hoisted_139 = { class: "badge neutral" };
const _hoisted_140 = { class: "badge warn" };
const _hoisted_141 = { style: { "display": "flex", "align-items": "center", "gap": "10px" } };
const _hoisted_142 = { style: { "display": "flex", "align-items": "center", "gap": "5px", "font-size": "12px", "cursor": "pointer" } };
const _hoisted_143 = { style: { "display": "flex", "align-items": "center", "gap": "5px", "font-size": "12px", "cursor": "pointer" } };
const _hoisted_144 = { style: { "position": "relative", "width": "100%", "background": "#000", "border-radius": "8px", "overflow": "hidden" } };
const _hoisted_145 = ["src", "alt"];
const _hoisted_146 = ["viewBox"];
const _hoisted_147 = ["x", "y", "width", "height", "fill", "stroke", "stroke-width"];
const _hoisted_148 = ["x", "y", "fill"];
const inspectPageSize = 48;
const _sfc_main = defineComponent({
    __name: 'DataCleaningView',
    setup(__props) {
        const router = useRouter();
        const route = useRoute();
        const ui = useUiStore();
        const activeTab = ref(route.query.tab === "clips" ? "clips" : "workspace");
        const createDrawerOpen = ref(false);
        function openRawImport() {
            activeTab.value = "workspace";
            createDrawerOpen.value = true;
        }
        const poolQuery = ref("");
        const loading = ref(false);
        const statsLoading = ref(false);
        const submitting = ref(false);
        const totalAssets = ref(0);
        const cacheFrames = ref(0);
        const cursorCount = ref(0);
        const projects = ref([]);
        const pools = ref([]);
        const stats = ref(null);
        const sortedProjects = computed(() => [...projects.value].sort((a, b) => (b.asset_count || 0) - (a.asset_count || 0)));
        const dayNightDonut = computed(() => {
            const list = stats.value?.time_dist || [];
            let day = 0;
            let night = 0;
            for (const it of list) {
                if (it.name === "白天")
                    day += it.count;
                else
                    night += it.count;
            }
            const total = Math.max(1, day + night);
            const dayPct = Math.round((day / total) * 1000) / 10;
            const nightPct = Math.round((100 - dayPct) * 10) / 10;
            const C = 2 * Math.PI * 46;
            return {
                day,
                night,
                total: day + night,
                dayPct,
                nightPct,
                dayStroke: `${((day / total) * C).toFixed(1)} ${C.toFixed(1)}`,
                nightStroke: `${((night / total) * C).toFixed(1)} ${C.toFixed(1)}`,
                nightOffset: -((day / total) * C),
            };
        });
        function projectSharePct(cnt) {
            if (!totalAssets.value)
                return "0.0%";
            return `${Math.min(100, (cnt / totalAssets.value) * 100).toFixed(1)}%`;
        }
        function quickCleanProject(projName) {
            selectedProject.value = projName;
            activeTab.value = "workspace";
            createDrawerOpen.value = true;
        }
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
        const dayQuota = ref(500);
        const nightQuota = ref(500);
        const requireTsr = ref(true);
        const dedup = ref(true);
        const incremental = ref(true);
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
        let statsRequest;
        async function fetchStats(projectName) {
            statsRequest?.abort();
            const request = statsRequest = new AbortController();
            statsLoading.value = true;
            try {
                const r = await fetch(`/api/mining/project_stats?project=${encodeURIComponent(projectName)}`, { signal: request.signal });
                const d = await r.json();
                if (!request.signal.aborted)
                    stats.value = d.ok ? d : null;
            }
            catch {
                if (!request.signal.aborted)
                    stats.value = null;
            }
            finally {
                if (!request.signal.aborted)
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
                cacheFrames.value = Number(pr.cache_frames || 0);
                cursorCount.value = Number(pr.cursor_count || 0);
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
            if (tab === "analytics" && selectedProject.value) {
                fetchStats(selectedProject.value);
            }
        });
        const clipSelection = ref(null);
        function useClips(project, ids) {
            clipSelection.value = { project, ids };
            targetModule.value = "TSR";
            dayQuota.value = 0;
            nightQuota.value = 0;
            requireTsr.value = true;
            stride.value = 1;
            incremental.value = false;
            activeTab.value = "workspace";
            createDrawerOpen.value = true;
        }
        async function submitClean() {
            if (targetModule.value === "TSR" && !(await validCountry(country.value)))
                return;
            if (submitting.value)
                return;
            const isCustomDir = !clipSelection.value && selectedProject.value === "__CUSTOM_DIR__";
            if (isCustomDir && !rawDir.value.trim()) {
                ui.toast("请输入自定义目录路径", "warn");
                return;
            }
            submitting.value = true;
            try {
                if (isCustomDir) {
                    try {
                        const pn = rawDir.value.trim().replace(/[\\/]+$/, "").split(/[\\/]/).pop() || "RAW";
                        const rr = await fetch("/api/raw/register_project", {
                            method: "POST", headers: { "Content-Type": "application/json" },
                            body: JSON.stringify({ path: rawDir.value.trim(), project: pn }),
                        });
                        const rd = await rr.json();
                        if (rd.ok)
                            ui.toast(`原始数据正在后台登记并同步到 Clip 分布（${rd.project}），同步完成后刷新查看并手动批量判定`, "success");
                    }
                    catch { }
                }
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
                        project: clipSelection.value?.project || selectedProject.value,
                        clip_ids: clipSelection.value?.ids,
                        module: targetModule.value,
                        country: country.value,
                        name: poolName.value.trim(),
                        keyword: keyword.value.trim(),
                        stride: stride.value,
                        max_frames: maxFrames.value,
                        day_quota: dayQuota.value,
                        night_quota: nightQuota.value,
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
                ui.toast(`清洗任务已启动（${d.pool_id}），自动执行 TSR 标牌检测`, "success");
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
            const list = inspectSamples.value.length ? inspectSamples.value : (stats.value?.samples || []);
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
            window.addEventListener("keydown", onKeyDown);
            pollTimer = window.setInterval(() => {
                if (!document.hidden && hasRunningPool.value) {
                    fetchPoolsOnly();
                }
            }, 3000);
        });
        onUnmounted(() => {
            window.removeEventListener("keydown", onKeyDown);
            statsRequest?.abort();
            if (pollTimer)
                window.clearInterval(pollTimer);
        });
        return (_ctx, _cache) => {
            const _component_router_link = resolveComponent("router-link");
            return (openBlock(), createElementBlock("div", _hoisted_1, [
                createCommentVNode(" 简洁高级顶栏 "),
                createBaseVNode("div", _hoisted_2, [
                    createBaseVNode("div", _hoisted_3, [
                        _cache[39] || (_cache[39] = createBaseVNode("h1", null, "数据清洗", -1)),
                        createBaseVNode("div", _hoisted_4, [
                            createBaseVNode("button", {
                                type: "button",
                                class: normalizeClass({ active: activeTab.value === 'workspace' }),
                                onClick: _cache[0] || (_cache[0] = ($event) => (activeTab.value = 'workspace'))
                            }, [
                                _cache[37] || (_cache[37] = createTextVNode(" 清洗工作台 ", -1)),
                                createBaseVNode("small", null, toDisplayString(pools.value.length), 1)
                            ], 2),
                            createBaseVNode("button", {
                                type: "button",
                                class: normalizeClass({ active: activeTab.value === 'analytics' }),
                                onClick: _cache[1] || (_cache[1] = ($event) => { activeTab.value = 'analytics'; createDrawerOpen.value = false; })
                            }, [
                                _cache[38] || (_cache[38] = createTextVNode(" 数据仓库仪表盘 ", -1)),
                                createBaseVNode("small", null, toDisplayString(formatNum(totalAssets.value)), 1)
                            ], 2),
                            createBaseVNode("button", {
                                type: "button",
                                class: normalizeClass({ active: activeTab.value === 'clips' }),
                                onClick: _cache[2] || (_cache[2] = ($event) => { activeTab.value = 'clips'; createDrawerOpen.value = false; })
                            }, " Clip 分布与判定 ", 2)
                        ])
                    ]),
                    createBaseVNode("div", _hoisted_5, [
                        (activeTab.value !== 'workspace')
                            ? (openBlock(), createElementBlock("button", {
                                key: 0,
                                class: "btn secondary",
                                onClick: _cache[3] || (_cache[3] = ($event) => (activeTab.value = activeTab.value === 'analytics' ? 'clips' : 'analytics'))
                            }, toDisplayString(activeTab.value === 'clips' ? '查看帧抽样' : '返回 Clip 分布'), 1))
                            : createCommentVNode("v-if", true),
                        (activeTab.value === 'workspace')
                            ? (openBlock(), createElementBlock("button", {
                                key: 1,
                                type: "button",
                                class: "btn secondary",
                                disabled: loading.value,
                                onClick: _cache[4] || (_cache[4] = ($event) => (fetchAll(true)))
                            }, [
                                createVNode(_sfc_main$3, {
                                    name: "refresh",
                                    size: 14
                                }),
                                createBaseVNode("span", null, toDisplayString(loading.value ? "同步中…" : "刷新"), 1)
                            ], 8, _hoisted_6))
                            : createCommentVNode("v-if", true),
                        createBaseVNode("button", {
                            type: "button",
                            class: "btn",
                            onClick: openRawImport
                        }, [
                            createVNode(_sfc_main$3, {
                                name: "plus",
                                size: 15
                            }),
                            _cache[40] || (_cache[40] = createBaseVNode("span", null, "导入原始数据", -1))
                        ])
                    ])
                ]),
                createCommentVNode(" 点击全展开：全宽新建零拷贝清洗任务面板 "),
                (createDrawerOpen.value)
                    ? (openBlock(), createElementBlock("div", _hoisted_7, [
                        createBaseVNode("div", _hoisted_8, [
                            _cache[41] || (_cache[41] = createBaseVNode("div", null, [
                                createBaseVNode("strong", { style: { "font-size": "15px" } }, "新建零拷贝清洗任务"),
                                createBaseVNode("span", {
                                    class: "muted",
                                    style: { "font-size": "12px", "margin-left": "10px" }
                                }, "自动执行昼夜亮度判定、感知去重与 tsr_sign.pt 标牌检测")
                            ], -1)),
                            createBaseVNode("button", {
                                type: "button",
                                class: "btn sm secondary",
                                onClick: _cache[5] || (_cache[5] = ($event) => (createDrawerOpen.value = false))
                            }, "收起")
                        ]),
                        _cache[57] || (_cache[57] = createBaseVNode("p", {
                            class: "muted",
                            style: { "margin": "0", "font-size": "11.5px", "line-height": "1.5" }
                        }, " 零拷贝入口：选择「+ 指定自定义目录路径」并填写原始图片目录（/mnt/... 或 W:\\...）。当前清洗直接读取原始 JPG/JPEG/PNG，不复制抽帧；视频 AVI/MP4/MKV/MOV 需先在 ad_mining 抽帧成图片目录后导入。LiDAR .bin / 标定等随源片段保留，不参与图片清洗复制。 ", -1)),
                        createBaseVNode("div", _hoisted_9, [
                            createBaseVNode("div", _hoisted_10, [
                                _cache[43] || (_cache[43] = createBaseVNode("span", {
                                    class: "muted",
                                    style: { "font-size": "12px" }
                                }, "数据仓来源（已有项目或自定义目录）", -1)),
                                (clipSelection.value)
                                    ? (openBlock(), createElementBlock("div", _hoisted_11, [
                                        createTextVNode(toDisplayString(clipSelection.value.project) + " · 已锁定 " + toDisplayString(clipSelection.value.ids.length) + " 段 ", 1),
                                        createBaseVNode("button", {
                                            class: "btn secondary",
                                            onClick: _cache[6] || (_cache[6] = ($event) => (clipSelection.value = null))
                                        }, "解除选段")
                                    ]))
                                    : withDirectives((openBlock(), createElementBlock("select", {
                                        key: 1,
                                        "onUpdate:modelValue": _cache[7] || (_cache[7] = ($event) => ((selectedProject).value = $event)),
                                        style: { "width": "100%", "height": "36px" }
                                    }, [
                                        createBaseVNode("option", _hoisted_12, "全部项目（跨库 " + toDisplayString(formatNum(totalAssets.value)) + " 帧）", 1),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(projects.value, (p) => {
                                            return (openBlock(), createElementBlock("option", {
                                                key: p.id,
                                                value: p.name
                                            }, toDisplayString(p.display_name) + " (" + toDisplayString(formatNum(p.asset_count)) + " 帧) ", 9, _hoisted_13));
                                        }), 128)),
                                        _cache[42] || (_cache[42] = createBaseVNode("option", { value: "__CUSTOM_DIR__" }, "+ 指定自定义目录路径…", -1))
                                    ], 512)), [
                                        [vModelSelect, selectedProject.value]
                                    ])
                            ]),
                            createBaseVNode("div", _hoisted_14, [
                                _cache[45] || (_cache[45] = createBaseVNode("span", {
                                    class: "muted",
                                    style: { "font-size": "12px" }
                                }, "下游仿真模块", -1)),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[8] || (_cache[8] = ($event) => ((targetModule).value = $event)),
                                    disabled: !!clipSelection.value,
                                    style: { "width": "100%", "height": "36px" }
                                }, [...(_cache[44] || (_cache[44] = [
                                        createBaseVNode("option", { value: "TSR" }, "TSR 标牌", -1),
                                        createBaseVNode("option", { value: "OBJ" }, "OBJ 目标", -1),
                                        createBaseVNode("option", { value: "GND" }, "GND 标线", -1)
                                    ]))], 8, _hoisted_15), [
                                    [vModelSelect, targetModule.value]
                                ])
                            ]),
                            createBaseVNode("div", _hoisted_16, [
                                _cache[47] || (_cache[47] = createBaseVNode("span", {
                                    class: "muted",
                                    style: { "font-size": "12px" }
                                }, "国家 / 区域", -1)),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[9] || (_cache[9] = ($event) => ((country).value = $event)),
                                    style: { "width": "100%", "height": "36px" }
                                }, [
                                    (targetModule.value === 'TSR')
                                        ? (openBlock(true), createElementBlock(Fragment, { key: 0 }, renderList(availableCountries.value, (cc) => {
                                            return (openBlock(), createElementBlock("option", {
                                                key: cc,
                                                value: cc
                                            }, toDisplayString(unref(regionNames).of(cc)) + " " + toDisplayString(cc), 9, _hoisted_17));
                                        }), 128))
                                        : (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                                            _cache[46] || (_cache[46] = createStaticVNode("<option value=\"FI\">芬兰 FI</option><option value=\"DE\">德国 DE</option><option value=\"EU\">欧洲 EU</option><option value=\"CN\">中国 CN</option><option value=\"BR\">巴西 BR</option><option value=\"TH\">泰国 TH</option>", 6))
                                        ], 64))
                                ], 512), [
                                    [vModelSelect, country.value]
                                ])
                            ]),
                            (!clipSelection.value && selectedProject.value === '__CUSTOM_DIR__')
                                ? (openBlock(), createElementBlock("div", _hoisted_18, [
                                    _cache[48] || (_cache[48] = createBaseVNode("span", {
                                        class: "muted",
                                        style: { "font-size": "12px" }
                                    }, "自定义原始目录路径（支持 Linux / W:\\ 网盘路径）", -1)),
                                    withDirectives(createBaseVNode("input", {
                                        "onUpdate:modelValue": _cache[10] || (_cache[10] = ($event) => ((rawDir).value = $event)),
                                        style: { "width": "100%", "height": "36px" },
                                        placeholder: "/mnt/Data_Platform/... 或 W:\\..."
                                    }, null, 512), [
                                        [vModelText, rawDir.value]
                                    ])
                                ]))
                                : createCommentVNode("v-if", true),
                            createBaseVNode("div", _hoisted_19, [
                                _cache[49] || (_cache[49] = createBaseVNode("span", {
                                    class: "muted",
                                    style: { "font-size": "12px" }
                                }, "白天配额 (帧)", -1)),
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[11] || (_cache[11] = ($event) => ((dayQuota).value = $event)),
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
                            createBaseVNode("div", _hoisted_20, [
                                _cache[50] || (_cache[50] = createBaseVNode("span", {
                                    class: "muted",
                                    style: { "font-size": "12px" }
                                }, "夜晚配额 (帧)", -1)),
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[12] || (_cache[12] = ($event) => ((nightQuota).value = $event)),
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
                            createBaseVNode("div", _hoisted_21, [
                                _cache[51] || (_cache[51] = createBaseVNode("span", {
                                    class: "muted",
                                    style: { "font-size": "12px" }
                                }, "抽帧步长 (Stride)", -1)),
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[13] || (_cache[13] = ($event) => ((stride).value = $event)),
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
                            createBaseVNode("div", _hoisted_22, [
                                _cache[52] || (_cache[52] = createBaseVNode("span", {
                                    class: "muted",
                                    style: { "font-size": "12px" }
                                }, "去重阈值 (dHash 0-20)", -1)),
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[14] || (_cache[14] = ($event) => ((dedupThreshold).value = $event)),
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
                        ]),
                        createBaseVNode("div", _hoisted_23, [
                            createBaseVNode("div", _hoisted_24, [
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[15] || (_cache[15] = ($event) => ((poolName).value = $event)),
                                    style: { "width": "220px", "height": "34px" },
                                    placeholder: "清洗池名称（可选，留空自动命名）"
                                }, null, 512), [
                                    [vModelText, poolName.value]
                                ]),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[16] || (_cache[16] = ($event) => ((qualityPreset).value = $event)),
                                    style: { "height": "34px" },
                                    title: "准入质量与产量平衡档位"
                                }, [...(_cache[53] || (_cache[53] = [
                                        createBaseVNode("option", { value: "balanced" }, "准入档位：生产均衡 (≥28px · 日/夜 0.45/0.35)", -1),
                                        createBaseVNode("option", { value: "high_yield" }, "准入档位：高产召回 (≥20px · 日/夜 0.30/0.25)", -1),
                                        createBaseVNode("option", { value: "strict" }, "准入档位：严苛特写 (≥40px · 日/夜 0.60/0.50)", -1)
                                    ]))], 512), [
                                    [vModelSelect, qualityPreset.value]
                                ]),
                                createBaseVNode("label", _hoisted_25, [
                                    withDirectives(createBaseVNode("input", {
                                        "onUpdate:modelValue": _cache[17] || (_cache[17] = ($event) => ((incremental).value = $event)),
                                        type: "checkbox"
                                    }, null, 512), [
                                        [vModelCheckbox, incremental.value]
                                    ]),
                                    _cache[54] || (_cache[54] = createBaseVNode("span", null, "增量遍历", -1))
                                ]),
                                createBaseVNode("label", _hoisted_26, [
                                    withDirectives(createBaseVNode("input", {
                                        "onUpdate:modelValue": _cache[18] || (_cache[18] = ($event) => ((requireTsr).value = $event)),
                                        type: "checkbox"
                                    }, null, 512), [
                                        [vModelCheckbox, requireTsr.value]
                                    ]),
                                    _cache[55] || (_cache[55] = createBaseVNode("span", null, "必含 TSR 标牌", -1))
                                ]),
                                createBaseVNode("label", _hoisted_27, [
                                    withDirectives(createBaseVNode("input", {
                                        "onUpdate:modelValue": _cache[19] || (_cache[19] = ($event) => ((dedup).value = $event)),
                                        type: "checkbox"
                                    }, null, 512), [
                                        [vModelCheckbox, dedup.value]
                                    ]),
                                    _cache[56] || (_cache[56] = createBaseVNode("span", null, "感知去重", -1))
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
                            ], 8, _hoisted_28)
                        ])
                    ]))
                    : createCommentVNode("v-if", true),
                createCommentVNode(" 顶部 4 格 KPI 概览卡（与任务中心视觉统一） "),
                (activeTab.value === 'workspace')
                    ? (openBlock(), createElementBlock("div", _hoisted_29, [
                        createBaseVNode("div", _hoisted_30, [
                            _cache[58] || (_cache[58] = createBaseVNode("span", null, "Mining 索引总帧数", -1)),
                            createBaseVNode("b", null, toDisplayString(formatNum(totalAssets.value)), 1)
                        ]),
                        createBaseVNode("div", _hoisted_31, [
                            _cache[59] || (_cache[59] = createBaseVNode("span", null, "已建清洗池", -1)),
                            createBaseVNode("b", null, toDisplayString(pools.value.length), 1)
                        ]),
                        createBaseVNode("div", _hoisted_32, [
                            _cache[60] || (_cache[60] = createBaseVNode("span", null, "运行中清洗任务", -1)),
                            createBaseVNode("b", null, toDisplayString(runningPoolCount.value), 1)
                        ]),
                        createBaseVNode("div", _hoisted_33, [
                            _cache[61] || (_cache[61] = createBaseVNode("span", null, "已验证可交付帧", -1)),
                            createBaseVNode("b", null, toDisplayString(formatNum(totalDeliveredFrames.value)), 1)
                        ])
                    ]))
                    : createCommentVNode("v-if", true),
                createCommentVNode(" TAB 1: 全宽清洗池列表（无左右挤压、无下方留白） "),
                (activeTab.value === 'workspace')
                    ? (openBlock(), createElementBlock(Fragment, { key: 2 }, [
                        createBaseVNode("div", _hoisted_34, [
                            _cache[62] || (_cache[62] = createBaseVNode("div", {
                                class: "muted",
                                style: { "font-size": "12.5px" }
                            }, " 点击任意行或「质检」可侧滑分页查看全部帧与 TSR 标牌框 ", -1)),
                            createBaseVNode("div", _hoisted_35, [
                                createBaseVNode("div", _hoisted_36, [
                                    createVNode(_sfc_main$3, {
                                        name: "search",
                                        size: 14
                                    }),
                                    withDirectives(createBaseVNode("input", {
                                        "onUpdate:modelValue": _cache[20] || (_cache[20] = ($event) => ((poolQuery).value = $event)),
                                        placeholder: "搜索清洗池名称 / ID / 项目…"
                                    }, null, 512), [
                                        [vModelText, poolQuery.value]
                                    ])
                                ])
                            ])
                        ]),
                        createBaseVNode("div", _hoisted_37, [
                            createBaseVNode("table", _hoisted_38, [
                                _cache[67] || (_cache[67] = createBaseVNode("colgroup", null, [
                                    createBaseVNode("col", { style: { "width": "18%" } }),
                                    createBaseVNode("col", { style: { "width": "8.5%" } }),
                                    createBaseVNode("col", { style: { "width": "11%" } }),
                                    createBaseVNode("col", { style: { "width": "10%" } }),
                                    createBaseVNode("col", { style: { "width": "20.5%" } }),
                                    createBaseVNode("col", { style: { "width": "8%" } }),
                                    createBaseVNode("col", { style: { "width": "10.5%" } }),
                                    createBaseVNode("col", { style: { "width": "13.5%" } })
                                ], -1)),
                                _cache[68] || (_cache[68] = createBaseVNode("thead", null, [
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
                                        ? (openBlock(), createElementBlock("tr", _hoisted_39, [...(_cache[63] || (_cache[63] = [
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
                                                createBaseVNode("div", _hoisted_41, [
                                                    createBaseVNode("strong", {
                                                        title: p.name
                                                    }, toDisplayString(p.name), 9, _hoisted_42),
                                                    createBaseVNode("div", _hoisted_43, toDisplayString(p.pool_id), 1)
                                                ])
                                            ]),
                                            createBaseVNode("td", null, [
                                                createBaseVNode("span", {
                                                    class: normalizeClass(["badge", p.module.toLowerCase()])
                                                }, toDisplayString(p.module), 3)
                                            ]),
                                            createBaseVNode("td", {
                                                title: p.project
                                            }, toDisplayString(p.project), 9, _hoisted_44),
                                            createBaseVNode("td", null, [
                                                createBaseVNode("span", {
                                                    class: normalizeClass(["badge", p.state === 'running' ? 'running' : p.state === 'paused' ? 'warn' : p.state === 'failed' ? 'failed' : 'done'])
                                                }, [
                                                    createBaseVNode("i", {
                                                        class: normalizeClass(["status-lamp", p.state === 'running' ? 'running' : p.state === 'paused' ? 'warn' : p.state === 'failed' ? 'failed' : 'done'])
                                                    }, null, 2),
                                                    createTextVNode(" " + toDisplayString(p.state === "running" ? "运行中" : p.state === "paused" ? "已暂停" : p.state === "failed" ? "失败" : "已完成"), 1)
                                                ], 2)
                                            ]),
                                            createBaseVNode("td", null, [
                                                createBaseVNode("div", _hoisted_45, [
                                                    createBaseVNode("div", _hoisted_46, [
                                                        createBaseVNode("div", _hoisted_47, [
                                                            createBaseVNode("span", _hoisted_48, [
                                                                _cache[64] || (_cache[64] = createTextVNode("有效 ", -1)),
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
                                                                    _cache[66] || (_cache[66] = createBaseVNode("span", { class: "pm-sep" }, "·", -1)),
                                                                    createBaseVNode("span", _hoisted_49, [
                                                                        _cache[65] || (_cache[65] = createTextVNode("已扫 ", -1)),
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
                                            createBaseVNode("td", _hoisted_50, toDisplayString(p.dedup_ratio || 0) + "% ", 1),
                                            createBaseVNode("td", _hoisted_51, toDisplayString(formatTime(p.created_at)), 1),
                                            createBaseVNode("td", {
                                                class: "col-sticky-right",
                                                onClick: _cache[21] || (_cache[21] = withModifiers(() => { }, ["stop"]))
                                            }, [
                                                createBaseVNode("div", _hoisted_52, [
                                                    createBaseVNode("button", {
                                                        type: "button",
                                                        class: "btn sm secondary",
                                                        onClick: ($event) => (openPoolConfirm(p))
                                                    }, "质检", 8, _hoisted_53),
                                                    createBaseVNode("button", {
                                                        type: "button",
                                                        class: "btn sm",
                                                        disabled: p.state !== 'done',
                                                        onClick: ($event) => (sendToWorkbench(p))
                                                    }, "送入仿真", 8, _hoisted_54),
                                                    createBaseVNode("button", {
                                                        type: "button",
                                                        class: "icon-btn",
                                                        title: "删除",
                                                        disabled: p.state === 'running' || p.state === 'paused',
                                                        onClick: ($event) => (deletePool(p))
                                                    }, [
                                                        createVNode(_sfc_main$3, {
                                                            name: "trash",
                                                            size: 13
                                                        })
                                                    ], 8, _hoisted_55)
                                                ])
                                            ])
                                        ], 8, _hoisted_40));
                                    }), 128))
                                ])
                            ])
                        ])
                    ], 64))
                    : (activeTab.value === 'clips')
                        ? (openBlock(), createBlock(_sfc_main$1, {
                            key: 3,
                            onPool: useClips,
                            onProject: _cache[22] || (_cache[22] = ($event) => (selectedProject.value = $event))
                        }))
                        : (openBlock(), createElementBlock(Fragment, { key: 4 }, [
                            createCommentVNode(" TAB 2: 数据仓库仪表盘（Executive Data Warehouse Dashboard） "),
                            createBaseVNode("div", _hoisted_56, [
                                createCommentVNode(" 顶部 5 格数据仓核心指标 "),
                                createBaseVNode("div", _hoisted_57, [
                                    createBaseVNode("div", _hoisted_58, [
                                        _cache[69] || (_cache[69] = createBaseVNode("span", { class: "wh-kpi-label" }, "数据仓索引总量", -1)),
                                        createBaseVNode("b", _hoisted_59, toDisplayString(formatNum(totalAssets.value)), 1),
                                        createBaseVNode("span", _hoisted_60, "覆盖 " + toDisplayString(projects.value.length) + " 个区域项目 · 零拷贝直读", 1)
                                    ]),
                                    createBaseVNode("div", _hoisted_61, [
                                        _cache[70] || (_cache[70] = createBaseVNode("span", { class: "wh-kpi-label" }, "本地检测缓存库", -1)),
                                        createBaseVNode("b", _hoisted_62, toDisplayString(formatNum(cacheFrames.value)), 1),
                                        _cache[71] || (_cache[71] = createBaseVNode("span", { class: "wh-kpi-sub" }, "SQLite 预热命中 · 0ms 免重扫", -1))
                                    ]),
                                    createBaseVNode("div", _hoisted_63, [
                                        _cache[72] || (_cache[72] = createBaseVNode("span", { class: "wh-kpi-label" }, "已沉淀清洗池", -1)),
                                        createBaseVNode("b", _hoisted_64, toDisplayString(pools.value.length), 1),
                                        createBaseVNode("span", _hoisted_65, "累计验证 " + toDisplayString(formatNum(totalDeliveredFrames.value)) + " 可交付帧", 1)
                                    ]),
                                    createBaseVNode("div", _hoisted_66, [
                                        _cache[73] || (_cache[73] = createBaseVNode("span", { class: "wh-kpi-label" }, "增量游标断点", -1)),
                                        createBaseVNode("b", _hoisted_67, toDisplayString(cursorCount.value), 1),
                                        _cache[74] || (_cache[74] = createBaseVNode("span", { class: "wh-kpi-sub" }, "自动续扫历史进度 · 跨池去重", -1))
                                    ]),
                                    _cache[75] || (_cache[75] = createStaticVNode("<div class=\"wh-kpi accent-purple\"><span class=\"wh-kpi-label\">高并发清洗引擎</span><b class=\"wh-kpi-val mono\" style=\"font-size:17px;display:flex;align-items:center;gap:6px;\"><i class=\"status-lamp done\"></i> 32T · FP16 </b><span class=\"wh-kpi-sub\">RTX 4070 Ti batch=48 · ~540 Mbps</span></div>", 1))
                                ]),
                                createCommentVNode(" 区域项目数据仓矩阵卡片 "),
                                createBaseVNode("div", _hoisted_68, [
                                    createBaseVNode("div", _hoisted_69, [
                                        _cache[76] || (_cache[76] = createBaseVNode("div", null, [
                                            createBaseVNode("strong", null, "区域数据仓项目矩阵"),
                                            createBaseVNode("span", {
                                                class: "muted",
                                                style: { "font-size": "12px", "margin-left": "8px" }
                                            }, "点击任意项目卡片切换下方分布仪表盘")
                                        ], -1)),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: "btn sm",
                                            onClick: _cache[23] || (_cache[23] = ($event) => (quickCleanProject(selectedProject.value)))
                                        }, " 基于当前项目新建清洗 → ")
                                    ]),
                                    createBaseVNode("div", _hoisted_70, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(sortedProjects.value, (p) => {
                                            return (openBlock(), createElementBlock("div", {
                                                key: p.id,
                                                class: normalizeClass(["wh-proj-card", { active: selectedProject.value === p.name }]),
                                                onClick: ($event) => (selectedProject.value = p.name)
                                            }, [
                                                createBaseVNode("div", _hoisted_72, [
                                                    createBaseVNode("strong", {
                                                        title: p.display_name
                                                    }, toDisplayString(p.display_name), 9, _hoisted_73),
                                                    createBaseVNode("span", _hoisted_74, toDisplayString(projectSharePct(p.asset_count)), 1)
                                                ]),
                                                createBaseVNode("div", _hoisted_75, [
                                                    createTextVNode(toDisplayString(formatNum(p.asset_count)) + " ", 1),
                                                    _cache[77] || (_cache[77] = createBaseVNode("small", { class: "muted" }, "帧", -1))
                                                ]),
                                                createBaseVNode("div", _hoisted_76, [
                                                    createBaseVNode("span", {
                                                        class: "progress-fill",
                                                        style: normalizeStyle({ width: projectSharePct(p.asset_count) })
                                                    }, null, 4)
                                                ])
                                            ], 10, _hoisted_71));
                                        }), 128))
                                    ])
                                ]),
                                createCommentVNode(" 3 列专业可视化仪表盘（昼夜环形图 / 分辨率占比 / YOLO 热门目标排行） "),
                                (statsLoading.value)
                                    ? (openBlock(), createElementBlock("div", _hoisted_77, " 正在加载「" + toDisplayString(selectedProject.value || "全仓") + "」像素亮度与标签分布仪表盘… ", 1))
                                    : (stats.value)
                                        ? (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                                            createBaseVNode("div", _hoisted_78, [
                                                createCommentVNode(" 卡片 1：昼夜光照 SVG 环形图 "),
                                                createBaseVNode("div", _hoisted_79, [
                                                    createBaseVNode("div", _hoisted_80, [
                                                        _cache[78] || (_cache[78] = createBaseVNode("strong", null, "昼夜光照占比", -1)),
                                                        createBaseVNode("span", _hoisted_81, "抽样 " + toDisplayString(stats.value.sampled) + " 帧", 1)
                                                    ]),
                                                    createBaseVNode("div", _hoisted_82, [
                                                        (openBlock(), createElementBlock("svg", _hoisted_83, [
                                                            _cache[79] || (_cache[79] = createBaseVNode("circle", {
                                                                cx: "60",
                                                                cy: "60",
                                                                r: "46",
                                                                fill: "none",
                                                                stroke: "rgba(255,255,255,0.07)",
                                                                "stroke-width": "12"
                                                            }, null, -1)),
                                                            createBaseVNode("circle", {
                                                                cx: "60",
                                                                cy: "60",
                                                                r: "46",
                                                                fill: "none",
                                                                stroke: "#38BDF8",
                                                                "stroke-width": "12",
                                                                "stroke-linecap": "round",
                                                                "stroke-dasharray": dayNightDonut.value.dayStroke,
                                                                transform: "rotate(-90 60 60)"
                                                            }, null, 8, _hoisted_84),
                                                            (dayNightDonut.value.night > 0)
                                                                ? (openBlock(), createElementBlock("circle", {
                                                                    key: 0,
                                                                    cx: "60",
                                                                    cy: "60",
                                                                    r: "46",
                                                                    fill: "none",
                                                                    stroke: "#818CF8",
                                                                    "stroke-width": "12",
                                                                    "stroke-linecap": "round",
                                                                    "stroke-dasharray": dayNightDonut.value.nightStroke,
                                                                    "stroke-dashoffset": dayNightDonut.value.nightOffset,
                                                                    transform: "rotate(-90 60 60)"
                                                                }, null, 8, _hoisted_85))
                                                                : createCommentVNode("v-if", true),
                                                            createBaseVNode("text", _hoisted_86, toDisplayString(dayNightDonut.value.dayPct) + "% ", 1),
                                                            _cache[80] || (_cache[80] = createBaseVNode("text", {
                                                                x: "60",
                                                                y: "73",
                                                                "text-anchor": "middle",
                                                                fill: "#8BA2BA",
                                                                "font-size": "10"
                                                            }, " 白天占比 ", -1))
                                                        ])),
                                                        createBaseVNode("div", _hoisted_87, [
                                                            createBaseVNode("div", _hoisted_88, [
                                                                _cache[81] || (_cache[81] = createBaseVNode("span", {
                                                                    class: "wh-dot",
                                                                    style: { "background": "#38BDF8" }
                                                                }, null, -1)),
                                                                _cache[82] || (_cache[82] = createBaseVNode("span", null, "白天场景", -1)),
                                                                createBaseVNode("b", _hoisted_89, toDisplayString(dayNightDonut.value.day) + " (" + toDisplayString(dayNightDonut.value.dayPct) + "%)", 1)
                                                            ]),
                                                            createBaseVNode("div", _hoisted_90, [
                                                                _cache[83] || (_cache[83] = createBaseVNode("span", {
                                                                    class: "wh-dot",
                                                                    style: { "background": "#818CF8" }
                                                                }, null, -1)),
                                                                _cache[84] || (_cache[84] = createBaseVNode("span", null, "夜晚 / 暗光", -1)),
                                                                createBaseVNode("b", _hoisted_91, toDisplayString(dayNightDonut.value.night) + " (" + toDisplayString(dayNightDonut.value.nightPct) + "%)", 1)
                                                            ]),
                                                            _cache[85] || (_cache[85] = createBaseVNode("div", {
                                                                class: "wh-leg-row muted",
                                                                style: { "font-size": "11px", "margin-top": "6px" }
                                                            }, " 基于图像真实像素亮度统计 ", -1))
                                                        ])
                                                    ])
                                                ]),
                                                createCommentVNode(" 卡片 2：图像分辨率分布 "),
                                                createBaseVNode("div", _hoisted_92, [
                                                    createBaseVNode("div", _hoisted_93, [
                                                        _cache[86] || (_cache[86] = createBaseVNode("strong", null, "图像分辨率分布", -1)),
                                                        createBaseVNode("span", _hoisted_94, toDisplayString(stats.value.res_dist.length) + " 种规格", 1)
                                                    ]),
                                                    createBaseVNode("div", _hoisted_95, [
                                                        (openBlock(true), createElementBlock(Fragment, null, renderList(stats.value.res_dist, (item) => {
                                                            return (openBlock(), createElementBlock("div", {
                                                                key: item.name,
                                                                class: "wh-bar-item"
                                                            }, [
                                                                createBaseVNode("div", _hoisted_96, [
                                                                    createBaseVNode("span", null, toDisplayString(item.name), 1),
                                                                    createBaseVNode("b", _hoisted_97, toDisplayString(item.count) + " 帧", 1)
                                                                ]),
                                                                createBaseVNode("div", _hoisted_98, [
                                                                    createBaseVNode("span", {
                                                                        class: "progress-fill",
                                                                        style: normalizeStyle({ width: barPct(item.count, stats.value.res_dist) })
                                                                    }, null, 4)
                                                                ])
                                                            ]));
                                                        }), 128)),
                                                        (!stats.value.res_dist.length)
                                                            ? (openBlock(), createElementBlock("div", _hoisted_99, "暂无分辨率统计"))
                                                            : createCommentVNode("v-if", true)
                                                    ])
                                                ]),
                                                createCommentVNode(" 卡片 3：YOLO / 目标检测热门标签排行 "),
                                                createBaseVNode("div", _hoisted_100, [
                                                    _cache[87] || (_cache[87] = createBaseVNode("div", { class: "wh-chart-head" }, [
                                                        createBaseVNode("strong", null, "检测目标 Top 排行"),
                                                        createBaseVNode("span", {
                                                            class: "muted",
                                                            style: { "font-size": "11px" }
                                                        }, "点击标签快捷建池")
                                                    ], -1)),
                                                    createBaseVNode("div", _hoisted_101, [
                                                        (openBlock(true), createElementBlock(Fragment, null, renderList(stats.value.label_dist.slice(0, 8), (item) => {
                                                            return (openBlock(), createElementBlock("button", {
                                                                key: item.name,
                                                                type: "button",
                                                                class: "wh-rank-btn",
                                                                onClick: ($event) => { keyword.value = item.name; quickCleanProject(selectedProject.value); }
                                                            }, [
                                                                createBaseVNode("span", _hoisted_103, toDisplayString(item.name), 1),
                                                                createBaseVNode("div", _hoisted_104, [
                                                                    createBaseVNode("span", {
                                                                        class: "progress-fill",
                                                                        style: normalizeStyle({ width: barPct(item.count, stats.value.label_dist) })
                                                                    }, null, 4)
                                                                ]),
                                                                createBaseVNode("b", _hoisted_105, toDisplayString(item.count), 1)
                                                            ], 8, _hoisted_102));
                                                        }), 128)),
                                                        (!stats.value.label_dist.length)
                                                            ? (openBlock(), createElementBlock("div", _hoisted_106, "当前抽样暂无检测框标签"))
                                                            : createCommentVNode("v-if", true)
                                                    ])
                                                ])
                                            ]),
                                            createCommentVNode(" 抽样原图质检画廊 "),
                                            (stats.value.samples.length)
                                                ? (openBlock(), createElementBlock("div", _hoisted_107, [
                                                    createBaseVNode("div", _hoisted_108, [
                                                        createBaseVNode("strong", null, "抽样原图与标牌预览（" + toDisplayString(selectedProject.value || "全仓") + "）", 1),
                                                        _cache[88] || (_cache[88] = createBaseVNode("span", {
                                                            class: "muted mono",
                                                            style: { "font-size": "11.5px" }
                                                        }, "点击任意缩略图查看高清大图与叠框", -1))
                                                    ]),
                                                    createBaseVNode("div", _hoisted_109, [
                                                        (openBlock(true), createElementBlock(Fragment, null, renderList(stats.value.samples.slice(0, 12), (sf) => {
                                                            return (openBlock(), createElementBlock("div", {
                                                                key: sf.asset_id,
                                                                class: "wh-thumb-card",
                                                                onClick: ($event) => (previewFrame.value = sf)
                                                            }, [
                                                                createBaseVNode("img", {
                                                                    src: thumbUrl(sf.path, 360),
                                                                    alt: sf.name,
                                                                    loading: "lazy"
                                                                }, null, 8, _hoisted_111),
                                                                createBaseVNode("div", _hoisted_112, [
                                                                    createBaseVNode("span", _hoisted_113, toDisplayString(sf.time_tag), 1),
                                                                    (tsrBoxCount(sf) > 0)
                                                                        ? (openBlock(), createElementBlock("span", _hoisted_114, "TSR " + toDisplayString(tsrBoxCount(sf)) + " 框", 1))
                                                                        : (openBlock(), createElementBlock("span", _hoisted_115, toDisplayString(sf.boxes.length) + " 框", 1))
                                                                ])
                                                            ], 8, _hoisted_110));
                                                        }), 128))
                                                    ])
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
                    onClose: _cache[30] || (_cache[30] = ($event) => (inspectPool.value = null))
                }, {
                    default: withCtx(() => [
                        (inspectPool.value)
                            ? (openBlock(), createElementBlock("div", _hoisted_116, [
                                createCommentVNode(" 分布概览 + 快捷操作 "),
                                createBaseVNode("div", _hoisted_117, [
                                    createBaseVNode("div", _hoisted_118, [
                                        (inspectPool.value.module === 'TSR' && inspectPool.value.quality_summary?.detection_stats)
                                            ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                                createBaseVNode("span", null, "夜间低亮度（<48）" + toDisplayString(inspectPool.value.quality_summary.deep_night) + " 帧", 1),
                                                createBaseVNode("span", null, "缓存复筛 " + toDisplayString(inspectPool.value.quality_summary.detection_stats.cache_hits || 0) + " 帧", 1),
                                                (inspectPool.value.quality_summary.day_missing || inspectPool.value.quality_summary.night_missing)
                                                    ? (openBlock(), createElementBlock("span", _hoisted_119, " 配额缺口 日 " + toDisplayString(inspectPool.value.quality_summary.day_missing) + " / 夜 " + toDisplayString(inspectPool.value.quality_summary.night_missing), 1))
                                                    : createCommentVNode("v-if", true)
                                            ], 64))
                                            : createCommentVNode("v-if", true),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList((inspectPool.value.quality_summary?.time_dist || []), (t) => {
                                            return (openBlock(), createElementBlock("span", {
                                                key: t.name,
                                                class: "badge neutral"
                                            }, [
                                                createTextVNode(toDisplayString(t.name) + " ", 1),
                                                createBaseVNode("b", _hoisted_120, toDisplayString(t.count), 1)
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
                                        onClick: _cache[24] || (_cache[24] = ($event) => (sendToWorkbench(inspectPool.value)))
                                    }, " 确认合格 · 送入仿真 → ", 8, _hoisted_121)
                                ]),
                                createCommentVNode(" 昼夜筛选 + 分页 "),
                                createBaseVNode("div", _hoisted_122, [
                                    createBaseVNode("div", _hoisted_123, [
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: inspectTimeFilter.value === '' }),
                                            onClick: _cache[25] || (_cache[25] = ($event) => (setInspectTimeFilter('')))
                                        }, "全部", 2),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: inspectTimeFilter.value === 'day' }),
                                            onClick: _cache[26] || (_cache[26] = ($event) => (setInspectTimeFilter('day')))
                                        }, "白天", 2),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass({ active: inspectTimeFilter.value === 'night' }),
                                            onClick: _cache[27] || (_cache[27] = ($event) => (setInspectTimeFilter('night')))
                                        }, "夜晚", 2)
                                    ]),
                                    createBaseVNode("div", _hoisted_124, [
                                        createBaseVNode("span", _hoisted_125, toDisplayString(inspectFilteredTotal.value) + " 帧 · " + toDisplayString(inspectPage.value) + "/" + toDisplayString(inspectTotalPages.value) + " 页", 1),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: "btn sm secondary",
                                            disabled: inspectPage.value <= 1 || inspectLoading.value,
                                            onClick: _cache[28] || (_cache[28] = ($event) => (fetchPoolPage(inspectPool.value.pool_id, inspectPage.value - 1)))
                                        }, "上一页", 8, _hoisted_126),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: "btn sm secondary",
                                            disabled: inspectPage.value >= inspectTotalPages.value || inspectLoading.value,
                                            onClick: _cache[29] || (_cache[29] = ($event) => (fetchPoolPage(inspectPool.value.pool_id, inspectPage.value + 1)))
                                        }, "下一页", 8, _hoisted_127)
                                    ])
                                ]),
                                (inspectLoading.value)
                                    ? (openBlock(), createElementBlock("div", _hoisted_128, "正在加载本页原图与 TSR 标牌框…"))
                                    : (openBlock(), createElementBlock("div", _hoisted_129, [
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
                                                }, null, 8, _hoisted_131),
                                                createBaseVNode("div", _hoisted_132, [
                                                    createBaseVNode("span", _hoisted_133, toDisplayString(sf.time_tag), 1),
                                                    (tsrBoxCount(sf) > 0)
                                                        ? (openBlock(), createElementBlock("span", _hoisted_134, "TSR " + toDisplayString(tsrBoxCount(sf)), 1))
                                                        : (openBlock(), createElementBlock("span", _hoisted_135, "无 TSR"))
                                                ])
                                            ], 8, _hoisted_130));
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
                        key: 5,
                        style: { "position": "fixed", "inset": "0", "background": "rgba(0,0,0,0.82)", "backdrop-filter": "blur(4px)", "z-index": "1400", "display": "flex", "align-items": "center", "justify-content": "center", "padding": "24px" },
                        onClick: _cache[36] || (_cache[36] = withModifiers(($event) => (previewFrame.value = null), ["self"]))
                    }, [
                        createBaseVNode("div", _hoisted_136, [
                            createBaseVNode("div", _hoisted_137, [
                                createBaseVNode("div", _hoisted_138, [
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
                                    createBaseVNode("span", _hoisted_139, toDisplayString(previewFrame.value.time_tag), 1),
                                    createBaseVNode("span", _hoisted_140, "TSR " + toDisplayString(tsrBoxCount(previewFrame.value)) + " 框", 1)
                                ]),
                                createBaseVNode("div", _hoisted_141, [
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm secondary",
                                        onClick: _cache[31] || (_cache[31] = ($event) => (stepPreviewFrame(-1)))
                                    }, "← 上一帧"),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm secondary",
                                        onClick: _cache[32] || (_cache[32] = ($event) => (stepPreviewFrame(1)))
                                    }, "下一帧 →"),
                                    createBaseVNode("label", _hoisted_142, [
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[33] || (_cache[33] = ($event) => ((tsrOnlyBoxes).value = $event)),
                                            type: "checkbox"
                                        }, null, 512), [
                                            [vModelCheckbox, tsrOnlyBoxes.value]
                                        ]),
                                        _cache[89] || (_cache[89] = createBaseVNode("span", null, "仅 TSR", -1))
                                    ]),
                                    createBaseVNode("label", _hoisted_143, [
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[34] || (_cache[34] = ($event) => ((showBoxes).value = $event)),
                                            type: "checkbox"
                                        }, null, 512), [
                                            [vModelCheckbox, showBoxes.value]
                                        ]),
                                        _cache[90] || (_cache[90] = createBaseVNode("span", null, "显示框", -1))
                                    ]),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "btn sm secondary",
                                        onClick: _cache[35] || (_cache[35] = ($event) => (previewFrame.value = null))
                                    }, "关闭")
                                ])
                            ]),
                            createBaseVNode("div", _hoisted_144, [
                                createBaseVNode("img", {
                                    src: thumbUrl(previewFrame.value.path, 1280),
                                    alt: previewFrame.value.name,
                                    style: { "width": "100%", "display": "block" }
                                }, null, 8, _hoisted_145),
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
                                                }, null, 8, _hoisted_147),
                                                createBaseVNode("text", {
                                                    x: b.box[0],
                                                    y: Math.max(22, b.box[1] - 6),
                                                    fill: isTsrBox(b) ? '#FBBF24' : '#22C58B',
                                                    "font-size": "22",
                                                    "font-weight": "700"
                                                }, toDisplayString(isTsrBox(b) ? "TSR · " : "") + toDisplayString(b.label) + " " + toDisplayString((b.confidence * 100).toFixed(0)) + "% ", 9, _hoisted_148)
                                            ]));
                                        }), 128))
                                    ], 8, _hoisted_146))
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
