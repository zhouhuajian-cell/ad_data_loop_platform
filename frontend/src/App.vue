<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useUiStore } from "./stores/ui";
import { useTasksStore } from "./stores/tasks";
import SvgIcon from "./components/SvgIcon.vue";
import SlideDrawer from "./components/SlideDrawer.vue";
import ToastHost from "./components/ToastHost.vue";
import CommandPalette from "./components/CommandPalette.vue";

const route = useRoute();
const router = useRouter();
const ui = useUiStore();
const tasksStore = useTasksStore();
const cmdOpen = ref(false);
const gpuHistory = ref<number[]>([0, 0, 0, 0, 0, 0, 0, 0]);

const gpuSparkPoints = computed(() => {
  const arr = gpuHistory.value;
  if (arr.length < 2) return "0,12 36,12";
  return arr
    .map((v, i) => {
      const x = (i / (arr.length - 1)) * 36;
      const y = 13 - Math.max(0, Math.min(100, v)) * 0.11;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
});

function onGlobalKey(ev: KeyboardEvent) {
  if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "k") {
    ev.preventDefault();
    cmdOpen.value = !cmdOpen.value;
  }
}

const primaryNav = [
  { key: "cleaning", label: "数据清洗", icon: "filter", to: "/cleaning" },
  { key: "workbench", label: "仿真工作台", icon: "workbench", to: "/workbench" },
  { key: "tasks", label: "任务中心", icon: "tasks", to: "/tasks", badge: true },
  { key: "delivery", label: "数据交付", icon: "delivery", to: "/delivery" },
];

const assetNav = [
  { key: "library", label: "素材库", icon: "library", to: "/library" },
  { key: "studio", label: "素材工坊", icon: "studio", to: "/studio" },
];

function isNavActive(to: string) {
  if (to === "/tasks" && (route.path.startsWith("/results/") || route.path.startsWith("/quality/"))) {
    return true;
  }
  return route.path.startsWith(to);
}

const gpuLabel = computed(() => {
  if (!ui.gpu) return "GPU 就绪";
  return `GPU ${Math.round(ui.gpu.utilization)}%`;
});

const vramLabel = computed(() => {
  if (!ui.gpu || !ui.gpu.total_mb) return "";
  return `${(ui.gpu.used_mb / 1024).toFixed(1)}/${(ui.gpu.total_mb / 1024).toFixed(0)}G`;
});

function estimateEta(t: any): string {
  if (t.state === "queued") return "排队等待 GPU 锁";
  const done = Number(t.done) || 0;
  const total = Number(t.frames) || 0;
  if (done < 3 || !total || !t.created) return "估算中";
  const elapsedSec = Math.max(1, Date.now() / 1000 - Number(t.created));
  const perFrame = elapsedSec / done;
  const remain = Math.max(0, Math.round((total - done) * perFrame));
  if (remain < 60) return `预计剩余 ${remain}s`;
  return `预计剩余 ${Math.ceil(remain / 60)} 分钟`;
}

let sysTimer: number | null = null;

onMounted(() => {
  window.addEventListener("keydown", onGlobalKey);
  ui.fetchSysInfo().then(() => {
    if (ui.gpu) gpuHistory.value = [...gpuHistory.value.slice(-15), Math.round(ui.gpu.utilization)];
  });
  ui.fetchVersions();
  tasksStore.fetchAll(true);
  sysTimer = window.setInterval(() => {
    if (!document.hidden) {
      ui.fetchSysInfo().then(() => {
        if (ui.gpu) gpuHistory.value = [...gpuHistory.value.slice(-15), Math.round(ui.gpu.utilization)];
      });
      tasksStore.fetchAll(true);
    }
  }, 15000) as unknown as number;
});

onUnmounted(() => {
  window.removeEventListener("keydown", onGlobalKey);
  if (sysTimer) window.clearInterval(sysTimer);
});
</script>

<template>
  <div class="shell">
    <header class="topbar">
      <div class="brand">
        <span class="brand-mark">◈</span>
        <strong>数据闭环管理平台</strong>
        <span class="brand-sub">PerceptionSim 2.0</span>
      </div>

      <div class="top-actions">
        <button
          type="button"
          class="sys-pill"
          title="全局快捷搜索与跳转 (Ctrl+K)"
          @click="cmdOpen = true"
        >
          <SvgIcon name="search" :size="13" />
          <span class="muted">搜索任务 / 跳转</span>
          <kbd class="cmdk-kbd">Ctrl K</kbd>
        </button>

        <button
          type="button"
          class="sys-pill"
          title="查看 GPU 资源与渲染任务队列"
          @click="ui.queueDrawerOpen = true"
        >
          <span
            class="status-dot"
            :class="{ offline: !ui.serviceOk, busy: ui.serviceOk && tasksStore.activeCount > 0 }"
          />
          <span>{{ ui.serviceOk ? "服务正常" : "连接异常" }}</span>
          <span class="muted">·</span>
          <svg width="36" height="14" viewBox="0 0 36 14" style="display: block">
            <polyline :points="gpuSparkPoints" fill="none" stroke="#327DF5" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" />
          </svg>
          <span class="mono">{{ gpuLabel }}</span>
          <span v-if="vramLabel" class="muted mono">{{ vramLabel }}</span>
          <span v-if="tasksStore.activeCount > 0" class="badge running">
            队列 {{ tasksStore.activeCount }}
          </span>
        </button>

        <button
          type="button"
          class="icon-btn"
          title="系统配置与版本信息"
          @click="router.push('/settings')"
        >
          <SvgIcon name="settings" :size="17" />
        </button>
      </div>
    </header>

    <div class="body">
      <aside class="sidebar" :class="{ collapsed: ui.sidebarCollapsed }">
        <nav class="nav-group">
          <router-link
            v-for="item in primaryNav"
            :key="item.key"
            :to="item.to"
            class="nav-item"
            :class="{ active: isNavActive(item.to) }"
            :title="ui.sidebarCollapsed ? item.label : undefined"
          >
            <SvgIcon :name="item.icon" :size="17" />
            <span v-if="!ui.sidebarCollapsed" class="nav-label">{{ item.label }}</span>
            <span v-if="item.badge && tasksStore.activeCount > 0" class="nav-badge">
              {{ tasksStore.activeCount }}
            </span>
          </router-link>
        </nav>

        <div class="nav-divider" />

        <nav class="nav-group">
          <router-link
            v-for="item in assetNav"
            :key="item.key"
            :to="item.to"
            class="nav-item"
            :class="{ active: isNavActive(item.to) }"
            :title="ui.sidebarCollapsed ? item.label : undefined"
          >
            <SvgIcon :name="item.icon" :size="17" />
            <span v-if="!ui.sidebarCollapsed" class="nav-label">{{ item.label }}</span>
          </router-link>
        </nav>

        <div class="side-bottom">
          <div class="nav-divider" />
          <router-link
            to="/settings"
            class="nav-item"
            :class="{ active: isNavActive('/settings') }"
            :title="ui.sidebarCollapsed ? '系统配置' : undefined"
          >
            <SvgIcon name="settings" :size="17" />
            <span v-if="!ui.sidebarCollapsed" class="nav-label">系统配置</span>
          </router-link>

          <div class="side-version-bar">
            <span v-if="!ui.sidebarCollapsed" class="mono">v{{ ui.versions.platform }}</span>
            <button
              type="button"
              class="icon-btn"
              :title="ui.sidebarCollapsed ? '展开导航栏' : '折叠为图标模式'"
              @click="ui.toggleSidebar()"
            >
              <SvgIcon :name="ui.sidebarCollapsed ? 'expand' : 'collapse'" :size="15" />
            </button>
          </div>
        </div>
      </aside>

      <main class="content">
        <router-view v-slot="{ Component }">
          <Transition name="page-fade" mode="out-in">
            <component :is="Component" />
          </Transition>
        </router-view>
      </main>
    </div>

    <!-- GPU 资源与任务队列抽屉 (§6.5) -->
    <SlideDrawer
      :open="ui.queueDrawerOpen"
      title="GPU 渲染资源与任务队列"
      subtitle="基于全局调度锁 (fcntl) 串行防抢占保护"
      width="460px"
      @close="ui.queueDrawerOpen = false"
    >
      <section class="panel">
        <h2>硬件实时负载</h2>
        <div class="kv-grid">
          <div class="kv-item">
            <span>显卡型号</span>
            <b>{{ ui.gpu?.name || "NVIDIA RTX 渲染节点" }}</b>
          </div>
          <div class="kv-item">
            <span>核心利用率 / 温度</span>
            <b class="mono">
              {{ ui.gpu ? `${ui.gpu.utilization}%` : "—" }}
              <template v-if="ui.gpu?.temp"> · {{ ui.gpu.temp }}°C</template>
            </b>
          </div>
          <div class="kv-item">
            <span>显存占用</span>
            <b class="mono">
              {{ ui.gpu ? `${(ui.gpu.used_mb / 1024).toFixed(2)} / ${(ui.gpu.total_mb / 1024).toFixed(1)} GB` : "—" }}
            </b>
          </div>
          <div class="kv-item">
            <span>系统可用内存</span>
            <b class="mono">
              {{ ui.mem?.total_mb ? `${((ui.mem.avail_mb || 0) / 1024).toFixed(1)} / ${(ui.mem.total_mb / 1024).toFixed(0)} GB` : "正常" }}
            </b>
          </div>
        </div>
      </section>

      <section class="panel">
        <div class="panel-head-row">
          <h2>当前队列 ({{ tasksStore.activeCount }})</h2>
          <button type="button" class="link-btn" @click="tasksStore.fetchAll()">刷新队列</button>
        </div>

        <div v-if="!tasksStore.activeQueue.length" class="muted" style="padding: 18px 0; text-align: center">
          当前 GPU 空闲，无运行中或排队任务，可随时提交新仿真。
        </div>

        <div v-else class="obj-target-list">
          <div
            v-for="(qt, idx) in tasksStore.activeQueue"
            :key="qt.job"
            class="obj-target-item"
            @click="ui.queueDrawerOpen = false; router.push('/tasks')"
          >
            <div style="min-width: 0; flex: 1">
              <div style="display: flex; align-items: center; gap: 6px">
                <span class="mono muted">{{ String(idx + 1).padStart(2, "0") }}</span>
                <span class="badge" :class="qt.module.toLowerCase()">{{ qt.module }}</span>
                <strong class="truncate">{{ qt.displayName }}</strong>
              </div>
              <div class="mono muted truncate" style="margin-top: 3px">
                {{ qt.job }} · {{ qt.done }}/{{ qt.frames || "—" }} · {{ estimateEta(qt) }}
              </div>
            </div>
            <span class="badge" :class="qt.state">
              {{ qt.state === "running" ? "运行中" : "排队中" }}
            </span>
          </div>
        </div>
      </section>
    </SlideDrawer>

    <CommandPalette :open="cmdOpen" @close="cmdOpen = false" />
    <ToastHost />
  </div>
</template>
