<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { useTasksStore } from "../stores/tasks";
import { useUiStore } from "../stores/ui";
import SvgIcon from "./SvgIcon.vue";

const props = defineProps<{ open: boolean }>();
const emit = defineEmits<{ (e: "close"): void }>();

const router = useRouter();
const tasksStore = useTasksStore();
const ui = useUiStore();

const q = ref("");
const activeIdx = ref(0);
const inputEl = ref<HTMLInputElement | null>(null);

interface CmdItem {
  id: string;
  group: string;
  title: string;
  keywords?: string;
  sub?: string;
  badge?: string;
  badgeClass?: string;
  run: () => void;
}

const staticCmds = computed<CmdItem[]>(() => [
  { id: "nav-wb-tsr", group: "工作台", title: "新建交通标牌仿真 (TSR)", sub: "/workbench?module=tsr", badge: "TSR", badgeClass: "tsr", run: () => { ui.setActiveModule("tsr"); router.push("/workbench?module=tsr"); } },
  { id: "nav-wb-obj", group: "工作台", title: "新建 OBJ 仿真", keywords: "目标障碍物 三维目标", sub: "/workbench?module=obj", badge: "OBJ", badgeClass: "obj", run: () => { ui.setActiveModule("obj"); router.push("/workbench?module=obj"); } },
  { id: "nav-wb-gnd", group: "工作台", title: "新建 GND 仿真", keywords: "建图 道路标线", sub: "/workbench?module=gnd", badge: "GND", badgeClass: "gnd", run: () => { ui.setActiveModule("gnd"); router.push("/workbench?module=gnd"); } },
  { id: "nav-tasks", group: "页面跳转", title: "任务中心", sub: "查看运行队列与全部任务", run: () => router.push("/tasks") },
  { id: "nav-delivery", group: "页面跳转", title: "任务交付", sub: "已产出任务的批量导出与交付记录", run: () => router.push("/delivery") },
  { id: "nav-library", group: "页面跳转", title: "素材库", sub: "TSR / OBJ / GND 资产检索与评级", run: () => router.push("/library") },
  { id: "nav-studio", group: "页面跳转", title: "素材工坊", sub: "素材校正与能力约束", run: () => router.push("/studio") },
  { id: "nav-settings", group: "页面跳转", title: "系统配置", sub: "节点监控与独立版本矩阵", run: () => router.push("/settings") },
  { id: "act-gpu", group: "快捷操作", title: "打开 GPU 渲染队列与显存监控", sub: "实时查看硬件负载", run: () => { ui.queueDrawerOpen = true; } },
  { id: "act-side", group: "快捷操作", title: ui.sidebarCollapsed ? "展开左侧导航栏" : "折叠左侧导航栏为图标模式", run: () => ui.toggleSidebar() },
]);

const results = computed<CmdItem[]>(() => {
  const kw = q.value.trim().toLowerCase();
  const matchedStatic = staticCmds.value.filter(
    (c) => !kw || `${c.title} ${c.keywords || ""} ${c.sub || ""} ${c.group}`.toLowerCase().includes(kw)
  );
  const matchedTasks: CmdItem[] = tasksStore.tasks
    .filter((t) => {
      if (!kw) return true;
      return `${t.displayName} ${t.job} ${t.module} ${t.country}`.toLowerCase().includes(kw);
    })
    .slice(0, kw ? 10 : 5)
    .map((t) => ({
      id: `task-${t.job}`,
      group: "直达任务结果",
      title: t.displayName,
      sub: t.job,
      badge: t.module,
      badgeClass: t.module.toLowerCase(),
      run: () => router.push(`/results/${encodeURIComponent(t.job)}`),
    }));
  return [...matchedTasks, ...matchedStatic].slice(0, 14);
});

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      q.value = "";
      activeIdx.value = 0;
      if (!tasksStore.initialized) tasksStore.fetchAll(true);
      nextTick(() => inputEl.value?.focus());
    }
  }
);

watch(results, () => {
  if (activeIdx.value >= results.value.length) activeIdx.value = 0;
});

function execute(item?: CmdItem) {
  if (!item) return;
  emit("close");
  item.run();
}

function onKey(ev: KeyboardEvent) {
  if (!props.open) return;
  if (ev.key === "Escape") {
    ev.preventDefault();
    emit("close");
  } else if (ev.key === "ArrowDown") {
    ev.preventDefault();
    if (results.value.length) activeIdx.value = (activeIdx.value + 1) % results.value.length;
  } else if (ev.key === "ArrowUp") {
    ev.preventDefault();
    if (results.value.length) activeIdx.value = (activeIdx.value - 1 + results.value.length) % results.value.length;
  } else if (ev.key === "Enter") {
    ev.preventDefault();
    execute(results.value[activeIdx.value]);
  }
}

onMounted(() => window.addEventListener("keydown", onKey));
onUnmounted(() => window.removeEventListener("keydown", onKey));
</script>

<template>
  <Teleport to="body">
    <Transition name="drawer-fade">
      <div v-if="open" class="cmdk-backdrop" @click.self="emit('close')">
        <div class="cmdk-box">
          <div class="cmdk-input-row">
            <SvgIcon name="search" :size="16" />
            <input
              ref="inputEl"
              v-model="q"
              placeholder="搜索任务 ID / 名称，或输入命令快速跳转…"
            />
            <kbd class="cmdk-kbd">ESC</kbd>
          </div>
          <div class="cmdk-list">
            <div v-if="!results.length" class="empty" style="padding: 24px">无匹配结果</div>
            <button
              v-for="(item, idx) in results"
              :key="item.id"
              type="button"
              class="cmdk-item"
              :class="{ active: idx === activeIdx }"
              @mouseenter="activeIdx = idx"
              @click="execute(item)"
            >
              <div style="min-width: 0; flex: 1">
                <div style="display: flex; align-items: center; gap: 8px">
                  <span v-if="item.badge" class="badge" :class="item.badgeClass">{{ item.badge }}</span>
                  <strong class="truncate">{{ item.title }}</strong>
                </div>
                <div v-if="item.sub" class="mono muted truncate" style="margin-top: 2px">{{ item.sub }}</div>
              </div>
              <span class="muted" style="font-size: 11px">{{ item.group }}</span>
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
