<script setup lang="ts">
import { useRequirements } from "../requirements";
import { computed, watch } from "vue";
import { useRoute } from "vue-router";
import { centers } from "../navigation";
import { useTasksStore } from "../stores/tasks";

const route = useRoute();
const preview = document.documentElement.hasAttribute("data-centers-preview");
const tasks = useTasksStore();
const { rows, source, busy, error, load, gap } = useRequirements();
watch(() => route.path, path => { if (path === "/") void load(); }, {immediate:true});
const center = computed(() => centers.find(item => item.to === route.path));
const sections = computed(() => center.value && center.value.to !== "/" ? [center.value] : centers.slice(1));
</script>

<template>
  <div class="page hub">
    <div class="page-head">
      <h1>{{ center?.label }}</h1>
      <router-link v-if="!preview" class="btn secondary" to="/tasks">
        全局任务 · {{ tasks.error ? "加载失败" : tasks.initialized ? "队列 " + tasks.activeCount : "加载中" }}
      </router-link>
    </div>
    <section v-if="route.path === '/'" class="panel overview">
      <router-link class="btn" to="/requirements">需求工作台 →</router-link>
      <span v-if="busy">正在读取需求…</span>
      <template v-else-if="error">{{ error }} <button class="btn secondary" @click="load">重试</button></template>
      <template v-else>
        <strong>{{ rows.length }} 条需求 · 当前估算缺口 {{ gap }} 张</strong>
        <span>已有冻结清单 {{ rows.filter(r => r.manifest_id).length }} 条</span>
        <small>{{ source }}</small>
      </template>
    </section>
    <router-link v-else-if="route.path !== '/delivery-center'" class="btn overview"
      :to="{path:'/requirements', query:{...route.query, from:route.path.slice(1)}}">
      从{{ center?.label }}进入需求工作台
    </router-link>
    <div class="sections">
      <section class="panel" v-for="item in sections" :key="item.to">
        <h2 v-if="route.path === '/'"><router-link :to="item.to">{{ item.label }} →</router-link></h2>
        <a v-if="item.extension" class="entry" :href="item.extension.href">
          {{ item.extension.label }} <span aria-hidden="true">›</span>
        </a>
        <p v-if="item.to === '/quality'">在任务操作菜单中选择「查看数据质量报告」或「查看结果与诊断」。</p>
        <router-link class="entry" v-for="link in item.links" :key="link.to" :to="link.to">
          {{ link.label }} <span aria-hidden="true">›</span>
        </router-link>
      </section>
    </div>
    <section v-if="!preview && route.path === '/quality'" class="panel">
      <h2>近期任务 · 查看质量报告</h2>
      <p v-if="tasks.error">任务加载失败，请到全局任务重试。</p>
      <p v-else-if="!tasks.initialized">正在加载任务…</p>
      <p v-else-if="!tasks.tasks.length">暂无任务</p>
      <template v-else>
        <router-link class="entry" v-for="task in tasks.tasks.slice(0, 8)" :key="task.job"
          :to="{ name: 'quality', params: { job: task.job } }">
          {{ task.job }} <span>{{ task.module }}</span>
        </router-link>
      </template>
    </section>
  </div>
</template>

<style scoped>
.overview { display:flex; align-items:center; flex-wrap:wrap; gap:14px; margin-bottom:16px; overflow-wrap:anywhere; }
.overview small { color:var(--warn); }
.hub { max-width: 1200px; }
.sections { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr)); gap: 16px; margin-bottom: 16px; }
.panel { padding: 20px; }
h1 { font-size: 22px; }
h2 { font-size: 16px; margin: 0 0 14px; }
p { line-height: 1.65; color: var(--muted); }
.entry { display: flex; justify-content: space-between; gap: 12px; overflow-wrap: anywhere; padding: 12px 4px; border-bottom: 1px solid var(--border); }
.entry:hover { background: var(--bg); }
</style>
