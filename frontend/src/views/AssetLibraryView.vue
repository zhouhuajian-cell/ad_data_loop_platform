<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";

const countries = ref<any[]>([]);
const activeCountry = ref("");
const query = ref("");
const activeTab = ref<"tsr" | "obj" | "gnd">("tsr");
const loading = ref(true);
const error = ref("");
const metaClasses = ref<any[]>([]);
const shapeFilter = ref("ALL");
const sourceFilter = ref("ALL");
const objGroups = ref<any[]>([]);
const objLoading = ref(false);
const objLoaded = ref(false);
const objQuery = ref("");
const motionFilter = ref("ALL");
const selectedObjGroup = ref("");
const LIFECYCLE_LABEL: Record<string, string> = {
  unrated: "未评级", pending: "待处理", corrected: "已校正",
  verified: "已验证", production: "生产可用", disabled: "已停用",
};
const lifecycleOptions = ["unrated", "pending", "corrected", "verified", "production", "disabled"];

const currentCountry = computed(() =>
  countries.value.find((c) => c.country === activeCountry.value) || null
);
const classes = computed(() => {
  const list = metaClasses.value.length
    ? metaClasses.value
    : (currentCountry.value?.classes || []).map((c: string) => ({
        class: c, count: 0, shape: "unknown", color_type: "unknown",
        source: "platform", lifecycle: "unrated",
      }));
  const q = query.value.trim().toLowerCase();
  return list.filter((c: any) => {
    if (q && !String(c.class).toLowerCase().includes(q)) return false;
    if (shapeFilter.value !== "ALL" && c.shape !== shapeFilter.value) return false;
    if (sourceFilter.value !== "ALL" && c.source !== sourceFilter.value) return false;
    return true;
  });
});
const totalAssets = computed(() =>
  countries.value.reduce((sum, c) => sum + (c.count || 0), 0)
);
const objAssetCount = computed(() =>
  objGroups.value.reduce((sum, g) => sum + (g.n || 0), 0)
);
const filteredObjGroups = computed(() => {
  const q = objQuery.value.trim().toLowerCase();
  return objGroups.value.filter((g: any) => {
    if (motionFilter.value !== "ALL" && g.motion_group !== motionFilter.value) return false;
    if (!q) return true;
    if (String(g.key).toLowerCase().includes(q)) return true;
    return (g.assets || []).some((a: any) =>
      String(a.display_name || a.uid || "").toLowerCase().includes(q));
  });
});
const selectedGroupAssets = computed(() => {
  const g = objGroups.value.find((x: any) => x.key === selectedObjGroup.value);
  return g?.assets || [];
});

onMounted(async () => {
  try {
    const r = await fetch("/api/tsr/library", { cache: "no-store" });
    if (!r.ok) throw new Error("素材库不可读取");
    const d = await r.json();
    countries.value = d.countries || [];
    activeCountry.value = countries.value.find((c: any) => c.country === "FI")?.country
      || countries.value[0]?.country || "";
  } catch (e) {
    error.value = String((e as Error).message || e);
  } finally {
    loading.value = false;
  }
});

async function loadMeta() {
  if (!activeCountry.value) return;
  metaClasses.value = [];
  try {
    const r = await fetch(`/api/tsr/library_meta?country=${encodeURIComponent(activeCountry.value)}`, { cache: "no-store" });
    if (r.ok) metaClasses.value = (await r.json()).classes || [];
  } catch (_) {}
}

async function loadObjAssets() {
  if (objLoaded.value || objLoading.value) return;
  objLoading.value = true;
  try {
    const r = await fetch("/api/assets/list?module=obj", { cache: "no-store" });
    const d = await r.json();
    objGroups.value = (d.assets?.obj) || [];
    objLoaded.value = true;
    if (objGroups.value.length) selectedObjGroup.value = objGroups.value[0].key;
  } catch (e) {
    error.value = String((e as Error).message || e);
  } finally {
    objLoading.value = false;
  }
}

async function onLifecycleChange(item: any, ev: Event) {
  const value = String((ev.target as HTMLSelectElement).value);
  if (!value) return;
  try {
    const r = await fetch("/api/assets/lifecycle", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        module: "tsr", country: activeCountry.value, class: item.class,
        lifecycle: value, verified: value === "verified" || value === "production",
      }),
    });
    const d = await r.json();
    if (r.ok && d.ok) {
      item.lifecycle = d.record.lifecycle;
      item.verified = d.record.verified;
    }
  } catch (_) {}
}

watch(activeTab, (tab) => {
  if (tab === "obj") loadObjAssets();
});

watch(activeCountry, () => {
  shapeFilter.value = "ALL";
  sourceFilter.value = "ALL";
  loadMeta();
});
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1>素材库</h1>
        <p class="sub">1.22.0 迁移试点 · 当前开放 TSR 素材浏览；OBJ / GND 能力与筛选后续接入</p>
      </div>
      <a class="btn ghost" href="/legacy/">旧版素材库</a>
    </div>
    <div class="tabs module-tabs">
      <button :class="{ active: activeTab === 'tsr' }" @click="activeTab = 'tsr'">交通标牌 TSR</button>
      <button :class="{ active: activeTab === 'obj' }" @click="activeTab = 'obj'">目标障碍物 OBJ</button>
      <button :class="{ active: activeTab === 'gnd' }" @click="activeTab = 'gnd'">道路标线 GND</button>
    </div>
    <div v-if="activeTab === 'gnd'" class="panel notice">
      GND 素材库视图将在后续迭代迁移，当前请使用旧版素材库。
    </div>
    <div v-else-if="activeTab === 'obj'">
      <div v-if="objLoading" class="panel muted">加载 OBJ 素材中…</div>
      <template v-else>
        <div class="stat-row">
          <div class="stat-card"><span>素材组</span><b>{{ objGroups.length }}</b></div>
          <div class="stat-card blue"><span>OBJ 素材文件</span><b>{{ objAssetCount }}</b></div>
          <div class="stat-card green"><span>动态素材组</span><b>{{ objGroups.filter(g => g.motion_group === 'dynamic').length }}</b></div>
          <div class="stat-card"><span>静态素材组</span><b>{{ objGroups.filter(g => g.motion_group === 'static').length }}</b></div>
        </div>
        <div class="filters">
          <div class="tabs">
            <button :class="{ active: motionFilter === 'ALL' }" @click="motionFilter = 'ALL'">全部</button>
            <button :class="{ active: motionFilter === 'dynamic' }" @click="motionFilter = 'dynamic'">动态</button>
            <button :class="{ active: motionFilter === 'static' }" @click="motionFilter = 'static'">静态</button>
          </div>
          <div class="filter-right">
            <input v-model="objQuery" placeholder="搜索类别 / 素材名…" />
          </div>
        </div>
        <div class="obj-layout">
          <div class="obj-groups">
            <button v-for="g in filteredObjGroups" :key="g.key" class="obj-group"
                    :class="{ active: selectedObjGroup === g.key }" @click="selectedObjGroup = g.key">
              <strong>{{ g.key }}</strong>
              <span class="muted">{{ g.motion_group === 'dynamic' ? '动态' : '静态' }} · {{ g.n }} 个</span>
              <span class="obj-badges">
                <i v-if="g.motion_group === 'dynamic'">可运动</i>
                <i v-else>固定世界坐标</i>
              </span>
            </button>
          </div>
          <div class="obj-assets">
            <div v-if="!selectedGroupAssets.length" class="panel muted">请选择左侧素材组</div>
            <div v-else class="obj-asset-grid">
              <article v-for="a in selectedGroupAssets" :key="a.uid" class="asset-card">
                <div class="asset-thumb">
                  <img :src="`/api/obj/asset_thumb?uid=${encodeURIComponent(a.uid)}`" loading="lazy" :alt="a.uid" />
                </div>
                <div class="asset-body">
                  <strong :title="a.display_name || a.uid">{{ a.display_name || a.uid }}</strong>
                  <span class="muted">{{ selectedObjGroup }} · {{ a.motion_group || '—' }}</span>
                  <span class="muted" v-if="a.lwh">尺寸 {{ a.lwh.map((v: number) => Number(v).toFixed(2)).join(' × ') }} m</span>
                  <div class="asset-tags">
                    <span v-if="a.fixed_pose">固定姿态</span>
                    <span v-if="a.wheel_count">轮组 {{ a.wheel_count }}</span>
                    <span v-if="a.pose_cycle">步态循环</span>
                    <span v-if="!a.fixed_pose && !a.wheel_count && !a.pose_cycle">仅位移</span>
                    <span>未评级</span>
                  </div>
                </div>
              </article>
            </div>
          </div>
        </div>
      </template>
    </div>
    <div v-else-if="loading" class="panel muted">加载素材库中…</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <template v-else>
      <div class="stat-row">
        <div class="stat-card"><span>国家 / 地区</span><b>{{ countries.length }}</b></div>
        <div class="stat-card blue"><span>TSR 素材总数</span><b>{{ totalAssets }}</b></div>
        <div class="stat-card green"><span>当前国家类别</span><b>{{ currentCountry?.class_count || 0 }}</b></div>
        <div class="stat-card"><span>当前国家素材</span><b>{{ currentCountry?.count || 0 }}</b></div>
      </div>
      <div class="filters">
        <div class="tabs country-tabs">
          <button v-for="c in countries" :key="c.country" :class="{ active: activeCountry === c.country }"
                  @click="activeCountry = c.country; query = ''">
            {{ c.country }} <small>{{ c.count }}</small>
          </button>
        </div>
        <div class="filter-right">
          <input v-model="query" placeholder="搜索素材类别…" />
          <select v-model="shapeFilter" class="state-filter">
            <option value="ALL">全部形状</option>
            <option value="circle">圆形</option>
            <option value="triangle">三角形</option>
            <option value="rect">矩形</option>
            <option value="square">方形</option>
            <option value="octagon">八角形</option>
          </select>
          <select v-model="sourceFilter" class="state-filter">
            <option value="ALL">全部来源</option>
            <option value="share_alpha">share alpha 导入</option>
            <option value="platform">平台素材库</option>
          </select>
        </div>
      </div>
      <div class="asset-grid">
        <article v-for="item in classes" :key="item.class" class="asset-card">
          <div class="asset-thumb">
            <img :src="`/api/tsr/library/thumb?country=${encodeURIComponent(activeCountry)}&class=${encodeURIComponent(item.class)}`"
                 loading="lazy" :alt="item.class" />
          </div>
          <div class="asset-body">
            <strong :title="item.class">{{ item.class }}</strong>
            <span class="muted">{{ activeCountry }} · 交通标牌<template v-if="item.count"> · {{ item.count }} 个文件</template></span>
            <div class="asset-tags">
              <select class="lifecycle-select" :value="item.lifecycle" title="修改生命周期会写入生产记录"
                      @change="onLifecycleChange(item, $event)">
                <option v-for="opt in lifecycleOptions" :key="opt" :value="opt">{{ LIFECYCLE_LABEL[opt] }}</option>
              </select>
              <span>{{ item.verified ? "已验证" : "待验证" }}</span>
              <span v-if="item.shape && item.shape !== 'unknown'">{{ item.shape }}</span>
              <span v-if="item.source">{{ item.source === 'share_alpha' ? 'share alpha' : '平台库' }}</span>
            </div>
            <div class="asset-actions">
              <a class="link-btn" href="/legacy/">旧版使用</a>
              <span class="muted">生命周期待接入</span>
            </div>
          </div>
        </article>
        <div v-if="!classes.length" class="panel muted">没有匹配的素材类别</div>
      </div>
    </template>
  </div>
</template>
