import { d as defineComponent, u as useRouter, a as useRoute, w as watch, c as createElementBlock, b as createBaseVNode, e as unref, n as normalizeClass, f as createCommentVNode, g as createBlock, F as Fragment, h as defineAsyncComponent, i as computed, r as ref, o as openBlock } from './index-ewQRynnI.js';

const _hoisted_1 = { class: "page" };
const _hoisted_2 = { class: "page-head" };
const _hoisted_3 = { class: "head-actions" };
const _hoisted_4 = { class: "tabs" };
const _hoisted_5 = {
    key: 0,
    class: "tabs"
};
const _hoisted_6 = { key: 0 };
const _sfc_main = defineComponent({
    __name: 'DataCleaningView',
    setup(__props) {
        const ClipFlow = defineAsyncComponent(() => import('./ClipFlow-BYS3OYOR.js'));
        const FrameScreen = defineAsyncComponent(() => import('./FrameScreen-Dfsyygn2.js'));
        const router = useRouter(), route = useRoute();
        const special = computed(() => route.query.tab === "objects");
        const mode = computed(() => route.query.mode === "object" ? "object" : "image");
        const projects = ref([]);
        const projectError = ref(false);
        watch(special, async (enabled) => {
            if (!enabled || projects.value.length)
                return;
            try {
                const r = await fetch("/api/mining/projects");
                if (!r.ok)
                    throw Error();
                projects.value = (await r.json()).projects.filter((p) => p.asset_count > 0 && !/^E2E_SI_/i.test(p.name));
                projectError.value = false;
            }
            catch {
                projectError.value = true;
            }
        }, { immediate: true });
        function sendSelection(project, ids) {
            sessionStorage.setItem("warehouse-clip-selection", JSON.stringify({ project, ids }));
            router.push({ path: "/workbench/prepare", query: { selection: "warehouse" } });
        }
        return (_ctx, _cache) => {
            return (openBlock(), createElementBlock("div", _hoisted_1, [
                createBaseVNode("div", _hoisted_2, [
                    createBaseVNode("div", _hoisted_3, [
                        _cache[4] || (_cache[4] = createBaseVNode("h1", null, "数据清洗", -1)),
                        createBaseVNode("div", _hoisted_4, [
                            createBaseVNode("button", {
                                class: normalizeClass({ active: !special.value }),
                                onClick: _cache[0] || (_cache[0] = ($event) => (special.value && unref(router).push('/cleaning')))
                            }, "场景清洗", 2),
                            createBaseVNode("button", {
                                class: normalizeClass({ active: special.value }),
                                onClick: _cache[1] || (_cache[1] = ($event) => (!special.value && unref(router).push('/cleaning?tab=objects')))
                            }, "特殊物体清洗", 2)
                        ]),
                        (special.value)
                            ? (openBlock(), createElementBlock("div", _hoisted_5, [
                                createBaseVNode("button", {
                                    class: normalizeClass({ active: mode.value === 'image' }),
                                    onClick: _cache[2] || (_cache[2] = ($event) => (unref(router).replace('/cleaning?tab=objects')))
                                }, "以图搜图", 2),
                                createBaseVNode("button", {
                                    class: normalizeClass({ active: mode.value === 'object' }),
                                    onClick: _cache[3] || (_cache[3] = ($event) => (unref(router).replace('/cleaning?tab=objects&mode=object')))
                                }, "按物体筛帧", 2)
                            ]))
                            : createCommentVNode("v-if", true)
                    ])
                ]),
                (!special.value)
                    ? (openBlock(), createBlock(unref(ClipFlow), {
                        key: unref(route).fullPath,
                        onPool: sendSelection
                    }))
                    : (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                        (projectError.value)
                            ? (openBlock(), createElementBlock("div", _hoisted_6, "项目读取失败，仍可指定源数据路径"))
                            : createCommentVNode("v-if", true),
                        (openBlock(), createBlock(unref(FrameScreen), {
                            key: mode.value,
                            mode: mode.value,
                            projects: projects.value
                        }, null, 8, ["mode", "projects"]))
                    ], 64))
            ]));
        };
    }
});

export { _sfc_main as default };
