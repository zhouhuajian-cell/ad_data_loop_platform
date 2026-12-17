<script setup lang="ts">
import { useRoute } from "vue-router";
const route = useRoute();
const nav = [
  { key: "workbench", label: "仿真工作台", to: "/workbench", status: "" },
  { key: "tasks", label: "任务中心", to: "/tasks", status: "" },
  { key: "delivery", label: "数据交付", to: "/delivery", status: "" },
  { key: "library", label: "素材库", to: "/library", status: "" },
  { key: "studio", label: "素材工坊", status: "1.22" },
  { key: "settings", label: "系统配置", status: "" },
];
</script>

<template>
  <div class="shell">
    <header class="topbar">
      <div class="brand">
        <span class="brand-mark">◈</span>
        <strong>PerceptionSim</strong>
        <span class="muted">感知仿真平台</span>
        <span class="version">2.0 · v2 试点</span>
      </div>
      <div class="top-actions">
        <a class="legacy-link" href="/legacy/">旧版工作台（legacy）</a>
      </div>
    </header>
    <div class="body">
      <aside class="sidebar">
        <nav>
          <component
            :is="item.to ? 'router-link' : 'span'"
            v-for="item in nav"
            :key="item.key"
            :to="item.to"
            class="nav-item"
            :class="{ active: item.to && route.path.startsWith(item.to) }"
          >
            {{ item.label }}
            <small v-if="item.status">{{ item.status }}</small>
          </component>
        </nav>
        <div class="side-foot">PerceptionSim v2 试点<br />旧版入口保留在右上角</div>
      </aside>
      <main class="content">
        <router-view />
      </main>
    </div>
  </div>
</template>
