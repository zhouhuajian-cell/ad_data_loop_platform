<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useUiStore } from "../stores/ui";
import SvgIcon from "../components/SvgIcon.vue";

const ui = useUiStore();
const statusInfo = ref<any>(null);
const loading = ref(false);

const storageMounts = [
  { path: "/data/render/tsr_v3_10", usage: "TSR 标牌合成任务产出与逐帧标注" },
  { path: "/data/render_hybrid", usage: "OBJ 三维目标与 GND 道路标线任务产出及全局 GPU 队列锁" },
  { path: "/data/tsr_library_v2", usage: "TSR 全球标牌素材库（86 国 / 34,770+ 素材）" },
  { path: "/data/assets_global/OBJ_3D", usage: "规范化三维车辆、行人及静态障碍物 GLB 库" },
  { path: "/data/delivery/v2", usage: "V2 四模式标准交付包（硬链接 + SHA-256 manifest + 导出台账）" },
  { path: "/mnt/done_data_new", usage: "只读挂载实拍数据源网盘（兼容 Windows V:\\ 映射）" },
  { path: "/mnt/Data_Platform/zhj_datasim", usage: "共享数据交付网盘（兼容 Windows W:\\ / Z:\\ 映射）" },
];

async function refreshStatus() {
  loading.value = true;
  await Promise.all([
    ui.fetchSysInfo(),
    ui.fetchVersions(),
    fetch("/api/status", { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        statusInfo.value = d;
      })
      .catch(() => {}),
  ]);
  loading.value = false;
}

function clearLocalPrefs() {
  localStorage.removeItem("psim_v2_recent_paths");
  localStorage.removeItem("psim_v2_tsr_param_preset");
  ui.toast("已清理本地最近路径与自定义参数缓存", "info");
}

onMounted(() => {
  refreshStatus();
});
</script>

<template>
  <div class="page">
    <div class="page-head">
      <h1>系统配置</h1>
      <div class="head-actions">
        <button type="button" class="btn secondary" :disabled="loading" @click="refreshStatus">
          <SvgIcon name="refresh" :size="14" />
          <span>{{ loading ? "检测中…" : "刷新" }}</span>
        </button>
      </div>
    </div>

    <!-- 平台与三大算法独立版本矩阵 (§15) -->
    <div class="stat-row">
      <div class="stat-card blue">
        <span>平台版本 (Platform)</span>
        <b>v{{ ui.versions.platform }}</b>
        <small>PerceptionSim 统一感知仿真平台</small>
      </div>
      <div class="stat-card">
        <span>交通标牌引擎 (TSR)</span>
        <b>v{{ ui.versions.tsr }}</b>
        <small>Qwen2-VL 形状判别 + Pipeline6 渲染</small>
      </div>
      <div class="stat-card">
        <span>三维目标引擎 (OBJ)</span>
        <b>v{{ ui.versions.obj }}</b>
        <small>Blender Cycles/OptiX + 点云遮挡融合</small>
      </div>
      <div class="stat-card">
        <span>道路标线引擎 (GND)</span>
        <b>v{{ ui.versions.gnd }}</b>
        <small>KISS-ICP 世界系轨迹 + 引擎盖掩码保护</small>
      </div>
    </div>

    <div class="qr-grid" style="margin-bottom: 14px">
      <!-- 服务器与渲染硬件状态 -->
      <section class="panel">
        <h2>服务器与 GPU 渲染节点</h2>
        <div class="kv-grid">
          <div class="kv-item">
            <span>API 服务连通性</span>
            <div>
              <span class="badge" :class="ui.serviceOk ? 'success' : 'danger'">
                {{ ui.serviceOk ? "● 在线运行正常" : "● 服务连接异常" }}
              </span>
            </div>
          </div>
          <div class="kv-item">
            <span>GPU 加速卡</span>
            <b>{{ ui.gpu?.name || "NVIDIA RTX 渲染节点" }}</b>
          </div>
          <div class="kv-item">
            <span>GPU 利用率 / 温度</span>
            <b class="mono">
              {{ ui.gpu ? `${ui.gpu.utilization}%` : "—" }}
              <template v-if="ui.gpu?.temp"> · {{ ui.gpu.temp }}°C</template>
            </b>
          </div>
          <div class="kv-item">
            <span>显存已用 / 总量</span>
            <b class="mono">
              {{ ui.gpu ? `${(ui.gpu.used_mb / 1024).toFixed(2)} / ${(ui.gpu.total_mb / 1024).toFixed(1)} GB` : "—" }}
            </b>
          </div>
          <div class="kv-item">
            <span>系统内存可用</span>
            <b class="mono">
              {{ ui.mem?.total_mb ? `${((ui.mem.avail_mb || 0) / 1024).toFixed(1)} / ${(ui.mem.total_mb / 1024).toFixed(0)} GB` : "—" }}
            </b>
          </div>
          <div class="kv-item">
            <span>全局任务队列调度</span>
            <b>fcntl 排他锁串行防显存争抢</b>
          </div>
        </div>
      </section>

      <!-- 本地偏好管理 -->
      <section class="panel">
        <h2>本地偏好与缓存</h2>
        <div class="kv-grid">
          <div class="kv-item">
            <span>当前版本</span>
            <b class="mono">PerceptionSim v{{ ui.versions.platform }}</b>
          </div>
          <div class="kv-item">
            <span>算法版本</span>
            <b class="mono">TSR {{ ui.versions.tsr }} · OBJ {{ ui.versions.obj }} · GND {{ ui.versions.gnd }}</b>
          </div>
          <div class="kv-item wide">
            <span>浏览器本地缓存</span>
            <div style="display: flex; align-items: center; gap: 10px; margin-top: 4px; flex-wrap: wrap">
              <button type="button" class="btn sm ghost" @click="clearLocalPrefs">
                重置最近路径与自定义参数
              </button>
            </div>
          </div>
        </div>
      </section>
    </div>

    <!-- 存储与网盘挂载映射表 -->
    <section class="panel" style="margin-bottom: 14px">
      <h2>生产存储与只读数据源挂载规范</h2>
      <table class="quota-table">
        <thead>
          <tr>
            <th style="width: 300px">服务器标准路径</th>
            <th>生产用途与读写策略</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="m in storageMounts" :key="m.path">
            <td class="mono">{{ m.path }}</td>
            <td>{{ m.usage }}</td>
          </tr>
        </tbody>
      </table>
    </section>

    <!-- 版本演进日志 -->
    <section v-if="ui.versionHistory.length" class="panel">
      <h2>最近版本更新记录 (release_versions.json)</h2>
      <div class="quota-table-wrap" style="max-height: 280px">
        <table class="quota-table">
          <thead>
            <tr>
              <th style="width: 170px">日期</th>
              <th style="width: 100px">组件</th>
              <th style="width: 90px">版本号</th>
              <th>更新摘要</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(ch, i) in ui.versionHistory" :key="i">
              <td class="mono muted">{{ String(ch.date).slice(0, 19).replace("T", " ") }}</td>
              <td><span class="badge neutral mono">{{ ch.component }}</span></td>
              <td class="mono">{{ ch.version }}</td>
              <td>{{ ch.summary }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>
