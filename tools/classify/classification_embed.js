import {
  d as defineComponent,
  r as ref,
  Y as reactive,
  i as computed,
  w as watch,
  k as onMounted,
  l as onBeforeUnmount,
  m as createVNode,
  E as createTextVNode,
} from "./index-DP8Zmg3b.js";

const ENDPOINT = "/api/classification";

const DEFAULT_PRESETS = {
  "道路类型": ["城市道路", "非城市道路", "高速"],
  "天气": ["晴天", "阴天", "雨天", "雪天", "雾天"],
  "光照": ["白天", "夜晚", "黄昏", "逆光"],
  "道路结构": ["路口", "环岛", "隧道", "桥梁", "普通道路"],
  "交通密度": ["畅通", "缓行", "拥堵"],
  "特殊场景": ["施工", "事故", "临时管制", "其他"],
};

const PAIR_PRESETS = [
  ["白天 vs 夜晚", "光照", ["白天", "夜晚"]],
  ["城市 vs 非城市", "道路类型", ["城市道路", "非城市道路"]],
  ["高速 vs 普通路", "道路类型", ["高速", "普通道路"]],
  ["雨天 vs 晴天", "天气", ["雨天", "晴天"]],
  ["拥堵 vs 畅通", "交通密度", ["拥堵", "畅通"]],
];

function h(tag, props = null, children = null) {
  if (children == null || children === false) return createVNode(tag, props, null);
  if (typeof children === "string" || typeof children === "number") return createVNode(tag, props, String(children));
  if (Array.isArray(children)) {
    const flat = [];
    const push = c => {
      if (c == null || c === false) return;
      if (Array.isArray(c)) c.forEach(push);
      else if (typeof c === "string" || typeof c === "number") flat.push(createTextVNode(String(c)));
      else flat.push(c);
    };
    children.forEach(push);
    return createVNode(tag, props, flat);
  }
  return createVNode(tag, props, [children]);
}

export async function callClassifyApi(params = {}, body = null) {
  const qs = new URLSearchParams(params).toString();
  const r = await fetch(ENDPOINT + (qs ? "?" + qs : ""), {
    cache: "no-store",
    ...(body ? {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Classification": "1" },
      body: JSON.stringify(body),
    } : {}),
  });
  const res = await r.json();
  if (!res.ok) throw Error(res.error || "分类请求失败");
  return res;
}

export function createDefaultDraft() {
  return reactive({
    uiMode: "single",        // "single" | "pair" | "multi_single" | "multi_label"
    activePreset: "道路类型",
    scheme: "道路类型",
    singleTarget: "高速",
    singleQuota: 200,
    pairA: "白天",
    pairB: "夜晚",
    pairQa: 200,
    pairQb: 200,
    chips: [
      { name: "城市道路", on: true, quota: 100 },
      { name: "非城市道路", on: true, quota: 100 },
      { name: "高速", on: true, quota: 100 },
    ],
    fallbackOther: false,
    excludeOther: true,
    uniformQuota: 100,
    rawMode: false,
    rawText: "",
    strategy: "all",         // "all" | "balanced" | "quota"
    review7b: true,
    feedback: true,
    taskName: "",
    configuredOnce: false,
  });
}

export function effectiveLabels(draft) {
  if (draft.rawMode) {
    const names = String(draft.rawText || "").split(/[\n,，、;；]+/).map(s => s.trim()).filter(Boolean);
    const out = [];
    const seen = new Set();
    for (const n of names) {
      const k = n.toLowerCase();
      if (!seen.has(k) && out.length < 24) {
        seen.add(k);
        out.push(n);
      }
    }
    return out;
  }
  if (draft.uiMode === "single") {
    const t = String(draft.singleTarget || "").trim();
    return t ? [t] : [];
  }
  if (draft.uiMode === "pair") {
    return [String(draft.pairA || "").trim(), String(draft.pairB || "").trim()].filter(Boolean);
  }
  const list = draft.chips.filter(c => c.on).map(c => c.name);
  if (draft.fallbackOther && !list.includes("其他")) list.push("其他");
  return list.slice(0, 24);
}

export function summarizeDraft(draft) {
  const list = effectiveLabels(draft);
  const isSingle = draft.uiMode === "single" || list.length === 1;
  const stratLabel = {
    all: isSingle ? "全量命中" : "全量保留",
    balanced: "各类均衡",
    quota: isSingle ? `提取 ${draft.singleQuota || 200} 张` : "按类限量",
  }[draft.strategy] || "全量";

  if (isSingle) {
    return {
      tag: "单类筛选",
      text: (list[0] ? `「${list[0]}」` : "未填目标") + " · " + stratLabel,
      submitText: list[0] ? `开始单类挖掘 · 「${list[0]}」` : "开始单类挖掘",
    };
  }
  if (draft.uiMode === "pair") {
    const vs = list.length === 2 ? `${list[0]} vs ${list[1]}` : "待填两类";
    return {
      tag: "指定两类",
      text: `${vs} · ${stratLabel}`,
      submitText: list.length === 2 ? `开始二分类 · ${vs}` : "开始二分类挖掘",
    };
  }
  const mTag = draft.uiMode === "multi_label" ? "多标签" : "多类单选";
  const preview = list.slice(0, 3).join("/") + (list.length > 3 ? ` 等${list.length}类` : ` (${list.length}类)`);
  return {
    tag: mTag,
    text: `${preview} · ${stratLabel}`,
    submitText: `开始分类挖掘（${list.length} 类${draft.uiMode === "multi_label" ? "多标" : "单选"}）`,
  };
}

export function buildClassifyPayload(draft, intervalSpec, groupInfo) {
  const list = effectiveLabels(draft);
  const isSingle = draft.uiMode === "single" || list.length === 1;
  if (isSingle && list.length !== 1) throw Error("请填写 1 个要筛选的目标类别");
  if (!isSingle && (list.length < 2 || list.length > 24)) {
    throw Error("多类/二分类模式请设置 2 到 24 个不重复类别（单类请切换至「单类筛选」）");
  }
  const strat = isSingle && draft.strategy === "balanced" ? "all" : draft.strategy;
  const excludeOther = !isSingle && draft.fallbackOther && draft.excludeOther;
  let targets = {};
  if (strat === "quota") {
    if (isSingle) {
      targets = { [list[0]]: Math.max(1, Math.round(Number(draft.singleQuota) || 200)) };
    } else if (draft.uiMode === "pair") {
      targets = {
        [list[0]]: Math.max(1, Math.round(Number(draft.pairQa) || 200)),
        [list[1]]: Math.max(1, Math.round(Number(draft.pairQb) || 200)),
      };
    } else {
      for (const c of draft.chips) {
        if (c.on) targets[c.name] = Math.max(1, Math.round(Number(c.quota) || 100));
      }
      if (list.includes("其他") && !excludeOther) {
        targets["其他"] = Math.max(1, Math.round(Number(draft.uniformQuota) || 100));
      }
    }
  }
  const schemeVal = String(draft.scheme || "").trim() || (isSingle ? list[0] : list.slice(0, 3).join("/"));
  return {
    action: "start",
    scheme: schemeVal,
    name: String(draft.taskName || "").trim(),
    group: groupInfo.group || "",
    group_name: groupInfo.groupName || "",
    ...(groupInfo.directories && groupInfo.directories.length ? { directories: groupInfo.directories } : {}),
    labels: list,
    single_target: isSingle,
    exclude_other: excludeOther,
    multi: !isSingle && draft.uiMode === "multi_label",
    strategy: strat,
    interval: intervalSpec,
    targets,
    review7b: !!draft.review7b,
    feedback: !!draft.feedback,
  };
}

export const ClassificationModal = defineComponent({
  name: "ClassificationModal",
  props: {
    open: { type: Boolean, default: false },
    draft: { type: Object, required: true },
    sourceSummary: { type: String, default: "" },
    sourceReady: { type: Boolean, default: true },
    sampleMode: { type: String, default: "interval" },
    sampleValue: { type: Number, default: 300 },
    sampleUnit: { type: String, default: "frame" },
    submitting: { type: Boolean, default: false },
    externalError: { type: String, default: "" },
  },
  emits: ["close", "update-sample", "submit"],
  setup(props, { emit }) {
    const presets = ref({ ...DEFAULT_PRESETS });
    const chipInput = ref("");
    const localError = ref("");

    onMounted(async () => {
      try {
        const meta = await callClassifyApi();
        if (meta.presets && Object.keys(meta.presets).length) presets.value = meta.presets;
      } catch (_) {}
    });

    function onKey(e) {
      if (props.open && e.key === "Escape") emit("close");
    }
    onMounted(() => window.addEventListener("keydown", onKey));
    onBeforeUnmount(() => window.removeEventListener("keydown", onKey));

    function syncChipsToRaw() {
      props.draft.rawText = effectiveLabels(props.draft).join("\n");
    }

    function syncRawToChips() {
      const unique = effectiveLabels(props.draft);
      if (props.draft.uiMode === "single") {
        if (unique[0]) props.draft.singleTarget = unique[0];
      } else if (props.draft.uiMode === "pair") {
        if (unique[0]) props.draft.pairA = unique[0];
        if (unique[1]) props.draft.pairB = unique[1];
      } else if (unique.length) {
        const oldQ = new Map(props.draft.chips.map(c => [c.name, c.quota]));
        props.draft.fallbackOther = unique.includes("其他");
        props.draft.chips = unique.filter(x => x !== "其他").map(name => ({
          name,
          on: true,
          quota: oldQ.get(name) || Number(props.draft.uniformQuota) || 100,
        }));
      }
    }

    function switchMode(m) {
      localError.value = "";
      if (props.draft.rawMode) syncRawToChips();
      props.draft.uiMode = m;
      if (m === "single") {
        if (props.draft.strategy === "balanced") props.draft.strategy = "all";
        if (!props.draft.singleTarget.trim()) {
          props.draft.singleTarget = props.draft.chips.find(c => c.on)?.name || "高速";
        }
      } else if (m === "pair") {
        if (!props.draft.pairA.trim() || !props.draft.pairB.trim()) {
          props.draft.pairA = "白天";
          props.draft.pairB = "夜晚";
          props.draft.scheme = "光照";
        }
      }
      if (props.draft.rawMode) syncChipsToRaw();
    }

    function applyPreset(name, values) {
      localError.value = "";
      props.draft.activePreset = name;
      props.draft.scheme = name;
      if (props.draft.uiMode === "single") {
        const first = values.find(x => x !== "其他") || values[0] || "";
        props.draft.singleTarget = first;
      } else if (props.draft.uiMode === "pair") {
        const biz = values.filter(x => x !== "其他");
        props.draft.pairA = biz[0] || "";
        props.draft.pairB = biz[1] || "其他";
      } else {
        props.draft.fallbackOther = values.includes("其他");
        const uq = Math.max(1, Number(props.draft.uniformQuota) || 100);
        props.draft.chips = values.filter(x => x !== "其他").map(v => ({ name: v, on: true, quota: uq }));
      }
      if (props.draft.rawMode) syncChipsToRaw();
    }

    function addChips() {
      const parts = chipInput.value.split(/[,，、;；\n]+/).map(s => s.trim()).filter(Boolean);
      if (!parts.length) return;
      const uq = Math.max(1, Number(props.draft.uniformQuota) || 100);
      for (const p of parts) {
        if (p === "其他") {
          props.draft.fallbackOther = true;
          continue;
        }
        const ex = props.draft.chips.find(c => c.name.toLowerCase() === p.toLowerCase());
        if (ex) ex.on = true;
        else if (props.draft.chips.length < 24) props.draft.chips.push({ name: p, on: true, quota: uq });
      }
      chipInput.value = "";
    }

    function setQuickSample(mode, val, unit) {
      emit("update-sample", { mode, value: val, unit });
    }

    function saveOnly() {
      if (props.draft.rawMode) syncRawToChips();
      props.draft.configuredOnce = true;
      localError.value = "";
      emit("close");
    }

    function saveAndStart() {
      if (props.draft.rawMode) syncRawToChips();
      const list = effectiveLabels(props.draft);
      const isSingle = props.draft.uiMode === "single" || list.length === 1;
      if (isSingle && list.length !== 1) {
        localError.value = "请填写 1 个要筛选的目标类别";
        return;
      }
      if (!isSingle && (list.length < 2 || list.length > 24)) {
        localError.value = "请设置 2 到 24 个不重复类别";
        return;
      }
      props.draft.configuredOnce = true;
      localError.value = "";
      emit("submit");
    }

    return () => {
      if (!props.open) return null;
      const d = props.draft;
      const isSingle = d.uiMode === "single";
      const isPair = d.uiMode === "pair";
      const summary = summarizeDraft(d);
      const curCandidates = (presets.value[d.activePreset] || DEFAULT_PRESETS["道路类型"]).filter(x => x !== "其他");
      const errMsg = localError.value || props.externalError;

      const sampleQuick = [
        ["每 300 帧", "interval", 300, "frame"],
        ["每 60 帧", "interval", 60, "frame"],
        ["每秒 1 帧", "second", 1, "s"],
        ["每 5 分钟", "interval", 5, "min"],
        ["每 30 分钟", "interval", 30, "min"],
        ["逐帧", "all", 1, "frame"],
      ];

      return h("div", {
        class: "cm-backdrop",
        onClick: e => { if (e.target === e.currentTarget) emit("close"); },
      }, [
        h("div", { class: "cm-dialog", role: "dialog", "aria-modal": "true", "aria-label": "分类挖掘配置" }, [
          // Header
          h("div", { class: "cm-head" }, [
            h("div", { class: "cm-head-title" }, [
              h("strong", null, "分类挖掘配置"),
              h("span", { class: "cm-src-badge" + (props.sourceReady ? "" : " warn") },
                props.sourceSummary || "未选择数据源"),
            ]),
            h("button", { type: "button", class: "cm-close", title: "关闭", onClick: () => emit("close") }, "×"),
          ]),

          // Body
          h("div", { class: "cm-body" }, [
            // 1. Sampling sync bar
            h("div", { class: "cm-sec" }, [
              h("div", { class: "cm-sec-head" }, [
                h("span", { class: "cm-sec-title" }, "1 · 抽帧间隔（与顶栏实时同步）"),
              ]),
              h("div", { class: "cm-row" }, [
                h("div", { class: "cm-pills" }, sampleQuick.map(([label, sMode, sVal, sUnit]) => {
                  const active = (sMode === "second" && props.sampleMode === "second")
                    || (sMode === "all" && props.sampleMode === "all")
                    || (sMode === "interval" && props.sampleMode === "interval" && props.sampleValue === sVal && props.sampleUnit === sUnit);
                  return h("button", {
                    type: "button",
                    class: "cm-pill" + (active ? " active" : ""),
                    onClick: () => setQuickSample(sMode, sVal, sUnit),
                  }, label);
                })),
                h("div", { class: "cm-row", style: "margin-left:auto" }, [
                  h("input", {
                    type: "number",
                    class: "cm-input",
                    style: "width:76px",
                    min: "1",
                    value: props.sampleMode === "second" ? 1 : (props.sampleMode === "all" ? 1 : props.sampleValue),
                    onInput: e => setQuickSample("interval", Math.max(1, Number(e.target.value) || 1), props.sampleMode === "second" ? "s" : props.sampleUnit),
                  }),
                  h("select", {
                    class: "cm-select",
                    value: props.sampleMode === "second" ? "s" : (props.sampleMode === "all" ? "frame" : props.sampleUnit),
                    onChange: e => setQuickSample("interval", props.sampleMode === "second" ? 1 : props.sampleValue, e.target.value),
                  }, [
                    h("option", { value: "frame" }, "帧"),
                    h("option", { value: "s" }, "秒"),
                    h("option", { value: "min" }, "分钟"),
                    h("option", { value: "h" }, "小时"),
                  ]),
                ]),
              ]),
            ]),

            // 2. Mode & Categories
            h("div", { class: "cm-sec" }, [
              h("div", { class: "cm-sec-head" }, [
                h("span", { class: "cm-sec-title" }, "2 · 分类模式与目标类别"),
                h("button", {
                  type: "button",
                  class: "picker-link",
                  style: "font-size:12px",
                  onClick: () => {
                    if (!d.rawMode) { syncChipsToRaw(); d.rawMode = true; }
                    else { syncRawToChips(); d.rawMode = false; }
                  },
                }, d.rawMode ? "返回可视化视图" : "批量文本输入"),
              ]),

              // 4-mode segmented bar
              h("div", { class: "cm-seg" }, [
                ["single", "单类筛选 (1类)"],
                ["pair", "指定两类 (A vs B)"],
                ["multi_single", "多类单选 (2–24类)"],
                ["multi_label", "多标签并存"],
              ].map(([mKey, mTitle]) => h("button", {
                type: "button",
                class: d.uiMode === mKey ? "active" : "",
                onClick: () => switchMode(mKey),
              }, mTitle))),

              // Preset bar
              !isPair && h("div", { class: "cm-pills" }, Object.entries(presets.value).map(([pName, pVals]) =>
                h("button", {
                  type: "button",
                  class: "cm-pill" + (d.activePreset === pName ? " active" : ""),
                  onClick: () => applyPreset(pName, pVals),
                }, pName)
              )),

              // Raw mode view
              d.rawMode ? h("textarea", {
                class: "cm-textarea",
                placeholder: "每行或逗号分隔输入类别（单类 1 个，多类 2–24 个）",
                value: d.rawText,
                onInput: e => { d.rawText = e.target.value; },
              })
              // Single-class view
              : isSingle ? h("div", { class: "cm-sec" }, [
                h("div", { class: "cm-pills" }, curCandidates.map(cand =>
                  h("button", {
                    type: "button",
                    class: "cm-pill" + (d.singleTarget.trim() === cand ? " active" : ""),
                    onClick: () => { d.singleTarget = cand; },
                  }, cand)
                )),
                h("div", { class: "cm-row" }, [
                  h("input", {
                    class: "cm-input",
                    style: "flex:1.4;min-width:180px",
                    maxlength: "40",
                    placeholder: "输入要筛选的单个类别，如：高速、雨天、施工、收费站",
                    value: d.singleTarget,
                    onInput: e => { d.singleTarget = e.target.value; },
                  }),
                  h("input", {
                    class: "cm-input",
                    style: "flex:1;min-width:140px",
                    maxlength: "60",
                    placeholder: "所属维度（可选，如：道路类型）",
                    value: d.scheme,
                    onInput: e => { d.scheme = e.target.value; },
                  }),
                ]),
              ])
              // Binary Pair view
              : isPair ? h("div", { class: "cm-sec" }, [
                h("div", { class: "cm-pills" }, PAIR_PRESETS.map(([pTitle, pScheme, [a, b]]) =>
                  h("button", {
                    type: "button",
                    class: "cm-pill" + (d.pairA.trim() === a && d.pairB.trim() === b ? " active" : ""),
                    onClick: () => { d.pairA = a; d.pairB = b; d.scheme = pScheme; },
                  }, pTitle)
                )),
                h("div", { class: "cm-pair-grid" }, [
                  h("input", {
                    class: "cm-input",
                    maxlength: "40",
                    placeholder: "类别 A（如：白天）",
                    value: d.pairA,
                    onInput: e => { d.pairA = e.target.value; },
                  }),
                  h("span", { class: "cm-vs" }, "VS"),
                  h("input", {
                    class: "cm-input",
                    maxlength: "40",
                    placeholder: "类别 B（如：夜晚）",
                    value: d.pairB,
                    onInput: e => { d.pairB = e.target.value; },
                  }),
                ]),
              ])
              // Multi-class Chips view
              : h("div", { class: "cm-sec" }, [
                h("div", { class: "cm-chips" }, [
                  ...d.chips.map((c, idx) => h("span", { class: "cm-chip" + (c.on ? "" : " off"), key: c.name }, [
                    h("span", {
                      class: "cm-chip-toggle",
                      title: c.on ? "点击临时停用" : "点击启用",
                      onClick: () => { c.on = !c.on; },
                    }, (c.on ? "✓ " : "+ ") + c.name),
                    c.on && d.strategy === "quota" && h("input", {
                      type: "number",
                      class: "cm-chip-q",
                      min: "1",
                      max: "1000000",
                      value: c.quota,
                      title: c.name + " 目标张数",
                      onClick: e => e.stopPropagation(),
                      onInput: e => { c.quota = Math.max(1, Number(e.target.value) || 1); },
                    }),
                    h("button", {
                      type: "button",
                      class: "cm-chip-del",
                      title: "移除",
                      onClick: () => { d.chips.splice(idx, 1); },
                    }, "×"),
                  ])),
                  d.fallbackOther && h("span", { class: "cm-chip fallback" }, "兜底 · 其他"),
                ]),
                h("div", { class: "cm-row" }, [
                  h("input", {
                    class: "cm-input",
                    style: "flex:1;min-width:180px",
                    placeholder: "输入新增类别，回车或逗号添加",
                    value: chipInput.value,
                    onInput: e => { chipInput.value = e.target.value; },
                    onKeydown: e => {
                      if (e.key === "Enter" || e.key === "," || e.key === "，") {
                        e.preventDefault();
                        addChips();
                      }
                    },
                  }),
                  h("button", { type: "button", class: "btn sm secondary", onClick: addChips }, "＋ 添加"),
                  h("label", { class: "cm-check" }, [
                    h("input", {
                      type: "checkbox",
                      checked: d.fallbackOther,
                      onChange: e => { d.fallbackOther = e.target.checked; },
                    }),
                    "自动加「其他」兜底",
                  ]),
                  d.fallbackOther && h("label", { class: "cm-check" }, [
                    h("input", {
                      type: "checkbox",
                      checked: d.excludeOther,
                      onChange: e => { d.excludeOther = e.target.checked; },
                    }),
                    "「其他」不占配额",
                  ]),
                ]),
              ]),
            ]),

            // 3. Quantity Strategy
            h("div", { class: "cm-sec" }, [
              h("div", { class: "cm-sec-head" }, [
                h("span", { class: "cm-sec-title" }, "3 · 抽取策略"),
              ]),
              isSingle ? h("div", { class: "cm-seg" }, [
                ["all", "全量命中（未命中折叠备查）"],
                ["quota", "指定目标张数"],
              ].map(([sKey, sLabel]) => h("button", {
                type: "button",
                class: d.strategy === sKey ? "active" : "",
                onClick: () => { d.strategy = sKey; },
              }, sLabel)))
              : h("div", { class: "cm-seg" }, [
                ["all", "全量保留归类"],
                ["balanced", "各类数量均衡"],
                ["quota", "按类指定张数"],
              ].map(([sKey, sLabel]) => h("button", {
                type: "button",
                class: d.strategy === sKey ? "active" : "",
                onClick: () => { d.strategy = sKey; },
              }, sLabel))),

              isSingle && d.strategy === "quota" && h("div", { class: "cm-row" }, [
                h("span", { style: "font-size:12.5px;color:#b8cae0" }, "目标提取张数："),
                h("input", {
                  type: "number",
                  class: "cm-input",
                  style: "width:110px",
                  min: "1",
                  max: "1000000",
                  value: d.singleQuota,
                  onInput: e => { d.singleQuota = Math.max(1, Number(e.target.value) || 1); },
                }),
                h("span", { style: "font-size:12px;color:#8ba3c0" }, "张（沿时间均匀抽取，未命中不占名额）"),
              ]),

              isPair && d.strategy === "quota" && h("div", { class: "cm-pair-grid" }, [
                h("div", { class: "cm-row" }, [
                  h("span", { style: "font-size:12px;color:#9eb3cc" }, (d.pairA || "A") + " 张数"),
                  h("input", {
                    type: "number",
                    class: "cm-input",
                    style: "width:95px",
                    min: "1",
                    value: d.pairQa,
                    onInput: e => { d.pairQa = Math.max(1, Number(e.target.value) || 1); },
                  }),
                ]),
                h("span", { class: "cm-vs" }, "/"),
                h("div", { class: "cm-row" }, [
                  h("span", { style: "font-size:12px;color:#9eb3cc" }, (d.pairB || "B") + " 张数"),
                  h("input", {
                    type: "number",
                    class: "cm-input",
                    style: "width:95px",
                    min: "1",
                    value: d.pairQb,
                    onInput: e => { d.pairQb = Math.max(1, Number(e.target.value) || 1); },
                  }),
                ]),
              ]),

              !isSingle && !isPair && d.strategy === "quota" && h("div", { class: "cm-row" }, [
                h("span", { style: "font-size:12px;color:#9eb3cc" }, "批量设每类张数："),
                h("input", {
                  type: "number",
                  class: "cm-input",
                  style: "width:90px",
                  min: "1",
                  value: d.uniformQuota,
                  onInput: e => { d.uniformQuota = Math.max(1, Number(e.target.value) || 1); },
                }),
                h("button", {
                  type: "button",
                  class: "btn sm secondary",
                  onClick: () => {
                    const v = Math.max(1, Number(d.uniformQuota) || 100);
                    d.chips.forEach(c => { c.quota = v; });
                  },
                }, "填入各类芯片"),
              ]),
            ]),

            errMsg && h("div", { class: "cm-error" }, errMsg),
          ]),

          // Footer
          h("div", { class: "cm-foot" }, [
            h("div", { class: "cm-foot-left" }, [
              h("label", { class: "cm-check" }, [
                h("input", {
                  type: "checkbox",
                  checked: d.review7b,
                  onChange: e => { d.review7b = e.target.checked; },
                }),
                "边界帧 7B 复核",
              ]),
              h("label", { class: "cm-check" }, [
                h("input", {
                  type: "checkbox",
                  checked: d.feedback,
                  onChange: e => { d.feedback = e.target.checked; },
                }),
                "复用人工纠正",
              ]),
              h("input", {
                class: "cm-input",
                style: "width:175px;height:30px;font-size:12px",
                maxlength: "80",
                placeholder: "任务名称（可选）",
                value: d.taskName,
                onInput: e => { d.taskName = e.target.value; },
              }),
            ]),
            h("div", { class: "cm-foot-right" }, [
              h("button", { type: "button", class: "btn secondary", onClick: saveOnly }, "保存方案"),
              h("button", {
                type: "button",
                class: "btn primary",
                disabled: props.submitting || !props.sourceReady,
                onClick: saveAndStart,
              }, props.submitting ? "提交中…" : summary.submitText),
            ]),
          ]),
        ]),
      ]);
    };
  },
});

export const ClassificationWorkspace = defineComponent({
  name: "ClassificationWorkspace",
  props: {
    jobId: { type: String, required: true },
  },
  emits: ["open-config", "job-sync"],
  setup(props, { emit }) {
    const job = ref(null);
    const rows = ref([]);
    const filtered = ref(0);
    const page = ref(1);
    const pageSize = ref(20);
    const label = ref("");
    const subset = ref("0");
    const uncertain = ref(false);
    const loading = ref(false);
    const error = ref("");
    const showDetails = ref(false);

    // Multi-select & Batch Reclassify
    const selectedMap = reactive(new Map());
    const lastCheckedIdx = ref(-1);
    const batchTarget = ref("");
    const batchBusy = ref(false);

    // Lightbox Viewer
    const viewerIdx = ref(-1);
    const viewerPicks = ref([]);
    const autoNext = ref(true);
    const saving = ref(false);
    const viewerMsg = ref("");

    let timer = null;
    let seq = 0;

    function thumbUrl(r, full = false) {
      return "/api/frame-screen?" + new URLSearchParams({
        id: props.jobId,
        image: r.sha256,
        ...(full ? {} : { thumb: "1" }),
      });
    }

    function queryParams() {
      return {
        id: props.jobId,
        label: label.value,
        page: page.value,
        size: pageSize.value,
        subset: subset.value,
        uncertain: uncertain.value ? "1" : "0",
      };
    }

    async function fetchView(firstLoad = false) {
      clearTimeout(timer);
      if (!props.jobId) return;
      const mySeq = ++seq;
      loading.value = true;
      try {
        let res = await callClassifyApi(queryParams());
        if (mySeq !== seq) return;
        if (firstLoad && res.job?.config?.single_target && subset.value === "0" && (res.job.selected_count || 0) > 0) {
          subset.value = "1";
          res = await callClassifyApi(queryParams());
          if (mySeq !== seq) return;
        }
        job.value = res.job;
        rows.value = res.rows || [];
        filtered.value = res.filtered || 0;
        page.value = res.page || 1;
        pageSize.value = res.page_size || 20;
        error.value = "";
        if (!batchTarget.value && res.job?.config?.labels?.length) {
          batchTarget.value = res.job.config.labels[0];
        }
        emit("job-sync", res.job);
        if (["running", "queued"].includes(res.job.state)) {
          timer = setTimeout(() => fetchView(false), 3200);
        }
      } catch (e) {
        if (mySeq === seq) error.value = e.message || "加载分类结果失败";
      } finally {
        if (mySeq === seq) loading.value = false;
      }
    }

    watch(() => props.jobId, () => {
      page.value = 1;
      label.value = "";
      subset.value = "0";
      uncertain.value = false;
      selectedMap.clear();
      viewerIdx.value = -1;
      batchTarget.value = "";
      fetchView(true);
    }, { immediate: true });

    function openViewer(idx) {
      if (idx < 0 || idx >= rows.value.length || !job.value) return;
      viewerIdx.value = idx;
      viewerPicks.value = [...rows.value[idx].classes];
      viewerMsg.value = "";
    }

    async function saveViewer(advance = false) {
      if (viewerIdx.value < 0 || viewerIdx.value >= rows.value.length || !job.value) return;
      if (!viewerPicks.value.length) {
        viewerMsg.value = "请至少选择 1 个类别";
        return;
      }
      const r = rows.value[viewerIdx.value];
      saving.value = true;
      try {
        await callClassifyApi({}, {
          action: "correct",
          id: props.jobId,
          classes: viewerPicks.value,
          number: r.number,
          sha256: r.sha256,
          revision: r.corrected,
        });
        const nextIdx = viewerIdx.value + 1;
        await fetchView(false);
        if (advance && nextIdx < rows.value.length) {
          openViewer(Math.min(nextIdx, rows.value.length - 1));
        } else {
          viewerIdx.value = -1;
        }
      } catch (e) {
        viewerMsg.value = e.message;
      } finally {
        saving.value = false;
      }
    }

    function toggleViewerClass(clsName) {
      if (!job.value || !["review", "stopped"].includes(job.value.state)) return;
      if (job.value.config.multi) {
        if (viewerPicks.value.includes(clsName)) {
          viewerPicks.value = viewerPicks.value.filter(x => x !== clsName);
        } else {
          viewerPicks.value = [...viewerPicks.value, clsName];
        }
      } else {
        viewerPicks.value = [clsName];
        if (autoNext.value) saveViewer(true);
      }
    }

    function onKeydown(e) {
      if (viewerIdx.value < 0 || !job.value) return;
      if (e.key === "Escape") {
        viewerIdx.value = -1;
      } else if (e.key === "ArrowLeft" || e.key === "a" || e.key === "A") {
        if (viewerIdx.value > 0) { e.preventDefault(); openViewer(viewerIdx.value - 1); }
      } else if (e.key === "ArrowRight" || e.key === "d" || e.key === "D") {
        if (viewerIdx.value + 1 < rows.value.length) { e.preventDefault(); openViewer(viewerIdx.value + 1); }
      } else if (/^[1-9]$/.test(e.key) && ["review", "stopped"].includes(job.value.state)) {
        const idx = Number(e.key) - 1;
        const labels = job.value.config.labels || [];
        if (idx < labels.length) {
          e.preventDefault();
          toggleViewerClass(labels[idx]);
        }
      }
    }

    onMounted(() => window.addEventListener("keydown", onKeydown));
    onBeforeUnmount(() => {
      clearTimeout(timer);
      window.removeEventListener("keydown", onKeydown);
    });

    function toggleCardCheck(e, r, idx) {
      e.stopPropagation();
      if (e.shiftKey && lastCheckedIdx.value >= 0) {
        const [a, b] = [Math.min(lastCheckedIdx.value, idx), Math.max(lastCheckedIdx.value, idx)];
        for (let j = a; j <= b; j++) {
          const item = rows.value[j];
          selectedMap.set(item.sha256, { number: item.number, sha256: item.sha256 });
        }
        lastCheckedIdx.value = idx;
        return;
      }
      lastCheckedIdx.value = idx;
      if (selectedMap.has(r.sha256)) selectedMap.delete(r.sha256);
      else selectedMap.set(r.sha256, { number: r.number, sha256: r.sha256 });
    }

    function toggleSelectPage() {
      if (!rows.value.length) return;
      const allIn = rows.value.every(r => selectedMap.has(r.sha256));
      if (allIn) rows.value.forEach(r => selectedMap.delete(r.sha256));
      else rows.value.forEach(r => selectedMap.set(r.sha256, { number: r.number, sha256: r.sha256 }));
    }

    async function applyBatch() {
      if (!selectedMap.size || !batchTarget.value) return;
      batchBusy.value = true;
      try {
        await callClassifyApi({}, {
          action: "batch_correct",
          id: props.jobId,
          items: [...selectedMap.values()],
          classes: [batchTarget.value],
        });
        selectedMap.clear();
        await fetchView(false);
      } catch (e) {
        error.value = e.message;
      } finally {
        batchBusy.value = false;
      }
    }

    function downloadKind(kind) {
      const a = document.createElement("a");
      a.href = ENDPOINT + "?" + new URLSearchParams({ ...queryParams(), download: kind });
      a.click();
    }

    async function stopJob() {
      if (!window.confirm("停止当前分类任务并保留已完成批次？")) return;
      try {
        await callClassifyApi({}, { action: "stop", id: props.jobId });
        await fetchView(false);
      } catch (e) {
        error.value = e.message;
      }
    }

    return () => {
      const j = job.value;
      if (!j) {
        return h("div", { class: "job-summary-card" }, error.value || "正在加载分类挖掘结果…");
      }
      const cfg = j.config;
      const isSingle = !!cfg.single_target;
      const running = ["running", "queued"].includes(j.state);
      const canEdit = ["review", "stopped"].includes(j.state);
      const chosen = subset.value === "1";
      const stateText = { queued: "排队中", running: "运行中", review: "待复核", stopped: "已停止", failed: "失败" }[j.state] || j.state;
      const modeLabel = isSingle
        ? `单类筛选 · ${cfg.labels[0]}`
        : (cfg.multi ? `${cfg.labels.length} 类多标签` : (cfg.labels.length === 2 ? `二分类 · ${cfg.labels.join(" vs ")}` : `${cfg.labels.length} 类单选`));
      const unitMap = { frame: "帧", s: "秒", min: "分钟", h: "小时" };
      const stratMap = { all: isSingle ? "全量命中" : "全量保留", balanced: "各类均衡", quota: isSingle ? "指定张数" : "按类限量" };

      const counts = chosen ? (j.selected_counts || {}) : (j.candidate_counts || {});
      const denom = Math.max(1, chosen ? (j.selected_count || 0) : (j.matched || 0));
      const pages = Math.max(1, Math.ceil(filtered.value / pageSize.value));

      const deficits = cfg.strategy === "quota"
        ? cfg.labels.filter(x => (cfg.targets?.[x] || 0) > 0 && (j.candidate_counts?.[x] || 0) < cfg.targets[x])
            .map(x => `${x} 缺 ${cfg.targets[x] - (j.candidate_counts?.[x] || 0)}`)
        : [];
      const warnList = [
        j.error,
        j.review_warning,
        running ? "" : deficits.join("，"),
        !running && cfg.strategy === "balanced" && !j.selected_count ? "最少业务类为 0 张，均衡集为空，请切至「全量帧」查看。" : "",
        error.value,
      ].filter(Boolean);

      const curViewerRow = viewerIdx.value >= 0 ? rows.value[viewerIdx.value] : null;

      return h("div", { class: "cw-wrap" }, [
        // 1. Job Summary Card (matches FrameScreen native .job-summary-card!)
        h("div", { class: "job-summary-card" }, [
          h("div", { class: "job-summary-bar" }, [
            h("div", { class: "job-summary-main" }, [
              h("span", { class: "job-badge " + j.state }, j.phase_name && running ? j.phase_name : stateText),
              h("span", { class: "job-badge sem" }, modeLabel),
              h("div", { class: "job-kpis" }, [
                h("span", { class: "job-kpi" }, ["已扫 ", h("b", null, `${j.scanned}/${j.planned || "—"}`)]),
                h("span", { class: "job-kpi" }, [isSingle ? "命中 " : "有效 ", h("b", null, isSingle ? (j.hit_count ?? (j.candidate_counts?.[cfg.labels[0]] || 0)) : j.matched)]),
                h("span", { class: "job-kpi" }, ["选出 ", h("b", null, j.selected_count || 0)]),
                h("span", { class: "job-kpi" + ((j.review_count || 0) > 0 ? " warn" : "") }, ["待复核 ", h("b", null, j.review_count || 0)]),
                h("span", { class: "job-kpi" }, ["已纠正 ", h("b", null, j.corrected || 0)]),
                (j.cache_hits || 0) > 0 && h("span", { class: "job-kpi" }, ["缓存复用 ", h("b", null, j.cache_hits)]),
              ]),
            ]),
            h("div", { class: "job-summary-actions" }, [
              h("div", { class: "cw-sub-seg" }, [
                h("button", {
                  type: "button",
                  class: subset.value === "0" ? "active" : "",
                  onClick: () => { subset.value = "0"; page.value = 1; selectedMap.clear(); fetchView(false); },
                }, "全量帧"),
                h("button", {
                  type: "button",
                  class: subset.value === "1" ? "active" : "",
                  onClick: () => { subset.value = "1"; page.value = 1; selectedMap.clear(); fetchView(false); },
                }, "仅选出集"),
              ]),
              h("label", { class: "class-nonzero", style: "margin:0 4px" }, [
                h("input", {
                  type: "checkbox",
                  checked: uncertain.value,
                  onChange: e => { uncertain.value = e.target.checked; page.value = 1; selectedMap.clear(); fetchView(false); },
                }),
                "仅待复核",
              ]),
              canEdit && h("button", { type: "button", class: "btn sm secondary", onClick: toggleSelectPage }, "全选本页"),
              h("button", {
                type: "button",
                class: "btn sm secondary",
                disabled: running || !filtered.value,
                onClick: () => downloadKind("paths"),
              }, "导出原始路径"),
              h("button", {
                type: "button",
                class: "btn sm primary",
                disabled: running || !filtered.value,
                onClick: () => downloadKind("images"),
              }, "导出分类原图"),
              running && h("button", { type: "button", class: "btn sm secondary", onClick: stopJob }, "停止"),
              h("button", {
                type: "button",
                class: "btn sm secondary",
                onClick: () => { showDetails.value = !showDetails.value; },
              }, showDetails.value ? "收起详情 ▴" : "详情 ▾"),
            ]),
          ]),
          warnList.length > 0 && h("div", { style: "margin-top:8px;color:#fbbf24;font-size:12.5px" }, warnList.join(" · ")),
          showDetails.value && h("div", { class: "job-summary-details" }, [
            h("div", { class: "detail-row" }, [
              h("span", { class: "detail-k" }, "分类配置"),
              h("span", { class: "detail-v" }, `每 ${cfg.interval.value} ${unitMap[cfg.interval.unit]}取 1 帧 · ${stratMap[cfg.strategy]} · 7B复核 ${j.review_done || 0}/${j.review_total || 0} · 不可读 ${j.unreadable || 0}`),
            ]),
            h("div", { class: "detail-row" }, [
              h("span", { class: "detail-k" }, "数据来源"),
              h("span", { class: "detail-v" }, cfg.project ? `仓库项目：${cfg.project}` : (cfg.directories || []).join(" · ")),
            ]),
          ]),
        ]),

        // 2. Batch Reclassify Bar (when frames selected)
        canEdit && selectedMap.size > 0 && h("div", { class: "cw-batch-bar" }, [
          h("strong", null, `已勾选 ${selectedMap.size} 张`),
          h("select", {
            class: "cm-select",
            style: "height:30px",
            value: batchTarget.value,
            onChange: e => { batchTarget.value = e.target.value; },
          }, cfg.labels.map(k => h("option", { value: k }, `批量归为：${k}`))),
          h("button", {
            type: "button",
            class: "btn sm primary",
            disabled: batchBusy.value,
            onClick: applyBatch,
          }, batchBusy.value ? "改判中…" : "确认批量改判"),
          h("button", {
            type: "button",
            class: "btn sm secondary",
            onClick: () => selectedMap.clear(),
          }, "取消勾选"),
          h("span", { style: "font-size:12px;color:#9cc2ea;margin-left:auto" }, "支持按住 Shift 连续勾选区间"),
        ]),

        // 3. Full-width Category Filter Grid
        h("div", { class: "class-filter-panel" }, [
          h("div", { class: "class-filter-grid" }, [
            h("button", {
              type: "button",
              class: "cw-cat-pill" + (!label.value ? " active" : ""),
              onClick: () => { label.value = ""; page.value = 1; selectedMap.clear(); fetchView(false); },
            }, [
              h("div", { class: "cw-cat-top" }, [
                h("b", null, chosen ? "选出汇总" : "全部抽样帧"),
                h("span", null, `${chosen ? (j.selected_count || 0) : j.matched} 张`),
              ]),
              h("div", { class: "cw-cat-bar" }, [h("i", { style: "width:100%" })]),
            ]),
            ...cfg.labels.map(k => {
              const isFb = k === "未命中" || (cfg.exclude_other && k === "其他");
              const rawCnt = j.candidate_counts?.[k] || 0;
              const shownCnt = isFb ? rawCnt : (counts[k] || 0);
              const ratio = isFb
                ? (j.matched ? (rawCnt * 100) / j.matched : 0)
                : ((chosen ? (j.selected_count || 0) : j.matched) ? (shownCnt * 100) / denom : 0);
              return h("button", {
                type: "button",
                key: k,
                class: "cw-cat-pill" + (label.value === k ? " active" : "") + (isFb ? " fallback" : ""),
                onClick: () => { label.value = k; page.value = 1; selectedMap.clear(); fetchView(false); },
              }, [
                h("div", { class: "cw-cat-top" }, [
                  h("b", null, (isSingle && k === cfg.labels[0] ? "🎯 " : "") + k),
                  h("span", null, `${shownCnt} (${ratio.toFixed(1)}%)`),
                ]),
                h("div", { class: "cw-cat-bar" }, [h("i", { style: `width:${Math.min(100, ratio).toFixed(1)}%` })]),
              ]);
            }),
          ]),
        ]),

        // 4. Full-width 5-column Image Card Grid (20 cards/page)
        rows.value.length ? h("div", { class: "grid" }, rows.value.map((r, idx) => {
          const checked = selectedMap.has(r.sha256);
          const clsStr = (r.export_classes || r.classes || []).join(" / ");
          const stText = r.corrected ? "人工已纠" : r.reused_correction ? "复用纠正" : r.ambiguous ? ("待复核" + (r.review7b ? "·" + r.review7b : "")) : (r.review7b ? "7B " + r.review7b : "初判");
          const stCls = "cw-state-tag" + (r.corrected || r.reused_correction ? " fix" : (r.ambiguous ? " amb" : ""));
          return h("article", {
            key: r.sha256 + "_" + r.number,
            class: checked ? "picked" : "",
          }, [
            canEdit && h("label", {
              class: "select-frame",
              onClick: e => e.stopPropagation(),
            }, [
              h("input", {
                type: "checkbox",
                checked,
                onClick: e => toggleCardCheck(e, r, idx),
              }),
            ]),
            h("button", {
              type: "button",
              class: "photo",
              onClick: () => openViewer(idx),
            }, [
              h("img", { loading: "lazy", src: thumbUrl(r, false), alt: clsStr }),
            ]),
            h("div", { class: "cw-card-meta" }, [
              h("span", { class: "cw-cls-badge" + (clsStr === "未命中" ? " unmatched" : ""), title: clsStr }, clsStr),
              h("span", { class: stCls }, stText),
            ]),
            h("div", { class: "cw-card-meta", style: "color:#8ba1bc;font-size:11.5px" }, [
              h("span", null, `#${r.number + 1}`),
              h("span", { class: "file", title: r.path }, r.path.split(/[\\/]/).pop()),
            ]),
          ]);
        }))
        : h("div", { class: "job-summary-card", style: "text-align:center;color:#93abc6;padding:28px" },
          running ? "正在抽帧与图文分类中，请稍候…" : "当前筛选条件下暂无图片"),

        // 5. Sticky Pagination Bar
        filtered.value > 0 && h("div", { class: "line pager pagebar" }, [
          h("button", {
            type: "button",
            class: "btn secondary",
            disabled: page.value <= 1 || loading.value,
            onClick: () => { page.value--; selectedMap.clear(); fetchView(false); },
          }, "上一页"),
          h("span", null, `第 ${page.value} / ${pages} 页（共 ${filtered.value} 张）`),
          h("button", {
            type: "button",
            class: "btn secondary",
            disabled: page.value >= pages || loading.value,
            onClick: () => { page.value++; selectedMap.clear(); fetchView(false); },
          }, "下一页"),
        ]),

        // 6. Full-screen Keyboard Lightbox Viewer
        curViewerRow && h("div", {
          class: "viewer reviewing",
          onClick: e => { if (e.target === e.currentTarget) viewerIdx.value = -1; },
        }, [
          h("div", { class: "line", style: "max-width:1180px" }, [
            h("strong", null, `第 ${curViewerRow.number + 1} 张（本页 ${viewerIdx.value + 1}/${rows.value.length}）· ${curViewerRow.classes.join(" / ")}`),
            h("span", { style: "color:#9ab0c9;font-size:12.5px" },
              `初判: ${(curViewerRow.model_classes || []).join("/")}` + (curViewerRow.review7b ? ` · 7B ${curViewerRow.review7b}` : "") + (curViewerRow.corrected ? " · 已人工纠正" : "")),
            !cfg.multi && canEdit && h("label", { class: "cm-check", style: "margin-left:auto" }, [
              h("input", {
                type: "checkbox",
                checked: autoNext.value,
                onChange: e => { autoNext.value = e.target.checked; },
              }),
              "点选自动存并跳下一张",
            ]),
            h("button", {
              type: "button",
              class: "btn sm secondary",
              style: cfg.multi || !canEdit ? "margin-left:auto" : "",
              disabled: viewerIdx.value <= 0,
              onClick: () => openViewer(viewerIdx.value - 1),
            }, "← 上一张"),
            h("button", {
              type: "button",
              class: "btn sm secondary",
              disabled: viewerIdx.value >= rows.value.length - 1,
              onClick: () => openViewer(viewerIdx.value + 1),
            }, "下一张 →"),
            h("button", { type: "button", class: "btn sm secondary", onClick: () => { viewerIdx.value = -1; } }, "关闭 Esc"),
          ]),
          h("div", { class: "viewport", style: "max-width:1180px;border-radius:10px" }, [
            h("img", { src: thumbUrl(curViewerRow, true), alt: "分类原图", style: "max-height:56vh;object-fit:contain" }),
          ]),
          h("div", { class: "cw-editor-pills" }, cfg.labels.map((k, kIdx) => {
            const on = viewerPicks.value.includes(k);
            return h("button", {
              type: "button",
              key: k,
              class: "cw-editor-pill" + (on ? " on" : ""),
              disabled: !canEdit || saving.value,
              onClick: () => toggleViewerClass(k),
            }, [
              kIdx < 9 && h("kbd", null, String(kIdx + 1)),
              k,
            ]);
          })),
          (cfg.multi || !autoNext.value || viewerMsg.value) && h("div", { class: "line", style: "justify-content:center" }, [
            viewerMsg.value && h("span", { style: "color:#fca5a5;font-size:12.5px" }, viewerMsg.value),
            canEdit && h("button", {
              type: "button",
              class: "btn primary",
              disabled: saving.value,
              onClick: () => saveViewer(false),
            }, saving.value ? "保存中…" : "保存改判"),
          ]),
          h("small", { class: "path", style: "color:#8ba1bc;font-size:12px" }, curViewerRow.path),
        ]),
      ]);
    };
  },
});
