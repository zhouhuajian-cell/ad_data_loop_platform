"use strict";
const $ = id => document.getElementById(id);
const endpoint = "/api/classification";
const rootUrl = new URL(location.href);

const PAIR_PRESETS = [
  ["白天 vs 夜晚", "光照", ["白天", "夜晚"]],
  ["城市 vs 非城市", "道路类型", ["城市道路", "非城市道路"]],
  ["高速 vs 普通路", "道路类型", ["高速", "普通道路"]],
  ["雨天 vs 非雨天", "天气", ["雨天", "晴天"]],
  ["拥堵 vs 畅通", "交通密度", ["拥堵", "畅通"]],
];

let task = rootUrl.searchParams.get("id") || "";
let page = 1;
let label = "";
let subset = "0";
let revision = 0;
let active = null;
let currentRows = [];
let editingIndex = -1;
let timer = null;
let selectedKeys = new Map(); // sha256 -> {number, sha256}
let lastCheckedIdx = -1;

// Form State
let uiMode = "multi_single"; // "single" | "pair" | "multi_single" | "multi_label"
let strategy = "all";        // "all" | "balanced" | "quota"
let rawMode = false;
let presetMap = {};
let activePresetName = "道路类型";
let chips = [
  { name: "城市道路", on: true, quota: 100 },
  { name: "非城市道路", on: true, quota: 100 },
  { name: "高速", on: true, quota: 100 },
];

function el(tag, text = "", cls = "") {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function showError(e) {
  $("error").textContent = e?.message || e || "";
}

async function api(params, body) {
  const qs = new URLSearchParams(params).toString();
  const r = await fetch(endpoint + (qs ? "?" + qs : ""), {
    cache: "no-store",
    ...(body ? {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Classification": "1" },
      body: JSON.stringify(body),
    } : {}),
  });
  const res = await r.json();
  if (!res.ok) throw Error(res.error || "请求失败");
  return res;
}

function updateDirCount() {
  const dirs = $("directories").value.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
  $("dir-count").textContent = dirs.length + " 个目录";
}

function syncChipsToRaw() {
  const list = getEffectiveLabels();
  $("categories-raw").value = list.join("\n");
}

function syncRawToChips() {
  const names = $("categories-raw").value.split(/[\n,，、;；]+/).map(s => s.trim()).filter(Boolean);
  const unique = [];
  const seen = new Set();
  for (const n of names) {
    const k = n.toLowerCase();
    if (!seen.has(k) && unique.length < 24) {
      seen.add(k);
      unique.push(n);
    }
  }
  if (uiMode === "single") {
    if (unique[0]) $("single-target").value = unique[0];
  } else if (uiMode === "pair") {
    if (unique[0]) $("pair-a").value = unique[0];
    if (unique[1]) $("pair-b").value = unique[1];
  } else {
    const oldQuotas = new Map(chips.map(c => [c.name, c.quota]));
    const hasOther = unique.includes("其他");
    $("fallback-other").checked = hasOther;
    chips = unique.filter(x => x !== "其他").map(name => ({
      name,
      on: true,
      quota: oldQuotas.get(name) || Number($("uniform-quota").value) || 100,
    }));
  }
}

function getEffectiveLabels() {
  if (rawMode) {
    const raw = $("categories-raw").value.split(/[\n,，、;；]+/).map(s => s.trim()).filter(Boolean);
    return [...new Set(raw)].slice(0, 24);
  }
  if (uiMode === "single") {
    const t = $("single-target").value.trim();
    return t ? [t] : [];
  }
  if (uiMode === "pair") {
    return [$("pair-a").value.trim(), $("pair-b").value.trim()].filter(Boolean);
  }
  const activeNames = chips.filter(c => c.on).map(c => c.name);
  if ($("fallback-other").checked && !activeNames.includes("其他")) {
    activeNames.push("其他");
  }
  return activeNames.slice(0, 24);
}

function renderSingleCandidates() {
  const wrap = $("single-candidates");
  wrap.replaceChildren();
  const candidates = presetMap[activePresetName] || ["高速", "城市道路", "雨天", "夜晚", "隧道", "拥堵", "施工"];
  const cur = $("single-target").value.trim();
  for (const name of candidates.filter(x => x !== "其他")) {
    const b = el("button", name, "pill" + (cur === name ? " active" : ""));
    b.type = "button";
    b.onclick = () => {
      $("single-target").value = name;
      if (!$("scheme").value.trim() || presetMap[$("scheme").value.trim()]) {
        $("scheme").value = activePresetName || name;
      }
      renderSingleCandidates();
      updateSubmitLabel();
    };
    wrap.append(b);
  }
}

function renderPairPresets() {
  const wrap = $("pair-presets");
  wrap.replaceChildren();
  for (const [title, schemeName, [a, b]] of PAIR_PRESETS) {
    const on = $("pair-a").value.trim() === a && $("pair-b").value.trim() === b;
    const btn = el("button", title, "pill" + (on ? " active" : ""));
    btn.type = "button";
    btn.onclick = () => {
      $("pair-a").value = a;
      $("pair-b").value = b;
      $("scheme").value = schemeName;
      renderPairPresets();
      updateSubmitLabel();
    };
    wrap.append(btn);
  }
}

function renderChips() {
  const wrap = $("chip-list");
  wrap.replaceChildren();
  const showQuota = strategy === "quota";
  for (let idx = 0; idx < chips.length; idx++) {
    const c = chips[idx];
    const node = el("span", "", "chip" + (c.on ? "" : " off"));
    const labelSpan = el("span", (c.on ? "✓ " : "+ ") + c.name, "toggle");
    labelSpan.title = c.on ? "点击临时停用该类别" : "点击启用该类别";
    labelSpan.onclick = () => {
      c.on = !c.on;
      renderChips();
      updateSubmitLabel();
    };
    node.append(labelSpan);
    if (c.on && showQuota) {
      const q = document.createElement("input");
      q.type = "number";
      q.className = "q-in";
      q.min = "1";
      q.max = "1000000";
      q.value = String(c.quota || 100);
      q.title = c.name + " 目标张数";
      q.onclick = e => e.stopPropagation();
      q.oninput = () => { c.quota = Math.max(1, Number(q.value) || 1); };
      node.append(q);
    }
    const del = el("button", "×", "del");
    del.type = "button";
    del.title = "移除类别";
    del.onclick = e => {
      e.stopPropagation();
      chips.splice(idx, 1);
      renderChips();
      updateSubmitLabel();
    };
    node.append(del);
    wrap.append(node);
  }
  if ($("fallback-other").checked) {
    const fb = el("span", "兜底 · 其他", "chip fallback");
    wrap.append(fb);
  }
  const activeLen = getEffectiveLabels().length;
  $("active-count").textContent = "已启用 " + activeLen + " 类";
}

function renderPresets() {
  const wrap = $("presets");
  wrap.replaceChildren();
  for (const [name, values] of Object.entries(presetMap)) {
    const b = el("button", name, "pill" + (activePresetName === name ? " active" : ""));
    b.type = "button";
    b.onclick = () => {
      activePresetName = name;
      $("scheme").value = name;
      if (uiMode === "single") {
        const first = values.find(x => x !== "其他") || values[0];
        $("single-target").value = first || "";
        renderSingleCandidates();
      } else if (uiMode === "pair") {
        const biz = values.filter(x => x !== "其他");
        $("pair-a").value = biz[0] || "";
        $("pair-b").value = biz[1] || "其他";
        renderPairPresets();
      } else {
        const hasOther = values.includes("其他");
        $("fallback-other").checked = hasOther;
        const uq = Number($("uniform-quota").value) || 100;
        chips = values.filter(x => x !== "其他").map(v => ({ name: v, on: true, quota: uq }));
        renderChips();
      }
      if (rawMode) syncChipsToRaw();
      renderPresets();
      updateSubmitLabel();
    };
    wrap.append(b);
  }
}

function renderModeUI() {
  for (const btn of $("mode-tabs").querySelectorAll("button")) {
    btn.classList.toggle("active", btn.dataset.mode === uiMode);
  }
  const isSingle = uiMode === "single";
  const isPair = uiMode === "pair";
  if (isSingle && strategy === "balanced") strategy = "all";

  $("view-single").hidden = rawMode || !isSingle;
  $("view-pair").hidden = rawMode || !isPair;
  $("view-chips").hidden = rawMode || isSingle || isPair;
  $("view-raw").hidden = !rawMode;

  $("strategy-single").hidden = !isSingle;
  $("strategy-multi").hidden = isSingle;
  for (const box of [$("strategy-single"), $("strategy-multi")]) {
    for (const b of box.querySelectorAll("button")) {
      b.classList.toggle("active", b.dataset.strat === strategy);
    }
  }

  $("single-quota-row").hidden = !(isSingle && strategy === "quota");
  $("pair-quota-row").hidden = !(isPair && strategy === "quota");
  $("multi-quota-tools").hidden = isSingle || isPair || (strategy === "all" && !$("fallback-other").checked);
  $("uniform-quota").hidden = $("apply-uniform").hidden = strategy !== "quota";
  $("exclude-other-wrap").hidden = !$("fallback-other").checked;

  const hints = {
    all: isSingle ? "筛出全部命中目标帧，未命中折叠备查" : "保留全部抽样帧并归类",
    balanced: "按最少业务类的数量沿时间均匀抽取",
    quota: isSingle ? "按时间均匀抽取指定张数的目标帧" : "按各类设定张数均匀抽取",
  };
  $("policy-hint").textContent = hints[strategy] || "";

  if (isSingle) renderSingleCandidates();
  else if (isPair) renderPairPresets();
  else renderChips();
  updateSubmitLabel();
}

function updateSubmitLabel() {
  const list = getEffectiveLabels();
  if (uiMode === "single" || list.length === 1) {
    $("start").textContent = list[0] ? `开始单类挖掘 · 「${list[0]}」` : "开始单类挖掘";
  } else if (uiMode === "pair") {
    $("start").textContent = list.length === 2 ? `开始二分类 · ${list[0]} vs ${list[1]}` : "开始二分类挖掘";
  } else {
    const mTag = uiMode === "multi_label" ? "多标签" : "单选";
    $("start").textContent = `开始分类挖掘（${list.length} 类${mTag}）`;
  }
}

function setFocus(on) {
  document.body.classList.toggle("focus", on);
  $("fold").textContent = on ? "展开配置" : "收起配置";
}

function chooseTask(id) {
  clearTimeout(timer);
  task = id;
  page = 1;
  label = "";
  setSubsetUI("0");
  active = null;
  selectedKeys.clear();
  updateBatchBar();
  revision++;
  $("uncertain").checked = false;
  $("empty").hidden = !!task;
  $("result").hidden = true;
  $("top-badge").hidden = !task;
  showError("");
  setFocus(!!id);
  if (id) rootUrl.searchParams.set("id", id);
  else rootUrl.searchParams.delete("id");
  history.replaceState(null, "", rootUrl);
  $("jobs").value = task;
  if (task) updateTaskView(true);
}

async function loadMeta() {
  const data = await api({});
  presetMap = data.presets || {};
  if (!chips.length && presetMap["道路类型"]) {
    chips = presetMap["道路类型"].map(name => ({ name, on: true, quota: 100 }));
  }
  renderPresets();
  renderModeUI();

  const stateNames = { review: "待复核", running: "运行中", queued: "排队中", stopped: "已停止", failed: "异常" };
  $("jobs").replaceChildren(
    new Option("新建分类任务", ""),
    ...(data.jobs || []).map(x => {
      const tag = x.single_target ? "单类" : (x.multi ? `${x.label_count}类多标` : `${x.label_count}类单选`);
      const st = stateNames[x.state] || x.state;
      return new Option(`${x.name} [${tag} · ${st} · ${x.hit_count ?? x.matched ?? 0}帧]`, x.id);
    })
  );
  $("jobs").value = task;

  // Populate quick project directory picker from classification sources + /api/frame-screen
  const sourceList = [...(data.sources || [])];
  try {
    const fs = await (await fetch("/api/frame-screen", { cache: "no-store" })).json();
    for (const p of (fs.projects || [])) {
      const dirs = (p.directories && p.directories.length ? p.directories : (p.directory ? [p.directory] : [])).filter(Boolean);
      if (dirs.length && !sourceList.some(s => s.directories.join("\n") === dirs.join("\n"))) {
        sourceList.push({ name: p.name || p.id, directories: dirs });
      }
    }
  } catch (_) {}
  const pick = $("project-pick");
  pick.replaceChildren(
    new Option("从已有项目带入…", ""),
    ...sourceList.map((s, idx) => {
      const opt = new Option(`${s.name} (${s.directories.length}目录)`, String(idx));
      opt.dataset.dirs = JSON.stringify(s.directories);
      return opt;
    })
  );
}

function thumbUrl(r, full = false) {
  return "/api/frame-screen?" + new URLSearchParams({ id: task, image: r.sha256, ...(full ? {} : { thumb: "1" }) });
}

function setSubsetUI(val) {
  subset = val;
  for (const b of $("subset-seg").querySelectorAll("button")) {
    b.classList.toggle("active", b.dataset.sub === subset);
  }
}

function queryParams() {
  return { id: task, label, page, size: 16, subset, uncertain: $("uncertain").checked ? "1" : "0" };
}

function updateBatchBar() {
  const n = selectedKeys.size;
  $("batch-bar").hidden = n === 0 || !active || !["review", "stopped"].includes(active.state);
  $("batch-count").textContent = `已选 ${n} 张`;
}

function openViewer(idx) {
  if (idx < 0 || idx >= currentRows.length || !active) return;
  editingIndex = idx;
  const r = currentRows[idx];
  const cfg = active.config;
  $("large").src = thumbUrl(r, true);
  $("caption").textContent = `第 ${r.number + 1} 张（本页 ${idx + 1}/${currentRows.length}）· ${r.classes.join(" / ")}`;
  $("path").textContent = r.path;
  $("reason").textContent = `初判: ${r.model_classes.join(" / ")}` + (r.review7b ? ` · 7B ${r.review7b}` : "") + (r.corrected ? " · 已人工纠正" : "");
  $("modal-prev").disabled = idx <= 0;
  $("modal-next").disabled = idx >= currentRows.length - 1;

  const canEdit = ["review", "stopped"].includes(active.state);
  $("save").disabled = !canEdit;
  const ed = $("editor");
  ed.replaceChildren(...cfg.labels.map((k, kIdx) => {
    const lab = el("label", "", r.classes.includes(k) ? "on" : "");
    const inp = document.createElement("input");
    inp.type = cfg.multi ? "checkbox" : "radio";
    inp.name = "correction";
    inp.value = k;
    inp.checked = r.classes.includes(k);
    inp.disabled = !canEdit;
    inp.onchange = () => {
      for (const lNode of ed.querySelectorAll("label")) {
        const cIn = lNode.querySelector("input");
        lNode.classList.toggle("on", !!cIn.checked);
      }
      if (!cfg.multi && $("auto-next").checked && canEdit) {
        saveViewerCorrection(true);
      }
    };
    const keyHint = kIdx < 9 ? el("kbd", String(kIdx + 1)) : null;
    if (keyHint) lab.append(inp, keyHint, document.createTextNode(" " + k));
    else lab.append(inp, document.createTextNode(k));
    return lab;
  }));
  if (!$("viewer").open) $("viewer").showModal();
}

async function saveViewerCorrection(advanceNext = false) {
  if (editingIndex < 0 || editingIndex >= currentRows.length) return;
  const r = currentRows[editingIndex];
  const names = [...$("editor").querySelectorAll("input:checked")].map(n => n.value);
  if (!names.length) {
    $("reason").textContent = "请至少选择一类";
    return;
  }
  $("save").disabled = true;
  try {
    await api({}, { action: "correct", id: task, classes: names, number: r.number, sha256: r.sha256, revision: r.corrected });
    if (advanceNext && editingIndex + 1 < currentRows.length) {
      await updateTaskView(false);
      openViewer(Math.min(editingIndex + 1, currentRows.length - 1));
    } else {
      $("viewer").close();
      await updateTaskView(false);
    }
  } catch (e) {
    $("reason").textContent = e.message;
  } finally {
    $("save").disabled = false;
  }
}

async function updateTaskView(firstLoad = false) {
  clearTimeout(timer);
  const seq = ++revision;
  if (!task) return;
  try {
    // On first open of a single-target task, default to subset="1" (only matched positives)
    let result = await api(queryParams());
    if (seq !== revision) return;
    if (firstLoad && result.job?.config?.single_target && subset === "0" && (result.job.selected_count || 0) > 0) {
      setSubsetUI("1");
      result = await api(queryParams());
      if (seq !== revision) return;
    }

    const job = active = result.job;
    const cfg = job.config;
    currentRows = result.rows || [];
    const chosen = subset === "1";
    const running = ["running", "queued"].includes(job.state);
    page = result.page;

    $("result").hidden = false;
    $("empty").hidden = true;
    $("title").textContent = cfg.task_name;

    const isSingle = !!cfg.single_target;
    const modeText = isSingle ? `单类筛选 · ${cfg.labels[0]}` : (cfg.multi ? `${cfg.labels.length} 类多标签` : (cfg.labels.length === 2 ? `二分类 · ${cfg.labels.join(" vs ")}` : `${cfg.labels.length} 类单选`));
    $("mode-pill").textContent = modeText;

    const unitMap = { frame: "帧", s: "秒", min: "分钟", h: "小时" };
    const stratMap = { all: isSingle ? "全量命中" : "全量保留", balanced: "各类均衡", quota: isSingle ? "指定张数" : "按类限量" };
    $("info").textContent = `每 ${cfg.interval.value} ${unitMap[cfg.interval.unit]}取 1 帧 · ${stratMap[cfg.strategy]} · ${cfg.directories.length} 个目录`;

    const stLabel = job.state === "failed" ? "失败" : (job.phase_name || job.state);
    $("status").textContent = stLabel;
    $("top-badge").hidden = false;
    $("top-badge").className = "badge " + (running ? "warn" : "ok");
    $("top-badge").textContent = `${stLabel} · 已扫 ${job.scanned}/${job.planned || "—"}`;

    const pct = job.planned ? Math.min(100, Math.round((job.scanned * 100) / job.planned)) : (job.state === "review" ? 100 : 0);
    $("prog-fill").style.width = pct + "%";

    $("kpi-scan").textContent = `${job.scanned} / ${job.planned || "—"}`;
    $("kpi-hit").textContent = String(isSingle ? (job.hit_count ?? (job.candidate_counts?.[cfg.labels[0]] || 0)) : job.matched);
    $("kpi-sel").textContent = String(job.selected_count || 0);
    $("kpi-rev").textContent = String(job.review_count || 0);
    $("kpi-fix").textContent = String(job.corrected || 0);
    $("detail").textContent = `缓存复用 ${job.cache_hits || 0} · 7B ${job.review_done || 0}/${job.review_total || 0} · 不可读 ${job.unreadable || 0}`;
    $("stop").hidden = !running;

    // Populate batch target dropdown
    $("batch-target").replaceChildren(...cfg.labels.map(k => new Option("归为：" + k, k)));
    updateBatchBar();

    const counts = chosen ? (job.selected_counts || {}) : (job.candidate_counts || {});
    const deficits = cfg.strategy === "quota"
      ? cfg.labels.filter(x => (cfg.targets[x] || 0) > 0 && (job.candidate_counts?.[x] || 0) < cfg.targets[x])
          .map(x => `${x} 缺 ${cfg.targets[x] - (job.candidate_counts?.[x] || 0)}`)
      : [];
    $("warning").textContent = [
      job.error,
      job.review_warning,
      running ? "" : deficits.join("，"),
      !running && cfg.strategy === "balanced" && !job.selected_count ? "最少业务类为 0 张，均衡集为空，请切至「全量帧」核查。" : "",
    ].filter(Boolean).join("　");

    const denom = Math.max(1, chosen ? (job.selected_count || 0) : (job.matched || 0));
    const filterTo = name => {
      label = name;
      // Clicking '未命中' automatically reveals it even when subset="1"
      page = 1;
      selectedKeys.clear();
      updateTaskView(false);
    };

    const countButtons = [];
    const allBtn = el("button", "", "cat-btn" + (!label ? " active" : ""));
    allBtn.type = "button";
    const allTop = el("span", "", "top");
    allTop.append(el("b", chosen ? "选出汇总" : "全部抽样"), el("span", String(chosen ? (job.selected_count || 0) : job.matched), "muted"));
    const allBar = el("span", "", "mini-bar");
    const allFill = document.createElement("i");
    allFill.style.width = "100%";
    allBar.append(allFill);
    allBtn.append(allTop, allBar);
    allBtn.onclick = () => filterTo("");
    countButtons.push(allBtn);

    for (const k of cfg.labels) {
      const isFb = k === "未命中" || (cfg.exclude_other && k === "其他");
      const rawCnt = job.candidate_counts?.[k] || 0;
      const shownCnt = isFb ? rawCnt : (counts[k] || 0);
      const ratio = isFb
        ? (job.matched ? (rawCnt * 100) / job.matched : 0)
        : ((chosen ? (job.selected_count || 0) : job.matched) ? (shownCnt * 100) / denom : 0);
      const btn = el("button", "", "cat-btn" + (label === k ? " active" : "") + (isFb ? " fallback-cat" : ""));
      btn.type = "button";
      const top = el("span", "", "top");
      top.append(el("b", (isSingle && k === cfg.labels[0] ? "🎯 " : "") + k), el("span", `${shownCnt} (${ratio.toFixed(1)}%)`, "muted"));
      const bar = el("span", "", "mini-bar");
      const fill = document.createElement("i");
      fill.style.width = Math.min(100, ratio).toFixed(1) + "%";
      if (isFb) fill.style.background = "#586e8a";
      bar.append(fill);
      btn.append(top, bar);
      btn.onclick = () => filterTo(k);
      countButtons.push(btn);
    }
    $("counts").replaceChildren(...countButtons);

    // Render Grid Cards
    $("grid").replaceChildren(...currentRows.map((r, idx) => {
      const isChecked = selectedKeys.has(r.sha256);
      const tile = el("article", "", "tile" + (isChecked ? " checked" : ""));
      if (["review", "stopped"].includes(job.state)) {
        const chkWrap = el("label", "", "tile-check");
        const chk = document.createElement("input");
        chk.type = "checkbox";
        chk.checked = isChecked;
        chkWrap.onclick = e => e.stopPropagation();
        chk.onclick = e => {
          e.stopPropagation();
          if (e.shiftKey && lastCheckedIdx >= 0) {
            const [a, b] = [Math.min(lastCheckedIdx, idx), Math.max(lastCheckedIdx, idx)];
            for (let j = a; j <= b; j++) {
              const rowJ = currentRows[j];
              selectedKeys.set(rowJ.sha256, { number: rowJ.number, sha256: rowJ.sha256 });
            }
            lastCheckedIdx = idx;
            updateTaskView(false);
            return;
          }
          lastCheckedIdx = idx;
          if (chk.checked) selectedKeys.set(r.sha256, { number: r.number, sha256: r.sha256 });
          else selectedKeys.delete(r.sha256);
          tile.classList.toggle("checked", chk.checked);
          updateBatchBar();
        };
        chkWrap.append(chk);
        tile.append(chkWrap);
      }

      const img = new Image();
      img.loading = "lazy";
      img.src = thumbUrl(r);
      img.alt = "原始帧预览";

      const meta = el("div", "", "tile-meta");
      const line1 = el("div", "", "tile-line");
      const clsStr = r.export_classes.join(" / ");
      line1.append(
        el("span", clsStr, "tile-cls" + (clsStr === "未命中" ? " unmatched" : "")),
        el("small", "#" + (r.number + 1), "muted")
      );
      const line2 = el("div", "", "tile-line");
      const stText = r.corrected ? "人工已纠" : r.reused_correction ? "复用纠正" : r.ambiguous ? ("待复核 · " + (r.review7b || "边界帧")) : (r.review7b ? "7B " + r.review7b : "模型初判");
      const stCls = "tag-state" + (r.corrected || r.reused_correction ? " fix" : (r.ambiguous ? " amb" : ""));
      line2.append(el("span", stText, stCls), el("small", r.path.split(/[\\/]/).pop().slice(-22), "muted"));
      meta.append(line1, line2);
      tile.append(img, meta);
      tile.tabIndex = 0;
      tile.onclick = () => openViewer(idx);
      tile.onkeydown = e => { if (e.key === "Enter") openViewer(idx); };
      return tile;
    }));

    const ps = result.page_size || 16;
    const pages = Math.max(1, Math.ceil(result.filtered / ps));
    $("page").textContent = `${page} / ${pages} 页（共 ${result.filtered} 张）`;
    $("next").disabled = page >= pages;
    $("prev").disabled = page <= 1;
    $("images").disabled = $("paths").disabled = !result.filtered || running;

    if (running) timer = setTimeout(() => updateTaskView(false), 3500);
  } catch (e) {
    if (seq === revision) showError(e);
  }
}

// Form Event Listeners
$("directories").oninput = updateDirCount;
$("project-pick").onchange = () => {
  const opt = $("project-pick").selectedOptions[0];
  if (opt && opt.dataset.dirs) {
    const dirs = JSON.parse(opt.dataset.dirs);
    $("directories").value = dirs.join("\n");
    updateDirCount();
  }
  $("project-pick").value = "";
};

for (const btn of $("interval-presets").querySelectorAll("button")) {
  btn.onclick = () => {
    $("interval").value = btn.dataset.v;
    $("unit").value = btn.dataset.u;
    for (const b of $("interval-presets").querySelectorAll("button")) b.classList.toggle("active", b === btn);
  };
}
$("interval").oninput = $("unit").onchange = () => {
  for (const b of $("interval-presets").querySelectorAll("button")) {
    b.classList.toggle("active", b.dataset.v === $("interval").value && b.dataset.u === $("unit").value);
  }
};

for (const btn of $("mode-tabs").querySelectorAll("button")) {
  btn.onclick = () => {
    if (rawMode) syncRawToChips();
    uiMode = btn.dataset.mode;
    if (uiMode === "single" && !$("single-target").value.trim()) {
      const first = chips.find(c => c.on)?.name || "高速";
      $("single-target").value = first;
    }
    if (rawMode) syncChipsToRaw();
    renderModeUI();
  };
}

$("raw-toggle").onclick = () => {
  if (!rawMode) {
    syncChipsToRaw();
    rawMode = true;
    $("raw-toggle").textContent = "返回芯片视图";
  } else {
    syncRawToChips();
    rawMode = false;
    $("raw-toggle").textContent = "批量文本";
  }
  renderModeUI();
};

function addChipFromInput() {
  const raw = $("chip-add").value;
  const parts = raw.split(/[,，、;；\n]+/).map(s => s.trim()).filter(Boolean);
  if (!parts.length) return;
  const uq = Number($("uniform-quota").value) || 100;
  for (const p of parts) {
    if (p === "其他") {
      $("fallback-other").checked = true;
      continue;
    }
    const existing = chips.find(c => c.name.toLowerCase() === p.toLowerCase());
    if (existing) existing.on = true;
    else if (chips.length < 24) chips.push({ name: p, on: true, quota: uq });
  }
  $("chip-add").value = "";
  renderChips();
  updateSubmitLabel();
}

$("chip-add-btn").onclick = addChipFromInput;
$("chip-add").onkeydown = e => {
  if (e.key === "Enter" || e.key === "," || e.key === "，") {
    e.preventDefault();
    addChipFromInput();
  }
};

$("fallback-other").onchange = () => { renderModeUI(); };
$("single-target").oninput = () => { renderSingleCandidates(); updateSubmitLabel(); };
$("pair-a").oninput = $("pair-b").oninput = () => { renderPairPresets(); updateSubmitLabel(); };
$("categories-raw").oninput = updateSubmitLabel;

for (const box of [$("strategy-multi"), $("strategy-single")]) {
  for (const btn of box.querySelectorAll("button")) {
    btn.onclick = () => {
      strategy = btn.dataset.strat;
      renderModeUI();
    };
  }
}

$("apply-uniform").onclick = () => {
  const v = Math.max(1, Number($("uniform-quota").value) || 100);
  for (const c of chips) c.quota = v;
  renderChips();
};

$("setup").onsubmit = async e => {
  e.preventDefault();
  if ($("start").disabled) return;
  if (rawMode) syncRawToChips();
  const list = getEffectiveLabels();
  const isSingle = uiMode === "single" || list.length === 1;
  if (isSingle && list.length !== 1) {
    showError("请填写 1 个要筛选的目标类别");
    return;
  }
  if (!isSingle && (list.length < 2 || list.length > 24)) {
    showError("多类/二分类模式请启用 2 到 24 个不重复类别（若只需挖 1 类请切换至「单类筛选」）");
    return;
  }
  const dirs = $("directories").value.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
  if (!dirs.length) {
    showError("请至少填写 1 个原始数据目录");
    return;
  }

  let targets = {};
  const excludeOther = !isSingle && $("fallback-other").checked && $("exclude-other").checked;
  if (strategy === "quota") {
    if (isSingle) {
      targets = { [list[0]]: Math.max(1, Number($("single-quota").value) || 100) };
    } else if (uiMode === "pair") {
      targets = {
        [list[0]]: Math.max(1, Number($("pair-qa").value) || 100),
        [list[1]]: Math.max(1, Number($("pair-qb").value) || 100),
      };
    } else {
      for (const c of chips) {
        if (c.on) targets[c.name] = Math.max(1, Number(c.quota) || 100);
      }
      if (list.includes("其他") && !excludeOther) {
        targets["其他"] = Math.max(1, Number($("uniform-quota").value) || 100);
      }
    }
  }

  const schemeVal = $("scheme").value.trim() || (isSingle ? list[0] : list.slice(0, 3).join("/"));
  const body = {
    action: "start",
    scheme: schemeVal,
    name: $("name").value.trim(),
    directories: dirs,
    labels: list,
    single_target: isSingle,
    exclude_other: excludeOther,
    multi: !isSingle && uiMode === "multi_label",
    strategy,
    interval: { value: Math.max(1, Number($("interval").value) || 1), unit: $("unit").value },
    targets,
    review7b: $("judge").checked,
    feedback: $("learn").checked,
  };

  $("start").disabled = true;
  showError("");
  try {
    const res = await api({}, body);
    await loadMeta();
    chooseTask(res.id);
  } catch (err) {
    showError(err);
  } finally {
    $("start").disabled = false;
  }
};

// Workspace Controls
$("new-btn").onclick = () => chooseTask("");
$("jobs").onchange = () => chooseTask($("jobs").value);
$("refresh").onclick = () => { loadMeta().catch(showError); if (task) updateTaskView(false); };
$("fold").onclick = () => setFocus(!document.body.classList.contains("focus"));

for (const btn of $("subset-seg").querySelectorAll("button")) {
  btn.onclick = () => {
    setSubsetUI(btn.dataset.sub);
    page = 1;
    selectedKeys.clear();
    updateTaskView(false);
  };
}

$("uncertain").onchange = () => { page = 1; selectedKeys.clear(); updateTaskView(false); };
$("prev").onclick = () => { page--; selectedKeys.clear(); updateTaskView(false); };
$("next").onclick = () => { page++; selectedKeys.clear(); updateTaskView(false); };

$("select-page").onclick = () => {
  if (!currentRows.length) return;
  const allSelected = currentRows.every(r => selectedKeys.has(r.sha256));
  if (allSelected) {
    for (const r of currentRows) selectedKeys.delete(r.sha256);
  } else {
    for (const r of currentRows) selectedKeys.set(r.sha256, { number: r.number, sha256: r.sha256 });
  }
  updateTaskView(false);
};

$("batch-clear").onclick = () => {
  selectedKeys.clear();
  updateTaskView(false);
};

$("batch-apply").onclick = async () => {
  if (!selectedKeys.size || !active) return;
  const targetCls = $("batch-target").value;
  if (!targetCls) return;
  $("batch-apply").disabled = true;
  try {
    await api({}, {
      action: "batch_correct",
      id: task,
      items: [...selectedKeys.values()],
      classes: [targetCls],
    });
    selectedKeys.clear();
    await updateTaskView(false);
  } catch (e) {
    showError(e);
  } finally {
    $("batch-apply").disabled = false;
  }
};

$("paths").onclick = $("images").onclick = e => {
  const link = document.createElement("a");
  link.href = endpoint + "?" + new URLSearchParams({ ...queryParams(), download: e.currentTarget.id });
  link.click();
};

$("stop").onclick = async () => {
  if (confirm("停止当前分类任务并保留已完成批次？")) {
    try { await api({}, { action: "stop", id: task }); updateTaskView(false); }
    catch (e) { showError(e); }
  }
};

// Viewer Modal & Keyboard Navigation
$("close").onclick = () => $("viewer").close();
$("save").onclick = () => saveViewerCorrection(false);
$("modal-prev").onclick = () => openViewer(editingIndex - 1);
$("modal-next").onclick = () => openViewer(editingIndex + 1);

$("viewer").addEventListener("keydown", e => {
  if (e.key === "ArrowLeft" || e.key === "a" || e.key === "A") {
    if (editingIndex > 0) { e.preventDefault(); openViewer(editingIndex - 1); }
  } else if (e.key === "ArrowRight" || e.key === "d" || e.key === "D") {
    if (editingIndex + 1 < currentRows.length) { e.preventDefault(); openViewer(editingIndex + 1); }
  } else if (/^[1-9]$/.test(e.key) && active && ["review", "stopped"].includes(active.state)) {
    const idx = Number(e.key) - 1;
    const inputs = [...$("editor").querySelectorAll("input")];
    if (idx < inputs.length && !inputs[idx].disabled) {
      e.preventDefault();
      if (active.config.multi) inputs[idx].checked = !inputs[idx].checked;
      else inputs[idx].checked = true;
      inputs[idx].dispatchEvent(new Event("change"));
    }
  }
});

loadMeta().then(() => { if (task) chooseTask(task); }).catch(showError);
