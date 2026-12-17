import { defineStore } from "pinia";

export interface ToastItem {
  id: number;
  message: string;
  kind: "success" | "info" | "warn" | "error";
}

export interface GpuStatus {
  name: string;
  used_mb: number;
  total_mb: number;
  utilization: number;
  temp?: number | null;
}

export interface MemStatus {
  total_mb: number;
  used_mb?: number;
  avail_mb?: number;
}

export interface RecentPathItem {
  path: string;
  label: string;
  module: "tsr" | "obj" | "gnd";
  country?: string;
  frames?: number;
  ts: number;
}

const LS_COLLAPSED = "psim_v2_sidebar_collapsed";
const LS_MODULE = "psim_v2_last_module";
const LS_RECENT_PATHS = "psim_v2_recent_paths";
const LS_OBJ_LAYOUT = "psim_v2_obj_layout";

let nextToastId = 1;

function loadJson<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

export const useUiStore = defineStore("ui", {
  state: () => ({
    sidebarCollapsed: localStorage.getItem(LS_COLLAPSED) === "1",
    activeModule: (localStorage.getItem(LS_MODULE) as "tsr" | "obj" | "gnd") || "tsr",
    objLayout: (localStorage.getItem(LS_OBJ_LAYOUT) as "split" | "cam_main" | "bev_full") || "split",
    recentPaths: loadJson<RecentPathItem[]>(LS_RECENT_PATHS, [
      {
        path: "/mnt/to_label_new/05_tlts/待送标/result/芬兰(FI)-已仿真/day_2212",
        label: "芬兰标牌数据 · day_2212",
        module: "tsr",
        country: "FI",
        ts: 0,
      },
    ]),
    toasts: [] as ToastItem[],
    serviceOk: true,
    gpu: null as GpuStatus | null,
    mem: null as MemStatus | null,
    versions: {
      platform: "2.0.0",
      tsr: "1.9.0",
      obj: "1.12.2",
      gnd: "1.0.10",
    } as Record<string, string>,
    versionHistory: [] as Array<{ date: string; component: string; version: string; summary: string }>,
    queueDrawerOpen: false,
  }),
  actions: {
    toggleSidebar() {
      this.sidebarCollapsed = !this.sidebarCollapsed;
      try {
        localStorage.setItem(LS_COLLAPSED, this.sidebarCollapsed ? "1" : "0");
      } catch {}
    },
    setActiveModule(mod: "tsr" | "obj" | "gnd") {
      this.activeModule = mod;
      try {
        localStorage.setItem(LS_MODULE, mod);
      } catch {}
    },
    setObjLayout(layout: "split" | "cam_main" | "bev_full") {
      this.objLayout = layout;
      try {
        localStorage.setItem(LS_OBJ_LAYOUT, layout);
      } catch {}
    },
    rememberPath(item: Omit<RecentPathItem, "ts">) {
      if (!item.path.trim()) return;
      const clean = item.path.trim();
      const filtered = this.recentPaths.filter((x) => x.path !== clean);
      this.recentPaths = [{ ...item, path: clean, ts: Date.now() }, ...filtered].slice(0, 8);
      try {
        localStorage.setItem(LS_RECENT_PATHS, JSON.stringify(this.recentPaths));
      } catch {}
    },
    toast(message: string, kind: ToastItem["kind"] = "info", durationMs = 2800) {
      const id = nextToastId++;
      this.toasts.push({ id, message, kind });
      if (this.toasts.length > 4) this.toasts.shift();
      window.setTimeout(() => this.dismissToast(id), durationMs);
    },
    dismissToast(id: number) {
      const idx = this.toasts.findIndex((t) => t.id === id);
      if (idx >= 0) this.toasts.splice(idx, 1);
    },
    async copyText(text: string, label = "内容") {
      if (!text) return;
      try {
        await navigator.clipboard.writeText(text);
        this.toast(`已复制${label}`, "success", 2000);
      } catch {
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        document.body.removeChild(ta);
        this.toast(`已复制${label}`, "success", 2000);
      }
    },
    async fetchSysInfo() {
      if (document.hidden) return;
      try {
        const r = await fetch("/api/sysinfo", { cache: "no-store" });
        if (!r.ok) {
          this.serviceOk = false;
          return;
        }
        const d = await r.json();
        this.serviceOk = d.ok !== false;
        if (d.gpu) this.gpu = d.gpu;
        if (d.mem) this.mem = d.mem;
      } catch {
        this.serviceOk = false;
      }
    },
    async fetchVersions() {
      try {
        const r = await fetch("/api/platform/versions", { cache: "no-store" });
        if (!r.ok) return;
        const d = await r.json();
        if (d.versions) {
          this.versions = { ...this.versions, ...d.versions };
        }
        if (Array.isArray(d.changes)) {
          this.versionHistory = d.changes.slice(-30).reverse();
        }
      } catch {}
    },
  },
});

export function normalizeDisplayPath(raw: string): { normalized: string; converted: boolean } {
  const s = raw.trim().replace(/^"|"$/g, "");
  if (!s) return { normalized: "", converted: false };
  const slash = s.replace(/\\/g, "/");
  const driveMap: Record<string, string> = {
    v: "/mnt/done_data_new",
    w: "/mnt/Data_Platform",
    z: "/mnt/Data_Platform",
  };
  if (slash.length >= 2 && slash[1] === ":") {
    const d = slash[0].toLowerCase();
    if (driveMap[d]) {
      const rest = slash.slice(2).replace(/^\/+/, "");
      return { normalized: rest ? `${driveMap[d]}/${rest}` : driveMap[d], converted: true };
    }
  }
  if (slash.startsWith("//")) {
    const parts = slash.slice(2).split("/");
    if (parts.length >= 2) {
      const share = parts[1];
      const mapShare: Record<string, string> = {
        done_data_new: "/mnt/done_data_new",
        data_platform: "/mnt/Data_Platform",
        done_data: "/mnt/done_data",
        to_label: "/mnt/to_label",
        to_label_new: "/mnt/to_label_new",
      };
      const base = mapShare[share.toLowerCase()] || `/mnt/${share}`;
      const rest = parts.slice(2).join("/");
      return { normalized: rest ? `${base}/${rest}` : base, converted: true };
    }
  }
  return { normalized: s, converted: false };
}
