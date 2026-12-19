import { d as defineComponent, r as ref, w as watch, o as onMounted, a as onUnmounted, A as openBlock, c as createElementBlock, e as createBaseVNode, F as Fragment, j as renderList, C as normalizeClass, t as toDisplayString, i as withDirectives, J as vShow, b as createCommentVNode, q as withModifiers, h as createTextVNode, n as createBlock, K as resolveDynamicComponent, v as vModelSelect, l as vModelText, m as vModelCheckbox, L as withKeys, y as computed, E as useAssetsStore, u as useUiStore, g as createVNode, p as withCtx, f as unref, G as _sfc_main$2, s as useRouter, z as resolveComponent, x as useRoute, B as _sfc_main$3, I as readableObjGroup, M as nextTick } from './index-CMmKgrE0-tsr3.js';

const _hoisted_1$1 = { class: "studio-ingest" };
const _hoisted_2$1 = {
    class: "tabs studio-methods",
    "aria-label": "素材制作方式"
};
const _hoisted_3$1 = ["disabled", "onClick"];
const _hoisted_4$1 = ["disabled"];
const _hoisted_5$1 = { class: "studio-work-content" };
const _hoisted_6$1 = {
    key: 0,
    class: "alert-box danger",
    role: "alert"
};
const _hoisted_7$1 = {
    key: 1,
    class: "studio-status",
    role: "status"
};
const _hoisted_8$1 = { class: "panel studio-panel" };
const _hoisted_9$1 = {
    class: "btn secondary",
    style: { "display": "inline-flex", "cursor": "pointer" }
};
const _hoisted_10$1 = ["disabled"];
const _hoisted_11$1 = ["title"];
const _hoisted_12$1 = {
    key: 0,
    class: "studio-viewer-pane"
};
const _hoisted_13$1 = {
    class: "muted",
    style: { "margin-bottom": "6px", "display": "flex", "align-items": "center", "justify-content": "space-between", "gap": "8px" }
};
const _hoisted_14$1 = {
    key: 0,
    class: "alert-box danger"
};
const _hoisted_15$1 = {
    key: 1,
    class: "studio-params-pane"
};
const _hoisted_16$1 = {
    key: 0,
    class: "alert-box danger",
    role: "alert"
};
const _hoisted_17$1 = {
    key: 1,
    class: "studio-status",
    role: "status"
};
const _hoisted_18$1 = { class: "studio-fields" };
const _hoisted_19$1 = ["value"];
const _hoisted_20$1 = ["onUpdate:modelValue"];
const _hoisted_21$1 = {
    key: 2,
    class: "studio-param-summary"
};
const _hoisted_22$1 = {
    key: 3,
    class: "studio-axis-warning",
    role: "alert"
};
const _hoisted_23$1 = ["disabled"];
const _hoisted_24$1 = { style: { "margin-top": "12px", "display": "flex", "gap": "10px", "align-items": "center", "flex-wrap": "wrap" } };
const _hoisted_25$1 = { key: 0 };
const _hoisted_26$1 = ["disabled"];
const _hoisted_27$1 = ["disabled"];
const _hoisted_28$1 = {
    key: 1,
    class: "studio-preview"
};
const _hoisted_29$1 = ["src"];
const _hoisted_30$1 = { class: "muted" };
const _hoisted_31$1 = {
    key: 0,
    class: "muted"
};
const _hoisted_32$1 = ["href"];
const _hoisted_33$1 = { class: "panel studio-panel" };
const _hoisted_34$1 = { style: { "margin-left": "12px" } };
const _hoisted_35 = { style: { "display": "flex", "gap": "8px", "flex-wrap": "wrap", "margin-top": "12px" } };
const _hoisted_36 = ["disabled"];
const _hoisted_37 = ["disabled"];
const _hoisted_38 = {
    key: 0,
    class: "studio-image-preview"
};
const _hoisted_39 = { key: 0 };
const _hoisted_40 = ["src"];
const _hoisted_41 = { key: 1 };
const _hoisted_42 = ["src"];
const _hoisted_43 = {
    key: 1,
    class: "studio-task"
};
const _hoisted_44 = ["title"];
const _hoisted_45 = ["disabled"];
const _hoisted_46 = { class: "panel studio-panel" };
const _hoisted_47 = { class: "studio-fields" };
const _hoisted_48 = ["disabled"];
const _hoisted_49 = {
    key: 0,
    class: "studio-preview"
};
const _hoisted_50 = ["src"];
const _hoisted_51 = { class: "muted" };
const _hoisted_52 = ["disabled"];
const _hoisted_53 = { class: "panel studio-panel" };
const _hoisted_54 = { style: { "display": "flex", "gap": "8px", "flex-wrap": "wrap", "align-items": "center" } };
const _hoisted_55 = ["disabled"];
const _hoisted_56 = { class: "muted" };
const _hoisted_57 = {
    key: 0,
    class: "studio-results"
};
const _hoisted_58 = ["src", "alt"];
const _hoisted_59 = { class: "muted" };
const _hoisted_60 = ["disabled", "onClick"];
const _hoisted_61 = ["href"];
const _hoisted_62 = {
    key: 1,
    style: { "display": "flex", "gap": "8px", "margin-top": "10px" }
};
const _hoisted_63 = ["disabled"];
const _hoisted_64 = ["disabled"];
const _hoisted_65 = {
    key: 2,
    style: { "margin-top": "16px" }
};
const _hoisted_66 = { class: "muted" };
const _hoisted_67 = ["onClick"];
const _hoisted_68 = ["href"];
const _sfc_main$1 = defineComponent({
    __name: 'StudioIngest',
    props: {
        review: { type: Boolean, required: false }
    },
    emits: ["published", "show-review", "show-ingest"],
    setup(__props, { expose: __expose, emit: __emit }) {
        const props = __props;
        const emit = __emit;
        const busy = ref("");
        const method = ref("model");
        const methods = [
            { key: "model", label: "GLB 导入 / 校正" },
            { key: "image", label: "图片生成 3D" },
            { key: "flat", label: "二维标牌与标线" },
            { key: "blend", label: "BlendKit 素材" },
        ];
        const imageOriginal = ref("");
        let imageOriginalUrl = "";
        const message = ref("");
        const error = ref("");
        const task = ref("");
        const version = ref("");
        const preview = ref(null);
        const rawModelUrl = ref("");
        const modelUrl = ref("");
        const modelError = ref("");
        const viewerModuleError = ref("");
        const viewerContainer = ref(null);
        let localModelUrl = "";
        function setModelUrl(url, local = false) {
            if (localModelUrl)
                URL.revokeObjectURL(localModelUrl);
            localModelUrl = local ? url : "";
            rawModelUrl.value = url;
            modelUrl.value = url;
            modelError.value = "";
        }
        const modelClass = ref("car");
        const dimensionMode = ref("proportional");
        const axis = ref("x");
        const size = ref(4.5);
        const dimensions = ref([4.5, 1.8, 1.5]);
        const yaw = ref(0);
        const displayName = ref("");
        const source = ref("");
        const license = ref("");
        const fixedPose = ref(false);
        const imageFile = ref(null);
        const imagePreview = ref("");
        const imageTask = ref(localStorage.getItem("studio-image3d-task") || localStorage.getItem("psim.studio.image3d.task") || "");
        const imageStatus = ref(null);
        const usePreprocess = ref(false);
        const module2d = ref("tsr");
        const task2d = ref("");
        const inspect2d = ref(null);
        const country = ref("FI");
        const name2d = ref("");
        const length2d = ref(1);
        const width2d = ref(0.15);
        const searchText = ref("");
        const blendType = ref("model");
        const searchPage = ref(1);
        const searchNext = ref(false);
        const freeOnly = ref(true);
        const searchItems = ref([]);
        const blendTasks = ref([]);
        const blendConfigured = ref(null);
        const classes = ["car", "suv", "pickup", "van", "truck", "bus", "tricycle", "motorcycle", "bicycle", "rickshaw", "low_speed_ev", "scooter", "skateboard", "pedestrian", "rider", "child", "camel", "kangaroo", "animal", "cone", "barrier"];
        const orientationIssue = computed(() => {
            const lwh = preview.value?.meta?.lwh;
            return Array.isArray(lwh) && ["car", "suv", "pickup", "van", "truck", "bus", "motorcycle", "bicycle"].includes(modelClass.value)
                && Number(lwh[1]) > Number(lwh[0]) * 1.2;
        });
        watch([modelClass, dimensionMode, axis, size, dimensions, yaw, source, license], () => { version.value = ""; preview.value = null; modelUrl.value = rawModelUrl.value; }, { deep: true });
        async function api(url, options) {
            const r = await fetch(url, options);
            const d = await r.json();
            if (!r.ok || d.ok === false)
                throw new Error(d.error || `请求失败 (${r.status})`);
            return d;
        }
        function json(body) {
            return { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
        }
        async function run(key, fn) {
            if (busy.value)
                return;
            busy.value = key;
            error.value = "";
            message.value = "";
            try {
                await fn();
            }
            catch (e) {
                error.value = String(e.message || e);
            }
            finally {
                busy.value = "";
            }
        }
        function chooseFile(event) {
            return event.target.files?.[0] || null;
        }
        async function uploadModel(file) {
            const d = await api("/api/studio/v2/upload", { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: file });
            task.value = d.task;
            version.value = "";
            preview.value = null;
            method.value = "model";
            setModelUrl(URL.createObjectURL(file), true);
            message.value = "模型已上传，请设置类别与尺寸并生成预览。";
        }
        async function selectModel(event) {
            const file = chooseFile(event);
            if (!file)
                return;
            await run("upload", () => uploadModel(file));
            event.target.value = "";
        }
        async function dropModel(event) {
            const file = event.dataTransfer?.files?.[0];
            if (!file || busy.value)
                return;
            if (!file.name.toLowerCase().endsWith(".glb")) {
                error.value = "请选择 GLB 模型文件。";
                return;
            }
            await run("upload", () => uploadModel(file));
        }
        async function startEdit(uid) {
            await run("edit", async () => {
                const d = await api("/api/studio/v2/edit-asset", json({ uid }));
                task.value = d.task;
                version.value = "";
                preview.value = null;
                method.value = "model";
                setModelUrl(`/api/studio/v2/model?task=${encodeURIComponent(d.task)}&version=source`);
                modelClass.value = d.cls || "car";
                yaw.value = Number(d.yaw) || 0;
                if (Array.isArray(d.lwh) && d.lwh.length === 3) {
                    dimensions.value = d.lwh.map(Number);
                    size.value = Number(d.lwh[0]);
                }
                source.value = d.source || "";
                license.value = d.license || "";
                message.value = "已载入原始模型，调整参数并重新预览。";
            });
        }
        __expose({ startEdit });
        async function previewModel() {
            await run("preview", async () => {
                const params = () => ({ task: task.value, cls: modelClass.value, axis: axis.value, size: size.value, yaw: yaw.value, dimension_mode: dimensionMode.value, dimensions: [...dimensions.value], source: source.value, license: license.value });
                const snapshot = params();
                const d = await api("/api/studio/v2/preview", json(snapshot));
                if (JSON.stringify(params()) !== JSON.stringify(snapshot))
                    throw new Error("参数已变更，请重新生成预览。");
                version.value = d.version;
                preview.value = d;
                modelError.value = "";
                modelUrl.value = `/api/studio/v2/model?task=${encodeURIComponent(task.value)}&version=${encodeURIComponent(version.value)}`;
                message.value = "校正预览已生成，检查后可入库。";
            });
        }
        async function publishModel() {
            await run("publish", async () => {
                const d = await api("/api/studio/v2/publish", json({ task: task.value, version: version.value, display_name: displayName.value, fixed_pose: fixedPose.value }));
                message.value = `素材已入库 ${d.uid || d.asset?.uid || ""}`;
                version.value = "";
                task.value = "";
                preview.value = null;
                setModelUrl("");
                emit("published");
            });
        }
        function setImage(event) {
            imageFile.value = chooseFile(event);
            usePreprocess.value = false;
            imagePreview.value = "";
            if (imageOriginalUrl)
                URL.revokeObjectURL(imageOriginalUrl);
            imageOriginalUrl = imageFile.value ? URL.createObjectURL(imageFile.value) : "";
            imageOriginal.value = imageOriginalUrl;
        }
        async function preprocessImage() {
            if (!imageFile.value)
                return;
            await run("preprocess", async () => { const d = await api("/api/studio/v2/image3d-preprocess", { method: "POST", body: imageFile.value }); imagePreview.value = `data:image/png;base64,${d.png_base64}`; message.value = (d.preprocess?.warnings || []).join("；") || "预处理完成。"; });
        }
        async function generateImage() {
            if (!imageFile.value)
                return;
            await run("generate", async () => {
                const d = await api(`/api/studio/v2/image3d-submit?preprocess=${usePreprocess.value ? 1 : 0}`, { method: "POST", body: imageFile.value });
                imageTask.value = d.task;
                localStorage.setItem("studio-image3d-task", d.task);
                message.value = "任务已提交，可在此查看进度。";
                await refreshImage();
            });
        }
        async function refreshImage() {
            if (!imageTask.value)
                return;
            try {
                imageStatus.value = await api(`/api/studio/v2/image3d-status?task=${encodeURIComponent(imageTask.value)}`);
            }
            catch (e) {
                error.value = String(e.message || e);
            }
        }
        async function useGeneratedModel() {
            await run("generated", async () => {
                const r = await fetch(`/api/studio/v2/image3d-model?task=${encodeURIComponent(imageTask.value)}`);
                if (!r.ok) {
                    const d = await r.json();
                    throw new Error(d.error || "模型读取失败");
                }
                await uploadModel(await r.blob());
            });
        }
        async function upload2d(event) {
            const file = chooseFile(event);
            if (!file)
                return;
            await run("2d-upload", async () => { const d = await api(`/api/studio/v2/2d-upload?module=${module2d.value}`, { method: "POST", body: file }); task2d.value = d.task; inspect2d.value = d; message.value = "图片已检查，请填写素材信息。"; });
            event.target.value = "";
        }
        async function publish2d() {
            await run("2d-publish", async () => { const d = await api("/api/studio/v2/2d-publish", json({ task: task2d.value, country: country.value, name: name2d.value, length_m: length2d.value, width_m: width2d.value, source: source.value, license: license.value })); message.value = `素材已入库 ${d.key || d.file || ""}`; task2d.value = ""; inspect2d.value = null; emit("published"); });
        }
        async function searchBlend(reset = false) {
            if (reset)
                searchPage.value = 1;
            await run("search", async () => { const q = new URLSearchParams({ q: searchText.value, type: blendType.value, page: String(searchPage.value), free: freeOnly.value ? "1" : "0" }); const d = await api(`/api/blendkit/search?${q}`); searchItems.value = d.items || []; searchNext.value = Boolean(d.has_next); message.value = `第 ${searchPage.value} 页，共 ${d.total || 0} 个结果。`; });
        }
        async function refreshBlend() {
            try {
                const d = await api("/api/blendkit/tasks");
                blendTasks.value = d.items || [];
                blendConfigured.value = Boolean(d.configured);
            }
            catch (e) {
                error.value = String(e.message || e);
            }
        }
        async function importBlend(id) {
            await run("blend-import", async () => { const d = await api("/api/blendkit/import", json({ asset_id: id })); message.value = d.reused ? "已找到下载记录。" : "已加入下载队列。"; await refreshBlend(); });
        }
        function useBlend(t) {
            task.value = t.studio_task;
            version.value = "";
            preview.value = null;
            method.value = "model";
            setModelUrl(t.model_url || `/api/blendkit/model?task=${encodeURIComponent(t.task)}`);
            if (t.suggested_class && classes.includes(t.suggested_class))
                modelClass.value = t.suggested_class;
            source.value = t.url || source.value;
            license.value = t.license || license.value;
            message.value = "已载入下载模型，请设置类别与尺寸并生成预览。";
        }
        const fullscreen = ref(false);
        function syncFullscreen() {
            fullscreen.value = document.fullscreenElement === viewerContainer.value;
        }
        async function toggleFullscreen() {
            try {
                if (fullscreen.value)
                    await document.exitFullscreen();
                else
                    await viewerContainer.value?.requestFullscreen();
            }
            catch (e) {
                error.value = "全屏切换失败：" + String(e.message || e);
            }
        }
        let timer;
        onMounted(() => {
            document.addEventListener("fullscreenchange", syncFullscreen);
            const viewerModule = "/static/model-viewer.min.js";
            import(viewerModule).catch(() => { viewerModuleError.value = "三维预览组件加载失败，请检查网络后刷新页面。"; });
            refreshImage();
            refreshBlend();
            timer = window.setInterval(() => { if (!document.hidden) {
                if (imageTask.value && !["completed", "failed"].includes(imageStatus.value?.state))
                    refreshImage();
                refreshBlend();
            } }, 5000);
        });
        onUnmounted(() => { document.removeEventListener("fullscreenchange", syncFullscreen); if (timer)
            window.clearInterval(timer); if (localModelUrl)
            URL.revokeObjectURL(localModelUrl); if (imageOriginalUrl)
            URL.revokeObjectURL(imageOriginalUrl); });
        return (_ctx, _cache) => {
            return (openBlock(), createElementBlock("div", _hoisted_1$1, [
                createBaseVNode("div", _hoisted_2$1, [
                    (openBlock(), createElementBlock(Fragment, null, renderList(methods, (item) => {
                        return createBaseVNode("button", {
                            key: item.key,
                            type: "button",
                            class: normalizeClass({ active: !props.review && method.value === item.key }),
                            disabled: Boolean(busy.value),
                            onClick: ($event) => { method.value = item.key; emit('show-ingest'); }
                        }, toDisplayString(item.label), 11, _hoisted_3$1);
                    }), 64)),
                    createBaseVNode("button", {
                        type: "button",
                        class: normalizeClass({ active: props.review }),
                        disabled: Boolean(busy.value),
                        onClick: _cache[0] || (_cache[0] = ($event) => (emit('show-review')))
                    }, "已入库素材", 10, _hoisted_4$1)
                ]),
                withDirectives(createBaseVNode("div", _hoisted_5$1, [
                    (error.value)
                        ? (openBlock(), createElementBlock("div", _hoisted_6$1, toDisplayString(error.value), 1))
                        : createCommentVNode("v-if", true),
                    (message.value)
                        ? (openBlock(), createElementBlock("div", _hoisted_7$1, toDisplayString(message.value), 1))
                        : createCommentVNode("v-if", true),
                    withDirectives(createBaseVNode("section", _hoisted_8$1, [
                        _cache[45] || (_cache[45] = createBaseVNode("h2", null, "三维模型制作与入库", -1)),
                        _cache[46] || (_cache[46] = createBaseVNode("p", { class: "muted" }, "导入模型，校正尺寸及朝向，检查预览后入库。", -1)),
                        createBaseVNode("div", {
                            class: "studio-drop",
                            onDragover: _cache[1] || (_cache[1] = withModifiers(() => { }, ["prevent"])),
                            onDrop: withModifiers(dropModel, ["prevent"])
                        }, [
                            createBaseVNode("label", _hoisted_9$1, [
                                _cache[28] || (_cache[28] = createTextVNode("选择 GLB 文件", -1)),
                                createBaseVNode("input", {
                                    type: "file",
                                    accept: ".glb,model/gltf-binary",
                                    hidden: "",
                                    disabled: Boolean(busy.value),
                                    onChange: selectModel
                                }, null, 40, _hoisted_10$1)
                            ]),
                            _cache[29] || (_cache[29] = createBaseVNode("span", {
                                class: "muted",
                                style: { "margin-left": "10px" }
                            }, "也可拖入 GLB 文件", -1)),
                            (task.value)
                                ? (openBlock(), createElementBlock("span", {
                                    key: 0,
                                    class: "mono muted",
                                    title: task.value,
                                    style: { "margin-left": "10px" }
                                }, "任务 " + toDisplayString(task.value.slice(0, 8)), 9, _hoisted_11$1))
                                : createCommentVNode("v-if", true)
                        ], 32),
                        (modelUrl.value || task.value)
                            ? (openBlock(), createElementBlock("div", {
                                key: 0,
                                ref_key: "viewerContainer",
                                ref: viewerContainer,
                                class: "studio-workspace",
                                style: { "margin-top": "14px" }
                            }, [
                                (modelUrl.value)
                                    ? (openBlock(), createElementBlock("div", _hoisted_12$1, [
                                        createBaseVNode("div", _hoisted_13$1, [
                                            createBaseVNode("span", null, toDisplayString(version.value ? '校正后模型' : '原始模型') + " · 拖动旋转 / 滚轮缩放", 1),
                                            createBaseVNode("button", {
                                                type: "button",
                                                class: "btn sm secondary",
                                                onClick: toggleFullscreen
                                            }, toDisplayString(fullscreen.value ? "退出全屏" : "全屏校正"), 1)
                                        ]),
                                        (openBlock(), createBlock(resolveDynamicComponent('model-viewer'), {
                                            src: modelUrl.value,
                                            class: "studio-model-canvas",
                                            "camera-controls": "",
                                            "touch-action": "pan-y",
                                            "shadow-intensity": "1",
                                            exposure: "1",
                                            "camera-orbit": "45deg 70deg auto",
                                            onError: _cache[2] || (_cache[2] = ($event) => (modelError.value = '无法加载模型预览，可尝试生成校正预览后查看。')),
                                            onLoad: _cache[3] || (_cache[3] = ($event) => (modelError.value = ''))
                                        }, null, 40, ["src"])),
                                        (viewerModuleError.value || modelError.value)
                                            ? (openBlock(), createElementBlock("div", _hoisted_14$1, toDisplayString(viewerModuleError.value || modelError.value), 1))
                                            : createCommentVNode("v-if", true)
                                    ]))
                                    : createCommentVNode("v-if", true),
                                (task.value)
                                    ? (openBlock(), createElementBlock("div", _hoisted_15$1, [
                                        _cache[43] || (_cache[43] = createBaseVNode("h3", { class: "studio-param-title" }, "模型参数", -1)),
                                        (fullscreen.value && error.value)
                                            ? (openBlock(), createElementBlock("div", _hoisted_16$1, toDisplayString(error.value), 1))
                                            : (fullscreen.value && message.value)
                                                ? (openBlock(), createElementBlock("div", _hoisted_17$1, toDisplayString(message.value), 1))
                                                : createCommentVNode("v-if", true),
                                        createBaseVNode("div", _hoisted_18$1, [
                                            createBaseVNode("label", null, [
                                                _cache[30] || (_cache[30] = createTextVNode("素材类别", -1)),
                                                withDirectives(createBaseVNode("select", {
                                                    "onUpdate:modelValue": _cache[4] || (_cache[4] = ($event) => ((modelClass).value = $event))
                                                }, [
                                                    (openBlock(), createElementBlock(Fragment, null, renderList(classes, (c) => {
                                                        return createBaseVNode("option", {
                                                            key: c,
                                                            value: c
                                                        }, toDisplayString(c), 9, _hoisted_19$1);
                                                    }), 64))
                                                ], 512), [
                                                    [vModelSelect, modelClass.value]
                                                ])
                                            ]),
                                            createBaseVNode("label", null, [
                                                _cache[32] || (_cache[32] = createTextVNode("尺寸方式", -1)),
                                                withDirectives(createBaseVNode("select", {
                                                    "onUpdate:modelValue": _cache[5] || (_cache[5] = ($event) => ((dimensionMode).value = $event))
                                                }, [...(_cache[31] || (_cache[31] = [
                                                        createBaseVNode("option", { value: "proportional" }, "等比例", -1),
                                                        createBaseVNode("option", { value: "independent" }, "分别设置长宽高", -1)
                                                    ]))], 512), [
                                                    [vModelSelect, dimensionMode.value]
                                                ])
                                            ]),
                                            createBaseVNode("label", null, [
                                                _cache[33] || (_cache[33] = createTextVNode("朝向角度（度）", -1)),
                                                withDirectives(createBaseVNode("input", {
                                                    "onUpdate:modelValue": _cache[6] || (_cache[6] = ($event) => ((yaw).value = $event)),
                                                    type: "number"
                                                }, null, 512), [
                                                    [
                                                        vModelText,
                                                        yaw.value,
                                                        void 0,
                                                        { number: true }
                                                    ]
                                                ])
                                            ]),
                                            (dimensionMode.value === 'proportional')
                                                ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                                    createBaseVNode("label", null, [
                                                        _cache[35] || (_cache[35] = createTextVNode("基准轴", -1)),
                                                        withDirectives(createBaseVNode("select", {
                                                            "onUpdate:modelValue": _cache[7] || (_cache[7] = ($event) => ((axis).value = $event))
                                                        }, [...(_cache[34] || (_cache[34] = [
                                                                createBaseVNode("option", { value: "x" }, "长度 X", -1),
                                                                createBaseVNode("option", { value: "y" }, "宽度 Y", -1),
                                                                createBaseVNode("option", { value: "z" }, "高度 Z", -1)
                                                            ]))], 512), [
                                                            [vModelSelect, axis.value]
                                                        ])
                                                    ]),
                                                    createBaseVNode("label", null, [
                                                        _cache[36] || (_cache[36] = createTextVNode("基准尺寸（米）", -1)),
                                                        withDirectives(createBaseVNode("input", {
                                                            "onUpdate:modelValue": _cache[8] || (_cache[8] = ($event) => ((size).value = $event)),
                                                            type: "number",
                                                            min: "0.05",
                                                            max: "100",
                                                            step: "0.1"
                                                        }, null, 512), [
                                                            [
                                                                vModelText,
                                                                size.value,
                                                                void 0,
                                                                { number: true }
                                                            ]
                                                        ])
                                                    ])
                                                ], 64))
                                                : (openBlock(), createElementBlock(Fragment, { key: 1 }, renderList(['长度 X（米）', '宽度 Y（米）', '高度 Z（米）'], (label, i) => {
                                                    return createBaseVNode("label", { key: label }, [
                                                        createTextVNode(toDisplayString(label), 1),
                                                        withDirectives(createBaseVNode("input", {
                                                            "onUpdate:modelValue": ($event) => ((dimensions.value[i]) = $event),
                                                            type: "number",
                                                            min: "0.05",
                                                            max: "100",
                                                            step: "0.1"
                                                        }, null, 8, _hoisted_20$1), [
                                                            [
                                                                vModelText,
                                                                dimensions.value[i],
                                                                void 0,
                                                                { number: true }
                                                            ]
                                                        ])
                                                    ]);
                                                }), 64)),
                                            createBaseVNode("label", null, [
                                                _cache[37] || (_cache[37] = createTextVNode("显示名称（可选）", -1)),
                                                withDirectives(createBaseVNode("input", {
                                                    "onUpdate:modelValue": _cache[9] || (_cache[9] = ($event) => ((displayName).value = $event))
                                                }, null, 512), [
                                                    [vModelText, displayName.value]
                                                ])
                                            ]),
                                            createBaseVNode("label", null, [
                                                _cache[38] || (_cache[38] = createTextVNode("素材来源（可选）", -1)),
                                                withDirectives(createBaseVNode("input", {
                                                    "onUpdate:modelValue": _cache[10] || (_cache[10] = ($event) => ((source).value = $event))
                                                }, null, 512), [
                                                    [vModelText, source.value]
                                                ])
                                            ]),
                                            createBaseVNode("label", null, [
                                                _cache[39] || (_cache[39] = createTextVNode("授权信息（可选）", -1)),
                                                withDirectives(createBaseVNode("input", {
                                                    "onUpdate:modelValue": _cache[11] || (_cache[11] = ($event) => ((license).value = $event))
                                                }, null, 512), [
                                                    [vModelText, license.value]
                                                ])
                                            ])
                                        ]),
                                        (preview.value)
                                            ? (openBlock(), createElementBlock("div", _hoisted_21$1, [
                                                _cache[40] || (_cache[40] = createBaseVNode("strong", null, "校正尺寸", -1)),
                                                createBaseVNode("span", null, toDisplayString(preview.value.meta?.lwh?.map((n) => Number(n).toFixed(2)).join(' × ') || '—') + " m", 1)
                                            ]))
                                            : createCommentVNode("v-if", true),
                                        (orientationIssue.value)
                                            ? (openBlock(), createElementBlock("div", _hoisted_22$1, [
                                                _cache[41] || (_cache[41] = createTextVNode(" 长轴仍在 Y 方向，请旋转后重新生成校正预览。 ", -1)),
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "btn sm secondary",
                                                    disabled: Boolean(busy.value),
                                                    onClick: _cache[12] || (_cache[12] = ($event) => (yaw.value = Number(yaw.value) + 90))
                                                }, "旋转 +90°", 8, _hoisted_23$1)
                                            ]))
                                            : createCommentVNode("v-if", true),
                                        createBaseVNode("div", _hoisted_24$1, [
                                            (['pedestrian', 'child', 'rider'].includes(modelClass.value))
                                                ? (openBlock(), createElementBlock("label", _hoisted_25$1, [
                                                    withDirectives(createBaseVNode("input", {
                                                        "onUpdate:modelValue": _cache[13] || (_cache[13] = ($event) => ((fixedPose).value = $event)),
                                                        type: "checkbox"
                                                    }, null, 512), [
                                                        [vModelCheckbox, fixedPose.value]
                                                    ]),
                                                    _cache[42] || (_cache[42] = createTextVNode(" 固定人体姿态", -1))
                                                ]))
                                                : createCommentVNode("v-if", true),
                                            createBaseVNode("button", {
                                                class: "btn secondary",
                                                disabled: Boolean(busy.value),
                                                onClick: previewModel
                                            }, toDisplayString(busy.value === 'preview' ? '生成预览中…' : '生成校正预览'), 9, _hoisted_26$1),
                                            createBaseVNode("button", {
                                                class: "btn",
                                                disabled: Boolean(busy.value) || !version.value || orientationIssue.value,
                                                onClick: publishModel
                                            }, "确认入库", 8, _hoisted_27$1)
                                        ])
                                    ]))
                                    : createCommentVNode("v-if", true)
                            ], 512))
                            : createCommentVNode("v-if", true),
                        (preview.value)
                            ? (openBlock(), createElementBlock("div", _hoisted_28$1, [
                                createBaseVNode("img", {
                                    src: preview.value.thumb_url,
                                    alt: "模型校正预览"
                                }, null, 8, _hoisted_29$1),
                                createBaseVNode("div", null, [
                                    _cache[44] || (_cache[44] = createBaseVNode("strong", null, "校正预览", -1)),
                                    createBaseVNode("p", _hoisted_30$1, "长宽高 " + toDisplayString(preview.value.meta?.lwh?.map((n) => Number(n).toFixed(2)).join(' × ') || '见预览') + " 米", 1),
                                    (preview.value.meta?.source_lwh)
                                        ? (openBlock(), createElementBlock("p", _hoisted_31$1, "原模型包围盒 " + toDisplayString(preview.value.meta.source_lwh.map((n) => Number(n).toFixed(2)).join(' × ')) + "（源文件单位）", 1))
                                        : createCommentVNode("v-if", true),
                                    createBaseVNode("a", {
                                        href: `/api/studio/v2/model?task=${encodeURIComponent(task.value)}&version=${encodeURIComponent(version.value)}`,
                                        target: "_blank",
                                        rel: "noopener"
                                    }, "下载预览模型", 8, _hoisted_32$1)
                                ])
                            ]))
                            : createCommentVNode("v-if", true)
                    ], 512), [
                        [vShow, method.value === 'model']
                    ]),
                    withDirectives(createBaseVNode("section", _hoisted_33$1, [
                        _cache[50] || (_cache[50] = createBaseVNode("h2", null, "图片生成 3D", -1)),
                        _cache[51] || (_cache[51] = createBaseVNode("p", { class: "muted" }, "支持 PNG、JPG、WebP，短边至少 256 像素。默认使用原图生成，完成后校正并入库。", -1)),
                        createBaseVNode("input", {
                            type: "file",
                            accept: "image/png,image/jpeg,image/webp",
                            onChange: setImage
                        }, null, 32),
                        createBaseVNode("label", _hoisted_34$1, [
                            withDirectives(createBaseVNode("input", {
                                "onUpdate:modelValue": _cache[14] || (_cache[14] = ($event) => ((usePreprocess).value = $event)),
                                type: "checkbox"
                            }, null, 512), [
                                [vModelCheckbox, usePreprocess.value]
                            ]),
                            _cache[47] || (_cache[47] = createTextVNode(" 生成前预处理（可选）", -1))
                        ]),
                        createBaseVNode("div", _hoisted_35, [
                            createBaseVNode("button", {
                                class: "btn secondary",
                                disabled: !imageFile.value || Boolean(busy.value),
                                onClick: preprocessImage
                            }, "预览预处理", 8, _hoisted_36),
                            createBaseVNode("button", {
                                class: "btn",
                                disabled: !imageFile.value || Boolean(busy.value),
                                onClick: generateImage
                            }, toDisplayString(busy.value === 'generate' ? '提交中…' : '开始生成'), 9, _hoisted_37)
                        ]),
                        (imageOriginal.value || imagePreview.value)
                            ? (openBlock(), createElementBlock("div", _hoisted_38, [
                                (imageOriginal.value)
                                    ? (openBlock(), createElementBlock("figure", _hoisted_39, [
                                        createBaseVNode("img", {
                                            src: imageOriginal.value,
                                            alt: "上传图片"
                                        }, null, 8, _hoisted_40),
                                        _cache[48] || (_cache[48] = createBaseVNode("figcaption", null, "原始图片", -1))
                                    ]))
                                    : createCommentVNode("v-if", true),
                                (imagePreview.value)
                                    ? (openBlock(), createElementBlock("figure", _hoisted_41, [
                                        createBaseVNode("img", {
                                            src: imagePreview.value,
                                            alt: "预处理结果"
                                        }, null, 8, _hoisted_42),
                                        _cache[49] || (_cache[49] = createBaseVNode("figcaption", null, "预处理结果", -1))
                                    ]))
                                    : createCommentVNode("v-if", true)
                            ]))
                            : createCommentVNode("v-if", true),
                        (imageTask.value)
                            ? (openBlock(), createElementBlock("div", _hoisted_43, [
                                createBaseVNode("span", {
                                    class: "mono",
                                    title: imageTask.value
                                }, "任务 " + toDisplayString(imageTask.value.slice(0, 8)), 9, _hoisted_44),
                                createBaseVNode("span", null, toDisplayString(imageStatus.value?.state || '查询中') + " " + toDisplayString(imageStatus.value?.stage || '') + " " + toDisplayString(imageStatus.value?.error || imageStatus.value?.message || ''), 1),
                                (imageStatus.value?.state === 'completed')
                                    ? (openBlock(), createElementBlock("button", {
                                        key: 0,
                                        class: "btn sm",
                                        disabled: Boolean(busy.value),
                                        onClick: useGeneratedModel
                                    }, "载入模型并校正", 8, _hoisted_45))
                                    : createCommentVNode("v-if", true),
                                createBaseVNode("button", {
                                    class: "btn sm ghost",
                                    onClick: refreshImage
                                }, "刷新")
                            ]))
                            : createCommentVNode("v-if", true)
                    ], 512), [
                        [vShow, method.value === 'image']
                    ]),
                    withDirectives(createBaseVNode("section", _hoisted_46, [
                        _cache[59] || (_cache[59] = createBaseVNode("h2", null, "二维标牌与标线导入", -1)),
                        createBaseVNode("div", _hoisted_47, [
                            createBaseVNode("label", null, [
                                _cache[53] || (_cache[53] = createTextVNode("素材类型", -1)),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[15] || (_cache[15] = ($event) => ((module2d).value = $event)),
                                    onChange: _cache[16] || (_cache[16] = ($event) => { task2d.value = ''; inspect2d.value = null; })
                                }, [...(_cache[52] || (_cache[52] = [
                                        createBaseVNode("option", { value: "tsr" }, "TSR 标牌", -1),
                                        createBaseVNode("option", { value: "gnd" }, "GND 标线", -1)
                                    ]))], 544), [
                                    [vModelSelect, module2d.value]
                                ])
                            ]),
                            createBaseVNode("label", null, [
                                _cache[54] || (_cache[54] = createTextVNode("选择图片", -1)),
                                createBaseVNode("input", {
                                    type: "file",
                                    accept: ".png,.jpg,.jpeg,.webp,.svg",
                                    disabled: Boolean(busy.value),
                                    onChange: upload2d
                                }, null, 40, _hoisted_48)
                            ]),
                            createBaseVNode("label", null, [
                                _cache[55] || (_cache[55] = createTextVNode("国家代码", -1)),
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[17] || (_cache[17] = ($event) => ((country).value = $event)),
                                    placeholder: "FI"
                                }, null, 512), [
                                    [vModelText, country.value]
                                ])
                            ]),
                            createBaseVNode("label", null, [
                                _cache[56] || (_cache[56] = createTextVNode("类别英文名", -1)),
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[18] || (_cache[18] = ($event) => ((name2d).value = $event)),
                                    placeholder: "speed_limit_50"
                                }, null, 512), [
                                    [vModelText, name2d.value]
                                ])
                            ]),
                            (module2d.value === 'gnd')
                                ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                    createBaseVNode("label", null, [
                                        _cache[57] || (_cache[57] = createTextVNode("实际长度（米）", -1)),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[19] || (_cache[19] = ($event) => ((length2d).value = $event)),
                                            type: "number",
                                            step: "0.1"
                                        }, null, 512), [
                                            [
                                                vModelText,
                                                length2d.value,
                                                void 0,
                                                { number: true }
                                            ]
                                        ])
                                    ]),
                                    createBaseVNode("label", null, [
                                        _cache[58] || (_cache[58] = createTextVNode("实际宽度（米）", -1)),
                                        withDirectives(createBaseVNode("input", {
                                            "onUpdate:modelValue": _cache[20] || (_cache[20] = ($event) => ((width2d).value = $event)),
                                            type: "number",
                                            step: "0.01"
                                        }, null, 512), [
                                            [
                                                vModelText,
                                                width2d.value,
                                                void 0,
                                                { number: true }
                                            ]
                                        ])
                                    ])
                                ], 64))
                                : createCommentVNode("v-if", true)
                        ]),
                        (inspect2d.value)
                            ? (openBlock(), createElementBlock("div", _hoisted_49, [
                                createBaseVNode("img", {
                                    src: inspect2d.value.thumb_url,
                                    alt: "二维素材预览"
                                }, null, 8, _hoisted_50),
                                createBaseVNode("span", _hoisted_51, toDisplayString(inspect2d.value.inspection?.width) + " × " + toDisplayString(inspect2d.value.inspection?.height), 1)
                            ]))
                            : createCommentVNode("v-if", true),
                        createBaseVNode("button", {
                            class: "btn",
                            style: { "margin-top": "12px" },
                            disabled: !task2d.value || !name2d.value || Boolean(busy.value),
                            onClick: publish2d
                        }, "确认入库", 8, _hoisted_52)
                    ], 512), [
                        [vShow, method.value === 'flat']
                    ]),
                    withDirectives(createBaseVNode("section", _hoisted_53, [
                        _cache[63] || (_cache[63] = createBaseVNode("h2", null, "BlendKit 素材检索", -1)),
                        createBaseVNode("div", _hoisted_54, [
                            withDirectives(createBaseVNode("select", {
                                "onUpdate:modelValue": _cache[21] || (_cache[21] = ($event) => ((blendType).value = $event)),
                                "aria-label": "素材类型"
                            }, [...(_cache[60] || (_cache[60] = [
                                    createBaseVNode("option", { value: "model" }, "三维模型", -1),
                                    createBaseVNode("option", { value: "material" }, "PBR 材质", -1),
                                    createBaseVNode("option", { value: "hdr" }, "HDRI 环境", -1)
                                ]))], 512), [
                                [vModelSelect, blendType.value]
                            ]),
                            withDirectives(createBaseVNode("input", {
                                "onUpdate:modelValue": _cache[22] || (_cache[22] = ($event) => ((searchText).value = $event)),
                                placeholder: "搜索素材",
                                onKeyup: _cache[23] || (_cache[23] = withKeys(($event) => (searchBlend(true)), ["enter"]))
                            }, null, 544), [
                                [vModelText, searchText.value]
                            ]),
                            createBaseVNode("label", null, [
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[24] || (_cache[24] = ($event) => ((freeOnly).value = $event)),
                                    type: "checkbox"
                                }, null, 512), [
                                    [vModelCheckbox, freeOnly.value]
                                ]),
                                _cache[61] || (_cache[61] = createTextVNode(" 仅免费", -1))
                            ]),
                            createBaseVNode("button", {
                                class: "btn secondary",
                                disabled: Boolean(busy.value),
                                onClick: _cache[25] || (_cache[25] = ($event) => (searchBlend(true)))
                            }, "搜索", 8, _hoisted_55),
                            createBaseVNode("span", _hoisted_56, toDisplayString(blendConfigured.value === null ? '' : blendConfigured.value ? '账户凭据已配置' : '未配置账户凭据'), 1)
                        ]),
                        (searchItems.value.length)
                            ? (openBlock(), createElementBlock("div", _hoisted_57, [
                                (openBlock(true), createElementBlock(Fragment, null, renderList(searchItems.value, (item) => {
                                    return (openBlock(), createElementBlock("article", {
                                        key: item.id,
                                        class: "studio-result"
                                    }, [
                                        (item.thumbnail)
                                            ? (openBlock(), createElementBlock("img", {
                                                key: 0,
                                                src: item.thumbnail,
                                                alt: item.name,
                                                loading: "lazy"
                                            }, null, 8, _hoisted_58))
                                            : createCommentVNode("v-if", true),
                                        createBaseVNode("strong", null, toDisplayString(item.name), 1),
                                        createBaseVNode("small", _hoisted_59, toDisplayString(item.author) + " · " + toDisplayString(item.license || '授权未提供'), 1),
                                        createBaseVNode("button", {
                                            class: "btn sm secondary",
                                            disabled: Boolean(busy.value),
                                            onClick: ($event) => (importBlend(item.id))
                                        }, "下载到工坊", 8, _hoisted_60),
                                        createBaseVNode("a", {
                                            href: item.url,
                                            target: "_blank",
                                            rel: "noopener"
                                        }, "查看来源", 8, _hoisted_61)
                                    ]));
                                }), 128))
                            ]))
                            : createCommentVNode("v-if", true),
                        (searchItems.value.length)
                            ? (openBlock(), createElementBlock("div", _hoisted_62, [
                                createBaseVNode("button", {
                                    class: "btn sm ghost",
                                    disabled: searchPage.value <= 1 || Boolean(busy.value),
                                    onClick: _cache[26] || (_cache[26] = ($event) => { searchPage.value--; searchBlend(); })
                                }, "上一页", 8, _hoisted_63),
                                createBaseVNode("button", {
                                    class: "btn sm ghost",
                                    disabled: !searchNext.value || Boolean(busy.value),
                                    onClick: _cache[27] || (_cache[27] = ($event) => { searchPage.value++; searchBlend(); })
                                }, "下一页", 8, _hoisted_64)
                            ]))
                            : createCommentVNode("v-if", true),
                        (blendTasks.value.length)
                            ? (openBlock(), createElementBlock("div", _hoisted_65, [
                                _cache[62] || (_cache[62] = createBaseVNode("strong", null, "下载任务", -1)),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(blendTasks.value, (t) => {
                                    return (openBlock(), createElementBlock("div", {
                                        key: t.task,
                                        class: "studio-task"
                                    }, [
                                        createBaseVNode("span", null, toDisplayString(t.name || t.asset_id), 1),
                                        createBaseVNode("span", _hoisted_66, toDisplayString(t.state) + " " + toDisplayString(t.progress || 0) + "% " + toDisplayString(t.error || t.message || ''), 1),
                                        (t.state === 'completed' && t.studio_task)
                                            ? (openBlock(), createElementBlock("button", {
                                                key: 0,
                                                class: "btn sm secondary",
                                                onClick: ($event) => (useBlend(t))
                                            }, "载入模型并校正", 8, _hoisted_67))
                                            : createCommentVNode("v-if", true),
                                        (t.state === 'completed')
                                            ? (openBlock(), createElementBlock("a", {
                                                key: 1,
                                                href: `/api/blendkit/source?task=${encodeURIComponent(t.task)}`
                                            }, "下载原始文件", 8, _hoisted_68))
                                            : createCommentVNode("v-if", true)
                                    ]));
                                }), 128))
                            ]))
                            : createCommentVNode("v-if", true)
                    ], 512), [
                        [vShow, method.value === 'blend']
                    ])
                ], 512), [
                    [vShow, !props.review]
                ])
            ]));
        };
    }
});

const _hoisted_1 = { class: "page" };
const _hoisted_2 = { class: "page-head" };
const _hoisted_3 = { style: { "display": "flex", "align-items": "center", "gap": "12px" } };
const _hoisted_4 = { class: "tabs" };
const _hoisted_5 = { class: "head-actions" };
const _hoisted_6 = {
    class: "btn ghost",
    href: "/obj",
    target: "_blank"
};
const _hoisted_7 = {
    key: 0,
    class: "wb-layout"
};
const _hoisted_8 = { class: "wb-main" };
const _hoisted_9 = { class: "panel" };
const _hoisted_10 = { class: "panel-head-row" };
const _hoisted_11 = ["value"];
const _hoisted_12 = {
    key: 0,
    style: { "display": "grid", "grid-template-columns": "200px 1fr", "gap": "16px", "align-items": "start" }
};
const _hoisted_13 = {
    class: "panel",
    style: { "padding": "10px", "background": "#0A0F16" }
};
const _hoisted_14 = { style: { "height": "140px" } };
const _hoisted_15 = { style: { "display": "flex", "flex-direction": "column", "gap": "10px" } };
const _hoisted_16 = { style: { "display": "flex", "align-items": "center", "gap": "8px", "flex-wrap": "wrap" } };
const _hoisted_17 = { style: { "font-size": "16px" } };
const _hoisted_18 = { class: "badge neutral mono" };
const _hoisted_19 = { class: "kv-grid" };
const _hoisted_20 = { class: "kv-item" };
const _hoisted_21 = { class: "mono" };
const _hoisted_22 = {
    key: 0,
    class: "kv-item"
};
const _hoisted_23 = { class: "kv-item" };
const _hoisted_24 = { style: { "display": "flex", "gap": "8px", "flex-wrap": "wrap", "margin-top": "6px" } };
const _hoisted_25 = ["disabled"];
const _hoisted_26 = ["disabled"];
const _hoisted_27 = ["disabled"];
const _hoisted_28 = ["disabled"];
const _hoisted_29 = { class: "wb-rail" };
const _hoisted_30 = { class: "panel" };
const _hoisted_31 = { class: "panel-head-row" };
const _hoisted_32 = {
    class: "mono",
    style: { "margin": "0", "padding": "10px", "background": "var(--input)", "border": "1px solid var(--border)", "border-radius": "6px", "font-size": "11.5px", "overflow-x": "auto", "color": "#93C5FD" }
};
const _hoisted_33 = { style: { "margin-top": "12px" } };
const _hoisted_34 = { class: "muted" };
const _sfc_main = defineComponent({
    __name: 'AssetStudioView',
    setup(__props) {
        const route = useRoute();
        const router = useRouter();
        const assetsStore = useAssetsStore();
        const ui = useUiStore();
        const studioTab = ref("ingest");
        const ingest = ref(null);
        const selectedUid = ref("");
        const savingLifecycle = ref(false);
        const selectedAsset = computed(() => assetsStore.objFlatAssets.find((a) => a.uid === selectedUid.value) || assetsStore.objFlatAssets[0] || null);
        const selectedGlbUrl = computed(() => {
            const a = selectedAsset.value;
            if (!a)
                return "";
            const key = String(a.key || ("CANON/" + (a.class || "car")));
            return `/api/assets/image?module=obj&kind=canon3d&key=${encodeURIComponent(key)}&file=${encodeURIComponent(String(a.uid || "") + ".glb")}`;
        });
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
                    orientation: a.lifecycle === "production" || a.lifecycle === "verified" ? "verified" : "pending",
                    ground_contact: a.lifecycle === "production" || a.lifecycle === "verified" ? "verified" : "pending",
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
                await nextTick();
                await ingest.value?.startEdit(selectedUid.value);
            }
            else if (assetsStore.objFlatAssets.length) {
                selectedUid.value = assetsStore.objFlatAssets[0].uid;
            }
        });
        return (_ctx, _cache) => {
            const _component_router_link = resolveComponent("router-link");
            return (openBlock(), createElementBlock("div", _hoisted_1, [
                createBaseVNode("div", _hoisted_2, [
                    createBaseVNode("div", _hoisted_3, [
                        _cache[13] || (_cache[13] = createBaseVNode("h1", null, "素材管理", -1)),
                        createBaseVNode("div", _hoisted_4, [
                            createVNode(_component_router_link, {
                                class: "btn secondary",
                                to: "/library"
                            }, {
                                default: withCtx(() => [...(_cache[11] || (_cache[11] = [
                                        createTextVNode("素材库", -1)
                                    ]))]),
                                _: 1
                            }),
                            createVNode(_component_router_link, {
                                class: "btn secondary",
                                "aria-current": "page",
                                to: "/studio"
                            }, {
                                default: withCtx(() => [...(_cache[12] || (_cache[12] = [
                                        createTextVNode("素材工坊", -1)
                                    ]))]),
                                _: 1
                            })
                        ])
                    ]),
                    createBaseVNode("div", _hoisted_5, [
                        createBaseVNode("a", _hoisted_6, [
                            _cache[14] || (_cache[14] = createTextVNode(" 3D 网格编辑器 ", -1)),
                            createVNode(_sfc_main$3, {
                                name: "external",
                                size: 13
                            })
                        ])
                    ])
                ]),
                createVNode(_sfc_main$1, {
                    ref_key: "ingest",
                    ref: ingest,
                    review: studioTab.value === 'calibrate',
                    onShowReview: _cache[0] || (_cache[0] = ($event) => (studioTab.value = 'calibrate')),
                    onShowIngest: _cache[1] || (_cache[1] = ($event) => (studioTab.value = 'ingest')),
                    onPublished: _cache[2] || (_cache[2] = ($event) => (unref(assetsStore).ensureObjAssets(true)))
                }, null, 8, ["review"]),
                createCommentVNode(" ==================== 2. 素材校正与运动能力约束 (§11.2 / §4.3) ==================== "),
                (studioTab.value === 'calibrate')
                    ? (openBlock(), createElementBlock("div", _hoisted_7, [
                        createBaseVNode("div", _hoisted_8, [
                            createBaseVNode("section", _hoisted_9, [
                                createBaseVNode("div", _hoisted_10, [
                                    _cache[15] || (_cache[15] = createBaseVNode("h2", null, "选择待核查 / 校正的三维素材", -1)),
                                    withDirectives(createBaseVNode("select", {
                                        "onUpdate:modelValue": _cache[3] || (_cache[3] = ($event) => ((selectedUid).value = $event)),
                                        style: { "min-width": "280px" }
                                    }, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(unref(assetsStore).objFlatAssets, (a) => {
                                            return (openBlock(), createElementBlock("option", {
                                                key: a.uid,
                                                value: a.uid
                                            }, toDisplayString(a.display_name || a.uid) + " (" + toDisplayString(unref(readableObjGroup)("CANON/" + (a.class || "car"))) + ") ", 9, _hoisted_11));
                                        }), 128))
                                    ], 512), [
                                        [vModelSelect, selectedUid.value]
                                    ])
                                ]),
                                (selectedAsset.value)
                                    ? (openBlock(), createElementBlock("div", _hoisted_12, [
                                        createBaseVNode("div", _hoisted_13, [
                                            createBaseVNode("div", _hoisted_14, [
                                                createVNode(_sfc_main$2, {
                                                    src: selectedGlbUrl.value,
                                                    label: selectedAsset.value.uid
                                                }, null, 8, ["src", "label"])
                                            ])
                                        ]),
                                        createBaseVNode("div", _hoisted_15, [
                                            createBaseVNode("div", _hoisted_16, [
                                                createBaseVNode("strong", _hoisted_17, toDisplayString(selectedAsset.value.display_name || selectedAsset.value.uid), 1),
                                                createBaseVNode("span", {
                                                    class: normalizeClass(["badge", selectedAsset.value.motion_group === 'static' ? 'warn' : 'info'])
                                                }, toDisplayString(selectedAsset.value.motion_group === "static" ? "静态障碍物" : "动态障碍物"), 3),
                                                createBaseVNode("span", _hoisted_18, toDisplayString(selectedAsset.value.lifecycle || "unrated"), 1)
                                            ]),
                                            createCommentVNode(" 按类型动态展示校正项 (§11.2) "),
                                            createBaseVNode("div", _hoisted_19, [
                                                createBaseVNode("div", _hoisted_20, [
                                                    _cache[16] || (_cache[16] = createBaseVNode("span", null, "真实长 × 宽 × 高校正", -1)),
                                                    createBaseVNode("b", _hoisted_21, toDisplayString(selectedAsset.value.lwh ? selectedAsset.value.lwh.map((v) => Number(v).toFixed(2)).join(" × ") + " m" : "待测量"), 1)
                                                ]),
                                                _cache[19] || (_cache[19] = createBaseVNode("div", { class: "kv-item" }, [
                                                    createBaseVNode("span", null, "前后朝向与接地基准"),
                                                    createBaseVNode("b", null, "规范为 +X 前向 · Z=0 接地")
                                                ], -1)),
                                                (selectedAsset.value.motion_group !== 'static')
                                                    ? (openBlock(), createElementBlock("div", _hoisted_22, [
                                                        _cache[17] || (_cache[17] = createBaseVNode("span", null, "轮轴识别 / 骨骼步态", -1)),
                                                        createBaseVNode("b", null, toDisplayString(selectedAsset.value.wheel_count
                                                            ? `已绑定 ${selectedAsset.value.wheel_count} 轮滚动轴`
                                                            : selectedAsset.value.pose_cycle
                                                                ? "已绑定骨骼步态循环"
                                                                : "固定姿态模型（禁止步行动画）"), 1)
                                                    ]))
                                                    : createCommentVNode("v-if", true),
                                                createBaseVNode("div", _hoisted_23, [
                                                    _cache[18] || (_cache[18] = createBaseVNode("span", null, "材质与光学属性", -1)),
                                                    createBaseVNode("b", null, toDisplayString(selectedAsset.value.motion_group === "static"
                                                        ? "反光材质与地面接触阴影"
                                                        : "AgX 车漆/玻璃 IOR 修正与车灯自发光组"), 1)
                                                ])
                                            ]),
                                            createBaseVNode("div", _hoisted_24, [
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "btn sm",
                                                    onClick: _cache[4] || (_cache[4] = ($event) => (unref(router).push('/workbench?module=obj&uid=' + encodeURIComponent(selectedAsset.value.uid))))
                                                }, "实景验证"),
                                                createBaseVNode("button", {
                                                    class: "btn sm secondary",
                                                    type: "button",
                                                    onClick: _cache[5] || (_cache[5] = ($event) => { studioTab.value = 'ingest'; ingest.value?.startEdit(selectedAsset.value.uid); })
                                                }, "3D 查看 / 重新校正"),
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "btn sm secondary",
                                                    disabled: savingLifecycle.value,
                                                    onClick: _cache[6] || (_cache[6] = ($event) => (markAssetLifecycle('corrected')))
                                                }, " 标记为已校正 ", 8, _hoisted_25),
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "btn sm secondary",
                                                    disabled: savingLifecycle.value,
                                                    onClick: _cache[7] || (_cache[7] = ($event) => (markAssetLifecycle('verified')))
                                                }, " 标记为已场景验证 ", 8, _hoisted_26),
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "btn sm",
                                                    disabled: savingLifecycle.value,
                                                    onClick: _cache[8] || (_cache[8] = ($event) => (markAssetLifecycle('production')))
                                                }, " 准入「生产可用」 ", 8, _hoisted_27),
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "btn sm danger",
                                                    disabled: savingLifecycle.value,
                                                    onClick: _cache[9] || (_cache[9] = ($event) => (markAssetLifecycle('disabled')))
                                                }, " 停用该素材 ", 8, _hoisted_28)
                                            ])
                                        ])
                                    ]))
                                    : createCommentVNode("v-if", true)
                            ])
                        ]),
                        createBaseVNode("aside", _hoisted_29, [
                            createBaseVNode("section", _hoisted_30, [
                                createBaseVNode("div", _hoisted_31, [
                                    _cache[20] || (_cache[20] = createBaseVNode("h2", null, "素材能力", -1)),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "link-btn",
                                        onClick: _cache[10] || (_cache[10] = ($event) => (unref(ui).copyText(JSON.stringify(capabilitySpec.value, null, 2), '能力 JSON')))
                                    }, " 复制 JSON ")
                                ]),
                                createBaseVNode("details", null, [
                                    _cache[21] || (_cache[21] = createBaseVNode("summary", null, "查看能力 JSON", -1)),
                                    createBaseVNode("pre", _hoisted_32, toDisplayString(JSON.stringify(capabilitySpec.value, null, 2)), 1)
                                ]),
                                createBaseVNode("details", _hoisted_33, [
                                    _cache[22] || (_cache[22] = createBaseVNode("summary", null, "场景验证标准", -1)),
                                    (openBlock(), createElementBlock(Fragment, null, renderList(verifyMatrix, (v) => {
                                        return createBaseVNode("div", {
                                            key: v.cond,
                                            style: { "margin": "10px 0" }
                                        }, [
                                            createBaseVNode("strong", null, toDisplayString(v.cond), 1),
                                            createBaseVNode("p", _hoisted_34, toDisplayString(v.spec), 1)
                                        ]);
                                    }), 64))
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
