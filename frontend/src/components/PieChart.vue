<script setup lang="ts">
import { computed } from "vue";
const props = defineProps<{ items: { name: string; count: number }[] }>();
const colors = ["#3b82f6", "#22c55e", "#f59e0b", "#a855f7", "#ec4899", "#06b6d4", "#84cc16", "#f97316", "#6366f1", "#14b8a6"];
const total = computed(() => props.items.reduce((s, x) => s + Number(x.count || 0), 0));
const slices = computed(() => {
  const t = total.value || 1; let acc = 0;
  return props.items.slice(0, 12).map((x, i) => {
    const from = acc / t * 360; acc += Number(x.count || 0);
    return { ...x, color: colors[i % colors.length], pct: Number(x.count || 0) / t * 100 };
  });
});
const conic = computed(() => {
  let acc = 0; const t = total.value || 1;
  return "conic-gradient(" + (slices.value.map(s => {
    const from = acc / t * 360; acc += s.count;
    return `${s.color} ${from}deg ${acc / t * 360}deg`;
  }).join(",") || "#253247 0deg 360deg") + ")";
});
</script>
<template>
  <div class="pie-chart">
    <div class="pie" :style="{ background: conic }"><div class="pie-hole" /></div>
    <div class="pie-legend">
      <div v-for="s in slices" :key="s.name" class="legend-row">
        <i :style="{ background: s.color }" /><span :title="s.name">{{ s.name }}</span>
        <b>{{ s.count }}</b><em>{{ s.pct.toFixed(1) }}%</em>
      </div>
      <div v-if="!slices.length" class="muted" style="padding:16px">暂无数据</div>
    </div>
  </div>
</template>
<style scoped>
.pie-chart{display:flex;align-items:center;gap:20px;padding:8px 0}
.pie{width:138px;height:138px;border-radius:50%;position:relative;flex:none}
.pie-hole{position:absolute;inset:32px;border-radius:50%;background:#0f1927}
.pie-legend{flex:1;min-width:0;max-height:240px;overflow:auto}
.legend-row{display:grid;grid-template-columns:10px minmax(0,1fr) 44px 48px;gap:8px;align-items:center;font-size:12px;margin:7px 0}
.legend-row i{width:9px;height:9px;border-radius:3px}
.legend-row span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text-muted)}
.legend-row b{text-align:right}.legend-row em{text-align:right;font-style:normal;color:var(--text-muted);font-size:11px}
</style>
