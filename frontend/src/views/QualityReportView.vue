<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";

const route = useRoute();
const job = computed(() => String(route.params.job || ""));
const detail = ref<any>({});
const reviews = ref<Record<string, any>>({});
const counts = ref({ approved: 0, issue: 0, pending: 0 });
const loading = ref(true);
const error = ref("");
const issueRows = computed(() => Object.values(reviews.value)
  .filter((r: any) => r.status === "issue")
  .sort((a: any, b: any) => (b.updated || 0) - (a.updated || 0)));

function pct(v: any) {
  return v == null ? "—" : `${(Number(v) * 100).toFixed(1)}%`;
}
function xmlStateLabel(k: string) {
  return ({ source_matched: "完整匹配", partial_source: "部分匹配", synthetic_only: "仅预标注" } as Record<string, string>)[k] || k;
}
function stateCn(s?: string) {
  return ({
    done: "完成", running: "运行", failed: "失败", queued: "排队",
    satisfied: "已满足", unmet: "未满足", none: "无配额",
    passed: "通过", pending_review: "待复核", unchecked: "未检查",
    complete: "完整", partial: "部分", prelabel_only: "仅预标注", unknown: "未知",
    not_exported: "未导出",
  } as Record<string, string>)[s || ""] || s || "未知";
}
function exportIssues() {
  const rows = issueRows.value.map((r: any) => ({
    job: r.job, stem: r.stem, issues: r.issues, note: r.note, updated: r.updated,
  }));
  const blob = new Blob([JSON.stringify(rows, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `${job.value}_issues.json`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

onMounted(async () => {
  try {
    const [dr, rr] = await Promise.all([
      fetch(`/api/tsr/job_detail?job=${encodeURIComponent(job.value)}`, { cache: "no-store" }),
      fetch(`/api/task_review?job=${encodeURIComponent(job.value)}`, { cache: "no-store" }),
    ]);
    if (!dr.ok) throw new Error("任务详情不可读");
    detail.value = await dr.json();
    if (rr.ok) {
      const rd = await rr.json();
      reviews.value = rd.reviews || {};
      counts.value = rd.counts || { approved: 0, issue: 0, pending: 0 };
    }
  } catch (e) {
    error.value = String((e as Error).message || e);
  } finally {
    loading.value = false;
  }
});
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1>数据质量报告</h1>
        <p class="sub">{{ job }}<template v-if="detail.dataset"> · {{ detail.dataset }}</template></p>
      </div>
      <div class="head-actions">
        <router-link class="btn ghost" to="/tasks">返回任务中心</router-link>
        <router-link class="btn ghost" :to="`/results/${encodeURIComponent(job)}`">结果查看器</router-link>
      </div>
    </div>
    <div v-if="loading" class="panel muted">加载质量报告…</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <template v-else>
      <div class="stat-row">
        <div class="stat-card"><span>生成图片</span><b>{{ detail.n ?? "—" }}</b></div>
        <div class="stat-card blue"><span>仿真标牌</span><b>{{ detail.targets_actual ?? "—" }} / {{ detail.targets_planned ?? "—" }}</b></div>
        <div class="stat-card green"><span>自动质检通过率</span><b>{{ pct(detail.auto_qc_rate) }}</b></div>
        <div class="stat-card red"><span>人工复核未完成</span><b>{{ counts.issue + counts.pending }}</b></div>
      </div>
      <div class="qr-grid">
        <section class="panel">
          <h2>任务与版本</h2>
          <div class="kv">
            <span>版本</span><b>{{ detail.version || detail.renderer || "未记录" }}</b>
            <span>数据集</span><b>{{ detail.dataset || "—" }}</b>
            <span>国家</span><b>{{ detail.country || "—" }}</b>
            <span>训练资格</span><b>{{ detail.training_eligible ? "通过" : "未通过" }}</b>
            <span>标注状态</span><b>{{ stateCn(detail.statuses?.annotation) }}</b>
            <span>交付状态</span><b>{{ stateCn(detail.statuses?.delivery) }}</b>
            <span>数据路径</span><b class="break">{{ detail.source_root || detail.source_path || "—" }}</b>
          </div>
        </section>
        <section class="panel">
          <h2>配额与运行/质量状态</h2>
          <div class="kv">
            <span>目标总量</span><b>{{ detail.targets_planned ?? "—" }}</b>
            <span>实际产出</span><b>{{ detail.targets_actual ?? "—" }}</b>
            <span>配额缺口</span><b :class="{ 'warn-text': detail.quota_gap }">{{ detail.quota_gap ?? 0 }}</b>
            <span>运行状态</span><b>{{ stateCn(detail.statuses?.run) }}</b>
            <span>配额状态</span><b>{{ stateCn(detail.statuses?.quota) }}</b>
            <span>质量状态</span><b>{{ stateCn(detail.statuses?.quality) }}</b>
          </div>
          <div v-if="detail.quota_shortfall && Object.keys(detail.quota_shortfall).length" class="shortfall">
            <span class="muted">缺额明细：</span>
            <span v-for="(v, k) in detail.quota_shortfall" :key="k" class="short-chip">{{ k }}: {{ v }}</span>
          </div>
        </section>
        <section class="panel">
          <h2>XML 状态</h2>
          <div class="kv">
            <template v-for="(v, k) in (detail.xml_status || {})" :key="k">
              <span>{{ xmlStateLabel(String(k)) }}</span><b>{{ v }} 帧</b>
            </template>
            <template v-if="!detail.xml_status || !Object.keys(detail.xml_status).length">
              <span>状态</span><b>当前任务无 XML 统计</b>
            </template>
          </div>
        </section>
        <section class="panel">
          <h2>人工复核</h2>
          <div class="review-stats">
            <div><span>通过</span><b class="ok">{{ counts.approved }}</b></div>
            <div><span>存在问题</span><b class="bad">{{ counts.issue }}</b></div>
            <div><span>待复核</span><b class="warn-text">{{ counts.pending }}</b></div>
          </div>
          <button class="btn ghost" :disabled="!issueRows.length" @click="exportIssues">导出问题清单 JSON</button>
        </section>
      </div>
      <section class="panel" style="margin-top: 16px">
        <h2>问题 / 待复核样本</h2>
        <div v-if="!Object.keys(reviews).length" class="muted">尚无人工复核记录。</div>
        <table v-else class="quota-table">
          <thead><tr><th>帧</th><th>状态</th><th>问题类型</th><th>备注</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="(r, stem) in reviews" :key="stem">
              <td class="mono">{{ stem }}</td>
              <td>{{ r.status === "approved" ? "通过" : r.status === "issue" ? "存在问题" : "待复核" }}</td>
              <td>{{ (r.issues || []).join(" · ") || "—" }}</td>
              <td>{{ r.note || "—" }}</td>
              <td><router-link class="link-btn" :to="`/results/${encodeURIComponent(job)}?stem=${encodeURIComponent(String(stem))}`">查看帧</router-link></td>
            </tr>
          </tbody>
        </table>
      </section>
    </template>
  </div>
</template>
