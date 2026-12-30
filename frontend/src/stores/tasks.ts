import { defineStore } from "pinia";
import type { ScreenTiming } from "../screenTiming";

const activeStates = ["running", "stopping", "queued"];

export function stopLabel(state?: string) {
  return state === "stopping" ? "正在停止" : state === "stopped" ? "已停止" : "";
}

export interface TaskRow {
  version?: string;
  screen?: ScreenTiming & {task_id?:string;runtime_version?:string;release?:string;strategy_version?:string;tsr_active?:boolean;tsr_switch?:boolean|null;tsr_effective_cuts?:Record<string,number>;expand?:boolean;reuse_tags?:boolean;secondary_review?:boolean;confidence?:number;qc_cut?:number;qc_iou?:number;resumable?:boolean;legacy_resume?:boolean;stopping?:boolean;mode:string;group:string;target:string;phase?:string;groupName:string;unreadable:number;router?:string;goals?:Record<string,number>;counts?:Record<string,number>;reason?:string;stride:number;per_second?:boolean;policy:string};
  job: string;
  displayName: string;
  customName?: string;
  archived?: boolean;
  module: "TSR" | "OBJ" | "GND" | "CLEAN" | "CLIP";
  state: string;
  created: number;
  elapsed?: number | null;
  frames: number;
  done: number;
  n: number;
  scanned?: number;
  source: string;
  country: string;
  error?: string;
  versions?: Record<string, string>;
  parent_job?: string;
  dataset?: string;
  pin_class?: string;
  trajectory?: string;
  asset_classes?: string[];
  mat?: string;
  lanes?: number;
  marking_mode?: string;
  auto_qc_rate?: number | null;
  quota_gap?: number | null;
  training_eligible?: boolean | null;
  phase?: string;
  step?: string;
  outputJob?: string;
  outputFrames?: number;
  outputTargets?: number;
  outputSyntheticFrames?: number;
  outputClasses?: string[];
}

export interface TaskDetail {
  job?: string;
  module?: string;
  n?: number;
  frames?: number;
  country?: string;
  dataset?: string;
  version?: string;
  renderer?: string;
  pin_class?: string;
  auto_qc_rate?: number;
  quota_gap?: number;
  targets_planned?: number;
  targets_actual?: number;
  quota_shortfall?: Record<string, number>;
  quota_breakdown?: Array<{
    class: string;
    label_zh: string;
    planned: number;
    actual: number;
    gap: number;
  }>;
  by_class?: Record<string, number>;
  training_eligible?: boolean;
  complete?: boolean;
  statuses?: Record<string, string>;
  source_root?: string;
  source_path?: string;
  dir?: string;
  xml_status?: Record<string, number>;
  parent_job_id?: string;
  total?: number;
  done?: number;
  ok?: number;
}

const COUNTRY_CN: Record<string, string> = {
  FI: "芬兰",
  CN: "中国",
  TH: "泰国",
  RU: "俄罗斯",
  DE: "德国",
  FR: "法国",
  US: "美国",
  JP: "日本",
  KR: "韩国",
  SE: "瑞典",
  NO: "挪威",
  AI: "通用区域",
};

const TRAJ_CN: Record<string, string> = {
  random: "随机多轨迹",
  follow_road: "沿自车道路",
  straight: "道路直行",
  turn: "左转轨迹",
  right: "右转轨迹",
  cross_lr: "左向右横穿",
  cross_rl: "右向左横穿",
  manual_world: "场景精细摆放",
};

const MAT_CN: Record<string, string> = {
  lane_solid_white: "白色实线",
  lane_dashed_white: "白色虚线",
  lane_solid_yellow: "黄色实线",
  lane_dashed_yellow: "黄色虚线",
};

export function countryLabel(code?: string): string {
  if (!code) return "—";
  const up = code.trim().toUpperCase();
  return COUNTRY_CN[up] ? `${COUNTRY_CN[up]} ${up}` : up;
}

export function buildDefaultTaskName(row: Partial<TaskRow>): string {
  const cc = (row.country || "").trim().toUpperCase();
  const cName = COUNTRY_CN[cc] || (cc ? `${cc} 地区` : "");
  if (row.module === "TSR") {
    if (row.dataset) {
      if (row.dataset.includes("20x50")) return `${cName || "芬兰"}标牌 · 20类严格配额`;
      if (row.dataset.includes("950")) return `${cName || "芬兰"}标牌 · 950配额生产`;
      return `${cName || "TSR"}标牌 · ${row.dataset}`;
    }
    if (row.pin_class) return `${cName || "TSR"}标牌 · 指定 ${row.pin_class}`;
    if (row.job?.includes("_Q")) return `${cName || "TSR"}标牌 · 按类配额`;
    return `${cName || "道路"}标牌 · 批量自动替换`;
  }
  if (row.module === "OBJ") {
    const traj = row.trajectory ? TRAJ_CN[row.trajectory] || row.trajectory : "";
    const clsCount = row.asset_classes?.length || 0;
    const suffix = traj || (clsCount > 1 ? `多目标(${clsCount})` : "目标障碍物仿真");
    return `${cName || "实拍道路"} · ${suffix}`;
  }
  if (row.module === "GND") {
    const mName = row.mat ? MAT_CN[row.mat] || row.mat : row.marking_mode === "replace" ? "擦除重绘" : "标线叠加";
    return `${cName || "道路标线"} · ${mName}`;
  }
  return row.job || "未命名仿真任务";
}

export function moduleFeatureSummary(t: TaskRow): string {
  if (t.module === "CLIP") return t.source || "Clip 自动判定";
  if (t.module === "TSR") {
    if (t.dataset) return `配额模板 · ${t.dataset}`;
    if (t.pin_class) return `指定 · ${t.pin_class}`;
    return "同形状自动匹配";
  }
  if (t.module === "OBJ") {
    const classes = t.asset_classes?.length ? Array.from(new Set(t.asset_classes)).join("/") : "3D目标";
    const traj = t.trajectory ? TRAJ_CN[t.trajectory] || t.trajectory : "默认轨迹";
    return `${classes} · ${traj}`;
  }
  if (t.module === "GND") {
    const mat = t.mat ? MAT_CN[t.mat] || t.mat : t.marking_mode === "replace" ? "擦除重绘" : "保留叠加";
    const lanes = t.lanes ? `${t.lanes}车道` : "";
    return [mat, lanes].filter(Boolean).join(" · ") || "世界系标线重绘";
  }
  return "—";
}

let fetchSeq = 0;
let detailAbort: AbortController | null = null;

export const useTasksStore = defineStore("tasks", {
  state: () => ({
    tasks: [] as TaskRow[],
    clipJobs: [] as {project:string;state:string;n:number}[],
    clipProgress: [] as any[],
    intakeJobs: [] as {id:string;project:string;state:string;error:string}[],
    deliveryJobs: [] as {id:string;state:string;error:string;items:any[];results:any[]}[],
    taskMeta: {} as Record<string, { name?: string; archived?: boolean; paused?: boolean }>,
    details: {} as Record<string, TaskDetail>,
    detailLoading: false,
    loading: false,
    initialized: false,
    error: "",
    lastSync: 0,
  }),
  getters: {
    activeQueue(state): TaskRow[] {
      return state.tasks
        .filter((t) => activeStates.includes(t.state))
        .sort((a, b) => {
          if (a.state !== b.state) return activeStates.indexOf(a.state) - activeStates.indexOf(b.state);
          return (a.created || 0) - (b.created || 0);
        });
    },
    activeCount(): number {
      return this.activeQueue.length;
    },
  },
  actions: {
    async fetchAll(silent = false) {
      const seq = ++fetchSeq;
      if (!silent && !this.initialized) this.loading = true;
      this.error = "";
      try {
        const [summaryRes, tsrRes] = await Promise.all([
          fetch("/api/tasks/summary", { cache: "no-store" }),
          fetch("/api/tsr/job_list", { cache: "no-store" }),
        ]);
        if (seq !== fetchSeq) return;
        const summary = await summaryRes.json();
        const tsr = await tsrRes.json();
        if (seq !== fetchSeq) return;
        const metaMap: Record<string, { name?: string; archived?: boolean; paused?: boolean }> = summary?.task_meta || this.taskMeta || {};
        this.clipJobs = summary?.clip_jobs || [];
        this.clipProgress = summary?.clip_progress || [];
        this.intakeJobs = summary?.intake_jobs || [];
        this.deliveryJobs = summary?.delivery_jobs || [];
        this.taskMeta = metaMap;

        // Build lookup of verified completed TSR output folders so stale failed status never hides real output
        const tsrOutputMap = new Map<string, any>();
        for (const j of tsr.jobs || []) {
          if (j?.job && Number(j.n) > 0) {
            tsrOutputMap.set(String(j.job), j);
          }
        }

        const byJob = new Map<string, TaskRow>();
        const upsert = (row: Omit<TaskRow, "displayName" | "archived">) => {
          if (!row.job) return;
          const verifiedTsr = row.module === "TSR" ? tsrOutputMap.get(row.job) : null;
          let state = row.state || "unknown";
          let frames = Number(row.frames) || 0;
          let done = Number(row.done) || 0;
          let n = Number(row.n) || 0;
          let source = row.source || "";
          let error = row.error || "";

          if (verifiedTsr && !activeStates.includes(state) && state !== "stopped" && (state === "failed" || n === 0)) {
            state = "done";
            frames = frames || Number(verifiedTsr.n) || 0;
            done = frames;
            n = Number(verifiedTsr.n) || n;
            source = source || verifiedTsr.source || "";
            error = "";
          }

          const custom = metaMap[row.job];
          if (custom?.paused && (state === "running" || state === "queued")) {
            state = "paused";
          }
          const existing = byJob.get(row.job);
          const merged: TaskRow = {
            ...(existing || {}),
            ...row,
            state,
            frames,
            done,
            n,
            source: source || existing?.source || "",
            country: (row.country || existing?.country || (row.job.match(/^([A-Z]{2})_/)?.[1] ?? "")).toUpperCase(),
            error,
            customName: custom?.name || "",
            archived: Boolean(custom?.archived),
            displayName: "",
          };
          merged.displayName = merged.customName || buildDefaultTaskName(merged);
          byJob.set(row.job, merged);
        };

        const manual = summary?.manual || {};
        const clip = summary?.clip || {};
        for (const mod of ["obj", "gnd", "tsr"] as const) {
          const modUp = mod.toUpperCase() as "TSR" | "OBJ" | "GND";
          for (const t of clip[mod] || []) {
            upsert({
              job: t.job,
              module: (String(t.module || modUp).toUpperCase() as "TSR" | "OBJ" | "GND"),
              state: t.state || "unknown",
              created: Number(t.created) || 0,
              elapsed: t.elapsed ?? null,
              frames: Number(t.frames) || 0,
              done: Number(t.done) || 0,
              n: Number(t.output_count ?? t.done ?? 0),
              source: t.source || "",
              country: t.country || "",
              error: t.error || "",
              versions: t.versions,
              dataset: t.dataset || "",
              pin_class: t.pin_class || "",
              trajectory: t.trajectory || "",
              asset_classes: t.asset_classes || [],
              mat: t.mat || "",
              lanes: t.lanes,
              marking_mode: t.mode || "",
              auto_qc_rate: t.auto_qc_rate ?? null,
              quota_gap: t.quota_gap ?? null,
              training_eligible: t.training_eligible ?? null,
              parent_job: t.parent_job || "",
            });
          }
          for (const r of manual[mod] || []) {
            const p = r.params || {};
            upsert({
              job: r.id,
              module: (String(r.kind || modUp).toUpperCase() as "TSR" | "OBJ" | "GND"),
              state: r.state || "unknown",
              created: Number(r.t0) || 0,
              elapsed: r.t1 && r.t0 ? Math.max(0, Number(r.t1) - Number(r.t0)) : null,
              frames: Number(r.total) || 0,
              done: Number(r.n) || 0,
              n: Number(r.n) || 0,
              source: r.source || "",
              country: r.country || "",
              error: r.err || "",
              versions: r.versions,
              trajectory: p.trajectory_mode || "",
              asset_classes: p.cls ? [p.cls] : [],
              mat: p.mat || "",
              lanes: p.lanes,
              marking_mode: p.marking_mode || "",
            });
          }
        }

        for (const q of summary?.quota || []) {
          if (!q.job) continue;
          upsert({
            job: q.job,
            module: "TSR",
            state: q.state || "unknown",
            created: Number(q.created) || 0,
            frames: Number(q.frames) || 0,
            done: q.state === "done" ? Number(q.frames) || 0 : 0,
            n: Number(q.output_count) || 0,
            source: q.source || "",
            country: q.country || "FI",
            error: q.error || "",
            dataset: q.dataset || "",
            auto_qc_rate: q.auto_qc_rate ?? null,
            quota_gap: q.quota_gap ?? null,
            parent_job: q.parent_job || "",
            phase: q.phase,
            step: q.step,
          });
        }

        for (const c of summary?.cleaning || []) {
          if (!c.job) continue;
          upsert({
            job: c.job,
            module: "CLEAN",
            state: c.state || "done",
            created: Number(c.created) || 0,
            frames: Number(c.frames) || 0,
            done: Number(c.done) || 0,
            n: Number(c.output_count) || 0,
            scanned: Number(c.scanned) || 0,
            source: c.source || "",
            country: c.country || "",
            error: c.error || "",
            dataset: c.dataset || "",
            customName: c.name || "",
          });
        }

        for (const j of tsr.jobs || []) {
          if (!j.job || byJob.has(j.job)) continue;
          upsert({
            job: j.job,
            module: (String(j.module || "TSR").toUpperCase() as "TSR" | "OBJ" | "GND"),
            state: "done",
            created: Number(j.mtime) || 0,
            frames: Number(j.n) || 0,
            done: Number(j.n) || 0,
            n: Number(j.n) || 0,
            source: j.source || j.path || "",
            country: "",
          });
        }

        this.tasks = Array.from(byJob.values()).sort((a, b) => (b.created || 0) - (a.created || 0));
        // Unified backend registry (CLIP/CLEAN/TSR/OBJ/GND) is authoritative for
        // non-CLIP rows; legacy-only fallback rows from task directories are kept.
        const unified = Array.isArray(summary?.unified_tasks) ? summary.unified_tasks : [];
        if (unified.length) {
          const registryJobs = new Set(unified.map((t: any) => t.job));
          const legacyOnly = this.tasks.filter((t) => !registryJobs.has(t.job));
          const old = new Map<string, TaskRow>(this.tasks.map((t) => [t.job, t]));
          const mapped = unified.map((t: any) => {
            const m: TaskRow = { ...(old.get(t.job) || {}), ...t } as TaskRow;
            m.archived = Boolean(metaMap[t.job]?.archived);
            m.customName = metaMap[t.job]?.name || "";
            m.displayName = m.customName || m.displayName || buildDefaultTaskName(m);
            return m;
          });
          this.tasks = [...legacyOnly, ...mapped].sort((a, b) => (b.created || 0) - (a.created || 0));
        }
        // Real inventory is authoritative for output existence and counts, while
        // the task registry remains authoritative for task lifecycle and metadata.
        const outputRows = Array.isArray(summary?.outputs) ? summary.outputs : [];
        const merged = new Map<string,TaskRow>(this.tasks.map(t=>[t.job,{...t,outputJob:undefined,outputFrames:undefined,outputTargets:undefined,outputSyntheticFrames:undefined,outputClasses:undefined}]));
        for(const output of outputRows){
          const alias=String(output.job).replace(/^(obj3d_|manual_gnd_)/,"");
          const id=merged.has(alias)?alias:output.job;
          if(id!==output.job)merged.delete(output.job);
          const existing=merged.get(id);
          const custom=metaMap[id]||metaMap[output.job];
          const row:TaskRow={
            job:id,module:output.module,state:"done",created:Number(output.created)||0,
            frames:Number(output.frames)||0,done:Number(output.frames)||0,n:Number(output.frames)||0,
            source:output.source||"",dataset:output.dataset||"",displayName:"",
            ...existing,
            country:output.country,outputJob:output.job,outputFrames:Number(output.frames)||0,
            outputTargets:Number(output.targets)||0,outputSyntheticFrames:Number(output.synthetic_frames)||0,
            outputClasses:output.classes||[],archived:Boolean(custom?.archived),customName:custom?.name||"",
          };
          row.displayName=row.customName||row.displayName||buildDefaultTaskName(row);
          merged.set(id,row);
        }
        this.tasks=Array.from(merged.values()).sort((a,b)=>(b.created||0)-(a.created||0));
        this.lastSync = Date.now();
        this.initialized = true;
      } catch (e) {
        this.error = String((e as Error).message || e);
      } finally {
        this.loading = false;
      }
    },

    async fetchDetail(job: string, force = false) {
      if (!job) return null;
      if (!force && this.details[job]) return this.details[job];
      if (detailAbort) detailAbort.abort();
      detailAbort = new AbortController();
      this.detailLoading = true;
      try {
        // Unified: try /api/tsr/job_detail first (supports walk_*, /data/render_hybrid/*), fallback to taskclip/render status
        let data: TaskDetail | null = null;
        const primaryUrl = `/api/tsr/job_detail?job=${encodeURIComponent(job)}`;
        const r = await fetch(primaryUrl, { cache: "no-store", signal: detailAbort.signal });
        if (r.ok) {
          data = (await r.json()) as TaskDetail;
        } else if (/^(objtask_|gndtask_)/i.test(job)) {
          const r2 = await fetch(`/api/taskclip/status?job=${encodeURIComponent(job)}`, {
            cache: "no-store",
            signal: detailAbort.signal,
          });
          if (r2.ok) data = (await r2.json()) as TaskDetail;
        } else if (/^(obj_|gnd_)/i.test(job)) {
          const r2 = await fetch(`/api/render/job?id=${encodeURIComponent(job)}`, {
            cache: "no-store",
            signal: detailAbort.signal,
          });
          if (r2.ok) data = (await r2.json()) as TaskDetail;
        }
        if (data) {
          this.details[job] = data;
          return data;
        }
      } catch (e: any) {
        if (e?.name !== "AbortError") {
          this.error = String(e);
        }
      } finally {
        this.detailLoading = false;
      }
      return null;
    },

    async updateTaskMeta(job: string, patch: { name?: string; archived?: boolean }) {
      const r = await fetch("/api/v2/task_meta", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ job, ...patch }),
      });
      const d = await r.json();
      if (!r.ok || !d.ok) throw new Error(d.error || "保存失败");
      this.taskMeta[job] = d.record;
      const row = this.tasks.find((t) => t.job === job);
      if (row) {
        if (patch.name !== undefined) {
          row.customName = d.record.name || "";
          row.displayName = row.customName || buildDefaultTaskName(row);
        }
        if (patch.archived !== undefined) {
          row.archived = Boolean(d.record.archived);
        }
      }
    },

    async togglePauseTask(job: string, pause: boolean) {
      const r = await fetch("/api/task/pause", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ job, pause }),
      });
      const d = await r.json();
      if (!r.ok || !d.ok) throw new Error(d.error || (pause ? "暂停失败" : "恢复失败"));
      this.taskMeta[job] = d.record;
      await this.fetchAll(true);
      return d;
    },

    async stopCleanTaskEarly(job: string) {
      const r = await fetch("/api/mining/pool/stop", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pool_id: job }),
      });
      const d = await r.json();
      if (!r.ok || !d.ok) throw new Error(d.error || "截停失败");
      await this.fetchAll(true);
      return d;
    },
  },
});
