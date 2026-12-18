<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import SvgIcon from "../components/SvgIcon.vue";

const route = useRoute();
const job = computed(() => String(route.params.job || ""));
const detail = ref<any>({});
const reviews = ref<Record<string, any>>({});
const counts = ref({ approved: 0, issue: 0, pending: 0 });
const loading = ref(true);
const error = ref("");
const onlyShortfall = ref(false);
const reviewFilter = ref<"ALL" | "issue" | "pending">("ALL");

const quotaCompletionRate = computed(() => {
  const plan = Number(detail.value.targets_planned || 0);
  const actual = Number(detail.value.targets_actual || 0);
  if (!plan) return detail.value.complete ? 1 : null;
  return Math.min(1, actual / plan);
});

const replacementRate = computed(() => {
  const ok = Number(detail.value.ok || detail.value.n || 0);
  const total = Number(detail.value.total || detail.value.frames || 0);
  if (!total || !ok) return null;
  return Math.min(1, ok / total);
});

const quotaBreakdownRows = computed(() => {
  if (Array.isArray(detail.value.quota_breakdown) && detail.value.quota_breakdown.length) {
    const list = detail.value.quota_breakdown;
    return onlyShortfall.value ? list.filter((r: any) => r.gap > 0) : list;
  }
  const byClass = detail.value.by_class || {};
  const shortfall = detail.value.quota_shortfall || {};
  const keys = Array.from(new Set([...Object.keys(byClass), ...Object.keys(shortfall)]));
  const rows = keys.map((k) => {
    const actual = Number(byClass[k] || 0);
    const gap = Number(shortfall[k] || 0);
    return { class: k, label_zh: k, planned: actual + gap, actual, gap };
  });
  return onlyShortfall.value ? rows.filter((r) => r.gap > 0) : rows;
});

const filteredReviews = computed(() => {
  return Object.entries(reviews.value)
    .map(([stem, r]: [string, any]) => ({ ...r, stem }))
    .filter((r) => (reviewFilter.value === "ALL" ? true : r.status === reviewFilter.value))
    .sort((a, b) => (b.updated || 0) - (a.updated || 0));
});

function pct(v: any): string {
  return v == null ? "—" : `${(Number(v) * 100).toFixed(1)}%`;
}

function xmlStateLabel(k: string): string {
  return (
    {
      source_matched: "原始 XML 完整匹配",
      partial_source: "部分目标匹配",
      synthetic_only: "缺少原始 XML（仅预标注）",
    } as Record<string, string>
  )[k] || k;
}

function stateCn(s?: string): string {
  return (
    {
      done: "已完成",
      running: "运行中",
      failed: "失败",
      queued: "排队中",
      satisfied: "配额已满足",
      unmet: "存在缺额",
      none: "无配额约束",
      passed: "质检通过",
      pending_review: "预标注待复核",
      unchecked: "未检查",
      complete: "完整匹配",
      partial: "部分匹配",
      prelabel_only: "仅预标注",
      unknown: "未知",
      not_exported: "未导出",
    } as Record<string, string>
  )[s || ""] || s || "未知";
}

function exportIssues() {
  const rows = Object.values(reviews.value)
    .filter((r: any) => r.status === "issue" || r.status === "pending")
    .map((r: any) => ({
      job: job.value,
      stem: r.stem,
      status: r.status,
      issues: r.issues,
      note: r.note,
      updated: r.updated,
    }));
  const blob = new Blob([JSON.stringify(rows, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `${job.value}_quality_issues.json`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

onMounted(async () => {
  try {
    const [dr, rr] = await Promise.all([
      fetch(`/api/tsr/job_detail?job=${encodeURIComponent(job.value)}`, { cache: "no-store" }),
      fetch(`/api/task_review?job=${encodeURIComponent(job.value)}`, { cache: "no-store" }),
    ]);
    if (!dr.ok) throw new Error("任务详情不可读或尚未生成报告");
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
        <p class="sub mono">{{ job }}<template v-if="detail.dataset"> · {{ detail.dataset }}</template></p>
      </div>
      <div class="head-actions">
        <router-link class="btn ghost" to="/tasks">← 返回任务中心</router-link>
        <router-link class="btn secondary" :to="`/results/${encodeURIComponent(job)}`">
          打开结果与复核查看器
        </router-link>
        <router-link class="btn" :to="`/delivery?job=${encodeURIComponent(job)}`">
          按条件交付导出
        </router-link>
      </div>
    </div>

    <div v-if="loading" class="panel muted">正在汇总数据质量报告…</div>
    <div v-else-if="error" class="alert-box danger">
      <SvgIcon name="alert" :size="16" />
      <span>{{ error }}</span>
    </div>

    <template v-else>
      <!-- 五个独立生产与交付维度 (§8.1) -->
      <div class="stat-row cols-5">
        <div class="stat-card">
          <span>1. 运行状态</span>
          <div>
            <span class="badge" :class="detail.statuses?.run || 'done'">
              {{ stateCn(detail.statuses?.run || "done") }}
            </span>
          </div>
          <small>生成图片 {{ detail.n ?? detail.frames ?? "—" }} 张</small>
        </div>

        <div class="stat-card">
          <span>2. 配额状态</span>
          <div>
            <span class="badge" :class="detail.statuses?.quota || 'neutral'">
              {{ stateCn(detail.statuses?.quota) }}
            </span>
          </div>
          <small>
            产出 {{ detail.targets_actual ?? detail.targets ?? "—" }}
            <template v-if="detail.targets_planned"> / {{ detail.targets_planned }}</template>
          </small>
        </div>

        <div class="stat-card">
          <span>3. 质量状态</span>
          <div>
            <span class="badge" :class="detail.statuses?.quality || 'neutral'">
              {{ stateCn(detail.statuses?.quality) }}
            </span>
          </div>
          <small>自动质检 {{ pct(detail.auto_qc_rate) }}</small>
        </div>

        <div class="stat-card">
          <span>4. 标注状态</span>
          <div>
            <span class="badge" :class="detail.statuses?.annotation || 'neutral'">
              {{ stateCn(detail.statuses?.annotation) }}
            </span>
          </div>
          <small>区分完整 XML 与预标注</small>
        </div>

        <div class="stat-card" :class="detail.training_eligible ? 'green' : 'warn'">
          <span>5. 正式训练资格</span>
          <b>{{ detail.training_eligible ? "准入通过" : "训练受限" }}</b>
          <small>{{ detail.training_eligible ? "可导出正式训练包" : "仅允许预览包 / 预标注送标" }}</small>
        </div>
      </div>

      <!-- 三大质检统计口径拆解 (§8.3) -->
      <div class="qr-grid" style="margin-bottom: 14px">
        <section class="panel">
          <h2>核心质检统计口径（防高拒绝率虚高）</h2>
          <div class="kv-grid" style="grid-template-columns: repeat(3, minmax(0, 1fr))">
            <div class="kv-item">
              <span>配额完成率</span>
              <b class="mono" style="font-size: 20px; color: var(--primary)">{{ pct(quotaCompletionRate) }}</b>
              <span class="muted">有效产出 ÷ 指定目标总数</span>
            </div>
            <div class="kv-item">
              <span>自动质检通过率</span>
              <b class="mono" style="font-size: 20px; color: var(--success)">{{ pct(detail.auto_qc_rate) }}</b>
              <span class="muted">质检通过数 ÷ 参与质检总数</span>
            </div>
            <div class="kv-item">
              <span>底图采纳 / 替换率</span>
              <b class="mono" style="font-size: 20px">{{ pct(replacementRate) }}</b>
              <span class="muted">有效合成帧 ÷ 扫描总帧数</span>
            </div>
          </div>

          <div class="kv-grid" style="margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--border-subtle)">
            <div class="kv-item">
              <span>算法 / 渲染版本</span>
              <b class="mono">{{ detail.version || detail.renderer || "未记录" }}</b>
            </div>
            <div class="kv-item">
              <span>源数据路径</span>
              <b class="mono truncate" :title="detail.source_root || detail.source_path">
                {{ detail.source_root || detail.source_path || "—" }}
              </b>
            </div>
          </div>
        </section>

        <!-- XML 标注匹配与人工复核统计 (§8.2) -->
        <section class="panel">
          <div class="panel-head-row">
            <h2>XML 标注完整性</h2>
            <button v-if="false"
              type="button"
              class="btn sm ghost"
              :disabled="!Object.keys(reviews).length"
              @click="exportIssues"
            >
              导出异常清单 JSON
            </button>
          </div>

          <div class="kv-grid">
            <template v-for="(v, k) in detail.xml_status || {}" :key="k">
              <div class="kv-item">
                <span>{{ xmlStateLabel(String(k)) }}</span>
                <b class="mono">{{ v }} 帧</b>
              </div>
            </template>
            <div v-if="!detail.xml_status || !Object.keys(detail.xml_status).length" class="kv-item">
              <span>XML 统计</span>
              <b>当前任务未包含 XML 对照统计</b>
            </div>

            <div v-if="false" class="kv-item">
              <span>人工复核 · 通过</span>
              <b class="mono" style="color: var(--success)">{{ counts.approved }} 帧</b>
            </div>
            <div v-if="false" class="kv-item">
              <span>人工复核 · 存在问题 / 待复核</span>
              <b class="mono" style="color: var(--danger)">{{ counts.issue }} 问题 / {{ counts.pending }} 待查</b>
            </div>
          </div>
        </section>
      </div>

      <!-- 类别分布与缺额补齐明细 (§3.2 / §8.2) -->
      <section v-if="quotaBreakdownRows.length || detail.quota_gap" class="panel" style="margin-bottom: 14px">
        <div class="panel-head-row">
          <h2>类别分布与配额缺额明细（共 {{ quotaBreakdownRows.length }} 类）</h2>
          <div style="display: flex; align-items: center; gap: 10px; flex-wrap: wrap">
            <label style="font-size: 12px; color: var(--muted); display: inline-flex; align-items: center; gap: 4px">
              <input v-model="onlyShortfall" type="checkbox" /> 仅看存在缺额类别
            </label>
            <router-link
              v-if="detail.quota_gap > 0"
              class="btn sm secondary"
              :to="`/workbench?parent=${encodeURIComponent(job)}`"
            >
              仅补齐缺额 (差 {{ detail.quota_gap }})
            </router-link>
            <router-link
              class="btn sm ghost"
              :to="`/workbench?parent=${encodeURIComponent(job)}`"
            >
              更换底图继续生成
            </router-link>
          </div>
        </div>

        <div class="quota-table-wrap" style="max-height: 300px">
          <table class="quota-table">
            <thead>
              <tr>
                <th>类别名称</th>
                <th style="width: 110px">目标配额</th>
                <th style="width: 110px">实际产出</th>
                <th style="width: 110px">缺额</th>
                <th style="width: 200px">达成进度</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in quotaBreakdownRows" :key="r.class">
                <td>
                  <strong>{{ r.label_zh }}</strong>
                  <span v-if="r.label_zh !== r.class" class="mono muted" style="margin-left: 8px">{{ r.class }}</span>
                </td>
                <td class="mono">{{ r.planned || "—" }}</td>
                <td class="mono">{{ r.actual }}</td>
                <td class="mono" :style="{ color: r.gap > 0 ? 'var(--warn)' : 'var(--success)' }">
                  {{ r.gap > 0 ? `-${r.gap}` : "0" }}
                </td>
                <td>
                  <div class="inline-progress">
                    <div class="progress-track" :class="r.gap > 0 ? 'warn' : 'done'">
                      <i :style="{ width: (r.planned ? Math.min(100, Math.round((r.actual / r.planned) * 100)) : 100) + '%' }" />
                    </div>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- 人工复核与异常样本记录表 -->
      <section v-if="false" class="panel">
        <div class="panel-head-row">
          <h2>人工复核样本记录 ({{ filteredReviews.length }})</h2>
          <div class="seg-mini">
            <button type="button" :class="{ active: reviewFilter === 'ALL' }" @click="reviewFilter = 'ALL'">
              全部
            </button>
            <button type="button" :class="{ active: reviewFilter === 'issue' }" @click="reviewFilter = 'issue'">
              存在问题 ({{ counts.issue }})
            </button>
            <button type="button" :class="{ active: reviewFilter === 'pending' }" @click="reviewFilter = 'pending'">
              待复核 ({{ counts.pending }})
            </button>
          </div>
        </div>

        <div v-if="!filteredReviews.length" class="muted" style="padding: 16px 0">
          暂无符合筛选条件的人工复核记录。可在结果查看器中按快捷键 `1 / 2 / 3` 快速标记帧状态。
        </div>

        <table v-else class="quota-table">
          <thead>
            <tr>
              <th>帧标识 (stem)</th>
              <th style="width: 110px">复核结论</th>
              <th>问题标签</th>
              <th>备注</th>
              <th style="width: 100px">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in filteredReviews" :key="r.stem">
              <td class="mono">{{ r.stem }}</td>
              <td>
                <span
                  class="badge"
                  :class="r.status === 'approved' ? 'success' : r.status === 'issue' ? 'danger' : 'warn'"
                >
                  {{ r.status === "approved" ? "通过" : r.status === "issue" ? "存在问题" : "待复核" }}
                </span>
              </td>
              <td>{{ (r.issues || []).join(" · ") || "—" }}</td>
              <td>{{ r.note || "—" }}</td>
              <td>
                <router-link
                  class="link-btn"
                  :to="`/results/${encodeURIComponent(job)}?stem=${encodeURIComponent(String(r.stem))}`"
                >
                  定位该帧 →
                </router-link>
              </td>
            </tr>
          </tbody>
        </table>
      </section>
    </template>
  </div>
</template>
