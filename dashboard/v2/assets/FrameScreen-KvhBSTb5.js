import { d as defineComponent, a as useRoute, r as ref, w as watch, k as onMounted, l as onUnmounted, C as resolveComponent, o as openBlock, c as createElementBlock, b as createBaseVNode, q as withDirectives, v as vModelSelect, F as Fragment, p as renderList, t as toDisplayString, f as createCommentVNode, y as vModelCheckbox, D as createTextVNode, s as vModelText, m as createVNode, z as withCtx, B as withModifiers, V as isRef, E as normalizeStyle, n as normalizeClass, i as computed } from './index-BZ90nTIs.js';

const _hoisted_1 = { class: "screen" };
const _hoisted_2 = { class: "panel form" };
const _hoisted_3 = { class: "line" };
const _hoisted_4 = ["disabled"];
const _hoisted_5 = ["value"];
const _hoisted_6 = { key: 1 };
const _hoisted_7 = { style: { "cursor": "pointer" } };
const _hoisted_8 = { class: "line" };
const _hoisted_9 = ["disabled", "value"];
const _hoisted_10 = {
    key: 3,
    class: "path muted"
};
const _hoisted_11 = { class: "line" };
const _hoisted_12 = ["value"];
const _hoisted_13 = { class: "line" };
const _hoisted_14 = { class: "muted" };
const _hoisted_15 = ["disabled"];
const _hoisted_16 = ["disabled"];
const _hoisted_17 = {
    key: 0,
    class: "pic"
};
const _hoisted_18 = ["src"];
const _hoisted_19 = { class: "muted" };
const _hoisted_20 = { class: "line" };
const _hoisted_21 = { class: "tabs" };
const _hoisted_22 = {
    key: 0,
    class: "line"
};
const _hoisted_23 = {
    key: 1,
    class: "line"
};
const _hoisted_24 = ["onClick"];
const _hoisted_25 = { class: "line" };
const _hoisted_26 = { key: 0 };
const _hoisted_27 = { class: "line" };
const _hoisted_28 = { key: 1 };
const _hoisted_29 = { key: 2 };
const _hoisted_30 = {
    key: 2,
    class: "line"
};
const _hoisted_31 = ["onUpdate:modelValue", "aria-label"];
const _hoisted_32 = { class: "muted" };
const _hoisted_33 = { class: "line" };
const _hoisted_34 = ["disabled"];
const _hoisted_35 = { class: "sampling" };
const _hoisted_36 = {
    key: 0,
    class: "muted"
};
const _hoisted_37 = { class: "muted" };
const _hoisted_38 = {
    key: 0,
    class: "muted"
};
const _hoisted_39 = {
    key: 1,
    class: "alert-box danger"
};
const _hoisted_40 = { class: "line" };
const _hoisted_41 = { key: 0 };
const _hoisted_42 = { key: 1 };
const _hoisted_43 = { key: 2 };
const _hoisted_44 = ["disabled"];
const _hoisted_45 = ["href"];
const _hoisted_46 = ["disabled"];
const _hoisted_47 = { class: "line muted" };
const _hoisted_48 = { class: "path" };
const _hoisted_49 = { key: 0 };
const _hoisted_50 = {
    key: 0,
    class: "muted"
};
const _hoisted_51 = {
    key: 1,
    class: "line"
};
const _hoisted_52 = { key: 0 };
const _hoisted_53 = {
    key: 2,
    class: "alert-box danger"
};
const _hoisted_54 = {
    key: 3,
    class: "muted"
};
const _hoisted_55 = {
    key: 4,
    class: "muted"
};
const _hoisted_56 = {
    key: 5,
    class: "muted"
};
const _hoisted_57 = {
    key: 6,
    class: "line"
};
const _hoisted_58 = ["disabled"];
const _hoisted_59 = ["disabled", "onClick"];
const _hoisted_60 = {
    key: 7,
    class: "grid"
};
const _hoisted_61 = ["onClick"];
const _hoisted_62 = { class: "pic" };
const _hoisted_63 = ["src"];
const _hoisted_64 = { class: "line" };
const _hoisted_65 = { key: 1 };
const _hoisted_66 = {
    key: 0,
    class: "muted"
};
const _hoisted_67 = {
    key: 1,
    class: "muted"
};
const _hoisted_68 = ["title"];
const _hoisted_69 = {
    key: 2,
    class: "line"
};
const _hoisted_70 = ["disabled", "onClick"];
const _hoisted_71 = ["disabled", "onClick"];
const _hoisted_72 = {
    key: 8,
    class: "line pager"
};
const _hoisted_73 = ["disabled"];
const _hoisted_74 = ["disabled"];
const _hoisted_75 = { class: "line" };
const _hoisted_76 = {
    key: 0,
    class: "alert-box danger"
};
const _hoisted_77 = {
    key: 1,
    class: "muted"
};
const _hoisted_78 = {
    key: 2,
    class: "muted"
};
const _hoisted_79 = { class: "pic" };
const _hoisted_80 = ["src"];
const _hoisted_81 = { class: "line" };
const _hoisted_82 = { class: "path" };
const _hoisted_83 = { class: "line pager" };
const _hoisted_84 = ["disabled"];
const _hoisted_85 = ["disabled"];
const base = "/api/frame-screen";
const _sfc_main = defineComponent({
    __name: 'FrameScreen',
    props: {
        projects: { type: Array, required: true },
        mode: { type: String, required: true }
    },
    setup(__props) {
        const route = useRoute();
        const composing = ref(!route.query.screenJob);
        const props = __props;
        const source = ref("directory"), directory = ref(""), project = ref(""), labels = ref([]);
        const custom = ref(false), target = ref(""), condition = ref(""), exclude = ref("");
        const options = ["减速带", "锥桶", "水马", "路桩", "防撞桶", "施工围挡", "道路落物", "轮胎", "三角警示牌"];
        const expand = ref(props.mode === 'object');
        const useGoals = ref(false), quantities = ref({});
        const goalKeys = computed(() => props.mode === "image" ? ["以图搜图"] : custom.value ? (target.value.trim() ? [target.value.trim()] : []) : labels.value);
        const goals = computed(() => useGoals.value ? Object.fromEntries(goalKeys.value.map(k => [k, quantities.value[k]])) : {});
        const goalsValid = computed(() => !useGoals.value || (goalKeys.value.length > 0 && Object.values(goals.value).every(v => Number.isInteger(v) && v > 0 && v <= 10000000)));
        const reasons = { goal: "各类目标已达成", exhausted: "数据已遍历完", stopped: "手动停止，已保留候选", limit: "已到旧版送检上限" };
        const perSecond = ref(true), stride = ref(10), similarity = ref(.72), confidence = ref(.35);
        const directoryError = computed(() => source.value === "directory" && /[\r\n]/.test(directory.value.trim()) ? "一次只能输入一个目录，长路径会自动换行" : "");
        const samplingValid = computed(() => (perSecond.value || (Number.isInteger(stride.value) && stride.value >= 1 && stride.value <= 1000)));
        const samplingHint = computed(() => {
            if (!samplingValid.value)
                return "间隔请输入 1 至 1000 的整数";
            if (perSecond.value)
                return "按原视频时间每秒取 1 帧，10 fps 即 10 抽 1。已抽帧索引按原时间取样，无时间信息的图片按 10 抽 1";
            return "依次取第 1、" + (1 + stride.value) + "、" + (1 + 2 * stride.value) + "… 张";
        });
        const picture = ref(""), input = ref(), preview = ref();
        const region = ref(null);
        let origin = null;
        const imageMode = computed(() => props.mode === "image");
        const job = ref(), jobs = ref([]), page = ref(1), idx = ref(-1), busy = ref(false), error = ref(""), notice = ref("");
        const selected = computed(() => job.value?.rows?.[idx.value]);
        const count = computed(() => job.value?.filtered ?? job.value?.matched ?? 0);
        const pages = computed(() => Math.max(1, Math.ceil(count.value / 15)));
        const pending = computed(() => (job.value?.rows || []).filter((r) => !r.decision).map((r) => r.sha256));
        function hitNames(row) { return [...new Set(row.hits.map((h) => h.label))].join("、"); }
        function batchExport() {
            if (window.confirm("导出此任务所有类别、所有页面已确认的 " + job.value.confirmed + " 张原图和清单？校验通过后将锁定复核结果。"))
                void action("export");
        }
        const locked = computed(() => !job.value?.rows || !["review", "failed"].includes(job.value.state));
        const statuses = { queued: "等待 GPU", running: "检索中", empty: "无匹配", review: "人工确认", ready: "已校验，待下载", packing: "核验原图中", delivered: "已交付", failed: "失败", stopped: "已停止" };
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
        async function open(id, p = 1, pos = -1, label = job.value?.id === id ? job.value.filter_label || "" : "") {
            const n = ++seq;
            try {
                const result = await api("?id=" + id + "&page=" + p + "&filter_label=" + encodeURIComponent(label));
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
        const groups = ref([]), group = ref(localStorage.getItem("screen-group") || "");
        const extraGroups = ref([]), taskName = ref(""), submitted = ref("");
        const groupName = ref(""), creating = ref(false);
        const current = computed(() => groups.value.find(g => g.id === group.value));
        async function createGroup() {
            busy.value = true;
            try {
                const r = await api("", { action: "new_project", name: groupName.value.trim(), directory: source.value === "directory" ? directory.value.trim() : "", project: source.value === "project" ? project.value : "" });
                group.value = r.job.id;
                groupName.value = "";
                directory.value = "";
                project.value = "";
                await init();
            }
            catch (e) {
                error.value = e.message;
            }
            finally {
                busy.value = false;
            }
        }
        let firstLoad = true;
        async function init() {
            if (!firstLoad)
                composing.value = true;
            creating.value = false;
            extraGroups.value = [];
            submitted.value = "";
            picture.value = "";
            region.value = null;
            const n = ++seq;
            idx.value = -1;
            job.value = null;
            notice.value = "";
            error.value = "";
            try {
                const list = await api("?group=none");
                if (n !== seq)
                    return;
                groups.value = list.projects;
                if (!job.value && route.query.screenJob && route.query.group && firstLoad)
                    group.value = String(route.query.group);
                if (!current.value)
                    group.value = groups.value[0]?.id || "";
                if (!group.value) {
                    creating.value = true;
                    return;
                }
                localStorage.setItem("screen-group", group.value);
                const r = await api("?group=" + encodeURIComponent(group.value) + "&mode=" + props.mode);
                if (n !== seq)
                    return;
                jobs.value = r.jobs.filter((j) => j.config.mode === props.mode);
                const requested = firstLoad ? route.query.screenJob : null;
                firstLoad = false;
                if (requested && !jobs.value.some(j => j.id === requested)) {
                    error.value = "清洗任务已删除或不存在";
                    return;
                }
                if (jobs.value.length)
                    await open(String(requested || jobs.value[0].id));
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
                const body = { id: job.value?.id, action: name, page: page.value, filter_label: job.value?.filter_label || "", ...data };
                if (name === "search") {
                    if (!current.value || group.value === "legacy")
                        throw Error("请选择清洗项目");
                    if (!imageMode.value && custom.value && !target.value.trim())
                        throw Error("请填写物体名称");
                    if (!imageMode.value && !custom.value && !labels.value.length)
                        throw Error("请至少选择一种物体");
                    Object.assign(body, { expand: expand.value, mode: props.mode, limit: 0, goals: goals.value, per_second: perSecond.value, stride: perSecond.value ? 10 : stride.value, similarity: similarity.value, confidence: confidence.value,
                        group: group.value, ...(!imageMode.value && custom.value ? { target: target.value, condition: condition.value, exclude: exclude.value } : {}),
                        labels: imageMode.value ? [] : labels.value, reference: imageMode.value ? reference() : undefined });
                    const ids = [group.value, ...extraGroups.value.filter(x => x !== group.value)];
                    const completed = [], failed = [];
                    submitted.value = "";
                    for (const id of ids) {
                        const g = groups.value.find(item => item.id === id);
                        try {
                            const response = await api("", { ...body, group: id, task_name: taskName.value.trim() });
                            completed.push(g.name);
                            if (n === seq && id === group.value) {
                                update(response.job);
                                page.value = 1;
                                idx.value = -1;
                            }
                        }
                        catch (e) {
                            failed.push(g.name + " · " + e.message);
                        }
                    }
                    extraGroups.value = [];
                    if (completed.length && !failed.length)
                        composing.value = false;
                    if (completed.length)
                        submitted.value = "已提交 " + completed.length + " 个项目 · " + completed.join("、");
                    error.value = failed.join("；");
                    return;
                }
                const r = await api("", body);
                if (n !== seq)
                    return;
                update(r.job);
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
            timer = window.setInterval(() => { if (!document.hidden && idx.value < 0 && !busy.value && ["running", "queued", "packing"].includes(job.value?.state))
                void open(job.value.id, page.value); }, 3000);
        });
        onUnmounted(() => { seq++; clearInterval(timer); window.removeEventListener("paste", paste); window.removeEventListener("keydown", keys); });
        return (_ctx, _cache) => {
            const _component_router_link = resolveComponent("router-link");
            return (openBlock(), createElementBlock("section", _hoisted_1, [
                createBaseVNode("div", _hoisted_2, [
                    createBaseVNode("div", _hoisted_3, [
                        (groups.value.length)
                            ? withDirectives((openBlock(), createElementBlock("select", {
                                key: 0,
                                "aria-label": "清洗项目",
                                "onUpdate:modelValue": _cache[0] || (_cache[0] = ($event) => ((group).value = $event)),
                                disabled: busy.value,
                                onChange: init
                            }, [
                                (openBlock(true), createElementBlock(Fragment, null, renderList(groups.value, (g) => {
                                    return (openBlock(), createElementBlock("option", {
                                        key: g.id,
                                        value: g.id
                                    }, toDisplayString(g.name), 9, _hoisted_5));
                                }), 128))
                            ], 40, _hoisted_4)), [
                                [vModelSelect, group.value]
                            ])
                            : createCommentVNode("v-if", true),
                        (composing.value && !creating.value && current.value && group.value !== 'legacy' && groups.value.filter(g => g.id !== 'legacy').length > 1)
                            ? (openBlock(), createElementBlock("details", _hoisted_6, [
                                createBaseVNode("summary", _hoisted_7, "同时提交其他项目 " + toDisplayString(extraGroups.value.length ? '· 已选 ' + extraGroups.value.length : ''), 1),
                                createBaseVNode("div", _hoisted_8, [
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(groups.value.filter(g => g.id !== group.value && g.id !== 'legacy'), (g) => {
                                        return (openBlock(), createElementBlock("label", {
                                            key: g.id
                                        }, [
                                            withDirectives(createBaseVNode("input", {
                                                type: "checkbox",
                                                "onUpdate:modelValue": _cache[1] || (_cache[1] = ($event) => ((extraGroups).value = $event)),
                                                disabled: busy.value,
                                                value: g.id
                                            }, null, 8, _hoisted_9), [
                                                [vModelCheckbox, extraGroups.value]
                                            ]),
                                            createTextVNode(" " + toDisplayString(g.name), 1)
                                        ]));
                                    }), 128))
                                ])
                            ]))
                            : createCommentVNode("v-if", true),
                        (composing.value && current.value && !creating.value)
                            ? withDirectives((openBlock(), createElementBlock("input", {
                                key: 2,
                                maxlength: "80",
                                "onUpdate:modelValue": _cache[2] || (_cache[2] = ($event) => ((taskName).value = $event)),
                                placeholder: "任务名称（留空自动生成）",
                                "aria-label": "任务名称"
                            }, null, 512)), [
                                [vModelText, taskName.value]
                            ])
                            : createCommentVNode("v-if", true),
                        (current.value)
                            ? (openBlock(), createElementBlock("span", _hoisted_10, toDisplayString(current.value.directory || current.value.project), 1))
                            : createCommentVNode("v-if", true),
                        createVNode(_component_router_link, {
                            class: "btn secondary right",
                            to: "/tasks?module=CLEAN"
                        }, {
                            default: withCtx(() => [...(_cache[41] || (_cache[41] = [
                                    createTextVNode("清洗任务", -1)
                                ]))]),
                            _: 1
                        }),
                        (current.value && !creating.value && !composing.value)
                            ? (openBlock(), createElementBlock("button", {
                                key: 4,
                                class: "btn",
                                onClick: _cache[3] || (_cache[3] = ($event) => (composing.value = true))
                            }, "＋ 新建任务"))
                            : createCommentVNode("v-if", true),
                        (!creating.value)
                            ? (openBlock(), createElementBlock("button", {
                                key: 5,
                                class: "btn secondary",
                                onClick: _cache[4] || (_cache[4] = ($event) => (creating.value = true))
                            }, "＋ 新建项目"))
                            : createCommentVNode("v-if", true)
                    ]),
                    (creating.value)
                        ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                            createBaseVNode("div", _hoisted_11, [
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[5] || (_cache[5] = ($event) => ((groupName).value = $event)),
                                    placeholder: "清洗项目名称",
                                    maxlength: "80"
                                }, null, 512), [
                                    [vModelText, groupName.value]
                                ]),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[6] || (_cache[6] = ($event) => ((source).value = $event))
                                }, [...(_cache[42] || (_cache[42] = [
                                        createBaseVNode("option", { value: "directory" }, "源数据路径", -1),
                                        createBaseVNode("option", { value: "project" }, "数据仓库项目", -1)
                                    ]))], 512), [
                                    [vModelSelect, source.value]
                                ]),
                                (source.value === 'directory')
                                    ? withDirectives((openBlock(), createElementBlock("textarea", {
                                        key: 0,
                                        class: "source-path",
                                        "onUpdate:modelValue": _cache[7] || (_cache[7] = ($event) => ((directory).value = $event)),
                                        rows: "2",
                                        "aria-label": "网盘或挂载目录",
                                        placeholder: "粘贴一个场景主目录，支持网盘或服务器挂载路径，例如 /mnt/logs_new/022_Mexico"
                                    }, null, 512)), [
                                        [
                                            vModelText,
                                            directory.value,
                                            void 0,
                                            { trim: true }
                                        ]
                                    ])
                                    : withDirectives((openBlock(), createElementBlock("select", {
                                        key: 1,
                                        class: "grow",
                                        "onUpdate:modelValue": _cache[8] || (_cache[8] = ($event) => ((project).value = $event))
                                    }, [
                                        _cache[43] || (_cache[43] = createBaseVNode("option", { value: "" }, "选择项目", -1)),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(__props.projects, (p) => {
                                            return (openBlock(), createElementBlock("option", {
                                                key: p.name,
                                                value: p.name
                                            }, toDisplayString(p.display_name || p.name) + " · " + toDisplayString(p.asset_count) + " 帧", 9, _hoisted_12));
                                        }), 128))
                                    ], 512)), [
                                        [vModelSelect, project.value]
                                    ])
                            ]),
                            createBaseVNode("div", _hoisted_13, [
                                createBaseVNode("span", _hoisted_14, toDisplayString(directoryError.value || "源数据只读，仅保存项目和任务记录，下载时读取原图。"), 1),
                                (groups.value.length)
                                    ? (openBlock(), createElementBlock("button", {
                                        key: 0,
                                        class: "btn secondary",
                                        disabled: busy.value,
                                        onClick: _cache[9] || (_cache[9] = ($event) => (creating.value = false))
                                    }, "取消", 8, _hoisted_15))
                                    : createCommentVNode("v-if", true),
                                createBaseVNode("button", {
                                    class: "btn right",
                                    disabled: busy.value || !!directoryError.value || !groupName.value.trim() || !(source.value === 'directory' ? directory.value.trim() : project.value),
                                    onClick: createGroup
                                }, "创建项目", 8, _hoisted_16)
                            ])
                        ], 64))
                        : (composing.value && current.value && group.value !== 'legacy')
                            ? (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                                (imageMode.value)
                                    ? (openBlock(), createElementBlock("div", {
                                        key: 0,
                                        class: "drop line",
                                        onDrop: _cache[15] || (_cache[15] = withModifiers(($event) => (pick($event.dataTransfer?.files[0])), ["prevent"])),
                                        onDragover: _cache[16] || (_cache[16] = withModifiers(() => { }, ["prevent"]))
                                    }, [
                                        createBaseVNode("input", {
                                            hidden: "",
                                            type: "file",
                                            accept: "image/png,image/jpeg,image/webp",
                                            ref_key: "input",
                                            ref: input,
                                            onChange: _cache[10] || (_cache[10] = ($event) => { pick(input.value?.files?.[0]); if (input.value)
                                                input.value.value = ''; })
                                        }, null, 544),
                                        (picture.value)
                                            ? (openBlock(), createElementBlock("div", _hoisted_17, [
                                                createBaseVNode("img", {
                                                    ref_key: "preview",
                                                    ref: preview,
                                                    src: picture.value,
                                                    draggable: "false",
                                                    onPointerdown: withModifiers(begin, ["prevent"]),
                                                    onPointermove: draw,
                                                    onPointerup: _cache[11] || (_cache[11] = ($event) => (isRef(origin)
                                                        ? origin.value = null : origin = null)),
                                                    onPointercancel: _cache[12] || (_cache[12] = ($event) => (isRef(origin)
                                                        ? origin.value = null : origin = null))
                                                }, null, 40, _hoisted_18),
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
                                            onClick: _cache[13] || (_cache[13] = ($event) => (input.value?.click()))
                                        }, toDisplayString(picture.value ? '换图' : '上传参考图'), 1),
                                        (region.value)
                                            ? (openBlock(), createElementBlock("button", {
                                                key: 1,
                                                class: "btn secondary",
                                                onClick: _cache[14] || (_cache[14] = ($event) => (region.value = null))
                                            }, "使用整图"))
                                            : createCommentVNode("v-if", true),
                                        createBaseVNode("span", _hoisted_19, toDisplayString(picture.value ? '在图上拖动框选目标，或直接用整图搜索' : '可拖入图片或 Ctrl + V 粘贴，支持 JPG、PNG、WebP'), 1)
                                    ], 32))
                                    : (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                                        createBaseVNode("div", _hoisted_20, [
                                            createBaseVNode("div", _hoisted_21, [
                                                createBaseVNode("button", {
                                                    class: normalizeClass({ active: !custom.value }),
                                                    onClick: _cache[17] || (_cache[17] = ($event) => (custom.value = false))
                                                }, "常用物体", 2),
                                                createBaseVNode("button", {
                                                    class: normalizeClass({ active: custom.value }),
                                                    onClick: _cache[18] || (_cache[18] = ($event) => (custom.value = true))
                                                }, "自定义条件", 2)
                                            ]),
                                            (custom.value)
                                                ? (openBlock(), createElementBlock("button", {
                                                    key: 0,
                                                    class: "btn sm secondary",
                                                    onClick: _cache[19] || (_cache[19] = ($event) => { target.value = '自行车'; condition.value = '倒地'; exclude.value = ''; })
                                                }, "示例 · 倒地自行车"))
                                                : createCommentVNode("v-if", true)
                                        ]),
                                        (custom.value)
                                            ? (openBlock(), createElementBlock("div", _hoisted_22, [
                                                withDirectives(createBaseVNode("input", {
                                                    "onUpdate:modelValue": _cache[20] || (_cache[20] = ($event) => ((target).value = $event)),
                                                    maxlength: "100",
                                                    placeholder: "目标，例如自行车",
                                                    "aria-label": "目标物体"
                                                }, null, 512), [
                                                    [
                                                        vModelText,
                                                        target.value,
                                                        void 0,
                                                        { trim: true }
                                                    ]
                                                ]),
                                                withDirectives(createBaseVNode("input", {
                                                    class: "grow",
                                                    "onUpdate:modelValue": _cache[21] || (_cache[21] = ($event) => ((condition).value = $event)),
                                                    maxlength: "100",
                                                    placeholder: "状态（可选），例如倒地",
                                                    "aria-label": "目标状态"
                                                }, null, 512), [
                                                    [
                                                        vModelText,
                                                        condition.value,
                                                        void 0,
                                                        { trim: true }
                                                    ]
                                                ]),
                                                withDirectives(createBaseVNode("input", {
                                                    class: "grow",
                                                    "onUpdate:modelValue": _cache[22] || (_cache[22] = ($event) => ((exclude).value = $event)),
                                                    maxlength: "100",
                                                    placeholder: "排除（可选），例如骑行、停靠",
                                                    "aria-label": "排除条件"
                                                }, null, 512), [
                                                    [
                                                        vModelText,
                                                        exclude.value,
                                                        void 0,
                                                        { trim: true }
                                                    ]
                                                ])
                                            ]))
                                            : (openBlock(), createElementBlock("div", _hoisted_23, [
                                                (openBlock(), createElementBlock(Fragment, null, renderList(options, (k) => {
                                                    return createBaseVNode("button", {
                                                        key: k,
                                                        class: normalizeClass(["btn sm", { secondary: !labels.value.includes(k) }]),
                                                        onClick: ($event) => (labels.value = labels.value.includes(k) ? labels.value.filter(x => x !== k) : [...labels.value, k])
                                                    }, toDisplayString(k), 11, _hoisted_24);
                                                }), 64)),
                                                _cache[44] || (_cache[44] = createBaseVNode("span", { class: "muted" }, "多选匹配任一物体", -1))
                                            ]))
                                    ], 64)),
                                createBaseVNode("div", _hoisted_25, [
                                    createBaseVNode("label", null, [
                                        _cache[46] || (_cache[46] = createTextVNode("抽帧策略 ", -1)),
                                        withDirectives(createBaseVNode("select", {
                                            "onUpdate:modelValue": _cache[23] || (_cache[23] = ($event) => ((perSecond).value = $event))
                                        }, [...(_cache[45] || (_cache[45] = [
                                                createBaseVNode("option", { value: true }, "每秒 1 帧", -1),
                                                createBaseVNode("option", { value: false }, "自定义间隔", -1)
                                            ]))], 512), [
                                            [vModelSelect, perSecond.value]
                                        ])
                                    ]),
                                    (!perSecond.value)
                                        ? (openBlock(), createElementBlock("label", _hoisted_26, [
                                            _cache[47] || (_cache[47] = createTextVNode("每 ", -1)),
                                            withDirectives(createBaseVNode("input", {
                                                type: "number",
                                                min: "1",
                                                max: "1000",
                                                "onUpdate:modelValue": _cache[24] || (_cache[24] = ($event) => ((stride).value = $event))
                                            }, null, 512), [
                                                [
                                                    vModelText,
                                                    stride.value,
                                                    void 0,
                                                    { number: true }
                                                ]
                                            ]),
                                            _cache[48] || (_cache[48] = createTextVNode(" 张取 1 张", -1))
                                        ]))
                                        : createCommentVNode("v-if", true),
                                    createBaseVNode("label", null, [
                                        _cache[50] || (_cache[50] = createTextVNode("结束条件 ", -1)),
                                        withDirectives(createBaseVNode("select", {
                                            "onUpdate:modelValue": _cache[25] || (_cache[25] = ($event) => ((useGoals).value = $event))
                                        }, [...(_cache[49] || (_cache[49] = [
                                                createBaseVNode("option", { value: false }, "遍历全部数据", -1),
                                                createBaseVNode("option", { value: true }, "按目标张数", -1)
                                            ]))], 512), [
                                            [vModelSelect, useGoals.value]
                                        ])
                                    ]),
                                    createBaseVNode("label", _hoisted_27, [
                                        withDirectives(createBaseVNode("input", {
                                            type: "checkbox",
                                            "onUpdate:modelValue": _cache[26] || (_cache[26] = ($event) => ((expand).value = $event))
                                        }, null, 512), [
                                            [vModelCheckbox, expand.value]
                                        ]),
                                        _cache[51] || (_cache[51] = createTextVNode("扩展召回", -1))
                                    ]),
                                    (imageMode.value)
                                        ? (openBlock(), createElementBlock("label", _hoisted_28, [
                                            createTextVNode(toDisplayString(expand.value ? '主检相似度' : '最低相似度') + " ", 1),
                                            withDirectives(createBaseVNode("input", {
                                                type: "number",
                                                step: ".01",
                                                min: ".5",
                                                max: "1",
                                                "onUpdate:modelValue": _cache[27] || (_cache[27] = ($event) => ((similarity).value = $event))
                                            }, null, 512), [
                                                [
                                                    vModelText,
                                                    similarity.value,
                                                    void 0,
                                                    { number: true }
                                                ]
                                            ])
                                        ]))
                                        : (openBlock(), createElementBlock("label", _hoisted_29, [
                                            _cache[52] || (_cache[52] = createTextVNode("检测阈值 ", -1)),
                                            withDirectives(createBaseVNode("input", {
                                                type: "number",
                                                step: ".05",
                                                min: ".25",
                                                max: ".95",
                                                "onUpdate:modelValue": _cache[28] || (_cache[28] = ($event) => ((confidence).value = $event))
                                            }, null, 512), [
                                                [
                                                    vModelText,
                                                    confidence.value,
                                                    void 0,
                                                    { number: true }
                                                ]
                                            ])
                                        ]))
                                ]),
                                (useGoals.value)
                                    ? (openBlock(), createElementBlock("div", _hoisted_30, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(goalKeys.value, (k) => {
                                            return (openBlock(), createElementBlock("label", { key: k }, [
                                                createTextVNode(toDisplayString(k) + " ", 1),
                                                withDirectives(createBaseVNode("input", {
                                                    type: "number",
                                                    min: "1",
                                                    max: "10000000",
                                                    "onUpdate:modelValue": ($event) => ((quantities.value[k]) = $event),
                                                    "aria-label": k + '目标张数',
                                                    placeholder: "张数"
                                                }, null, 8, _hoisted_31), [
                                                    [
                                                        vModelText,
                                                        quantities.value[k],
                                                        void 0,
                                                        { number: true }
                                                    ]
                                                ]),
                                                _cache[53] || (_cache[53] = createTextVNode(" 张", -1))
                                            ]));
                                        }), 128)),
                                        createBaseVNode("small", _hoisted_32, toDisplayString(goalKeys.value.length ? '每个项目按去重候选计数，各类全部达标或数据遍历完即停。交付仍需人工确认。' : '请先选择物体或输入目标'), 1)
                                    ]))
                                    : createCommentVNode("v-if", true),
                                createBaseVNode("div", _hoisted_33, [
                                    createBaseVNode("button", {
                                        class: "btn primary right",
                                        disabled: busy.value || !samplingValid.value || !goalsValid.value,
                                        onClick: _cache[29] || (_cache[29] = ($event) => (action('search')))
                                    }, toDisplayString(extraGroups.value.length ? '提交 ' + (extraGroups.value.length + 1) + ' 个项目' : imageMode.value ? '开始搜图' : '开始筛帧'), 9, _hoisted_34)
                                ]),
                                createBaseVNode("div", _hoisted_35, [
                                    createBaseVNode("span", null, toDisplayString(samplingHint.value), 1),
                                    (expand.value)
                                        ? (openBlock(), createElementBlock("small", _hoisted_36, toDisplayString(imageMode.value ? '增加类别核验，证据充分时补查至相似度 ' + Math.min(similarity.value, Math.max(.6, similarity.value - .1)).toFixed(2) : '结合画面语义复核，补查未检出的区域') + "。同项目同条件确认和排除各满 4 张且校验通过后，下次检索用反馈调整排序，耗时会增加。", 1))
                                        : createCommentVNode("v-if", true),
                                    createBaseVNode("small", _hoisted_37, toDisplayString(current.value.directory ? '一个主目录对应一个场景。按图片 → VIN → AVI 只选一种，有 2M 标记时只取该格式的 2M 文件。按目录、文件名和帧序连续抽帧' : '按项目索引读取') + "。跳过不可读帧，命中后去重，人工确认后交付。", 1)
                                ])
                            ], 64))
                            : createCommentVNode("v-if", true)
                ]),
                (submitted.value)
                    ? (openBlock(), createElementBlock("p", _hoisted_38, toDisplayString(submitted.value), 1))
                    : createCommentVNode("v-if", true),
                (error.value)
                    ? (openBlock(), createElementBlock("p", _hoisted_39, toDisplayString(error.value), 1))
                    : createCommentVNode("v-if", true),
                (job.value && !creating.value)
                    ? (openBlock(), createElementBlock(Fragment, { key: 2 }, [
                        createBaseVNode("div", _hoisted_40, [
                            createBaseVNode("strong", null, toDisplayString(job.value.config.task_name || (imageMode.value ? '以图搜图' : job.value.config.labels.join(' / '))) + " · " + toDisplayString(job.value.config.per_second ? "每秒 1 帧" : "1/" + job.value.config.stride), 1),
                            (job.value.config.source_format)
                                ? (openBlock(), createElementBlock("span", _hoisted_41, toDisplayString(job.value.config.source_format === 'image' ? '图片' : job.value.config.source_format) + toDisplayString(job.value.config.selected_2m ? ' · 2M' : '') + " · " + toDisplayString(job.value.config.source_files) + " 个文件", 1))
                                : createCommentVNode("v-if", true),
                            (job.value.config.feedback_counts)
                                ? (openBlock(), createElementBlock("span", _hoisted_42, "反馈校准 · 确认 " + toDisplayString(job.value.config.feedback_counts[0]) + " / 排除 " + toDisplayString(job.value.config.feedback_counts[1]), 1))
                                : (job.value.config.expand && job.value.config.condition)
                                    ? (openBlock(), createElementBlock("span", _hoisted_43, "扩展召回 · 冷启动"))
                                    : createCommentVNode("v-if", true),
                            createBaseVNode("span", null, toDisplayString(statuses[job.value.state]) + " · 已扫描 " + toDisplayString(job.value.scanned) + " · 不可读 " + toDisplayString(job.value.unreadable || 0) + " " + toDisplayString(job.value.fps ? " · " + job.value.fps + " 张/秒" : "") + " · 候选 " + toDisplayString(job.value.matched) + " · 已确认 " + toDisplayString(job.value.confirmed || 0) + " · 已排除 " + toDisplayString(job.value.excluded || 0), 1),
                            (!locked.value)
                                ? (openBlock(), createElementBlock("button", {
                                    key: 3,
                                    class: "btn secondary right",
                                    disabled: busy.value || !pending.value.length,
                                    onClick: _cache[30] || (_cache[30] = ($event) => (action('approve_page', { pending: pending.value })))
                                }, "一键确认本页 · " + toDisplayString(pending.value.length), 9, _hoisted_44))
                                : createCommentVNode("v-if", true),
                            (['delivered', 'ready'].includes(job.value.state))
                                ? (openBlock(), createElementBlock("a", {
                                    key: 4,
                                    class: "btn right",
                                    href: base + '?id=' + job.value.id + '&download=1'
                                }, "下载原图与清单 · " + toDisplayString(job.value.delivered) + " 帧", 9, _hoisted_45))
                                : (!locked.value)
                                    ? (openBlock(), createElementBlock("button", {
                                        key: 5,
                                        class: "btn",
                                        disabled: !job.value.confirmed || busy.value,
                                        onClick: batchExport
                                    }, "批量导出已确认 · " + toDisplayString(job.value.confirmed), 9, _hoisted_46))
                                    : createCommentVNode("v-if", true)
                        ]),
                        createBaseVNode("div", _hoisted_47, [
                            createBaseVNode("span", _hoisted_48, "来源 · " + toDisplayString(job.value.config.directory || job.value.config.project), 1),
                            (job.value.rows && job.value.state !== 'running')
                                ? (openBlock(), createElementBlock("span", _hoisted_49, toDisplayString(job.value.config.target ? '优先复核 ' + job.value.priority + ' 张 · 补充复核 ' + (job.value.matched - job.value.priority) + ' 张' : (imageMode.value ? (job.value.config.expand ? '分组内按相似度' : '相似度') : job.value.config.expand ? '检测结果优先，补充区域按匹配分' : '检测置信度') + '从高到低') + " · 仅交付人工确认的原图", 1))
                                : createCommentVNode("v-if", true)
                        ]),
                        (job.value.config.target)
                            ? (openBlock(), createElementBlock("div", _hoisted_50, "目标 · " + toDisplayString(job.value.config.target) + " " + toDisplayString(job.value.config.condition) + " " + toDisplayString(job.value.config.exclude ? ' · 排除 ' + job.value.config.exclude : '') + " · 分组内按综合分排序，请逐张确认", 1))
                            : createCommentVNode("v-if", true),
                        (job.value.candidate_counts)
                            ? (openBlock(), createElementBlock("div", _hoisted_51, [
                                (job.value.finish_reason)
                                    ? (openBlock(), createElementBlock("b", _hoisted_52, toDisplayString(reasons[job.value.finish_reason]), 1))
                                    : createCommentVNode("v-if", true),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(job.value.candidate_counts, (n, k) => {
                                    return (openBlock(), createElementBlock("span", { key: k }, toDisplayString(k) + " " + toDisplayString(n) + toDisplayString(job.value.config.goals?.[k] ? ' / ' + job.value.config.goals[k] : '') + " 张", 1));
                                }), 128))
                            ]))
                            : createCommentVNode("v-if", true),
                        (job.value.error)
                            ? (openBlock(), createElementBlock("p", _hoisted_53, toDisplayString(job.value.error), 1))
                            : createCommentVNode("v-if", true),
                        (job.value.state === 'running')
                            ? (openBlock(), createElementBlock("p", _hoisted_54, toDisplayString(job.value.candidate_counts ? "候选约每分钟更新，结束后统一排序并开放复核。" : "旧版任务完成后显示图片，中途停止不会保存候选。"), 1))
                            : createCommentVNode("v-if", true),
                        (job.value.state === 'stopped' && job.value.matched && !job.value.rows)
                            ? (openBlock(), createElementBlock("p", _hoisted_55, "扫描已停止，候选清单未保存。"))
                            : createCommentVNode("v-if", true),
                        (job.value.state === 'empty')
                            ? (openBlock(), createElementBlock("p", _hoisted_56, "没有符合条件的图片"))
                            : createCommentVNode("v-if", true),
                        (job.value.rows && !imageMode.value && Object.keys(job.value.label_counts || {}).length > 1)
                            ? (openBlock(), createElementBlock("div", _hoisted_57, [
                                createBaseVNode("button", {
                                    class: normalizeClass(["btn sm", { secondary: job.value.filter_label }]),
                                    disabled: busy.value,
                                    onClick: _cache[31] || (_cache[31] = ($event) => (open(job.value.id, 1, -1, '')))
                                }, "全部 " + toDisplayString(job.value.published ?? job.value.matched), 11, _hoisted_58),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(job.value.label_counts, (num, label) => {
                                    return (openBlock(), createElementBlock("button", {
                                        key: label,
                                        class: normalizeClass(["btn sm", { secondary: job.value.filter_label !== label }]),
                                        disabled: busy.value || !num,
                                        onClick: ($event) => (open(job.value.id, 1, -1, String(label)))
                                    }, toDisplayString(label) + " " + toDisplayString(num), 11, _hoisted_59));
                                }), 128)),
                                _cache[54] || (_cache[54] = createBaseVNode("small", { class: "muted" }, "按图片计数，同一张可命中多类", -1))
                            ]))
                            : createCommentVNode("v-if", true),
                        (job.value.rows)
                            ? (openBlock(), createElementBlock("div", _hoisted_60, [
                                (openBlock(true), createElementBlock(Fragment, null, renderList(job.value.rows, (r, i) => {
                                    return (openBlock(), createElementBlock("article", {
                                        key: r.sha256,
                                        class: normalizeClass(r.decision)
                                    }, [
                                        createBaseVNode("button", {
                                            class: "photo",
                                            onClick: ($event) => (idx.value = i)
                                        }, [
                                            createBaseVNode("span", _hoisted_62, [
                                                createBaseVNode("img", {
                                                    src: url(r, true),
                                                    loading: "lazy"
                                                }, null, 8, _hoisted_63),
                                                (openBlock(true), createElementBlock(Fragment, null, renderList(r.hits, (h, k) => {
                                                    return (openBlock(), createElementBlock("i", {
                                                        key: k,
                                                        class: normalizeClass({ region: h.region }),
                                                        style: normalizeStyle(box(r, h))
                                                    }, null, 6));
                                                }), 128))
                                            ])
                                        ], 8, _hoisted_61),
                                        createBaseVNode("div", _hoisted_64, [
                                            (job.value.config.target || job.value.config.feedback_counts)
                                                ? (openBlock(), createElementBlock("span", {
                                                    key: 0,
                                                    class: normalizeClass({ muted: r.hits[0].priority === false })
                                                }, toDisplayString(r.hits[0].priority !== false ? '优先复核' : '补充复核'), 3))
                                                : createCommentVNode("v-if", true),
                                            createBaseVNode("b", null, toDisplayString(imageMode.value ? '相似度' : hitNames(r)) + " " + toDisplayString((100 * r.score).toFixed(1)) + toDisplayString(job.value.config.target || (!imageMode.value && r.hits[0].region) ? ' 分' : '%'), 1),
                                            (r.decision)
                                                ? (openBlock(), createElementBlock("span", _hoisted_65, toDisplayString(r.decision === 'yes' ? '已确认' : '已排除'), 1))
                                                : createCommentVNode("v-if", true)
                                        ]),
                                        (r.hits[0].weak_context)
                                            ? (openBlock(), createElementBlock("small", _hoisted_66, "上下文不足 · 补充复核"))
                                            : (r.hits.some((h) => h.expanded))
                                                ? (openBlock(), createElementBlock("small", _hoisted_67, "扩展匹配"))
                                                : createCommentVNode("v-if", true),
                                        createBaseVNode("div", {
                                            class: "file muted",
                                            title: r.path
                                        }, toDisplayString(r.path.split('/').pop()), 9, _hoisted_68),
                                        (!locked.value)
                                            ? (openBlock(), createElementBlock("div", _hoisted_69, [
                                                createBaseVNode("button", {
                                                    class: "btn sm",
                                                    disabled: busy.value,
                                                    onClick: ($event) => (decide(r, 'yes'))
                                                }, toDisplayString(r.decision === 'yes' ? '撤销确认' : '确认'), 9, _hoisted_70),
                                                createBaseVNode("button", {
                                                    class: "btn sm secondary",
                                                    disabled: busy.value,
                                                    onClick: ($event) => (decide(r, 'no'))
                                                }, toDisplayString(r.decision === 'no' ? '撤销排除' : '排除'), 9, _hoisted_71)
                                            ]))
                                            : createCommentVNode("v-if", true)
                                    ], 2));
                                }), 128))
                            ]))
                            : createCommentVNode("v-if", true),
                        (pages.value > 1 && job.value.rows)
                            ? (openBlock(), createElementBlock("div", _hoisted_72, [
                                createBaseVNode("button", {
                                    class: "btn secondary",
                                    disabled: page.value === 1 || busy.value,
                                    onClick: _cache[32] || (_cache[32] = ($event) => (open(job.value.id, page.value - 1)))
                                }, "上一页", 8, _hoisted_73),
                                createTextVNode(toDisplayString(page.value) + " / " + toDisplayString(pages.value), 1),
                                createBaseVNode("button", {
                                    class: "btn secondary",
                                    disabled: page.value >= pages.value || busy.value,
                                    onClick: _cache[33] || (_cache[33] = ($event) => (open(job.value.id, page.value + 1)))
                                }, "下一页", 8, _hoisted_74)
                            ]))
                            : createCommentVNode("v-if", true),
                        (selected.value)
                            ? (openBlock(), createElementBlock("div", {
                                key: 9,
                                class: "viewer",
                                onClick: _cache[40] || (_cache[40] = withModifiers(($event) => (idx.value = -1), ["self"]))
                            }, [
                                createBaseVNode("div", _hoisted_75, [
                                    createBaseVNode("b", null, toDisplayString((page.value - 1) * 15 + idx.value + 1) + " / " + toDisplayString(count.value), 1),
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(selected.value.hits, (h, i) => {
                                        return (openBlock(), createElementBlock("span", { key: i }, toDisplayString(h.label) + " " + toDisplayString((100 * h.score).toFixed(1)) + toDisplayString(job.value.config.target || (!imageMode.value && h.region) ? ' 分' : '%'), 1));
                                    }), 128)),
                                    createBaseVNode("button", {
                                        class: "btn secondary right",
                                        onClick: _cache[34] || (_cache[34] = ($event) => (idx.value = -1))
                                    }, "关闭")
                                ]),
                                (error.value)
                                    ? (openBlock(), createElementBlock("p", _hoisted_76, toDisplayString(error.value), 1))
                                    : createCommentVNode("v-if", true),
                                (selected.value.hits.some((h) => h.region))
                                    ? (openBlock(), createElementBlock("div", _hoisted_77, "虚线表示检索区域，不能作为目标标注"))
                                    : createCommentVNode("v-if", true),
                                (job.value.config.target && !selected.value.hits[0].region)
                                    ? (openBlock(), createElementBlock("div", _hoisted_78, toDisplayString(selected.value.hits[0].priority ? '优先复核' : '补充复核') + " · 检测 " + toDisplayString(selected.value.hits[0].detection) + " · 局部 " + toDisplayString(selected.value.hits[0].visual_support) + " · 周边 " + toDisplayString(selected.value.hits[0].context_support), 1))
                                    : createCommentVNode("v-if", true),
                                createBaseVNode("div", _hoisted_79, [
                                    createBaseVNode("img", {
                                        src: url(selected.value)
                                    }, null, 8, _hoisted_80),
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(selected.value.hits, (h, i) => {
                                        return (openBlock(), createElementBlock("i", {
                                            key: i,
                                            class: normalizeClass({ region: h.region }),
                                            style: normalizeStyle(box(selected.value, h))
                                        }, null, 6));
                                    }), 128))
                                ]),
                                createBaseVNode("div", _hoisted_81, [
                                    createBaseVNode("span", _hoisted_82, toDisplayString(selected.value.path), 1),
                                    createBaseVNode("button", {
                                        class: "btn sm secondary",
                                        onClick: _cache[35] || (_cache[35] = ($event) => (copy(selected.value.path)))
                                    }, "复制源路径"),
                                    createTextVNode(toDisplayString(notice.value), 1)
                                ]),
                                createBaseVNode("div", _hoisted_83, [
                                    createBaseVNode("button", {
                                        class: "btn secondary",
                                        onClick: _cache[36] || (_cache[36] = ($event) => (move(-1)))
                                    }, "← 上一张"),
                                    (!locked.value)
                                        ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                            createBaseVNode("button", {
                                                class: "btn",
                                                disabled: busy.value,
                                                onClick: _cache[37] || (_cache[37] = ($event) => (decide(selected.value, 'yes')))
                                            }, toDisplayString(selected.value.decision === 'yes' ? '撤销确认' : '确认交付'), 9, _hoisted_84),
                                            createBaseVNode("button", {
                                                class: "btn secondary",
                                                disabled: busy.value,
                                                onClick: _cache[38] || (_cache[38] = ($event) => (decide(selected.value, 'no')))
                                            }, toDisplayString(selected.value.decision === 'no' ? '撤销排除' : '排除'), 9, _hoisted_85)
                                        ], 64))
                                        : createCommentVNode("v-if", true),
                                    createBaseVNode("button", {
                                        class: "btn secondary",
                                        onClick: _cache[39] || (_cache[39] = ($event) => (move(1)))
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

_sfc_main.__scopeId = "data-v-7f306f7f";

export { _sfc_main as default };
