import { defineStore } from "pinia";

export interface TaskRow {
  job: string;
  module: string;
  state?: string;
  created?: number;
  frames?: number;
  done?: number;
  n?: number;
  source?: string;
  country?: string;
  error?: string;
  versions?: Record<string, string>;
  parent_job?: string;
}

export interface TaskDetail {
  job?: string;
  n?: number;
  country?: string;
  dataset?: string;
  version?: string;
  renderer?: string;
  auto_qc_rate?: number;
  quota_gap?: number;
  targets_planned?: number;
  targets_actual?: number;
  quota_shortfall?: Record<string, number>;
  training_eligible?: boolean;
  complete?: boolean;
  statuses?: Record<string, string>;
  source_root?: string;
  source_path?: string;
  dir?: string;
  xml_status?: Record<string, number>;
  parent_job_id?: string;
}

export const useTasksStore = defineStore("tasks", {
  state: () => ({
    tasks: [] as TaskRow[],
    details: {} as Record<string, TaskDetail>,
    detailLoading: false,
    loading: false,
    error: "",
    lastSync: 0,
  }),
  actions: {
    async fetchAll() {
      this.loading = true;
      this.error = "";
      try {
        const [summaryRes, tsrRes] = await Promise.all([
          fetch("/api/tasks/summary", { cache: "no-store" }),
          fetch("/api/tsr/job_list", { cache: "no-store" }),
        ]);
        const summary = await summaryRes.json();
        const tsr = await tsrRes.json();
        const rows: TaskRow[] = [];
        const manual = summary?.manual || {};
        const clip = summary?.clip || {};
        for (const mod of ["obj", "gnd", "tsr"]) {
          for (const t of clip[mod] || []) {
            rows.push({
              job: t.job,
              module: String(t.module || mod).toUpperCase(),
              state: t.state,
              created: t.created,
              frames: t.frames,
              done: t.done,
              n: t.output_count ?? t.done ?? 0,
              source: t.source,
              country: t.country,
              error: t.error,
              versions: t.versions,
            });
          }
          for (const r of manual[mod] || []) {
            rows.push({
              job: r.id,
              module: String(r.kind || mod).toUpperCase(),
              state: r.state,
              created: r.t0,
              frames: r.total || 0,
              done: r.n || 0,
              n: r.n || 0,
              source: r.source,
              country: r.country,
              error: r.err,
              versions: r.versions,
            });
          }
        }
        const seen = new Set(rows.map((r) => r.job));
        for (const q of summary.quota || []) {
          if (!q.job || seen.has(q.job)) continue;
          rows.push({
            job: q.job,
            module: "TSR",
            state: q.state,
            created: q.created,
            frames: q.frames || 0,
            done: 0,
            n: q.output_count || 0,
            source: q.source || "",
            country: q.country || "FI",
            error: q.error || "",
            parent_job: q.parent_job || "",
          });
          seen.add(q.job);
        }
        for (const j of tsr.jobs || []) {
          if (seen.has(j.job)) continue;
          rows.push({
            job: j.job,
            module: String(j.module || "TSR").toUpperCase(),
            state: "done",
            created: j.mtime,
            frames: j.n || 0,
            done: j.n || 0,
            n: j.n || 0,
            source: j.source,
            country: "",
          });
        }
        this.tasks = rows.sort((a, b) => (b.created || 0) - (a.created || 0));
        this.lastSync = Date.now();
      } catch (e) {
        this.error = String(e);
      } finally {
        this.loading = false;
      }
    },
    async fetchDetail(job: string, force = false) {
      if (!force && this.details[job]) return this.details[job];
      if (force) delete this.details[job];
      this.detailLoading = true;
      try {
        let url = "";
        if (/^(objtask_|gndtask_)/i.test(job)) {
          url = `/api/taskclip/status?job=${encodeURIComponent(job)}`;
        } else if (/^(obj_|gnd_)/i.test(job)) {
          url = `/api/render/job?id=${encodeURIComponent(job)}`;
        } else {
          url = `/api/tsr/job_detail?job=${encodeURIComponent(job)}`;
        }
        const r = await fetch(url, { cache: "no-store" });
        if (r.ok) {
          const data = (await r.json()) as TaskDetail;
          this.details[job] = data;
          return data;
        }
      } catch (e) {
        this.error = String(e);
      } finally {
        this.detailLoading = false;
      }
      return null;
    },
  },
});
