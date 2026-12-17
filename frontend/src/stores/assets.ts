import { defineStore } from "pinia";

export interface TsrCountry {
  country: string;
  count: number;
  class_count: number;
  classes: string[];
}

export interface TsrClassMeta {
  class: string;
  count: number;
  shape: string;
  color_type: string;
  source: string;
  lifecycle: string;
  verified?: boolean;
}

export interface ObjAssetItem {
  uid: string;
  path?: string;
  class?: string;
  lwh?: [number, number, number];
  display_name?: string;
  source?: string;
  license?: string;
  fixed_pose?: boolean;
  motion_group?: "dynamic" | "static";
  wheel_count?: number;
  pose_cycle?: boolean;
  lifecycle?: string;
}

export interface ObjAssetGroup {
  key: string;
  kind: string;
  motion_group: "dynamic" | "static";
  n: number;
  assets?: ObjAssetItem[];
  files?: string[];
}

export interface GndAssetItem {
  key: string;
  name?: string;
  label_zh?: string;
  color?: string;
  pattern?: string;
  thumb: string;
  supported_clip?: boolean;
}

const OBJ_GROUP_CN: Record<string, string> = {
  "CANON/car": "家用轿车 · 机动车",
  "CANON/suv": "SUV / 越野车",
  "CANON/van": "厢式货车 / 面包车",
  "CANON/truck": "重型卡车 / 货车",
  "CANON/bus": "公交 / 大巴车",
  "CANON/pickup": "皮卡车",
  "CANON/motorcycle": "摩托车",
  "CANON/bicycle": "自行车",
  "CANON/cyclist": "骑行者",
  "CANON/tricycle": "三轮车",
  "CANON/pedestrian": "行人",
  "CANON/forklift": "叉车 · 工程车",
  "CANON/wheelbarrow": "手推车",
  "OBS/cone": "交通锥桶",
  "OBS/traffic_cone": "交通锥桶",
  "OBS/barrier": "道路护栏 / 水马",
  "OBS/water_barrier": "水马护栏",
  "OBS/bollard": "防撞立柱",
  "OBS/drum": "防撞桶",
  "OBS/warning_triangle": "三角警示牌",
  "OBS/tire": "散落轮胎",
  "OBS/box": "散落纸箱 / 杂物",
};

const GND_KEY_CN: Record<string, { label: string; color: string; pattern: string; supported: boolean }> = {
  lane_solid_white: { label: "白色单实线", color: "白色", pattern: "实线", supported: true },
  lane_dashed_white: { label: "白色单虚线", color: "白色", pattern: "虚线", supported: true },
  lane_solid_yellow: { label: "黄色单实线", color: "黄色", pattern: "实线", supported: true },
  lane_dashed_yellow: { label: "黄色单虚线", color: "黄色", pattern: "虚线", supported: true },
  lane_double_yellow: { label: "双黄实线", color: "黄色", pattern: "双实线", supported: false },
  lane_double_white: { label: "双白实线", color: "白色", pattern: "双实线", supported: false },
  stop_line_white: { label: "白色停止线", color: "白色", pattern: "停止线", supported: false },
  crosswalk_white: { label: "人行横道斑马线", color: "白色", pattern: "斑马线", supported: false },
};

export function readableObjGroup(key: string): string {
  if (OBJ_GROUP_CN[key]) return OBJ_GROUP_CN[key];
  const clean = key.replace(/^(CANON|OBS)\//, "");
  return OBJ_GROUP_CN[`CANON/${clean}`] || OBJ_GROUP_CN[`OBS/${clean}`] || clean;
}

export function readableTsrCategory(cls: string): string {
  const s = cls.toLowerCase();
  if (s.includes("speed_limit") || s.includes("end_of_speed")) return "限速标牌";
  if (s.includes("prohibition") || s.includes("no_") || s.includes("stop")) return "禁令标牌";
  if (s.includes("warning") || s.includes("caution") || s.includes("danger") || s.includes("pedestrian")) return "警告标牌";
  if (s.includes("mandatory") || s.includes("turn") || s.includes("ahead") || s.includes("direction")) return "指示标牌";
  return "通用标牌";
}

let metaAbort: AbortController | null = null;

export const useAssetsStore = defineStore("assets", {
  state: () => ({
    tsrCountries: [] as TsrCountry[],
    tsrTotalAssets: 0,
    tsrLoadedAt: 0,
    tsrLoading: false,
    tsrMetaByCountry: {} as Record<string, TsrClassMeta[]>,
    tsrMetaLoading: false,

    objGroups: [] as ObjAssetGroup[],
    objFlatAssets: [] as ObjAssetItem[],
    objLoaded: false,
    objLoading: false,

    gndAssets: [] as GndAssetItem[],
    gndLoaded: false,
    gndLoading: false,

    quotaTemplates: [] as any[],
    quotaLoaded: false,
    error: "",
  }),
  actions: {
    async ensureTsrLibrary(force = false) {
      if (!force && this.tsrCountries.length && Date.now() - this.tsrLoadedAt < 300_000) {
        return this.tsrCountries;
      }
      if (this.tsrLoading) return this.tsrCountries;
      this.tsrLoading = true;
      this.error = "";
      try {
        const r = await fetch("/api/tsr/library");
        if (!r.ok) throw new Error(`TSR 素材库读取失败 (${r.status})`);
        const d = await r.json();
        this.tsrCountries = d.countries || [];
        this.tsrTotalAssets = d.total_assets || this.tsrCountries.reduce((s, c) => s + (c.count || 0), 0);
        this.tsrLoadedAt = Date.now();
      } catch (e) {
        this.error = String((e as Error).message || e);
      } finally {
        this.tsrLoading = false;
      }
      return this.tsrCountries;
    },

    async loadTsrCountryMeta(country: string, force = false) {
      const cc = country.trim().toUpperCase();
      if (!cc) return [];
      if (!force && this.tsrMetaByCountry[cc]) return this.tsrMetaByCountry[cc];
      if (metaAbort) metaAbort.abort();
      metaAbort = new AbortController();
      this.tsrMetaLoading = true;
      try {
        const r = await fetch(`/api/tsr/library_meta?country=${encodeURIComponent(cc)}`, {
          signal: metaAbort.signal,
        });
        if (r.ok) {
          const d = await r.json();
          const list = (d.classes || []) as TsrClassMeta[];
          this.tsrMetaByCountry[cc] = list;
          return list;
        }
      } catch (e: any) {
        if (e?.name === "AbortError") return [];
      } finally {
        this.tsrMetaLoading = false;
      }
      return [];
    },

    async ensureQuotaTemplates(force = false) {
      if (!force && this.quotaLoaded && this.quotaTemplates.length) return this.quotaTemplates;
      try {
        const r = await fetch("/api/tsr/quota_templates", { cache: "no-store" });
        if (r.ok) {
          const d = await r.json();
          this.quotaTemplates = d.templates || [];
          this.quotaLoaded = true;
        }
      } catch {}
      return this.quotaTemplates;
    },

    async ensureObjAssets(force = false) {
      if (!force && this.objLoaded) return this.objGroups;
      if (this.objLoading) return this.objGroups;
      this.objLoading = true;
      try {
        const [groupRes, flatRes, lcRes] = await Promise.all([
          fetch("/api/assets/list?module=obj"),
          fetch("/api/taskclip/assets").catch(() => null),
          fetch("/api/assets/lifecycle?module=obj").catch(() => null),
        ]);
        const lcRecords: Record<string, any> = lcRes && lcRes.ok ? ((await lcRes.json()).records || {}) : {};
        if (groupRes.ok) {
          const d = await groupRes.json();
          const groups = (d.assets?.obj || []) as ObjAssetGroup[];
          for (const g of groups) {
            if (!g.assets && Array.isArray(g.files)) {
              const cls = g.key.replace(/^OBS\//, "");
              g.assets = g.files.map((fn) => ({
                uid: fn.replace(/\.glb$/i, ""),
                class: cls,
                display_name: `${readableObjGroup(g.key)} · ${fn.replace(/\.glb$/i, "")}`,
                motion_group: g.motion_group,
                fixed_pose: true,
                lifecycle: lcRecords[`obj:${fn.replace(/\.glb$/i, "")}`]?.lifecycle || "unrated",
              }));
            } else if (g.assets) {
              for (const a of g.assets) {
                a.class = a.class || g.key.replace(/^(CANON|OBS)\//, "");
                a.lifecycle = lcRecords[`obj:${a.uid}`]?.lifecycle || "unrated";
              }
            }
          }
          this.objGroups = groups;
        }
        if (flatRes && flatRes.ok) {
          const fd = await flatRes.json();
          this.objFlatAssets = (fd.assets || []).map((a: any) => ({
            ...a,
            lifecycle: lcRecords[`obj:${a.uid}`]?.lifecycle || "unrated",
          }));
        } else {
          this.objFlatAssets = this.objGroups.flatMap((g) => g.assets || []);
        }
        this.objLoaded = true;
      } catch (e) {
        this.error = String((e as Error).message || e);
      } finally {
        this.objLoading = false;
      }
      return this.objGroups;
    },

    async ensureGndAssets(force = false) {
      if (!force && this.gndLoaded) return this.gndAssets;
      if (this.gndLoading) return this.gndAssets;
      this.gndLoading = true;
      try {
        const r = await fetch("/api/gnd/assets");
        if (r.ok) {
          const d = await r.json();
          const raw = (d.assets || []) as any[];
          this.gndAssets = raw.map((a) => {
            const preset = GND_KEY_CN[a.key];
            return {
              key: a.key,
              name: a.name || a.key,
              label_zh: preset?.label || a.label_zh || a.name || a.key,
              color: preset?.color || a.color || (String(a.key).includes("yellow") ? "黄色" : "白色"),
              pattern: preset?.pattern || (String(a.key).includes("dash") ? "虚线" : "实线"),
              thumb: a.thumb || `/api/gnd/asset_thumb?key=${encodeURIComponent(a.key)}&wear=0`,
              supported_clip: preset ? preset.supported : ["lane_solid_white", "lane_solid_yellow", "lane_dashed_white", "lane_dashed_yellow"].includes(a.key),
            };
          });
        }
        if (!this.gndAssets.length) {
          this.gndAssets = Object.entries(GND_KEY_CN).slice(0, 4).map(([key, info]) => ({
            key,
            name: key,
            label_zh: info.label,
            color: info.color,
            pattern: info.pattern,
            thumb: `/api/gnd/asset_thumb?key=${encodeURIComponent(key)}&wear=0`,
            supported_clip: info.supported,
          }));
        }
        this.gndLoaded = true;
      } catch (e) {
        this.error = String((e as Error).message || e);
      } finally {
        this.gndLoading = false;
      }
      return this.gndAssets;
    },
  },
});
