<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { useUiStore } from "../stores/ui";
import SvgIcon from "../components/SvgIcon.vue";

interface MiningProject {
  id: number;
  name: string;
  display_name: string;
  description: string;
  asset_count: number;
  updated_at: string;
}

interface CleanPool {
  pool_id: string;
  name: string;
  project: string;
  module: "TSR" | "OBJ" | "GND";
  country: string;
  frame_count: number;
  scanned_count: number;
  dedup_dropped: number;
  zero_copy: boolean;
  common_dir: string;
  manifest_path: string;
  created_at: number;
}

interface DistItem {
  name: string;
  count: number;
}

interface BoxItem {
  engine: string;
  label: string;
  confidence: number;
  box: [number, number, number, number];
}

interface SampleFrame {
  asset_id: string;
  path: string;
  name: string;
  width: number;
  height: number;
  time_tag: string;
  weather_tag: string;
  boxes: BoxItem[];
}

interface ProjectStats {
  project: string;
  total_assets: number;
  sampled: number;
  sign_frames: number;
  time_dist: DistItem[];
  weather_dist: DistItem[];
  label_dist: DistItem[];
  res_dist: DistItem[];
  samples: SampleFrame[];
}

const router = useRouter();
const ui = useUiStore();

const loading = ref(false);
const statsLoading = ref(false);
const cleaning = ref(false);
const totalAssets = ref(0);
const projects = ref<MiningProject[]>([]);
const pools = ref<CleanPool[]>([]);
const stats = ref<ProjectStats | null>(null);
const previewFrame = ref<SampleFrame | null>(null);
const showBoxes = ref(true);

// Form state
const selectedProject = ref("");
const targetModule = ref<"TSR" | "OBJ" | "GND">("TSR");
const country = ref("FI");
const poolName = ref("");
const keyword = ref("");
const minWidth = ref(1280);
const minHeight = ref(720);
const stride = ref(2);
const maxFrames = ref(500);
const dedup = ref(true);

const totalPoolFrames = computed(() =>
  pools.value.reduce((acc, p) => acc + (p.frame_count || 0), 0)
);

function formatNum(n: number): string {
  if (n >= 10000) return `${(n / 10000).toFixed(1)}w`;
  return String(n);
}

function formatTime(ts?: number): string {
  if (!ts) return "—";
  const d = new Date(ts * 1000);
  if (Number.isNaN(d.getTime())) return "—";
  const mm = String(d.getMonth() + 1).padStart(2, "0");
  const dd = String(d.getDate()).padStart(2, "0");
  const hh = String(d.getHours()).padStart(2, "0");
  const mi = String(d.getMinutes()).padStart(2, "0");
  return `${mm}-${dd} ${hh}:${mi}`;
}

function barPct(count: number, list: DistItem[]): string {
  const max = Math.max(1, ...list.map((x) => x.count));
  return `${Math.max(6, Math.round((count / max) * 100))}%`;
}

function thumbUrl(path: string, max = 480): string {
  return `/api/mining/thumb?path=${encodeURIComponent(path)}&max=${max}`;
}

async function fetchStats(projectName: string) {
  statsLoading.value = true;
  try {
    const r = await fetch(`/api/mining/project_stats?project=${encodeURIComponent(projectName)}`);
    const d = await r.json();
    if (d.ok) stats.value = d as ProjectStats;
  } catch {
    stats.value = null;
  } finally {
    statsLoading.value = false;
  }
}

async function fetchAll(force = false) {
  loading.value = true;
  try {
    const [pr, pl] = await Promise.all([
      fetch(`/api/mining/projects${force ? "?force=1" : ""}`).then((r) => r.json()),
      fetch("/api/mining/pools").then((r) => r.json()),
    ]);
    totalAssets.value = Number(pr.total_assets || 0);
    projects.value = Array.isArray(pr.projects) ? pr.projects : [];
    if (!selectedProject.value && projects.value.length > 0) {
      const eu = projects.value.find((p) => p.name.includes("欧洲")) || projects.value[0];
      selectedProject.value = eu.name;
    }
    pools.value = Array.isArray(pl.pools) ? pl.pools : [];
    if (selectedProject.value) {
      fetchStats(selectedProject.value);
    }
  } catch (e) {
    ui.toast(`加载 Mining 索引失败：${String((e as Error).message || e)}`, "error");
  } finally {
    loading.value = false;
  }
}

watch(selectedProject, (val) => {
  if (val !== undefined) fetchStats(val);
});

async function runClean(autoSendToWorkbench = false) {
  if (cleaning.value) return;
  cleaning.value = true;
  try {
    const r = await fetch("/api/mining/clean", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        project: selectedProject.value,
        module: targetModule.value,
        country: country.value,
        name: poolName.value.trim(),
        keyword: keyword.value.trim(),
        min_width: minWidth.value,
        min_height: minHeight.value,
        stride: stride.value,
        max_frames: maxFrames.value,
        dedup: dedup.value,
      }),
    });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || "清洗失败");
    const pool = d.pool as CleanPool;
    ui.toast(`零拷贝清洗完成：产出 ${pool.frame_count} 帧索引池`, "success");
    poolName.value = "";
    await fetchAll(false);
    if (autoSendToWorkbench) {
      sendToWorkbench(pool);
    }
  } catch (e) {
    ui.toast(String((e as Error).message || e), "error");
  } finally {
    cleaning.value = false;
  }
}

function sendToWorkbench(pool: CleanPool) {
  ui.activeModule = pool.module || "TSR";
  router.push({
    path: "/workbench",
    query: {
      module: pool.module || "TSR",
      source: pool.common_dir || pool.manifest_path,
      country: pool.country || "FI",
      pool_id: pool.pool_id,
    },
  });
}

async function deletePool(pool: CleanPool) {
  if (!window.confirm(`删除清洗池「${pool.name}」？（仅删除索引清单，不删除原始数据）`)) return;
  try {
    const r = await fetch("/api/mining/pool/delete", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pool_id: pool.pool_id }),
    });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || "删除失败");
    ui.toast("已删除清洗池索引", "info");
    await fetchAll(false);
  } catch (e) {
    ui.toast(String((e as Error).message || e), "error");
  }
}

onMounted(() => {
  fetchAll(false);
});
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div style="display: flex; align-items: center; gap: 10px">
        <h1>数据清洗中心</h1>
        <span class="badge done">
          <i class="status-lamp done" />
          ad_mining 零拷贝索引 · 按需读帧
        </span>
      </div>
      <div class="head-actions">
        <button type="button" class="btn secondary" :disabled="loading" @click="fetchAll(true)">
          <SvgIcon name="refresh" :size="14" />
          <span>{{ loading ? "同步中…" : "刷新索引" }}</span>
        </button>
      </div>
    </div>

    <!-- 数据闭环 4 步 Pipeline 流程条 -->
    <div class="panel" style="padding: 10px 16px; display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap">
      <div style="display: flex; align-items: center; gap: 8px; font-size: 12.5px">
        <span class="badge running">① 原始数据抽帧</span>
        <span class="muted">→</span>
        <span class="badge running">② YOLO / VLM 标牌·时间·天气分析</span>
        <span class="muted">→</span>
        <span class="badge done">③ 零拷贝筛选建池</span>
        <span class="muted">→</span>
        <span class="badge warn">④ 一键送入仿真工作台</span>
      </div>
      <span class="muted" style="font-size: 11.5px">不另存抽帧副本 · 全程按索引指针直读原图</span>
    </div>

    <div class="stat-row">
      <div class="stat-card blue">
        <span>Mining 索引总帧数</span>
        <b>{{ formatNum(totalAssets) }}</b>
      </div>
      <div class="stat-card">
        <span>已接入数据项目</span>
        <b>{{ projects.length }}</b>
      </div>
      <div class="stat-card green">
        <span>可用清洗底图池</span>
        <b>{{ pools.length }}</b>
      </div>
      <div class="stat-card warn">
        <span>已沉淀清洗帧索引</span>
        <b>{{ formatNum(totalPoolFrames) }}</b>
      </div>
    </div>

    <!-- 项目数据分布分析（时间 / 天气 / YOLO 标牌与目标标签） -->
    <div class="panel" style="padding: 14px 16px; display: flex; flex-direction: column; gap: 12px">
      <div style="display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap">
        <div style="display: flex; align-items: center; gap: 10px">
          <strong style="font-size: 14px">项目数据分布分析（YOLO / 标签统计）</strong>
          <select v-model="selectedProject" style="min-width: 220px">
            <option value="">全部项目（跨库统计）</option>
            <option v-for="p in projects" :key="p.id" :value="p.name">
              {{ p.display_name }} ({{ formatNum(p.asset_count) }} 帧)
            </option>
          </select>
        </div>
        <span v-if="stats" class="muted mono" style="font-size: 11.5px">
          项目总帧 {{ formatNum(stats.total_assets) }} · 抽样分析 {{ stats.sampled }} 帧
        </span>
      </div>

      <div v-if="statsLoading" class="muted" style="padding: 16px 0; font-size: 12.5px">正在读取 YOLO 与场景标签分布…</div>
      <div v-else-if="stats" style="display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px">
        <!-- 时间分布 -->
        <div style="background: rgba(13, 20, 29, 0.7); border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px">
          <div class="muted" style="font-size: 11.5px; margin-bottom: 8px">时间 / 光照分布</div>
          <div v-for="item in stats.time_dist" :key="item.name" style="display: flex; align-items: center; gap: 8px; margin-bottom: 6px; font-size: 12px">
            <span style="width: 66px; flex-shrink: 0">{{ item.name }}</span>
            <div class="progress-track" style="flex: 1"><i :style="{ width: barPct(item.count, stats.time_dist) }" /></div>
            <span class="mono muted" style="width: 40px; text-align: right">{{ item.count }}</span>
          </div>
        </div>

        <!-- 天气分布 -->
        <div style="background: rgba(13, 20, 29, 0.7); border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px">
          <div class="muted" style="font-size: 11.5px; margin-bottom: 8px">天气场景分布</div>
          <div v-for="item in stats.weather_dist" :key="item.name" style="display: flex; align-items: center; gap: 8px; margin-bottom: 6px; font-size: 12px">
            <span style="width: 66px; flex-shrink: 0">{{ item.name }}</span>
            <div class="progress-track done" style="flex: 1"><i :style="{ width: barPct(item.count, stats.weather_dist) }" /></div>
            <span class="mono muted" style="width: 40px; text-align: right">{{ item.count }}</span>
          </div>
        </div>

        <!-- YOLO 检测目标与标牌分布 -->
        <div style="background: rgba(13, 20, 29, 0.7); border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px">
          <div class="muted" style="font-size: 11.5px; margin-bottom: 8px">YOLO 检测目标 / 标牌分布（点击可快速筛选）</div>
          <div style="display: flex; flex-wrap: wrap; gap: 6px">
            <button
              v-for="item in stats.label_dist.slice(0, 10)"
              :key="item.name"
              type="button"
              class="badge neutral"
              style="cursor: pointer; border: 1px solid var(--border)"
              @click="keyword = item.name"
            >
              <span>{{ item.name }}</span>
              <b class="mono" style="margin-left: 4px; color: #6EA8FE">{{ item.count }}</b>
            </button>
            <span v-if="!stats.label_dist.length" class="muted" style="font-size: 12px">当前抽样暂无 YOLO 检测框</span>
          </div>
        </div>
      </div>

      <!-- 抽样图片与 Label 预览条 -->
      <div v-if="stats && stats.samples.length" style="margin-top: 2px">
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px">
          <span class="muted" style="font-size: 12px">抽样原图与 Label 预览（点击查看大图与检测框）</span>
          <span class="muted mono" style="font-size: 11px">{{ stats.samples.length }} 张样本</span>
        </div>
        <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 8px">
          <div
            v-for="sf in stats.samples.slice(0, 8)"
            :key="sf.asset_id"
            style="background: #0D141D; border: 1px solid var(--border); border-radius: 6px; overflow: hidden; cursor: pointer"
            @click="previewFrame = sf"
          >
            <img
              :src="thumbUrl(sf.path, 360)"
              :alt="sf.name"
              loading="lazy"
              style="width: 100%; height: 88px; object-fit: cover; display: block"
            />
            <div style="padding: 5px 7px; display: flex; align-items: center; justify-content: space-between; font-size: 11px">
              <span class="muted">{{ sf.time_tag }} · {{ sf.weather_tag }}</span>
              <span class="mono" style="color: #6EA8FE">{{ sf.boxes.length }} 框</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div style="display: grid; grid-template-columns: 360px minmax(0, 1fr); gap: 16px; align-items: start">
      <!-- 左侧：新建零拷贝清洗任务 -->
      <div class="panel" style="padding: 16px; display: flex; flex-direction: column; gap: 12px">
        <div style="display: flex; align-items: center; justify-content: space-between">
          <strong style="font-size: 14px">新建零拷贝清洗池</strong>
          <span class="muted" style="font-size: 11px">筛选 → 建池 → 仿真</span>
        </div>

        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px">
          <label class="field">
            <span>目标仿真模块</span>
            <select v-model="targetModule">
              <option value="TSR">交通标牌 TSR</option>
              <option value="OBJ">目标障碍物 OBJ</option>
              <option value="GND">道路标线 GND</option>
            </select>
          </label>
          <label class="field">
            <span>国家 / 区域</span>
            <select v-model="country">
              <option value="FI">芬兰 FI</option>
              <option value="DE">德国 DE</option>
              <option value="EU">欧洲 EU</option>
              <option value="CN">中国 CN</option>
              <option value="RU">俄罗斯 RU</option>
              <option value="BR">巴西 BR</option>
              <option value="TH">泰国 TH</option>
            </select>
          </label>
        </div>

        <label class="field">
          <span>标签 / 路径关键词（如 traffic_sign / car）</span>
          <input v-model="keyword" placeholder="点击上方 YOLO 标签可自动填入…" />
        </label>

        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px">
          <label class="field">
            <span>最小宽度 (px)</span>
            <input v-model.number="minWidth" type="number" min="0" step="160" />
          </label>
          <label class="field">
            <span>抽帧步长 (Stride)</span>
            <input v-model.number="stride" type="number" min="1" max="50" />
          </label>
        </div>

        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px">
          <label class="field">
            <span>最大产出帧数</span>
            <input v-model.number="maxFrames" type="number" min="10" max="10000" step="100" />
          </label>
          <label class="field" style="justify-content: flex-end">
            <span style="display: flex; align-items: center; gap: 6px; cursor: pointer; padding-top: 18px">
              <input v-model="dedup" type="checkbox" />
              <span>启用帧去重</span>
            </span>
          </label>
        </div>

        <label class="field">
          <span>清洗池名称（留空自动生成）</span>
          <input v-model="poolName" placeholder="例如：欧洲高质标牌底图池" />
        </label>

        <div style="display: flex; gap: 8px; margin-top: 4px">
          <button type="button" class="btn secondary" style="flex: 1" :disabled="cleaning" @click="runClean(false)">
            <span>{{ cleaning ? "清洗中…" : "仅生成清洗池" }}</span>
          </button>
          <button type="button" class="btn" style="flex: 1" :disabled="cleaning" @click="runClean(true)">
            <span>{{ cleaning ? "处理中…" : "清洗并进入仿真 →" }}</span>
          </button>
        </div>
      </div>

      <!-- 右侧：已建零拷贝清洗池列表 -->
      <div class="table-wrap">
        <table class="data-table">
          <colgroup>
            <col style="width: 30%" />
            <col style="width: 64px" />
            <col style="width: 16%" />
            <col style="width: 112px" />
            <col style="width: 96px" />
            <col style="width: 138px" />
          </colgroup>
          <thead>
            <tr>
              <th>清洗池名称 / 索引 ID</th>
              <th>模块</th>
              <th>来源项目</th>
              <th>有效帧 / 去重</th>
              <th>创建时间</th>
              <th class="col-sticky-right">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="!pools.length">
              <td colspan="6" class="muted" style="text-align: center; height: 96px">
                暂无清洗池，在左侧选择筛选条件即可秒级生成零拷贝仿真底图池
              </td>
            </tr>
            <tr v-for="p in pools" :key="p.pool_id">
              <td>
                <div class="task-title-cell">
                  <strong :title="p.name">{{ p.name }}</strong>
                  <div class="task-id-sub mono">
                    <span :title="p.manifest_path">{{ p.pool_id }}</span>
                  </div>
                </div>
              </td>
              <td>
                <span class="badge" :class="p.module.toLowerCase()">{{ p.module }}</span>
              </td>
              <td :title="p.project">{{ p.project }}</td>
              <td>
                <div class="num" style="font-weight: 600">{{ p.frame_count }} 帧</div>
                <div v-if="p.dedup_dropped > 0" class="muted mono" style="font-size: 11px">
                  去重 -{{ p.dedup_dropped }}
                </div>
              </td>
              <td class="mono muted">{{ formatTime(p.created_at) }}</td>
              <td class="col-sticky-right">
                <div class="row-actions">
                  <button type="button" class="btn sm" @click="sendToWorkbench(p)">
                    送入仿真
                  </button>
                  <button type="button" class="icon-btn" title="删除清洗池索引" @click="deletePool(p)">
                    <SvgIcon name="trash" :size="13" />
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- 图片与 Label 叠框大图查看弹窗 -->
    <div
      v-if="previewFrame"
      style="position: fixed; inset: 0; background: rgba(0,0,0,0.78); z-index: 1200; display: flex; align-items: center; justify-content: center; padding: 24px"
      @click.self="previewFrame = null"
    >
      <div class="panel" style="width: min(1080px, 95vw); max-height: 92vh; overflow: auto; padding: 16px; display: flex; flex-direction: column; gap: 12px">
        <div style="display: flex; align-items: center; justify-content: space-between; gap: 10px">
          <div style="display: flex; align-items: center; gap: 8px">
            <strong>{{ previewFrame.name }}</strong>
            <span class="badge neutral">{{ previewFrame.time_tag }}</span>
            <span class="badge neutral">{{ previewFrame.weather_tag }}</span>
            <span class="badge running">{{ previewFrame.boxes.length }} 个检测框</span>
          </div>
          <div style="display: flex; align-items: center; gap: 10px">
            <label style="display: flex; align-items: center; gap: 5px; font-size: 12px; cursor: pointer">
              <input v-model="showBoxes" type="checkbox" />
              <span>显示 YOLO/Label 框</span>
            </label>
            <button type="button" class="btn sm secondary" @click="previewFrame = null">关闭</button>
          </div>
        </div>

        <div style="position: relative; width: 100%; background: #000; border-radius: 6px; overflow: hidden">
          <img
            :src="thumbUrl(previewFrame.path, 1280)"
            :alt="previewFrame.name"
            style="width: 100%; display: block"
          />
          <svg
            v-if="showBoxes && previewFrame.width > 0 && previewFrame.height > 0"
            :viewBox="`0 0 ${previewFrame.width} ${previewFrame.height}`"
            style="position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none"
          >
            <g v-for="(b, idx) in previewFrame.boxes" :key="idx">
              <rect
                :x="b.box[0]"
                :y="b.box[1]"
                :width="Math.max(2, b.box[2] - b.box[0])"
                :height="Math.max(2, b.box[3] - b.box[1])"
                fill="rgba(34, 197, 139, 0.12)"
                stroke="#22C58B"
                stroke-width="3"
              />
              <text
                :x="b.box[0]"
                :y="Math.max(20, b.box[1] - 6)"
                fill="#22C58B"
                font-size="22"
                font-weight="700"
              >
                {{ b.label }} {{ (b.confidence * 100).toFixed(0) }}%
              </text>
            </g>
          </svg>
        </div>

        <div class="mono muted" style="font-size: 11.5px; word-break: break-all">
          原图路径：{{ previewFrame.path }}
        </div>
      </div>
    </div>
  </div>
</template>
