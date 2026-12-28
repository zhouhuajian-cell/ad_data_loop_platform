import { computed, ref } from "vue";

export interface Requirement {
  project: string; demand_id: string; revision: string; line_id: string;
  country: string; target: string; scene: string; quantity: number;
  min_real_pct: number; max_synthetic_pct: number;
  acceptance: string; output_format: string; owner: string; deadline: string;
}
interface Quota {
  real: number; synthetic: number; gap: number; real_needed: number; synthetic_remaining: number;
}
export interface Summary {
  id: string; requirement: Requirement; version: number; quota: Quota;
  selected_count: number; approved_count: number; manifest_id: string | null;
}
export interface Candidate {
  id: string; name: string; origin: string; eligible: boolean; readable: boolean;
  selected: boolean; included: boolean; decision: string; reason: string | null;
  source_id: string; camera: string; captured_at: string; review_id: string;
  task_id: string; target_id: string; asset_key: string; image_sha256: string; asset_sha256: string;
}
export interface Detail extends Summary {
  items: Candidate[];
  manifests: {manifest_id: string; version: number; quota: Quota}[];
}

export class Conflict extends Error {}
const base = "/api/centers";
async function request(path: string, body?: object) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 20000);
  try {
    const response = await fetch(base + path, {
      signal: controller.signal, cache: "no-store",
      ...(body && {method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify(body)})
    }).catch(() => { throw new Error("需求服务离线或超时，请刷新核对最新状态。"); });
    const data = await response.json().catch(() => null);
    if (response.status === 409) throw new Conflict(data?.error || "版本冲突");
    if (!response.ok || data?.ok !== true)
      throw new Error(data?.error || "需求接口未启用或响应异常（" + response.status + "）");
    return data;
  } finally {
    clearTimeout(timer);
  }
}
function valid(row: Summary) {
  return row?.id && row.requirement && Number.isInteger(row.version) &&
    row.quota && ["real","synthetic","gap","real_needed","synthetic_remaining"]
      .every(key => Number.isInteger(row.quota[key as keyof Quota]));
}
export function useRequirements() {
  const rows = ref<Summary[]>([]);
  const busy = ref(false);
  const error = ref("");
  const source = ref("");
  const gap = computed(() => rows.value.reduce((sum, r) => sum + r.quota.gap, 0));
  async function load() {
    if (busy.value) return;
    busy.value = true;
    error.value = "";
    rows.value = [];
    try {
      const [health, data] = await Promise.all([
        request("/health").catch(() => null), request("/requirements")
      ]);
      source.value = health?.sandbox === true
        ? (health.demo === true ? "隔离预览 · 演示数据" : "隔离预览 · 本地库存")
        : "需求接口 · /api/centers/requirements";
      if (!Array.isArray(data.items) || !data.items.every(valid)) throw new Error("需求列表格式异常");
      rows.value = data.items;
    } catch (e) { error.value = (e as Error).message; }
    finally { busy.value = false; }
  }
  return {rows, busy, error, source, gap, load};
}

const pathFor = (id: string) => "/requirements/" + encodeURIComponent(id);
type Change = {action:"select"; ids:string[]} | {action:"review"; ids:string[];
  decision:string; reviewer:string; note:string} | {action:"freeze"};
export async function detail(id: string, change?: Change & {version:number}, create?: Requirement): Promise<Detail> {
  let path = id ? pathFor(id) : "/requirements";
  let body: object | undefined = create && {requirement:create};
  if (change) {
    const {action, ...payload} = change;
    path += "/" + action;
    body = payload;
  }
  const result = await request(path, body);
  if (!valid(result) || (id && result.id !== id) || !Array.isArray(result.items) || !Array.isArray(result.manifests))
    throw new Error("需求详情异常，请刷新核对。");
  return result;
}
export async function manifest(id: string, snapshot: string) {
  const result = await request(pathFor(id) + "/manifests/" + encodeURIComponent(snapshot));
  if (result.manifest_id !== snapshot || result.training_eligible !== false || !Array.isArray(result.items))
    throw new Error("清单标识或内部复核标记异常，已取消下载。");
  return JSON.stringify(result, null, 2);
}
export function toggleVisible(ids: string[], visible: Candidate[], checked: boolean) {
  const result = new Set(ids);
  for (const row of visible) checked ? result.add(row.id) : result.delete(row.id);
  return [...result];
}
export const decisions: Record<string,string> = {
  pending:"待复核", approved:"已批准", rejected:"已拒绝", withdrawn:"已撤回"
};
const reasons: Record<string,string> = {
  ...decisions, unapproved:"未批准", duplicate_frame:"重复帧", duplicate_image:"重复图片",
  version_conflict:"版本冲突", synthetic_limit:"合成已达上限", quota_full:"配额已满",
  invalid_digest:"摘要无效", invalid_origin:"来源无效", missing_path:"缺少路径", ineligible:"质量未达标"
};
export function exclusion(row: Candidate) {
  if (!row.readable) return "不可读";
  if (!row.eligible) return "质量未达标";
  if (!row.selected) return "未选择";
  if (row.included) return "计入配额";
  return row.reason ? reasons[row.reason] || row.reason : "未计入";
}

export interface Evidence {
  width:number; height:number; score:number; image_sha256:string; thumb_sha256:string;
  boxes:{box:number[]; score:number; usable:boolean}[];
  sim_stem:string|null;
}
export interface Snapshot {
  summary:{
    task_id:string; state:string; scanned:number; planned:number; matched:number;
    available:number; excluded:number; sim_ready:number; model:string; cut:number;
    reasons:Record<string,number>;
  };
  items:Record<string,Evidence>;
}
export const needsEvidence = (r:Candidate) => r.id.startsWith("ro_") || r.task_id === "890de4a3a0d44535826c9caf53492da4";
const digest = /^[0-9a-f]{64}$/;
const scoreValid = (n:number) => Number.isFinite(n) && n >= 0 && n <= 1;

export async function loadEvidence():Promise<Snapshot> {
  const data = await request("/ro-evidence");
  if (!data.summary?.task_id || !scoreValid(data.summary.cut) || !data.items || Array.isArray(data.items))
    throw new Error("缺少有效的库存证据。");
  return data;
}

export function evidenceFor(r:Candidate, snapshot?:Snapshot) {
  const e = snapshot?.items[r.id];
  if (!snapshot || !e || r.origin !== "real" || r.source_id !== "frame_screen" ||
      r.task_id !== snapshot.summary.task_id || r.id !== "ro_"+r.image_sha256 ||
      !digest.test(r.image_sha256) || e.image_sha256 !== r.image_sha256 || !digest.test(e.thumb_sha256) ||
      !Number.isInteger(e.width) || !Number.isInteger(e.height) || !scoreValid(e.score) ||
      !Array.isArray(e.boxes) || !e.boxes.length || !e.boxes.every(hit => {
        if (!Array.isArray(hit?.box) || hit.box.length !== 4 || !hit.box.every(Number.isFinite)) return false;
        const [x,y,u,v] = hit.box;
        return x >= 0 && y >= 0 && u > x && v > y && u <= e.width && v <= e.height &&
          scoreValid(hit.score) && hit.score >= snapshot.summary.cut && typeof hit.usable === "boolean";
      })) return;
  return e;
}
export function simStem(e?:Evidence) {
  return typeof e?.sim_stem === "string" && e.sim_stem.trim() && e.boxes.some(b => b.usable)
    ? e.sim_stem : undefined;
}
export function canApprove(r:Candidate, evidence:Evidence|undefined, loaded:boolean) {
  return r.eligible === true && r.readable === true && (!needsEvidence(r) || (!!evidence && loaded));
}
export function handoff(json:string, snapshot:Snapshot) {
  const frozen = JSON.parse(json);
  const stems = new Set<string>();
  if (frozen.requirement?.country !== "RO" || !frozen.manifest_id || frozen.training_eligible !== false)
    throw new Error("清单来源异常，无法导出。");
  for (const row of frozen.items) {
    if (row.decision !== "approved" || !row.eligible || !row.readable || row.country !== "RO") continue;
    const stem = simStem(evidenceFor(row,snapshot));
    if (stem) stems.add(stem);
  }
  if (!stems.size) throw new Error("该快照暂无已批准且证据匹配的可仿真图片。");
  return {task:snapshot.summary.task_id.slice(0,10), country:"RO", manifest_id:frozen.manifest_id, stems:[...stems]};
}

export const pageSize = 24;
export function pageRows(rows:Candidate[], page:number) {
  return rows.slice((page-1)*pageSize,page*pageSize);
}
export function reviewTargets(visible:Candidate[], batch:string[]) {
  const ids = new Set(batch);
  return visible.filter(r => r.selected && ids.has(r.id));
}
