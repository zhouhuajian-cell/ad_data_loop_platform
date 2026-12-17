<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { useRoute } from "vue-router";

const route = useRoute();
const job = computed(() => String(route.params.job || ""));
const dir = ref("");
const items = ref<any[]>([]);
const detail = ref<any>({});
const index = ref(0);
const mode = ref<"compare" | "sim" | "orig">("compare");
const showBoxes = ref(true);
const zoom = ref(1);
const panX = ref(0);
const panY = ref(0);
const dragging = ref(false);
let dragLast = { x: 0, y: 0 };
const loading = ref(true);
const error = ref("");
const reviewStatus = ref("");
const reviewIssues = ref<string[]>([]);
const reviewNote = ref("");
const reviewSavedAt = ref(0);
const reviewSaving = ref(false);
const TSR_ISSUES = ["形状错误", "标牌漏边", "位置偏移", "双牌覆盖", "光照失真", "XML错误"];

const cur = computed(() => items.value[index.value] || null);
const total = computed(() => items.value.length);
const anomalyCount = computed(() => items.value.filter(isAnomaly).length);
const zoomStyle = computed(() => ({
  transform: `translate(${panX.value}px, ${panY.value}px) scale(${zoom.value})`,
}));

function origUrl(it: any) {
  return `/api/tsr/src?dir=${encodeURIComponent(dir.value)}&stem=${encodeURIComponent(it.stem)}&max=1920`;
}
function simUrl(it: any) {
  return `/api/tsr/result?dir=${encodeURIComponent(dir.value)}&file=${encodeURIComponent(it.composed)}&max=1920`;
}
function isAnomaly(it: any) {
  const objs = it.objects || [];
  if (!objs.length) return true;
  return objs.some((o: any) =>
    !Array.isArray(o.bbox) || !Array.isArray(o.source_bbox) ||
    (typeof o.mask_iou === "number" && o.mask_iou < 0.9));
}
function jumpAnomaly(dir: number) {
  if (!anomalyCount.value) return;
  let i = index.value;
  for (let step = 0; step < items.value.length; step++) {
    i = (i + dir + items.value.length) % items.value.length;
    if (isAnomaly(items.value[i])) {
      index.value = i;
      resetView();
      return;
    }
  }
}
function bboxStyle(b: any, it: any) {
  if (!Array.isArray(b) || b.length !== 4) return { display: "none" };
  const w = Number(it.width) || 1920;
  const h = Number(it.height) || 1080;
  const [x1, y1, x2, y2] = b.map(Number);
  return {
    left: `${(x1 / w) * 100}%`,
    top: `${(y1 / h) * 100}%`,
    width: `${Math.max(0, ((x2 - x1) / w) * 100)}%`,
    height: `${Math.max(0, ((y2 - y1) / h) * 100)}%`,
  };
}
function go(delta: number) {
  index.value = Math.max(0, Math.min(items.value.length - 1, index.value + delta));
}
function resetView() {
  zoom.value = 1;
  panX.value = 0;
  panY.value = 0;
}
function zoomBy(factor: number) {
  zoom.value = Math.max(1, Math.min(5, Number((zoom.value * factor).toFixed(2))));
  if (zoom.value === 1) {
    panX.value = 0;
    panY.value = 0;
  }
}
function onWheel(e: WheelEvent) {
  zoomBy(e.deltaY < 0 ? 1.15 : 1 / 1.15);
}
function onPointerDown(e: PointerEvent) {
  if (zoom.value <= 1) return;
  dragging.value = true;
  dragLast = { x: e.clientX, y: e.clientY };
  try { (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId); } catch (_) {}
}
function onPointerMove(e: PointerEvent) {
  if (!dragging.value) return;
  panX.value += e.clientX - dragLast.x;
  panY.value += e.clientY - dragLast.y;
  dragLast = { x: e.clientX, y: e.clientY };
}
function onPointerUp() { dragging.value = false; }
function onKey(e: KeyboardEvent) {
  if (e.key === "ArrowLeft") go(-1);
  if (e.key === "ArrowRight") go(1);
}

async function loadReview(it: any) {
  if (!it) return;
  try {
    const r = await fetch(`/api/task_review?job=${encodeURIComponent(job.value)}&stem=${encodeURIComponent(it.stem)}`, { cache: "no-store" });
    const d = await r.json();
    const rv = d.review || {};
    reviewStatus.value = rv.status || "";
    reviewIssues.value = rv.issues || [];
    reviewNote.value = rv.note || "";
    reviewSavedAt.value = 0;
  } catch (_) {}
}

async function saveReview() {
  const it = cur.value;
  if (!it || !reviewStatus.value) return;
  reviewSaving.value = true;
  try {
    const r = await fetch("/api/task_review", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        job: job.value, stem: it.stem, status: reviewStatus.value,
        issues: reviewIssues.value, note: reviewNote.value,
      }),
    });
    if (r.ok) reviewSavedAt.value = Date.now();
  } finally {
    reviewSaving.value = false;
  }
}

function setStatus(s: string) { reviewStatus.value = s; saveReview(); }
function toggleIssue(issue: string) {
  const i = reviewIssues.value.indexOf(issue);
  if (i >= 0) reviewIssues.value.splice(i, 1);
  else reviewIssues.value.push(issue);
  saveReview();
}

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const dr = await fetch(`/api/tsr/job_detail?job=${encodeURIComponent(job.value)}`, { cache: "no-store" });
    if (!dr.ok) throw new Error("任务不存在或详情不可读");
    detail.value = await dr.json();
    if (!detail.value.dir) throw new Error("该任务没有仿真结果目录");
    dir.value = detail.value.dir;
    const gr = await fetch(`/api/tsr/gallery?dir=${encodeURIComponent(dir.value)}&limit=500`, { cache: "no-store" });
    if (!gr.ok) throw new Error("结果目录不可读取");
    const g = await gr.json();
    items.value = (g.items || []).filter((x: any) => !!x.composed);
    if (!items.value.length) throw new Error("该任务没有可显示的仿真图");
    const wantStem = String(route.query.stem || "");
    if (wantStem) {
      const idx = items.value.findIndex((x: any) => x.stem === wantStem);
      if (idx >= 0) index.value = idx;
    }
  } catch (e) {
    error.value = String((e as Error).message || e);
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  load();
  window.addEventListener("keydown", onKey);
});
onUnmounted(() => window.removeEventListener("keydown", onKey));
watch(cur, (it) => loadReview(it));
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1>TSR 结果查看</h1>
        <p class="sub">{{ job }} · 只读对比查看（V2 试点）</p>
      </div>
      <div class="head-actions">
        <router-link class="btn ghost" to="/tasks">返回任务中心</router-link>
        <router-link class="btn ghost" :to="`/quality/${encodeURIComponent(job)}`">质量报告</router-link>
        <a class="btn ghost" :href="`/?tsr_job=${encodeURIComponent(job)}`">旧版查看器</a>
      </div>
    </div>
    <div v-if="loading" class="detail muted">加载结果中…</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <template v-else-if="cur">
      <div class="viewer-toolbar">
        <div class="tabs">
          <button :class="{ active: mode === 'compare' }" @click="mode = 'compare'">左右对比</button>
          <button :class="{ active: mode === 'sim' }" @click="mode = 'sim'">仿真图</button>
          <button :class="{ active: mode === 'orig' }" @click="mode = 'orig'">原图</button>
        </div>
        <label class="box-toggle"><input type="checkbox" v-model="showBoxes" /> BBox 诊断</label>
        <div class="diag-layers">
          <span class="muted">诊断层：</span>
          <button class="layer-btn active" @click="showBoxes = !showBoxes">2D BBox</button>
          <button class="layer-btn" disabled title="当前任务未生成 Mask 数据">Mask</button>
          <button class="layer-btn" disabled title="当前任务未生成深度图">深度</button>
          <button class="layer-btn" disabled title="当前任务未生成遮挡关系">遮挡</button>
        </div>
        <div class="zoom-ctl">
          <button @click="zoomBy(1 / 1.25)">−</button>
          <span class="mono">{{ Math.round(zoom * 100) }}%</span>
          <button @click="zoomBy(1.25)">+</button>
          <button @click="resetView">重置</button>
        </div>
        <div class="frame-ctl">
          <button @click="go(-1)" :disabled="index <= 0">上一帧</button>
          <span class="mono">{{ index + 1 }} / {{ total }}</span>
          <button @click="go(1)" :disabled="index >= total - 1">下一帧</button>
        </div>
        <div class="frame-ctl">
          <span class="anomaly-note">低覆盖 {{ anomalyCount }}</span>
          <button title="上一低覆盖帧" :disabled="!anomalyCount" @click="jumpAnomaly(-1)">上一异常</button>
          <button title="下一低覆盖帧" :disabled="!anomalyCount" @click="jumpAnomaly(1)">下一异常</button>
        </div>
        <div class="viewer-meta">
          <span>{{ detail.dataset || "—" }}</span>
          <span v-if="detail.auto_qc_rate != null">QC {{ (detail.auto_qc_rate * 100).toFixed(1) }}%</span>
          <span v-if="detail.statuses?.quality">质量 {{ detail.statuses.quality }}</span>
          <span v-if="detail.review">复核 通过{{ detail.review.approved || 0 }} / 问题{{ detail.review.issue || 0 }} / 待复核{{ detail.review.pending || 0 }}</span>
        </div>
      </div>
      <div class="review-bar">
        <span class="muted">人工复核：</span>
        <button :class="{ active: reviewStatus === 'approved' }" @click="setStatus('approved')">通过</button>
        <button :class="{ active: reviewStatus === 'issue' }" @click="setStatus('issue')">存在问题</button>
        <button :class="{ active: reviewStatus === 'pending' }" @click="setStatus('pending')">待复核</button>
        <span v-if="reviewStatus === 'issue'" class="issue-chips">
          <label v-for="iss in TSR_ISSUES" :key="iss">
            <input type="checkbox" :checked="reviewIssues.includes(iss)" @change="toggleIssue(iss)" /> {{ iss }}
          </label>
        </span>
        <input class="review-note" v-model="reviewNote" placeholder="复核备注" @blur="saveReview" />
        <span class="muted" v-if="reviewSaving">保存中…</span>
        <span class="saved" v-else-if="reviewSavedAt">已保存 {{ new Date(reviewSavedAt).toLocaleTimeString() }}</span>
      </div>
      <div class="viewer-grid" :class="{ single: mode !== 'compare' }">
        <figure v-if="mode !== 'sim'" class="frame-card">
          <figcaption>原图 · {{ cur.stem }}<span v-if="isAnomaly(cur)" class="anomaly-tag">低覆盖/异常</span></figcaption>
          <div class="img-stage" :class="{ zoomed: zoom > 1, dragging }" @wheel.prevent="onWheel">
            <div class="img-zoom" :style="zoomStyle" @pointerdown="onPointerDown"
                 @pointermove="onPointerMove" @pointerup="onPointerUp" @pointercancel="onPointerUp">
              <img :src="origUrl(cur)" alt="原图" draggable="false" />
              <template v-if="showBoxes">
                <div v-for="(o, i) in (cur.objects || [])" :key="'o' + i" class="bbox real"
                     :style="bboxStyle(o.source_bbox, cur)">
                  <span>原 {{ o.orig_class || o.detected_as || o.source_class || 'sign' }}</span>
                </div>
              </template>
            </div>
          </div>
        </figure>
        <figure v-if="mode !== 'orig'" class="frame-card">
          <figcaption>仿真图<span v-if="isAnomaly(cur)" class="anomaly-tag">低覆盖/异常</span></figcaption>
          <div class="img-stage" :class="{ zoomed: zoom > 1, dragging }" @wheel.prevent="onWheel">
            <div class="img-zoom" :style="zoomStyle" @pointerdown="onPointerDown"
                 @pointermove="onPointerMove" @pointerup="onPointerUp" @pointercancel="onPointerUp">
              <img :src="simUrl(cur)" alt="仿真图" draggable="false" />
              <template v-if="showBoxes">
                <div v-for="(o, i) in (cur.objects || [])" :key="'s' + i" class="bbox sim"
                     :style="bboxStyle(o.bbox || o.bbox2d, cur)">
                  <span>{{ o.class || o.cls || 'sign' }}</span>
                </div>
              </template>
            </div>
          </div>
        </figure>
      </div>
      <div class="frame-strip">
        <button
          v-for="(it, i) in items"
          :key="it.stem"
          class="thumb"
          :class="{ active: i === index, anomaly: isAnomaly(it) }"
          :title="it.stem"
          @click="index = i; resetView()"
        >
          <img :src="simUrl(it)" loading="lazy" alt="" />
        </button>
      </div>
    </template>
  </div>
</template>
