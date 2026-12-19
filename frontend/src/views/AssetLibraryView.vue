<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import {
  readableObjGroup,
  readableTsrCategory,
  useAssetsStore,
  type ObjAssetItem,
} from "../stores/assets";
import { useUiStore } from "../stores/ui";
import SafeThumb from "../components/SafeThumb.vue";
import SvgIcon from "../components/SvgIcon.vue";

const router = useRouter();
const assetsStore = useAssetsStore();
const ui = useUiStore();

const activeTab = ref<"tsr" | "obj" | "gnd">("tsr");

// TSR filters & pagination (36/page prevents main-thread DOM freeze!)
const activeCountry = ref("FI");
const tsrQuery = ref("");
const shapeFilter = ref("ALL");
const catFilter = ref("ALL");
const lifecycleFilter = ref("ALL");
const tsrPage = ref(1);
const PAGE_SIZE = 36;

// OBJ filters & pagination
const selectedObjGroup = ref("ALL");
const motionFilter = ref<"ALL" | "dynamic" | "static">("ALL");
const capFilter = ref<"ALL" | "wheel" | "gait" | "fixed">("ALL");
const objQuery = ref("");
const objPage = ref(1);

// GND filters
const gndColorFilter = ref("ALL");
const gndPatternFilter = ref("ALL");

const openCardMenu = ref("");
const assetDist = ref<any>(null);
onMounted(async () => {
  try {
    const r = await fetch("/api/assets/distribution", { cache: "no-store" });
    if (r.ok) assetDist.value = await r.json();
  } catch {}
});

const LIFECYCLE_LABEL: Record<string, string> = {
  unrated: "未评级",
  pending: "待处理",
  corrected: "已校正",
  verified: "已验证",
  production: "生产可用",
  disabled: "已停用",
};
const lifecycleOptions = ["unrated", "pending", "corrected", "verified", "production", "disabled"];

const SHAPE_LABEL: Record<string, string> = {
  circle: "圆形",
  triangle: "三角形",
  rect: "矩形",
  square: "方形",
  octagon: "八角形",
  diamond: "菱形",
  hexagon: "六角形",
};

const topCountries = computed(() => {
  const preferred = ["FI", "CN", "TH", "RU", "DE", "FR", "US", "SE"];
  const map = new Map(assetsStore.tsrCountries.map((c) => [c.country, c]));
  const pinned = preferred.map((k) => map.get(k)).filter(Boolean) as typeof assetsStore.tsrCountries;
  if (pinned.length >= 6) return pinned;
  return assetsStore.tsrCountries.slice(0, 8);
});

const currentCountryObj = computed(
  () => assetsStore.tsrCountries.find((c) => c.country === activeCountry.value) || null
);

const tsrRawClasses = computed(() => {
  const cc = activeCountry.value;
  const meta = assetsStore.tsrMetaByCountry[cc];
  if (meta && meta.length) return meta;
  return (currentCountryObj.value?.classes || []).map((c) => ({
    class: c,
    count: 1,
    shape: "unknown",
    color_type: "unknown",
    source: "platform",
    lifecycle: "unrated",
    verified: false,
  }));
});

const filteredTsr = computed(() => {
  const q = tsrQuery.value.trim().toLowerCase();
  return tsrRawClasses.value.filter((c) => {
    if (q && !c.class.toLowerCase().includes(q)) return false;
    if (shapeFilter.value !== "ALL" && c.shape !== shapeFilter.value) return false;
    if (catFilter.value !== "ALL" && readableTsrCategory(c.class) !== catFilter.value) return false;
    if (lifecycleFilter.value !== "ALL" && (c.lifecycle || "unrated") !== lifecycleFilter.value) return false;
    return true;
  });
});

const tsrPageCount = computed(() => Math.max(1, Math.ceil(filteredTsr.value.length / PAGE_SIZE)));
const pagedTsr = computed(() => {
  const start = (tsrPage.value - 1) * PAGE_SIZE;
  return filteredTsr.value.slice(start, start + PAGE_SIZE);
});

watch([activeCountry, tsrQuery, shapeFilter, catFilter, lifecycleFilter], () => {
  tsrPage.value = 1;
});

function objThumb(a: any) {
  const cls = a.class || String(a.groupKey || "").split("/").pop() || "car";
  const key = String(a.uid || "").startsWith("OBS/") ? a.uid : `CANON/${cls}`;
  return `/api/assets/image?module=obj&kind=canon3d&key=${encodeURIComponent(key)}&file=${encodeURIComponent(String(a.uid || "") + ".glb")}`;
}

// OBJ computed
const filteredObjGroups = computed(() =>
  assetsStore.objGroups.filter((g) =>
    motionFilter.value === "ALL" ? true : g.motion_group === motionFilter.value
  )
);

const filteredObjAssets = computed(() => {
  const q = objQuery.value.trim().toLowerCase();
  const list: Array<ObjAssetItem & { groupKey: string; groupLabel: string }> = [];
  for (const g of filteredObjGroups.value) {
    if (selectedObjGroup.value !== "ALL" && g.key !== selectedObjGroup.value) continue;
    for (const a of g.assets || []) {
      if (capFilter.value === "wheel" && !(a.wheel_count && a.wheel_count > 0)) continue;
      if (capFilter.value === "gait" && !a.pose_cycle) continue;
      if (capFilter.value === "fixed" && !a.fixed_pose) continue;
      const gLabel = readableObjGroup(g.key);
      if (q && !`${a.display_name || ""} ${a.uid} ${gLabel} ${g.key}`.toLowerCase().includes(q)) continue;
      list.push({ ...a, groupKey: g.key, groupLabel: gLabel });
    }
  }
  return list;
});

const objPageCount = computed(() => Math.max(1, Math.ceil(filteredObjAssets.value.length / PAGE_SIZE)));
const pagedObj = computed(() => {
  const start = (objPage.value - 1) * PAGE_SIZE;
  return filteredObjAssets.value.slice(start, start + PAGE_SIZE);
});

watch([selectedObjGroup, motionFilter, capFilter, objQuery], () => {
  objPage.value = 1;
});

// GND computed
const filteredGnd = computed(() =>
  assetsStore.gndAssets.filter((m) => {
    if (gndColorFilter.value !== "ALL" && m.color !== gndColorFilter.value) return false;
    if (gndPatternFilter.value !== "ALL" && m.pattern !== gndPatternFilter.value) return false;
    return true;
  })
);

async function updateTsrLifecycle(item: any, lifecycle: string) {
  openCardMenu.value = "";
  try {
    const r = await fetch("/api/assets/lifecycle", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        module: "tsr",
        country: activeCountry.value,
        class: item.class,
        lifecycle,
        verified: lifecycle === "verified" || lifecycle === "production",
      }),
    });
    const d = await r.json();
    if (r.ok && d.ok) {
      item.lifecycle = d.record.lifecycle;
      item.verified = d.record.verified;
      ui.toast(`已更新为「${LIFECYCLE_LABEL[lifecycle]}」`, "success");
    }
  } catch (e) {
    ui.toast(String(e), "error");
  }
}

async function updateObjLifecycle(item: ObjAssetItem, lifecycle: string) {
  openCardMenu.value = "";
  try {
    const r = await fetch("/api/assets/lifecycle", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        module: "obj",
        uid: item.uid,
        lifecycle,
        verified: lifecycle === "verified" || lifecycle === "production",
      }),
    });
    const d = await r.json();
    if (r.ok && d.ok) {
      item.lifecycle = d.record.lifecycle;
      ui.toast(`素材生命周期已设为「${LIFECYCLE_LABEL[lifecycle]}」`, "success");
    }
  } catch (e) {
    ui.toast(String(e), "error");
  }
}

watch(activeTab, async (tab) => {
  if (tab === "obj") await assetsStore.ensureObjAssets();
    else if (tab === "gnd") await assetsStore.ensureGndAssets(true);
});

watch(activeCountry, (cc) => {
  if (cc) assetsStore.loadTsrCountryMeta(cc);
});

function closeMenus() {
  openCardMenu.value = "";
}

onMounted(async () => {
  window.addEventListener("click", closeMenus);
  await assetsStore.ensureTsrLibrary();
  if (assetsStore.tsrCountries.length) {
    const hasFi = assetsStore.tsrCountries.some((c) => c.country === "FI");
    activeCountry.value = hasFi ? "FI" : assetsStore.tsrCountries[0].country;
    assetsStore.loadTsrCountryMeta(activeCountry.value);
  }
});

onUnmounted(() => {
  window.removeEventListener("click", closeMenus);
});
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div style="display:flex;align-items:center;gap:12px">
        <h1>素材管理</h1>
        <div class="tabs">
          <router-link class="btn secondary" aria-current="page" to="/library">素材库</router-link>
          <router-link class="btn secondary" to="/studio">素材工坊</router-link>
        </div>
      </div>

    </div>

    <div class="module-bar">
      <div class="tabs">
        <button type="button" :class="{ active: activeTab === 'tsr' }" @click="activeTab = 'tsr'">
          交通标牌 TSR
        </button>
        <button type="button" :class="{ active: activeTab === 'obj' }" @click="activeTab = 'obj'">
          目标障碍物 OBJ
        </button>
        <button type="button" :class="{ active: activeTab === 'gnd' }" @click="activeTab = 'gnd'">
          道路标线 GND
        </button>
      </div>
    </div>

    <section v-if="assetDist?.ok" class="panel" style="margin-bottom: 12px">
      <div class="panel-head-row"><h2 style="margin:0">资产分布</h2><span class="muted" style="font-size:11px">按当前库数据实时统计</span></div>
      <div v-if="activeTab === 'tsr'" style="display:flex;gap:8px;flex-wrap:wrap;font-size:12px">
        <span class="badge info">TSR {{ assetDist.tsr.total }} 个素材</span>
        <span v-for="(n, k) in assetDist.tsr.shapes" :key="'sh'+k" class="tag-pill">{{ SHAPE_LABEL[k] || k }} {{ n }}</span>
        <span v-for="(n, k) in assetDist.tsr.countries" :key="'cc'+k" v-show="Number(n) >= 50" class="tag-pill">{{ k }} {{ n }}</span>
        <span v-for="(n, k) in assetDist.lifecycle" :key="'lc'+k" class="tag-pill">{{ LIFECYCLE_LABEL[k] || k }} {{ n }}</span>
      </div>
      <div v-else-if="activeTab === 'obj'" style="display:flex;gap:8px;flex-wrap:wrap;font-size:12px">
        <span class="badge info">OBJ {{ assetDist.obj.total }} 个模型</span>
        <span v-for="(n, k) in assetDist.obj.motion" :key="'m'+k" class="tag-pill">{{ k === 'static' ? '静态' : '动态' }} {{ n }}</span>
        <span class="tag-pill">轮转 {{ assetDist.obj.wheel }}</span>
        <span class="tag-pill">步态 {{ assetDist.obj.gait }}</span>
        <span v-for="(n, k) in assetDist.obj.classes" :key="'cls'+k" class="tag-pill">{{ k }} {{ n }}</span>
      </div>
      <div v-else style="display:flex;gap:8px;flex-wrap:wrap;font-size:12px">
        <span class="badge info">GND {{ assetDist.gnd.total }} 个标线素材</span>
      </div>
    </section>

    <!-- ==================== TSR 素材库 (§10.2 / §10.3) ==================== -->
    <template v-if="activeTab === 'tsr'">
      <div class="stat-row">
        <div class="stat-card">
          <span>覆盖国家 / 地区</span>
          <b>{{ assetsStore.tsrCountries.length }}</b>
        </div>
        <div class="stat-card blue">
          <span>全球标牌文件总数</span>
          <b>{{ assetsStore.tsrTotalAssets.toLocaleString() }}</b>
        </div>
        <div class="stat-card green">
          <span>{{ activeCountry }} 标牌类别数</span>
          <b>{{ currentCountryObj?.class_count || tsrRawClasses.length }}</b>
        </div>
        <div class="stat-card">
          <span>当前筛选命中</span>
          <b>{{ filteredTsr.length }}</b>
        </div>
      </div>

      <div class="filters">
        <div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap">
          <div class="tabs">
            <button
              v-for="c in topCountries"
              :key="c.country"
              type="button"
              :class="{ active: activeCountry === c.country }"
              @click="activeCountry = c.country"
            >
              {{ c.country }} <small>{{ c.class_count }}</small>
            </button>
          </div>
          <select v-model="activeCountry" title="切换全部国家/地区">
            <option v-for="c in assetsStore.tsrCountries" :key="c.country" :value="c.country">
              {{ c.country }} ({{ c.class_count }} 类 / {{ c.count }} 张)
            </option>
          </select>
        </div>

        <div class="filter-right">
          <select v-model="catFilter">
            <option value="ALL">全部功能分类</option>
            <option value="限速标牌">限速标牌</option>
            <option value="禁令标牌">禁令标牌</option>
            <option value="警告标牌">警告标牌</option>
            <option value="指示标牌">指示标牌</option>
            <option value="通用标牌">通用标牌</option>
          </select>

          <select v-model="shapeFilter">
            <option value="ALL">全部几何形状</option>
            <option value="circle">圆形</option>
            <option value="triangle">三角形</option>
            <option value="rect">矩形</option>
            <option value="square">方形</option>
            <option value="octagon">八角形</option>
          </select>

          <select v-model="lifecycleFilter">
            <option value="ALL">全部质量分级</option>
            <option v-for="lc in lifecycleOptions" :key="lc" :value="lc">{{ LIFECYCLE_LABEL[lc] }}</option>
          </select>

          <div class="search-box">
            <SvgIcon name="search" :size="14" />
            <input v-model="tsrQuery" placeholder="搜索标牌类别名…" />
          </div>
        </div>
      </div>

      <div v-if="assetsStore.tsrLoading && !pagedTsr.length" class="panel muted">正在加载素材索引…</div>

      <div v-else class="asset-grid">
        <article v-for="item in pagedTsr" :key="item.class" class="asset-card">
          <div class="asset-thumb">
            <SafeThumb
              :src="`/api/tsr/library/thumb?country=${encodeURIComponent(activeCountry)}&class=${encodeURIComponent(item.class)}`"
              :label="item.class"
            />
          </div>
          <div class="asset-body">
            <strong :title="item.class">{{ item.class }}</strong>
            <span class="muted">
              {{ activeCountry }} · {{ readableTsrCategory(item.class) }}
              <template v-if="item.count"> · {{ item.count }} 变体</template>
            </span>

            <div class="asset-tags">
              <span
                class="tag-pill"
                :class="{ verified: item.lifecycle === 'verified' || item.lifecycle === 'production' }"
              >
                {{ LIFECYCLE_LABEL[item.lifecycle || "unrated"] }}
              </span>
              <span v-if="item.shape && item.shape !== 'unknown'" class="tag-pill">
                {{ SHAPE_LABEL[item.shape] || item.shape }}
              </span>
            </div>

            <div class="asset-foot">
              <button
                type="button"
                class="btn sm secondary"
                @click="router.push(`/workbench?module=tsr&country=${encodeURIComponent(activeCountry)}&pin=${encodeURIComponent(item.class)}`)"
              >
                使用素材
              </button>

              <div style="position: relative" @click.stop>
                <button
                  type="button"
                  class="icon-btn"
                  title="生命周期评级与更多操作"
                  @click="openCardMenu = openCardMenu === item.class ? '' : item.class"
                >
                  <SvgIcon name="more" :size="15" />
                </button>
                <div v-if="openCardMenu === item.class" class="dropdown-menu" style="bottom: 34px; top: auto">
                  <button
                    v-for="lc in lifecycleOptions"
                    :key="lc"
                    type="button"
                    @click="updateTsrLifecycle(item, lc)"
                  >
                    设为：{{ LIFECYCLE_LABEL[lc] }}
                  </button>
                  <div class="menu-sep" />
                  <button type="button" @click="ui.copyText(item.class, '标牌类别'); openCardMenu = ''">
                    复制类别标识
                  </button>
                </div>
              </div>
            </div>
          </div>
        </article>
      </div>

      <div class="pager">
        <span>
          当前国家共 <b>{{ filteredTsr.length }}</b> 类匹配 · 第 {{ tsrPage }} / {{ tsrPageCount }} 页（分页渲染保障零卡顿）
        </span>
        <div class="pager-btns">
          <button type="button" class="btn sm ghost" :disabled="tsrPage <= 1" @click="tsrPage--">上一页</button>
          <button type="button" class="btn sm ghost" :disabled="tsrPage >= tsrPageCount" @click="tsrPage++">下一页</button>
        </div>
      </div>
    </template>

    <!-- ==================== OBJ 三维模型库 (§10.1 / §10.2) ==================== -->
    <template v-else-if="activeTab === 'obj'">
      <div class="stat-row">
        <div class="stat-card">
          <span>三维类别分组</span>
          <b>{{ assetsStore.objGroups.length }}</b>
        </div>
        <div class="stat-card blue">
          <span>筛选命中模型</span>
          <b>{{ filteredObjAssets.length }}</b>
        </div>
        <div class="stat-card green">
          <span>动态目标组</span>
          <b>{{ assetsStore.objGroups.filter((g) => g.motion_group === "dynamic").length }}</b>
        </div>
        <div class="stat-card">
          <span>静态障碍物组</span>
          <b>{{ assetsStore.objGroups.filter((g) => g.motion_group === "static").length }}</b>
        </div>
      </div>

      <div class="filters">
        <div style="display: flex; gap: 8px; flex-wrap: wrap">
          <div class="tabs">
            <button type="button" :class="{ active: motionFilter === 'ALL' }" @click="motionFilter = 'ALL'">
              全部类型
            </button>
            <button type="button" :class="{ active: motionFilter === 'dynamic' }" @click="motionFilter = 'dynamic'">
              动态目标
            </button>
            <button type="button" :class="{ active: motionFilter === 'static' }" @click="motionFilter = 'static'">
              静态障碍物
            </button>
          </div>

          <select v-model="selectedObjGroup">
            <option value="ALL">全部障碍物类别</option>
            <option v-for="g in filteredObjGroups" :key="g.key" :value="g.key">
              {{ readableObjGroup(g.key) }} ({{ g.n }})
            </option>
          </select>
        </div>

        <div class="filter-right">
          <select v-model="capFilter">
            <option value="ALL">全部运动能力</option>
            <option value="wheel">支持车轮转动</option>
            <option value="gait">支持骨骼步态</option>
            <option value="fixed">真人扫描固定姿态</option>
          </select>

          <div class="search-box">
            <SvgIcon name="search" :size="14" />
            <input v-model="objQuery" placeholder="搜索模型名称 / UID…" />
          </div>
        </div>
      </div>

      <div v-if="assetsStore.objLoading" class="panel muted">正在加载三维模型库…</div>

      <div v-else class="asset-grid">
        <article v-for="a in pagedObj" :key="a.uid" class="asset-card">
          <div class="asset-thumb">
            <SafeThumb :src="objThumb(a)" :label="a.display_name || a.uid" />
          </div>
          <div class="asset-body">
            <strong :title="a.display_name || a.uid">{{ a.display_name || a.groupLabel }}</strong>
            <span class="muted">
              {{ a.groupLabel }} · {{ a.motion_group === "static" ? "静态固定" : "动态障碍物" }}
            </span>
            <span v-if="a.lwh" class="mono muted" style="font-size: 11px">
              {{ a.lwh.map((v) => Number(v).toFixed(2)).join(" × ") }} m
            </span>

            <div class="asset-tags">
              <span v-if="a.wheel_count" class="tag-pill verified">轮组可转 ({{ a.wheel_count }})</span>
              <span v-if="a.pose_cycle" class="tag-pill verified">支持步态</span>
              <span v-if="a.fixed_pose" class="tag-pill">固定姿态</span>
              <span v-if="a.motion_group === 'static'" class="tag-pill">世界坐标固定</span>
              <span class="tag-pill">{{ LIFECYCLE_LABEL[a.lifecycle || "unrated"] }}</span>
            </div>

            <div class="asset-foot">
              <button
                type="button"
                class="btn sm secondary"
                @click="router.push(`/workbench?module=obj&uid=${encodeURIComponent(a.uid)}`)"
              >
                使用素材
              </button>

              <div style="position: relative" @click.stop>
                <button
                  type="button"
                  class="icon-btn"
                  title="管理操作"
                  @click="openCardMenu = openCardMenu === a.uid ? '' : a.uid"
                >
                  <SvgIcon name="more" :size="15" />
                </button>
                <div v-if="openCardMenu === a.uid" class="dropdown-menu" style="bottom: 34px; top: auto">
                  <router-link :to="`/studio?uid=${encodeURIComponent(a.uid)}`">在素材工坊中校正</router-link>
                  <div class="menu-sep" />
                  <button
                    v-for="lc in ['corrected', 'verified', 'production', 'disabled']"
                    :key="lc"
                    type="button"
                    @click="updateObjLifecycle(a, lc)"
                  >
                    设为：{{ LIFECYCLE_LABEL[lc] }}
                  </button>
                  <div class="menu-sep" />
                  <button type="button" @click="ui.copyText(a.uid, '模型 UID'); openCardMenu = ''">
                    复制 UID ({{ a.uid.slice(0, 10) }})
                  </button>
                </div>
              </div>
            </div>
          </div>
        </article>
      </div>

      <div class="pager">
        <span>共 <b>{{ filteredObjAssets.length }}</b> 个三维模型 · 第 {{ objPage }} / {{ objPageCount }} 页</span>
        <div class="pager-btns">
          <button type="button" class="btn sm ghost" :disabled="objPage <= 1" @click="objPage--">上一页</button>
          <button type="button" class="btn sm ghost" :disabled="objPage >= objPageCount" @click="objPage++">下一页</button>
        </div>
      </div>
    </template>

    <!-- ==================== GND 道路标线库 (§10.2) ==================== -->
    <template v-else>
      <div class="filters">
        <div class="tabs">
          <button type="button" :class="{ active: gndColorFilter === 'ALL' }" @click="gndColorFilter = 'ALL'">
            全部颜色
          </button>
          <button type="button" :class="{ active: gndColorFilter === '白色' }" @click="gndColorFilter = '白色'">
            白色标线
          </button>
          <button type="button" :class="{ active: gndColorFilter === '黄色' }" @click="gndColorFilter = '黄色'">
            黄色标线
          </button>
        </div>

        <div class="filter-right">
          <select v-model="gndPatternFilter">
            <option value="ALL">全部线型</option>
            <option value="实线">实线</option>
            <option value="虚线">虚线</option>
          </select>
        </div>
      </div>

      <div class="asset-grid">
        <article v-for="m in filteredGnd" :key="m.key" class="asset-card">
          <div class="asset-thumb">
            <SafeThumb :src="m.thumb" :label="m.label_zh" />
          </div>
          <div class="asset-body">
            <strong>{{ m.label_zh }}</strong>
            <span class="mono muted">{{ m.key }}</span>
            <div class="asset-tags">
              <span class="tag-pill">{{ m.color }}</span>
              <span class="tag-pill">{{ m.pattern }}</span>
              <span class="tag-pill" :class="{ verified: m.supported_clip }">
                {{ m.supported_clip ? "生产可用" : "规划中" }}
              </span>
            </div>
            <div class="asset-foot">
              <button
                type="button"
                class="btn sm secondary"
                :disabled="!m.supported_clip"
                @click="router.push(`/workbench?module=gnd&mat=${encodeURIComponent(m.key)}`)"
              >
                使用素材
              </button>
            </div>
          </div>
        </article>
      </div>
    </template>
  </div>
</template>
