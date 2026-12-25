<script setup lang="ts">
defineProps<{modelValue:string;clip?:boolean;disabled?:boolean}>();
defineEmits<{'update:modelValue':[value:string]}>();
</script>
<template>
 <label class="mining-sort">排序
  <select :value="modelValue" aria-label="挖掘结果排序" :disabled="disabled"
   @change="$emit('update:modelValue',($event.target as HTMLSelectElement).value)">
   <option value="priority">{{clip?'优先复核 → 普通 → 补充':'优先复核 → 扩展匹配'}}</option>
   <option value="score_desc">分数从高到低</option>
   <option value="score_asc">分数从低到高</option>
   <option value="time_asc">时间从早到晚</option>
   <option value="time_desc">时间从晚到早</option>
  </select>
 </label>
</template>
<style scoped>
.mining-sort{display:inline-flex;align-items:center;gap:8px;font-size:14px;white-space:nowrap}
.mining-sort select{height:34px;font:inherit;padding:0 8px;background:#101a26;color:inherit;border:1px solid var(--border);border-radius:6px}
</style>
