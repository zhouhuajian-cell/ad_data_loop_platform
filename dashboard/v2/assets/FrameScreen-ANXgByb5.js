import { d as defineComponent, w as watch, k as onMounted, l as onUnmounted, o as openBlock, c as createElementBlock, b as createBaseVNode, q as withDirectives, v as vModelSelect, s as vModelText, F as Fragment, p as renderList, t as toDisplayString, B as withModifiers, V as isRef, E as normalizeStyle, f as createCommentVNode, n as normalizeClass, D as createTextVNode, r as ref, i as computed } from './index-DArLrrzW.js';

const _hoisted_1 = { class: "screen" };
const _hoisted_2 = { class: "panel form" };
const _hoisted_3 = { class: "line" };
const _hoisted_4 = ["value"];
const _hoisted_5 = {
    key: 0,
    class: "pic"
};
const _hoisted_6 = ["src"];
const _hoisted_7 = { class: "muted" };
const _hoisted_8 = {
    key: 1,
    class: "line"
};
const _hoisted_9 = ["onClick"];
const _hoisted_10 = { class: "line" };
const _hoisted_11 = { key: 0 };
const _hoisted_12 = { key: 1 };
const _hoisted_13 = ["disabled"];
const _hoisted_14 = {
    key: 0,
    class: "alert-box danger"
};
const _hoisted_15 = { class: "line" };
const _hoisted_16 = ["value", "disabled"];
const _hoisted_17 = ["value"];
const _hoisted_18 = {
    key: 0,
    class: "muted"
};
const _hoisted_19 = ["href"];
const _hoisted_20 = ["disabled"];
const _hoisted_21 = { class: "line muted" };
const _hoisted_22 = ["src"];
const _hoisted_23 = { class: "path" };
const _hoisted_24 = { key: 1 };
const _hoisted_25 = {
    key: 0,
    class: "alert-box danger"
};
const _hoisted_26 = {
    key: 1,
    class: "muted"
};
const _hoisted_27 = {
    key: 2,
    class: "grid"
};
const _hoisted_28 = ["onClick"];
const _hoisted_29 = { class: "pic" };
const _hoisted_30 = ["src"];
const _hoisted_31 = { class: "line" };
const _hoisted_32 = { key: 0 };
const _hoisted_33 = ["title"];
const _hoisted_34 = {
    key: 0,
    class: "line"
};
const _hoisted_35 = ["disabled", "onClick"];
const _hoisted_36 = ["disabled", "onClick"];
const _hoisted_37 = {
    key: 3,
    class: "line pager"
};
const _hoisted_38 = ["disabled"];
const _hoisted_39 = ["disabled"];
const _hoisted_40 = { class: "line" };
const _hoisted_41 = {
    key: 0,
    class: "alert-box danger"
};
const _hoisted_42 = { class: "pic" };
const _hoisted_43 = ["src"];
const _hoisted_44 = { class: "line" };
const _hoisted_45 = { class: "path" };
const _hoisted_46 = { class: "line pager" };
const _hoisted_47 = ["disabled"];
const _hoisted_48 = ["disabled"];
const base = "/api/frame-screen";
const _sfc_main = defineComponent({
    __name: 'FrameScreen',
    props: {
        projects: { type: Array, required: true },
        mode: { type: String, required: true }
    },
    setup(__props) {
        const props = __props;
        const source = ref("directory"), directory = ref(""), project = ref(""), labels = ref([]);
        const options = ["减速带", "锥桶", "水马", "路桩", "防撞桶", "施工围挡", "道路落物", "轮胎", "三角警示牌"];
        const limit = ref(500), stride = ref(1), similarity = ref(.72), confidence = ref(.35);
        const picture = ref(""), input = ref(), preview = ref();
        const region = ref(null);
        let origin = null;
        const imageMode = computed(() => props.mode === "image");
        const job = ref(), jobs = ref([]), page = ref(1), idx = ref(-1), busy = ref(false), error = ref(""), notice = ref("");
        const selected = computed(() => job.value?.rows?.[idx.value]);
        const pages = computed(() => Math.max(1, Math.ceil((job.value?.matched || 0) / 15)));
        const locked = computed(() => !job.value?.rows || !["review", "failed"].includes(job.value.state));
        const statuses = { queued: "等待 GPU", running: "检索中", empty: "无匹配", review: "人工确认", packing: "打包校验中", delivered: "已交付", failed: "失败", stopped: "已停止" };
        let timer, seq = 0;
        async function api(query = "", body) {
            const res = await fetch(base + query, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : { cache: "no-store" });
            const value = await res.json();
            if (!value.ok)
                throw Error(value.error || "加载失败");
            return value;
        }
        function update(j) {
            job.value = j;
            jobs.value = [j, ...jobs.value.filter(t => t.id !== j.id)];
        }
        async function open(id, p = 1, pos = -1) {
            const n = ++seq;
            try {
                const result = await api("?id=" + id + "&page=" + p);
                if (n !== seq)
                    return;
                update(result.job);
                page.value = p;
                idx.value = pos;
                error.value = "";
            }
            catch (e) {
                if (seq === n)
                    error.value = e.message;
            }
        }
        async function init() {
            const n = ++seq;
            idx.value = -1;
            job.value = null;
            notice.value = "";
            error.value = "";
            try {
                const r = await api();
                if (n !== seq)
                    return;
                jobs.value = r.jobs.filter((j) => j.config.mode === props.mode);
                if (jobs.value.length)
                    await open(jobs.value[0].id);
            }
            catch (e) {
                error.value = e.message;
            }
        }
        watch(() => props.mode, init);
        function pick(file) {
            if (!file)
                return;
            if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
                error.value = "请使用 JPG、PNG 或 WebP";
                return;
            }
            const url = URL.createObjectURL(file), img = new Image();
            img.onload = () => {
                URL.revokeObjectURL(url);
                if (Math.min(img.width, img.height) < 32) {
                    error.value = "参考图短边至少 32 像素";
                    return;
                }
                const c = document.createElement("canvas"), scale = Math.min(1, 1600 / Math.max(img.width, img.height));
                c.width = Math.round(img.width * scale);
                c.height = Math.round(img.height * scale);
                c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
                picture.value = c.toDataURL("image/jpeg", .96);
                region.value = null;
                error.value = "";
            };
            img.onerror = () => { URL.revokeObjectURL(url); error.value = "参考图无法读取"; };
            img.src = url;
        }
        function point(e) {
            const b = preview.value.getBoundingClientRect();
            return [(e.clientX - b.left) / b.width, (e.clientY - b.top) / b.height].map(v => Math.min(1, Math.max(0, v)));
        }
        function begin(e) {
            preview.value.setPointerCapture(e.pointerId);
            origin = point(e);
            region.value = null;
        }
        function draw(e) {
            if (!origin)
                return;
            const [a, b] = origin, [x, y] = point(e);
            region.value = [Math.min(a, x), Math.min(b, y), Math.abs(x - a), Math.abs(y - b)];
        }
        function reference() {
            const im = preview.value;
            if (!im || !im.naturalWidth)
                throw Error("请先上传参考图");
            const [x, y, w, h] = region.value || [0, 0, 1, 1];
            const c = document.createElement("canvas");
            c.width = im.naturalWidth * w;
            c.height = im.naturalHeight * h;
            if (Math.min(c.width, c.height) < 32)
                throw Error("框选区域过小，请放大选区");
            c.getContext("2d").drawImage(im, im.naturalWidth * x, im.naturalHeight * y, c.width, c.height, 0, 0, c.width, c.height);
            return c.toDataURL("image/jpeg", .96).split(",")[1];
        }
        async function action(name, data = {}) {
            if (busy.value)
                return;
            busy.value = true;
            error.value = "";
            notice.value = "";
            const n = ++seq;
            try {
                const body = { id: job.value?.id, action: name, page: page.value, ...data };
                if (name === "search") {
                    if (source.value === "directory" ? !directory.value.trim() : !project.value)
                        throw Error("请填写源数据路径或选择项目");
                    if (!imageMode.value && !labels.value.length)
                        throw Error("请至少选择一种物体");
                    Object.assign(body, { mode: props.mode, limit: limit.value, stride: stride.value, similarity: similarity.value, confidence: confidence.value,
                        project: source.value === "project" ? project.value : "", directory: source.value === "directory" ? directory.value.trim() : "",
                        labels: imageMode.value ? [] : labels.value, reference: imageMode.value ? reference() : undefined });
                }
                const r = await api("", body);
                if (n !== seq)
                    return;
                update(r.job);
                if (name === "search") {
                    page.value = 1;
                    idx.value = -1;
                }
                if (name === "review" && idx.value >= 0 && data.decision)
                    await move(1);
            }
            catch (e) {
                error.value = e.message;
            }
            finally {
                busy.value = false;
            }
        }
        function decide(row, d) { return action("review", { sha256: row.sha256, decision: row.decision === d ? "" : d }); }
        async function move(step) {
            const j = idx.value + step;
            if (j >= 0 && j < job.value.rows.length)
                idx.value = j;
            else if (page.value + step >= 1 && page.value + step <= pages.value)
                await open(job.value.id, page.value + step, step < 0 ? 14 : 0);
        }
        function keys(e) {
            if (!selected.value || busy.value)
                return;
            if (e.key === "Escape")
                idx.value = -1;
            if (e.key === "ArrowLeft")
                void move(-1);
            if (e.key === "ArrowRight")
                void move(1);
        }
        function paste(e) { if (imageMode.value && idx.value < 0 && e.clipboardData?.files[0])
            pick(e.clipboardData.files[0]); }
        function url(row, thumb = false) { return base + "?id=" + job.value.id + "&image=" + row.sha256 + (thumb ? "&thumb=1" : ""); }
        function box(row, h) {
            const [x, y, r, b] = h.box;
            return { left: 100 * x / row.width + "%", top: 100 * y / row.height + "%", width: 100 * (r - x) / row.width + "%", height: 100 * (b - y) / row.height + "%" };
        }
        function copy(text) {
            const el = document.createElement("textarea");
            el.value = text;
            document.body.appendChild(el);
            el.select();
            notice.value = document.execCommand("copy") ? "已复制源路径" : "请选中路径复制";
            el.remove();
        }
        onMounted(() => {
            void init();
            window.addEventListener("paste", paste);
            window.addEventListener("keydown", keys);
            timer = window.setInterval(() => { if (!document.hidden && !busy.value && ["running", "queued", "packing"].includes(job.value?.state))
                void open(job.value.id, page.value); }, 3000);
        });
        onUnmounted(() => { seq++; clearInterval(timer); window.removeEventListener("paste", paste); window.removeEventListener("keydown", keys); });
        return (_ctx, _cache) => {
            return (openBlock(), createElementBlock("section", _hoisted_1, [
                createBaseVNode("div", _hoisted_2, [
                    createBaseVNode("div", _hoisted_3, [
                        withDirectives(createBaseVNode("select", {
                            "onUpdate:modelValue": _cache[0] || (_cache[0] = ($event) => ((source).value = $event))
                        }, [...(_cache[27] || (_cache[27] = [
                                createBaseVNode("option", { value: "directory" }, "源数据路径", -1),
                                createBaseVNode("option", { value: "project" }, "数据仓库项目", -1)
                            ]))], 512), [
                            [vModelSelect, source.value]
                        ]),
                        (source.value === 'directory')
                            ? withDirectives((openBlock(), createElementBlock("input", {
                                key: 0,
                                class: "grow",
                                "onUpdate:modelValue": _cache[1] || (_cache[1] = ($event) => ((directory).value = $event)),
                                placeholder: "粘贴服务器挂载目录或网盘路径，例如 /mnt/logs_new/022_Mexico"
                            }, null, 512)), [
                                [vModelText, directory.value]
                            ])
                            : withDirectives((openBlock(), createElementBlock("select", {
                                key: 1,
                                class: "grow",
                                "onUpdate:modelValue": _cache[2] || (_cache[2] = ($event) => ((project).value = $event))
                            }, [
                                _cache[28] || (_cache[28] = createBaseVNode("option", { value: "" }, "选择项目", -1)),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(__props.projects, (p) => {
                                    return (openBlock(), createElementBlock("option", {
                                        key: p.name,
                                        value: p.name
                                    }, toDisplayString(p.display_name || p.name) + " · " + toDisplayString(p.asset_count) + " 帧", 9, _hoisted_4));
                                }), 128))
                            ], 512)), [
                                [vModelSelect, project.value]
                            ])
                    ]),
                    (imageMode.value)
                        ? (openBlock(), createElementBlock("div", {
                            key: 0,
                            class: "drop line",
                            onDrop: _cache[8] || (_cache[8] = withModifiers(($event) => (pick($event.dataTransfer?.files[0])), ["prevent"])),
                            onDragover: _cache[9] || (_cache[9] = withModifiers(() => { }, ["prevent"]))
                        }, [
                            createBaseVNode("input", {
                                hidden: "",
                                type: "file",
                                accept: "image/png,image/jpeg,image/webp",
                                ref_key: "input",
                                ref: input,
                                onChange: _cache[3] || (_cache[3] = ($event) => { pick(input.value?.files?.[0]); if (input.value)
                                    input.value.value = ''; })
                            }, null, 544),
                            (picture.value)
                                ? (openBlock(), createElementBlock("div", _hoisted_5, [
                                    createBaseVNode("img", {
                                        ref_key: "preview",
                                        ref: preview,
                                        src: picture.value,
                                        draggable: "false",
                                        onPointerdown: withModifiers(begin, ["prevent"]),
                                        onPointermove: draw,
                                        onPointerup: _cache[4] || (_cache[4] = ($event) => (isRef(origin)
                                            ? origin.value = null : origin = null)),
                                        onPointercancel: _cache[5] || (_cache[5] = ($event) => (isRef(origin)
                                            ? origin.value = null : origin = null))
                                    }, null, 40, _hoisted_6),
                                    (region.value)
                                        ? (openBlock(), createElementBlock("i", {
                                            key: 0,
                                            style: normalizeStyle({ left: region.value[0] * 100 + '%', top: region.value[1] * 100 + '%', width: region.value[2] * 100 + '%', height: region.value[3] * 100 + '%' })
                                        }, null, 4))
                                        : createCommentVNode("v-if", true)
                                ]))
                                : createCommentVNode("v-if", true),
                            createBaseVNode("button", {
                                class: "btn secondary",
                                onClick: _cache[6] || (_cache[6] = ($event) => (input.value?.click()))
                            }, toDisplayString(picture.value ? '换图' : '上传参考图'), 1),
                            (region.value)
                                ? (openBlock(), createElementBlock("button", {
                                    key: 1,
                                    class: "btn secondary",
                                    onClick: _cache[7] || (_cache[7] = ($event) => (region.value = null))
                                }, "使用整图"))
                                : createCommentVNode("v-if", true),
                            createBaseVNode("span", _hoisted_7, toDisplayString(picture.value ? '在图上拖动框选目标，或直接用整图搜索' : '可拖入图片或 Ctrl + V 粘贴，支持 JPG、PNG、WebP'), 1)
                        ], 32))
                        : (openBlock(), createElementBlock("div", _hoisted_8, [
                            (openBlock(), createElementBlock(Fragment, null, renderList(options, (k) => {
                                return createBaseVNode("button", {
                                    key: k,
                                    class: normalizeClass(["btn sm", { secondary: !labels.value.includes(k) }]),
                                    onClick: ($event) => (labels.value = labels.value.includes(k) ? labels.value.filter(x => x !== k) : [...labels.value, k])
                                }, toDisplayString(k), 11, _hoisted_9);
                            }), 64)),
                            _cache[29] || (_cache[29] = createBaseVNode("span", { class: "muted" }, "多选匹配任一物体", -1))
                        ])),
                    createBaseVNode("div", _hoisted_10, [
                        createBaseVNode("label", null, [
                            _cache[30] || (_cache[30] = createTextVNode("扫描上限 ", -1)),
                            withDirectives(createBaseVNode("input", {
                                type: "number",
                                min: "0",
                                "onUpdate:modelValue": _cache[10] || (_cache[10] = ($event) => ((limit).value = $event))
                            }, null, 512), [
                                [
                                    vModelText,
                                    limit.value,
                                    void 0,
                                    { number: true }
                                ]
                            ]),
                            _cache[31] || (_cache[31] = createTextVNode(" 帧，0 为全部", -1))
                        ]),
                        createBaseVNode("label", null, [
                            _cache[32] || (_cache[32] = createTextVNode("每 ", -1)),
                            withDirectives(createBaseVNode("input", {
                                type: "number",
                                min: "1",
                                "onUpdate:modelValue": _cache[11] || (_cache[11] = ($event) => ((stride).value = $event))
                            }, null, 512), [
                                [
                                    vModelText,
                                    stride.value,
                                    void 0,
                                    { number: true }
                                ]
                            ]),
                            _cache[33] || (_cache[33] = createTextVNode(" 帧取 1 帧", -1))
                        ]),
                        (imageMode.value)
                            ? (openBlock(), createElementBlock("label", _hoisted_11, [
                                _cache[34] || (_cache[34] = createTextVNode("最低相似度 ", -1)),
                                withDirectives(createBaseVNode("input", {
                                    type: "number",
                                    step: ".01",
                                    min: ".5",
                                    max: "1",
                                    "onUpdate:modelValue": _cache[12] || (_cache[12] = ($event) => ((similarity).value = $event))
                                }, null, 512), [
                                    [
                                        vModelText,
                                        similarity.value,
                                        void 0,
                                        { number: true }
                                    ]
                                ])
                            ]))
                            : (openBlock(), createElementBlock("label", _hoisted_12, [
                                _cache[35] || (_cache[35] = createTextVNode("检测阈值 ", -1)),
                                withDirectives(createBaseVNode("input", {
                                    type: "number",
                                    step: ".05",
                                    min: ".25",
                                    max: ".95",
                                    "onUpdate:modelValue": _cache[13] || (_cache[13] = ($event) => ((confidence).value = $event))
                                }, null, 512), [
                                    [
                                        vModelText,
                                        confidence.value,
                                        void 0,
                                        { number: true }
                                    ]
                                ])
                            ])),
                        createBaseVNode("button", {
                            class: "btn primary right",
                            disabled: busy.value,
                            onClick: _cache[14] || (_cache[14] = ($event) => (action('search')))
                        }, toDisplayString(imageMode.value ? '开始搜图' : '开始筛帧'), 9, _hoisted_13)
                    ])
                ]),
                (error.value)
                    ? (openBlock(), createElementBlock("p", _hoisted_14, toDisplayString(error.value), 1))
                    : createCommentVNode("v-if", true),
                (job.value)
                    ? (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                        createBaseVNode("div", _hoisted_15, [
                            createBaseVNode("select", {
                                value: job.value.id,
                                onChange: _cache[15] || (_cache[15] = ($event) => (open($event.target.value))),
                                disabled: busy.value
                            }, [
                                (openBlock(true), createElementBlock(Fragment, null, renderList(jobs.value, (j) => {
                                    return (openBlock(), createElementBlock("option", {
                                        key: j.id,
                                        value: j.id
                                    }, toDisplayString(new Date(j.created * 1000).toLocaleString()) + " · " + toDisplayString(j.config.mode === 'image' ? '以图搜图' : j.config.labels.join(' / ')) + " · " + toDisplayString(statuses[j.state]), 9, _hoisted_17));
                                }), 128))
                            ], 40, _hoisted_16),
                            createBaseVNode("span", null, toDisplayString(statuses[job.value.state]) + " · 已扫描 " + toDisplayString(job.value.scanned) + " · 候选 " + toDisplayString(job.value.matched) + " · 已确认 " + toDisplayString(job.value.confirmed || 0) + " · 已排除 " + toDisplayString(job.value.excluded || 0), 1),
                            (job.value.unreadable)
                                ? (openBlock(), createElementBlock("span", _hoisted_18, "不可读 " + toDisplayString(job.value.unreadable), 1))
                                : createCommentVNode("v-if", true),
                            (['queued', 'running'].includes(job.value.state))
                                ? (openBlock(), createElementBlock("button", {
                                    key: 1,
                                    class: "btn secondary right",
                                    onClick: _cache[16] || (_cache[16] = ($event) => (action('stop')))
                                }, "停止检索"))
                                : (job.value.state === 'delivered')
                                    ? (openBlock(), createElementBlock("a", {
                                        key: 2,
                                        class: "btn right",
                                        href: base + '?id=' + job.value.id + '&download=1'
                                    }, "下载原图与清单 · " + toDisplayString(job.value.delivered) + " 帧", 9, _hoisted_19))
                                    : (!locked.value)
                                        ? (openBlock(), createElementBlock("button", {
                                            key: 3,
                                            class: "btn right",
                                            disabled: !job.value.confirmed || busy.value,
                                            onClick: _cache[17] || (_cache[17] = ($event) => (action('export')))
                                        }, "打包已确认原图 · " + toDisplayString(job.value.confirmed), 9, _hoisted_20))
                                        : createCommentVNode("v-if", true)
                        ]),
                        createBaseVNode("div", _hoisted_21, [
                            (imageMode.value)
                                ? (openBlock(), createElementBlock("img", {
                                    key: 0,
                                    src: base + '?id=' + job.value.id + '&reference=1',
                                    alt: "本次检索参考图",
                                    style: { "max-width": "100px", "max-height": "64px" }
                                }, null, 8, _hoisted_22))
                                : createCommentVNode("v-if", true),
                            createBaseVNode("span", _hoisted_23, "来源 · " + toDisplayString(job.value.config.directory || job.value.config.project), 1),
                            (job.value.rows)
                                ? (openBlock(), createElementBlock("span", _hoisted_24, toDisplayString(imageMode.value ? '相似度' : '检测置信度') + "从高到低 · 仅交付人工确认的原图", 1))
                                : createCommentVNode("v-if", true)
                        ]),
                        (job.value.error)
                            ? (openBlock(), createElementBlock("p", _hoisted_25, toDisplayString(job.value.error), 1))
                            : createCommentVNode("v-if", true),
                        (job.value.state === 'empty')
                            ? (openBlock(), createElementBlock("p", _hoisted_26, "没有符合条件的图片"))
                            : createCommentVNode("v-if", true),
                        (job.value.rows)
                            ? (openBlock(), createElementBlock("div", _hoisted_27, [
                                (openBlock(true), createElementBlock(Fragment, null, renderList(job.value.rows, (r, i) => {
                                    return (openBlock(), createElementBlock("article", {
                                        key: r.sha256,
                                        class: normalizeClass(r.decision)
                                    }, [
                                        createBaseVNode("button", {
                                            class: "photo",
                                            onClick: ($event) => (idx.value = i)
                                        }, [
                                            createBaseVNode("span", _hoisted_29, [
                                                createBaseVNode("img", {
                                                    src: url(r, true),
                                                    loading: "lazy"
                                                }, null, 8, _hoisted_30),
                                                (openBlock(true), createElementBlock(Fragment, null, renderList(r.hits, (h, k) => {
                                                    return (openBlock(), createElementBlock("i", {
                                                        key: k,
                                                        style: normalizeStyle(box(r, h))
                                                    }, null, 4));
                                                }), 128))
                                            ])
                                        ], 8, _hoisted_28),
                                        createBaseVNode("div", _hoisted_31, [
                                            createBaseVNode("b", null, toDisplayString(imageMode.value ? '相似度' : r.hits[0].label) + " " + toDisplayString((100 * r.score).toFixed(1)) + "%", 1),
                                            (r.decision)
                                                ? (openBlock(), createElementBlock("span", _hoisted_32, toDisplayString(r.decision === 'yes' ? '已确认' : '已排除'), 1))
                                                : createCommentVNode("v-if", true)
                                        ]),
                                        createBaseVNode("div", {
                                            class: "file muted",
                                            title: r.path
                                        }, toDisplayString(r.path.split('/').pop()), 9, _hoisted_33),
                                        (!locked.value)
                                            ? (openBlock(), createElementBlock("div", _hoisted_34, [
                                                createBaseVNode("button", {
                                                    class: "btn sm",
                                                    disabled: busy.value,
                                                    onClick: ($event) => (decide(r, 'yes'))
                                                }, toDisplayString(r.decision === 'yes' ? '撤销确认' : '确认'), 9, _hoisted_35),
                                                createBaseVNode("button", {
                                                    class: "btn sm secondary",
                                                    disabled: busy.value,
                                                    onClick: ($event) => (decide(r, 'no'))
                                                }, toDisplayString(r.decision === 'no' ? '撤销排除' : '排除'), 9, _hoisted_36)
                                            ]))
                                            : createCommentVNode("v-if", true)
                                    ], 2));
                                }), 128))
                            ]))
                            : createCommentVNode("v-if", true),
                        (pages.value > 1 && job.value.rows)
                            ? (openBlock(), createElementBlock("div", _hoisted_37, [
                                createBaseVNode("button", {
                                    class: "btn secondary",
                                    disabled: page.value === 1 || busy.value,
                                    onClick: _cache[18] || (_cache[18] = ($event) => (open(job.value.id, page.value - 1)))
                                }, "上一页", 8, _hoisted_38),
                                createTextVNode(toDisplayString(page.value) + " / " + toDisplayString(pages.value), 1),
                                createBaseVNode("button", {
                                    class: "btn secondary",
                                    disabled: page.value >= pages.value || busy.value,
                                    onClick: _cache[19] || (_cache[19] = ($event) => (open(job.value.id, page.value + 1)))
                                }, "下一页", 8, _hoisted_39)
                            ]))
                            : createCommentVNode("v-if", true),
                        (selected.value)
                            ? (openBlock(), createElementBlock("div", {
                                key: 4,
                                class: "viewer",
                                onClick: _cache[26] || (_cache[26] = withModifiers(($event) => (idx.value = -1), ["self"]))
                            }, [
                                createBaseVNode("div", _hoisted_40, [
                                    createBaseVNode("b", null, toDisplayString((page.value - 1) * 15 + idx.value + 1) + " / " + toDisplayString(job.value.matched), 1),
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(selected.value.hits, (h, i) => {
                                        return (openBlock(), createElementBlock("span", { key: i }, toDisplayString(h.label) + " " + toDisplayString((100 * h.score).toFixed(1)) + "%", 1));
                                    }), 128)),
                                    createBaseVNode("button", {
                                        class: "btn secondary right",
                                        onClick: _cache[20] || (_cache[20] = ($event) => (idx.value = -1))
                                    }, "关闭")
                                ]),
                                (error.value)
                                    ? (openBlock(), createElementBlock("p", _hoisted_41, toDisplayString(error.value), 1))
                                    : createCommentVNode("v-if", true),
                                createBaseVNode("div", _hoisted_42, [
                                    createBaseVNode("img", {
                                        src: url(selected.value)
                                    }, null, 8, _hoisted_43),
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(selected.value.hits, (h, i) => {
                                        return (openBlock(), createElementBlock("i", {
                                            key: i,
                                            style: normalizeStyle(box(selected.value, h))
                                        }, null, 4));
                                    }), 128))
                                ]),
                                createBaseVNode("div", _hoisted_44, [
                                    createBaseVNode("span", _hoisted_45, toDisplayString(selected.value.path), 1),
                                    createBaseVNode("button", {
                                        class: "btn sm secondary",
                                        onClick: _cache[21] || (_cache[21] = ($event) => (copy(selected.value.path)))
                                    }, "复制源路径"),
                                    createTextVNode(toDisplayString(notice.value), 1)
                                ]),
                                createBaseVNode("div", _hoisted_46, [
                                    createBaseVNode("button", {
                                        class: "btn secondary",
                                        onClick: _cache[22] || (_cache[22] = ($event) => (move(-1)))
                                    }, "← 上一张"),
                                    (!locked.value)
                                        ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                            createBaseVNode("button", {
                                                class: "btn",
                                                disabled: busy.value,
                                                onClick: _cache[23] || (_cache[23] = ($event) => (decide(selected.value, 'yes')))
                                            }, toDisplayString(selected.value.decision === 'yes' ? '撤销确认' : '确认交付'), 9, _hoisted_47),
                                            createBaseVNode("button", {
                                                class: "btn secondary",
                                                disabled: busy.value,
                                                onClick: _cache[24] || (_cache[24] = ($event) => (decide(selected.value, 'no')))
                                            }, toDisplayString(selected.value.decision === 'no' ? '撤销排除' : '排除'), 9, _hoisted_48)
                                        ], 64))
                                        : createCommentVNode("v-if", true),
                                    createBaseVNode("button", {
                                        class: "btn secondary",
                                        onClick: _cache[25] || (_cache[25] = ($event) => (move(1)))
                                    }, "下一张 →")
                                ])
                            ]))
                            : createCommentVNode("v-if", true)
                    ], 64))
                    : createCommentVNode("v-if", true)
            ]));
        };
    }
});

export { _sfc_main as default };
