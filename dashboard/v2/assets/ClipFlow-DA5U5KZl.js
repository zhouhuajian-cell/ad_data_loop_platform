import { d as defineComponent, r as ref, o as onMounted, a as onUnmounted, A as openBlock, c as createElementBlock, e as createBaseVNode, i as withDirectives, v as vModelSelect, F as Fragment, j as renderList, t as toDisplayString, l as vModelText, b as createCommentVNode, C as normalizeClass, h as createTextVNode, q as withModifiers, x as useRoute, y as computed } from './index-Ddv8d8dM.js';

const _hoisted_1 = { class: "flow" };
const _hoisted_2 = { class: "panel" };
const _hoisted_3 = { class: "bar" };
const _hoisted_4 = ["value"];
const _hoisted_5 = ["value"];
const _hoisted_6 = ["value"];
const _hoisted_7 = ["disabled"];
const _hoisted_8 = ["value"];
const _hoisted_9 = {
    key: 0,
    class: "facets"
};
const _hoisted_10 = ["onClick"];
const _hoisted_11 = { key: 0 };
const _hoisted_12 = {
    key: 0,
    role: "alert"
};
const _hoisted_13 = { class: "bar" };
const _hoisted_14 = ["disabled"];
const _hoisted_15 = ["disabled"];
const _hoisted_16 = ["disabled"];
const _hoisted_17 = {
    key: 3,
    class: "muted"
};
const _hoisted_18 = ["disabled"];
const _hoisted_19 = ["disabled"];
const _hoisted_20 = {
    key: 1,
    class: "panel"
};
const _hoisted_21 = { class: "cards" };
const _hoisted_22 = { class: "bar" };
const _hoisted_23 = ["aria-label", "checked", "onChange"];
const _hoisted_24 = { class: "muted" };
const _hoisted_25 = ["onClick"];
const _hoisted_26 = ["src", "onClick"];
const _hoisted_27 = ["title"];
const _hoisted_28 = { class: "muted" };
const _hoisted_29 = {
    key: 0,
    class: "muted"
};
const _hoisted_30 = {
    class: "panel review",
    role: "dialog",
    "aria-label": "片段复核"
};
const _hoisted_31 = { class: "bar" };
const _hoisted_32 = ["src"];
const _hoisted_33 = { class: "bar" };
const _hoisted_34 = ["disabled"];
const _hoisted_35 = ["max"];
const _hoisted_36 = { key: 0 };
const _hoisted_37 = { class: "bar" };
const _hoisted_38 = ["disabled", "onClick"];
const _hoisted_39 = { class: "facets" };
const _sfc_main = defineComponent({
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
            return (openBlock(), createElementBlock("div", _hoisted_1, [
                createBaseVNode("div", _hoisted_2, [
                    createBaseVNode("div", _hoisted_3, [
                        withDirectives(createBaseVNode("select", {
                            "onUpdate:modelValue": _cache[0] || (_cache[0] = ($event) => ((project).value = $event)),
                            "aria-label": "项目",
                            onChange: reset
                        }, [
                            (openBlock(true), createElementBlock(Fragment, null, renderList(data.value?.projects, (p) => {
                                return (openBlock(), createElementBlock("option", {
                                    key: p.project,
                                    value: p.project
                                }, toDisplayString(p.project), 9, _hoisted_4));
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
                                }, toDisplayString(label), 9, _hoisted_5);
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
                                }, toDisplayString(labels[key] || key) + " · " + toDisplayString(count), 9, _hoisted_6));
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
                        }, toDisplayString(data.value?.syncing ? '同步中…' : '同步索引'), 9, _hoisted_7),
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
                                    }, toDisplayString(labels[state] || '已判定') + " " + toDisplayString(data.value?.jobs?.[state] || 0), 9, _hoisted_8);
                                }), 64))
                            ], 544)), [
                                [vModelSelect, job.value]
                            ])
                            : createCommentVNode("v-if", true)
                    ]),
                    (data.value)
                        ? (openBlock(), createElementBlock("div", _hoisted_9, [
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
                                ], 10, _hoisted_10));
                            }), 128)),
                            (!data.value.facets.length)
                                ? (openBlock(), createElementBlock("small", _hoisted_11, "当前维度尚无标签"))
                                : createCommentVNode("v-if", true)
                        ]))
                        : createCommentVNode("v-if", true),
                    _cache[22] || (_cache[22] = createBaseVNode("small", { class: "muted" }, "全项目标签分布 · 同一片段可有多个标签，未标注片段不计入标签数", -1))
                ]),
                (error.value || data.value?.sync_error)
                    ? (openBlock(), createElementBlock("div", _hoisted_12, [
                        createTextVNode(toDisplayString(error.value || '索引更新失败，仍使用上次快照') + " ", 1),
                        createBaseVNode("button", {
                            class: "btn secondary",
                            onClick: _cache[10] || (_cache[10] = ($event) => (load(page.value)))
                        }, "刷新")
                    ]))
                    : createCommentVNode("v-if", true),
                createBaseVNode("div", _hoisted_13, [
                    createBaseVNode("strong", null, toDisplayString(loading.value ? '加载中…' : (data.value?.total || 0).toLocaleString() + ' 段'), 1),
                    createBaseVNode("button", {
                        class: "btn secondary",
                        onClick: _cache[11] || (_cache[11] = ($event) => (data.value.items.forEach((x) => { if (!selected.value[x.id])
                            pick(x); }))),
                        disabled: !data.value || loading.value
                    }, "选本页", 8, _hoisted_14),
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
                        }, "7B 判定", 8, _hoisted_15))
                        : createCommentVNode("v-if", true),
                    (ids.value.length)
                        ? (openBlock(), createElementBlock("button", {
                            key: 2,
                            class: "btn",
                            disabled: !ready.value,
                            title: "仅通过的片段可建池",
                            onClick: _cache[14] || (_cache[14] = ($event) => (emit('pool', project.value, ids.value)))
                        }, "按选段建池", 8, _hoisted_16))
                        : createCommentVNode("v-if", true),
                    (ids.value.length && !ready.value)
                        ? (openBlock(), createElementBlock("span", _hoisted_17, "仅自动或人工通过可建池"))
                        : createCommentVNode("v-if", true),
                    createBaseVNode("button", {
                        class: "btn secondary prev",
                        disabled: page.value <= 1 || loading.value,
                        onClick: _cache[15] || (_cache[15] = ($event) => (load(page.value - 1)))
                    }, "上一页", 8, _hoisted_18),
                    createBaseVNode("span", null, toDisplayString(page.value) + " / " + toDisplayString(Math.max(1, Math.ceil((data.value?.total || 0) / 12))), 1),
                    createBaseVNode("button", {
                        class: "btn secondary",
                        disabled: !data.value || page.value * 12 >= data.value.total || loading.value,
                        onClick: _cache[16] || (_cache[16] = ($event) => (load(page.value + 1)))
                    }, "下一页", 8, _hoisted_19)
                ]),
                (data.value && !data.value.total && !loading.value)
                    ? (openBlock(), createElementBlock("div", _hoisted_20, [
                        _cache[23] || (_cache[23] = createTextVNode("当前条件没有匹配片段 ", -1)),
                        createBaseVNode("button", {
                            class: "btn secondary",
                            onClick: reset
                        }, "清除筛选")
                    ]))
                    : createCommentVNode("v-if", true),
                createBaseVNode("div", _hoisted_21, [
                    (openBlock(true), createElementBlock(Fragment, null, renderList(data.value?.items, (x) => {
                        return (openBlock(), createElementBlock("article", {
                            key: x.id,
                            class: normalizeClass(["panel", { chosen: selected.value[x.id] }])
                        }, [
                            createBaseVNode("div", _hoisted_22, [
                                createBaseVNode("input", {
                                    type: "checkbox",
                                    "aria-label": x.name,
                                    checked: !!selected.value[x.id],
                                    onChange: ($event) => (pick(x))
                                }, null, 40, _hoisted_23),
                                createBaseVNode("span", null, toDisplayString(labels[x.state] || labels[x.status] || x.status), 1),
                                createBaseVNode("small", _hoisted_24, toDisplayString(x.n) + " 帧", 1),
                                createBaseVNode("button", {
                                    class: "btn secondary prev",
                                    onClick: ($event) => (inspect(x))
                                }, "查看 / 复核", 8, _hoisted_25)
                            ]),
                            createBaseVNode("img", {
                                loading: "lazy",
                                decoding: "async",
                                src: image(x.id),
                                alt: "预览不可用",
                                onClick: ($event) => (inspect(x))
                            }, null, 8, _hoisted_26),
                            createBaseVNode("div", {
                                title: x.video
                            }, toDisplayString(x.name), 9, _hoisted_27),
                            createBaseVNode("small", _hoisted_28, toDisplayString([...(x.tags.time || []), ...(x.tags.weather || []), ...(x.tags[dim.value] || [])].filter((v, i, a) => a.indexOf(v) === i).join(' · ') || '暂无标签'), 1),
                            (x.sim?.length)
                                ? (openBlock(), createElementBlock("small", _hoisted_29, "仿真：" + toDisplayString(x.sim[0].job) + " · " + toDisplayString(x.sim[0].status), 1))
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
                        createBaseVNode("section", _hoisted_30, [
                            createBaseVNode("div", _hoisted_31, [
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
                            }, null, 8, _hoisted_32),
                            createBaseVNode("div", _hoisted_33, [
                                createBaseVNode("button", {
                                    class: "btn",
                                    disabled: (detail.value.n || 1) <= 1,
                                    onClick: togglePlay
                                }, toDisplayString(buffering.value ? `缓冲中 ${bufferDone.value}/${detail.value.n}` : playing.value ? "暂停" : "播放"), 9, _hoisted_34),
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
                                }, null, 40, _hoisted_35), [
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
                                ? (openBlock(), createElementBlock("p", _hoisted_36, toDisplayString(detail.value.error), 1))
                                : createCommentVNode("v-if", true),
                            createBaseVNode("div", _hoisted_37, [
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
                                    }, toDisplayString(labels[a] || '7B 判定'), 9, _hoisted_38);
                                }), 64))
                            ]),
                            createBaseVNode("div", _hoisted_39, [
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

export { _sfc_main as _ };
