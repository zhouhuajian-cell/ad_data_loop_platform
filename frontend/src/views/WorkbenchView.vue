<script setup lang="ts">
import { onUnmounted, ref, watch } from "vue";

const moduleName = ref("tsr");
const path = ref("");
const country = ref("FI");
const limit = ref(500);
const conf = ref(0.25);
const minSign = ref(40);
const mode = ref<"auto" | "pin" | "quota">("auto");
const checking = ref(false);
const checkResult = ref<any>(null);
const checkError = ref("");
const submitting = ref(false);
const submitError = ref("");
const job = ref("");
const progress = ref<any>({});
const showAdvanced = ref(false);
let pollTimer: number | null = null;

watch(path, () => {
  checkResult.value = null;
  checkError.value = "";
});

async function checkData() {
  if (!path.value.trim()) {
    checkError.value = "请输入本地挂载路径或网络共享路径";
    return;
  }
  checking.value = true;
  checkError.value = "";
  checkResult.value = null;
  try {
    const r = await fetch(`/api/tsr/path_info?path=${encodeURIComponent(path.value.trim())}`, { cache: "no-store" });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || `HTTP ${r.status}`);
    checkResult.value = d;
    if (d.country) country.value = d.country;
  } catch (e) {
    checkError.value = String((e as Error).message || e);
  } finally {
    checking.value = false;
  }
}

async function poll() {
  if (!job.value) return;
  try {
    const r = await fetch(`/api/tsr/walk_progress?job=${encodeURIComponent(job.value)}`, { cache: "no-store" });
    if (r.ok) {
      progress.value = await r.json();
      const phase = String(progress.value.phase || "");
      if (["done", "failed", "stopped", "cancelled"].includes(phase)) {
        if (pollTimer) window.clearTimeout(pollTimer);
        pollTimer = null;
        submitting.value = false;
        return;
      }
    }
  } catch (_) {}
  pollTimer = window.setTimeout(poll, 2500) as unknown as number;
}

async function start() {
  if (submitting.value) return;
  if (!path.value.trim()) {
    submitError.value = "请先填写数据来源";
    return;
  }
  if (mode.value !== "auto") {
    submitError.value = "该策略将在 1.20.0 后续迭代接入，当前试点仅开放自动匹配";
    return;
  }
  submitting.value = true;
  submitError.value = "";
  job.value = "";
  progress.value = {};
  try {
    const r = await fetch("/api/tsr/walk", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        root: path.value.trim(),
        country: country.value.trim().toUpperCase(),
        limit: Number(limit.value) || 500,
        conf: Number(conf.value) || 0.25,
        min_sign: Number(minSign.value) || 40,
        vary_class: true,
        pin_class: "",
        pin_material: "",
      }),
    });
    const d = await r.json();
    if (!r.ok || d.error) throw new Error(d.error || `HTTP ${r.status}`);
    job.value = d.job || d.tag || "";
    if (!job.value) throw new Error("任务已提交但未返回 job id");
    poll();
  } catch (e) {
    submitError.value = String((e as Error).message || e);
    submitting.value = false;
  }
}

function progressPct() {
  const p = progress.value || {};
  if (p.phase === "done") return 100;
  if (!p.total) return 0;
  return Math.max(0, Math.min(99, Math.round((Number(p.done) || 0) / Number(p.total) * 100)));
}

onUnmounted(() => {
  if (pollTimer) window.clearTimeout(pollTimer);
});
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1>仿真工作台</h1>
        <p class="sub">1.20.0 迁移试点 · 当前开放 TSR 快速仿真；OBJ / GND 请在旧版工作台操作</p>
      </div>
      <a class="btn ghost" href="/legacy/">旧版工作台</a>
    </div>
    <div class="tabs module-tabs">
      <button :class="{ active: moduleName === 'tsr' }" @click="moduleName = 'tsr'">交通标牌 TSR</button>
      <button :class="{ active: moduleName === 'obj' }" @click="moduleName = 'obj'">目标障碍物 OBJ</button>
      <button :class="{ active: moduleName === 'gnd' }" @click="moduleName = 'gnd'">道路标线 GND</button>
    </div>
    <div v-if="moduleName !== 'tsr'" class="panel notice">
      {{ moduleName.toUpperCase() }} 工作台将在本版本后续迭代迁移。
      <a class="link-btn" href="/legacy/">前往旧版工作台</a>
    </div>
    <div v-else class="wb-grid">
      <section class="panel">
        <h2>数据来源</h2>
        <label class="field-label">服务器挂载路径 / 网络共享路径</label>
        <div class="path-row">
          <input v-model="path" placeholder="例如 /mnt/to_label_new/.../芬兰(FI)-已仿真/day_2212" />
          <button class="btn" :disabled="checking" @click="checkData">{{ checking ? "检查中…" : "检查数据" }}</button>
        </div>
        <p v-if="checkError" class="error-inline">{{ checkError }}</p>
        <div v-if="checkResult" class="check-card">
          <strong>✓ 数据可用</strong>
          <div class="check-grid">
            <span>图片数量</span><b>{{ checkResult.images }}</b>
            <span>识别国家</span><b>{{ checkResult.country || "未识别" }}</b>
            <span>目录</span><b class="break">{{ checkResult.path }}</b>
          </div>
        </div>
        <label class="field-label" style="margin-top: 14px">国家地区</label>
        <input v-model="country" maxlength="2" class="small-input" placeholder="FI" />
      </section>
      <section class="panel">
        <h2>仿真策略</h2>
        <label class="radio"><input type="radio" value="auto" v-model="mode" /> 自动匹配（同形状素材）</label>
        <label class="radio"><input type="radio" value="pin" v-model="mode" /> 指定标牌（后续迭代）</label>
        <label class="radio"><input type="radio" value="quota" v-model="mode" /> 按类配额（后续迭代）</label>
        <button class="link-btn" @click="showAdvanced = !showAdvanced">{{ showAdvanced ? "收起" : "展开" }}高级参数</button>
        <div v-if="showAdvanced" class="adv-grid">
          <label>数量上限<input v-model.number="limit" type="number" /></label>
          <label>检测置信度<input v-model.number="conf" type="number" step="0.05" /></label>
          <label>最小标牌尺寸<input v-model.number="minSign" type="number" /></label>
        </div>
        <p v-if="submitError" class="error-inline">{{ submitError }}</p>
        <div class="actions">
          <button class="btn" :disabled="submitting" @click="start">{{ submitting ? "已提交…" : "开始仿真" }}</button>
          <span v-if="submitting" class="muted">任务运行中，页面会自动轮询进度</span>
        </div>
        <div v-if="job" class="job-box">
          <div class="job-head">
            <strong>{{ job }}</strong>
            <router-link v-if="progress.phase === 'done'" class="link-btn" :to="`/results/${encodeURIComponent(job)}`">查看结果</router-link>
          </div>
          <div class="progress"><i :style="{ width: progressPct() + '%' }"></i></div>
          <div class="muted">{{ progress.phase || "提交成功" }} · {{ progress.done || 0 }} / {{ progress.total || 0 }}</div>
        </div>
      </section>
    </div>
  </div>
</template>
