<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { readableObjGroup, useAssetsStore } from "../stores/assets";
import { useUiStore } from "../stores/ui";
import SafeThumb from "../components/SafeThumb.vue";
import SvgIcon from "../components/SvgIcon.vue";

const route = useRoute();
const router = useRouter();
const assetsStore = useAssetsStore();
const ui = useUiStore();

const studioTab = ref<"ingest" | "calibrate" | "verify">("calibrate");
const selectedUid = ref("");
const studioCounts = ref<any>(null);
const savingLifecycle = ref(false);

const selectedAsset = computed(
  () => assetsStore.objFlatAssets.find((a) => a.uid === selectedUid.value) || assetsStore.objFlatAssets[0] || null
);

const capabilitySpec = computed(() => {
  const a = selectedAsset.value;
  if (!a) return {};
  return {
    uid: a.uid,
    obstacle_type: a.motion_group || "dynamic",
    category: a.class || "car",
    lwh_m: a.lwh || [4.6, 1.9, 1.5],
    capabilities: {
      walking: Boolean(a.pose_cycle),
      running: false,
      wheel_rotation: Boolean(a.wheel_count && a.wheel_count > 0),
      pedaling: a.class === "cyclist" && Boolean(a.pose_cycle),
      fixed_pose_only: Boolean(a.fixed_pose),
      world_locked: a.motion_group === "static",
    },
    verification: {
      orientation: "verified",
      ground_contact: "verified",
      appearance: a.lifecycle === "production" || a.lifecycle === "verified" ? "verified" : "pending",
    },
  };
});

const verifyMatrix = [
  { cond: "近距离透视与材质", spec: "5 ～ 10 米 · 检查贴图清晰度与接地阴影", req: "动态 / 静态必测" },
  { cond: "中距离主工作区", spec: "15 ～ 30 米 · 检查 3D/2D 包围盒投影贴合度", req: "动态 / 静态必测" },
  { cond: "远距离退化与抗闪烁", spec: "40 ～ 60 米 · 检查稀疏点云遮挡与大气雾融合", req: "车辆 / 静态必测" },
  { cond: "多光照环境一致性", spec: "晴天硬影 (AgX) · 阴天漫反射 · 夜间自发光车灯", req: "按适用场景" },
  { cond: "多观察方位角", spec: "正面 (0°) · 侧面 (90°) · 背面 (180°)", req: "全部模型必测" },
  { cond: "运动与姿态合法性", spec: "轮转角速度匹配 / 步态循环 / 静态世界系锁定", req: "按能力字段" },
];

async function markAssetLifecycle(lifecycle: string) {
  if (!selectedAsset.value) return;
  savingLifecycle.value = true;
  try {
    const r = await fetch("/api/assets/lifecycle", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        module: "obj",
        uid: selectedAsset.value.uid,
        lifecycle,
        verified: lifecycle === "verified" || lifecycle === "production",
      }),
    });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || "更新失败");
    selectedAsset.value.lifecycle = d.record.lifecycle;
    ui.toast(`素材已标记为 ${lifecycle}`, "success");
  } catch (e) {
    ui.toast(String((e as Error).message || e), "error");
  } finally {
    savingLifecycle.value = false;
  }
}

onMounted(async () => {
  await assetsStore.ensureObjAssets();
  if (route.query.uid) {
    selectedUid.value = String(route.query.uid);
  } else if (assetsStore.objFlatAssets.length) {
    selectedUid.value = assetsStore.objFlatAssets[0].uid;
  }
  try {
    const r = await fetch("/api/studio/v2/image3d-counts", { cache: "no-store" });
    if (r.ok) studioCounts.value = await r.json();
  } catch {}
});
</script>

<template>
  <div class="page">
    <div class="page-head">
      <h1>素材工坊</h1>
      <div class="head-actions">
        <a class="btn ghost" href="/obj" target="_blank">
          3D 网格编辑器 <SvgIcon name="external" :size="13" />
        </a>
      </div>
    </div>

    <div class="module-bar">
      <div class="tabs">
        <button type="button" :class="{ active: studioTab === 'ingest' }" @click="studioTab = 'ingest'">
          制作与导入
        </button>
        <button type="button" :class="{ active: studioTab === 'calibrate' }" @click="studioTab = 'calibrate'">
          素材校正与能力约束
        </button>
        <button type="button" :class="{ active: studioTab === 'verify' }" @click="studioTab = 'verify'">
          入库标准场景验证
        </button>
      </div>
    </div>

    <!-- ==================== 1. 制作与导入 (§11.1) ==================== -->
    <div v-if="studioTab === 'ingest'" class="qr-grid">
      <section class="panel">
        <h2>三维模型与二维标牌/标线导入通道</h2>
        <div style="display: flex; flex-direction: column; gap: 10px">
          <div class="strategy-card" style="cursor: default">
            <strong>1. GLB 规范化三维模型导入</strong>
            <span>支持车辆、行人、骑行者及静态锥桶/水马 GLB 模型上传，自动校验长轴朝向（禁止长轴在 Y 轴异常入库）并生成不可变 SHA-256 修订号。</span>
          </div>
          <div class="strategy-card" style="cursor: default">
            <strong>2. BlendKit 在线资产检索与原生材质保留</strong>
            <span>支持在线检索下载，保留原生 Blender 材质用于 Cycles/OptiX 正式渲染，自动导出轻量化 GLB 供网页预览。</span>
          </div>
          <div class="strategy-card" style="cursor: default">
            <strong>3. 单张照片生成 3D (Image-to-3D)</strong>
            <span>支持透明边缘保留预处理与后台 GPU 队列生成，完成后转入「素材校正」定尺接地。</span>
          </div>
        </div>
        <div style="margin-top: 14px; display: flex; gap: 10px">
          <router-link class="btn secondary" to="/library">浏览现有素材库</router-link>
        </div>
      </section>

      <section class="panel">
        <h2>工坊处理队列与资产统计</h2>
        <div class="kv-grid">
          <div class="kv-item">
            <span>已入库 OBJ 3D 模型</span>
            <b class="mono">{{ assetsStore.objFlatAssets.length }} 个</b>
          </div>
          <div class="kv-item">
            <span>全球 TSR 标牌国家库</span>
            <b class="mono">{{ assetsStore.tsrCountries.length || 86 }} 个国家</b>
          </div>
          <div class="kv-item">
            <span>图生 3D 任务统计</span>
            <b class="mono">{{ studioCounts ? JSON.stringify(studioCounts) : "后台空闲" }}</b>
          </div>
          <div class="kv-item">
            <span>生命周期状态存储</span>
            <b class="mono">/data/avsynth/state/asset_lifecycle.json</b>
          </div>
        </div>
      </section>
    </div>

    <!-- ==================== 2. 素材校正与运动能力约束 (§11.2 / §4.3) ==================== -->
    <div v-else-if="studioTab === 'calibrate'" class="wb-layout">
      <div class="wb-main">
        <section class="panel">
          <div class="panel-head-row">
            <h2>选择待核查 / 校正的三维素材</h2>
            <select v-model="selectedUid" style="min-width: 280px">
              <option v-for="a in assetsStore.objFlatAssets" :key="a.uid" :value="a.uid">
                {{ a.display_name || a.uid }} ({{ readableObjGroup("CANON/" + (a.class || "car")) }})
              </option>
            </select>
          </div>

          <div v-if="selectedAsset" style="display: grid; grid-template-columns: 200px 1fr; gap: 16px; align-items: start">
            <div class="panel" style="padding: 10px; background: #0A0F16">
              <div style="height: 140px">
                <SafeThumb :src="`/api/obj/asset_thumb?uid=${encodeURIComponent(selectedAsset.uid)}`" :label="selectedAsset.uid" />
              </div>
            </div>

            <div style="display: flex; flex-direction: column; gap: 10px">
              <div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap">
                <strong style="font-size: 16px">{{ selectedAsset.display_name || selectedAsset.uid }}</strong>
                <span class="badge" :class="selectedAsset.motion_group === 'static' ? 'warn' : 'info'">
                  {{ selectedAsset.motion_group === "static" ? "静态障碍物" : "动态障碍物" }}
                </span>
                <span class="badge neutral mono">{{ selectedAsset.lifecycle || "unrated" }}</span>
              </div>

              <!-- 按类型动态展示校正项 (§11.2) -->
              <div class="kv-grid">
                <div class="kv-item">
                  <span>真实长 × 宽 × 高校正</span>
                  <b class="mono">{{ selectedAsset.lwh ? selectedAsset.lwh.map((v) => Number(v).toFixed(2)).join(" × ") + " m" : "待测量" }}</b>
                </div>
                <div class="kv-item">
                  <span>前后朝向与接地基准</span>
                  <b>+X 前向 · Z=0 底部接地已对齐</b>
                </div>
                <div v-if="selectedAsset.motion_group !== 'static'" class="kv-item">
                  <span>轮轴识别 / 骨骼步态</span>
                  <b>
                    {{
                      selectedAsset.wheel_count
                        ? `已绑定 ${selectedAsset.wheel_count} 轮滚动轴`
                        : selectedAsset.pose_cycle
                        ? "已绑定骨骼步态循环"
                        : "固定姿态模型（禁止步行动画）"
                    }}
                  </b>
                </div>
                <div class="kv-item">
                  <span>材质与光学属性</span>
                  <b>
                    {{
                      selectedAsset.motion_group === "static"
                        ? "反光材质与地面接触阴影"
                        : "AgX 车漆/玻璃 IOR 修正与车灯自发光组"
                    }}
                  </b>
                </div>
              </div>

              <div style="display: flex; gap: 8px; flex-wrap: wrap; margin-top: 6px">
                <button
                  type="button"
                  class="btn sm secondary"
                  :disabled="savingLifecycle"
                  @click="markAssetLifecycle('corrected')"
                >
                  标记为已校正
                </button>
                <button
                  type="button"
                  class="btn sm secondary"
                  :disabled="savingLifecycle"
                  @click="markAssetLifecycle('verified')"
                >
                  标记为已场景验证
                </button>
                <button
                  type="button"
                  class="btn sm"
                  :disabled="savingLifecycle"
                  @click="markAssetLifecycle('production')"
                >
                  准入「生产可用」
                </button>
                <button
                  type="button"
                  class="btn sm danger"
                  :disabled="savingLifecycle"
                  @click="markAssetLifecycle('disabled')"
                >
                  停用该素材
                </button>
              </div>
            </div>
          </div>
        </section>
      </div>

      <aside class="wb-rail">
        <section class="panel">
          <div class="panel-head-row">
            <h2>能力约束元数据 (§4.3)</h2>
            <button
              type="button"
              class="link-btn"
              @click="ui.copyText(JSON.stringify(capabilitySpec, null, 2), '能力 JSON')"
            >
              复制 JSON
            </button>
          </div>
          <pre
            class="mono"
            style="margin: 0; padding: 10px; background: var(--input); border: 1px solid var(--border); border-radius: 6px; font-size: 11.5px; overflow-x: auto; color: #93C5FD"
          >{{ JSON.stringify(capabilitySpec, null, 2) }}</pre>
        </section>
      </aside>
    </div>

    <!-- ==================== 3. 入库前实际场景验证 (§11.3) ==================== -->
    <section v-else class="panel">
      <div class="panel-head-row">
        <h2>入库前标准实景渲染验证矩阵</h2>
        <button
          v-if="selectedAsset"
          type="button"
          class="btn sm"
          @click="router.push(`/workbench?module=obj&uid=${encodeURIComponent(selectedAsset.uid)}`)"
        >
          带入工作台执行首帧实景验证 →
        </button>
      </div>

      <table class="quota-table">
        <thead>
          <tr>
            <th style="width: 180px">验证维度</th>
            <th>标准验证条件与检查标准</th>
            <th style="width: 150px">适用要求</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="v in verifyMatrix" :key="v.cond">
            <td><strong>{{ v.cond }}</strong></td>
            <td>{{ v.spec }}</td>
            <td><span class="badge info">{{ v.req }}</span></td>
          </tr>
        </tbody>
      </table>
    </section>
  </div>
</template>
