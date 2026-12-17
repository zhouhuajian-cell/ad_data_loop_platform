<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from "vue";
import { useTasksStore, type TaskRow } from "../stores/tasks";

const store = useTasksStore();
const activeModule = ref("ALL");
const query = ref("");
const timer = ref<number | null>(null);

const filtered = computed(() => {
  const q = query.value.trim().toLowerCase();
  return store.tasks.filter((t) => {
    if (activeModule.value !== "ALL" && t.module !== activeModule.value) return false;
    if (!q) return true;
    return `${t.job} ${t.module} ${t.source || ""}`.toLowerCase().includes(q);
  });
});

const counts = computed(() => {
  const out: Record<string, number> = { ALL: store.tasks.length, TSR: 0, OBJ: 0, GND: 0 };
  for (const t of store.tasks) out[t.module] = (out[t.module] || 0) + 1;
  return out;
});

function stateLabel(s?: string) {
  return (
    { done: "已完成", running: "运行中", queued: "排队中", failed: "失败", stopped: "已停止" } as Record<string, string>
  )[s || ""] || s || "未知";
}

function openLegacy(t: TaskRow) {
  window.location.href = "/";
}

onMounted(() => {
  store.fetchAll();
  timer.value = window.setInterval(() => {
    if (!document.hidden) store.fetchAll();
  }, 15000) as unknown as number;
});
onUnmounted(() => {
  if (timer.value) window.clearInterval(timer.value);
});
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1>任务中心</h1>
        <p class="sub">PerceptionSim 2.0 试点壳 · 任务列表只读接入，创建入口仍在旧版工作台</p>
      </div>
      <div class="head-actions">
        <span class="sync-note">最近同步 {{ store.lastSync ? new Date(store.lastSync).toLocaleTimeString() : "—" }}</span>
        <button class="btn" @click="store.fetchAll()" :disabled="store.loading">
          {{ store.loading ? "刷新中…" : "刷新" }}
        </button>
      </div>
    </div>
    <div v-if="store.error" class="error">加载失败：{{ store.error }}</div>
    <div class="filters">
      <div class="tabs">
        <button
          v-for="m in ['ALL', 'TSR', 'OBJ', 'GND']"
          :key="m"
          :class="{ active: activeModule === m }"
          @click="activeModule = m"
        >
          {{ m === "ALL" ? "全部" : m }} <small>{{ counts[m] || 0 }}</small>
        </button>
      </div>
      <input v-model="query" placeholder="搜索任务 ID / 路径…" />
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>模块</th>
            <th>状态</th>
            <th>任务 ID</th>
            <th>国家</th>
            <th>产出</th>
            <th>数据路径</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="t in filtered" :key="t.job">
            <td><span class="mod" :class="t.module.toLowerCase()">{{ t.module }}</span></td>
            <td><span class="state" :class="t.state">{{ stateLabel(t.state) }}</span></td>
            <td class="mono">{{ t.job }}</td>
            <td>{{ t.country || "—" }}</td>
            <td class="num">{{ t.n ?? 0 }}</td>
            <td class="path" :title="t.source || ''">{{ t.source || "—" }}</td>
            <td><button class="link-btn" @click="openLegacy(t)">旧版查看</button></td>
          </tr>
          <tr v-if="!filtered.length">
            <td colspan="7" class="empty">{{ store.loading ? "加载中…" : "暂无任务" }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
