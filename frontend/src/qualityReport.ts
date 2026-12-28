import { ref, watch, type Ref } from "vue";

export function ratio(actual: unknown, total: unknown) {
  if (actual == null || actual === "" || total == null || total === "") return null;
  const n = Number(actual), d = Number(total);
  return Number.isFinite(n) && n >= 0 && Number.isFinite(d) && d > 0 ? Math.min(1, n / d) : null;
}

export function replacementRate(detail: Record<string, unknown>) {
  return ratio(detail.ok ?? detail.n, detail.total ?? detail.frames);
}

type Counts = { approved: number; issue: number; pending: number };

async function read(path: string, job: string, signal: AbortSignal) {
  const response = await fetch(`${path}?job=${encodeURIComponent(job)}`, { cache: "no-store", signal });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const data = await response.json();
  if (!data || typeof data !== "object" || Array.isArray(data) || data.ok === false ||
      (data.job != null && data.job !== job)) throw new Error(data?.error || "任务数据异常");
  return data;
}

export function useQualityReport(job: Ref<string>) {
  const detail = ref<Record<string, any>>({});
  const reviews = ref<Record<string, any>>({});
  const counts = ref<Counts | null>(null);
  const loading = ref(true);
  const error = ref("");
  const reviewError = ref("");

  watch(job, (id, _, onCleanup) => {
    const controller = new AbortController();
    const { signal } = controller;
    onCleanup(() => controller.abort());
    detail.value = {};
    reviews.value = {};
    counts.value = null;
    error.value = reviewError.value = "";
    loading.value = true;

    read("/api/tsr/job_detail", id, signal).then(data => {
      if (!signal.aborted) detail.value = data;
    }).catch(e => {
      if (!signal.aborted) error.value = "任务详情加载失败：" + e.message;
    }).finally(() => {
      if (!signal.aborted) loading.value = false;
    });

    read("/api/task_review", id, signal).then(data => {
      if (signal.aborted) return;
      const c = data.counts;
      if (data.ok !== true || !data.reviews || typeof data.reviews !== "object" ||
          Array.isArray(data.reviews) || !c || ![c.approved, c.issue, c.pending]
            .every(n => Number.isSafeInteger(n) && n >= 0)) throw new Error("复核数据不完整");
      const observed: Counts = { approved: 0, issue: 0, pending: 0 };
      for (const record of Object.values(data.reviews) as any[]) {
        const status = record?.status;
        if (status !== "approved" && status !== "pending" && status !== "issue")
          throw new Error("复核记录状态异常");
        if (record.issues != null && !Array.isArray(record.issues))
          throw new Error("复核问题标签异常");
        observed[status as keyof Counts]++;
      }
      if (observed.approved !== c.approved || observed.pending !== c.pending || observed.issue !== c.issue)
        throw new Error("复核计数与记录不一致");
      counts.value = c;
      reviews.value = data.reviews;
    }).catch(e => {
      if (!signal.aborted) reviewError.value = "人工复核数据不可用：" + e.message;
    });
  }, { immediate: true, flush: "sync" });

  return { detail, reviews, counts, loading, error, reviewError };
}
