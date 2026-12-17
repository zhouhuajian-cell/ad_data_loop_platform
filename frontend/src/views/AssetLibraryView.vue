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
    <div v-if="activeTab !== 'tsr'" class="panel notice">
      {{ activeTab.toUpperCase() }} 素材库视图将在后续迭代迁移，当前请使用旧版素材库。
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
              <span>未评级</span>
              <span>待验证</span>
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
