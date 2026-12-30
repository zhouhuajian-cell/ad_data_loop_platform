<script setup lang="ts">
defineProps<{title:string;startLabel:string;disabled:boolean;advanced:boolean;adjusted:boolean;tasks:string;taskLabel:string;newProject?:()=>void}>();
defineEmits<{start:[];toggle:[]}>();
</script>
<template>
 <form class="mining-controls" @submit.prevent="!disabled&&$emit('start')">
  <strong>{{title}}</strong>
  <slot/>
  <button type="submit" class="btn" :disabled="disabled">{{startLabel}}</button>
  <button type="button" class="mining-more" :aria-expanded="advanced" @click="$emit('toggle')">
   {{advanced?'收起':'更多选项'}}{{!advanced&&adjusted?' · 已调整':''}} {{advanced?'▴':'▾'}}
  </button>
  <button v-if="newProject" type="button" class="mining-more" @click="newProject">新建项目</button>
  <router-link v-else :to="tasks">{{taskLabel}}</router-link>
 </form>
</template>
<style scoped>
.mining-controls{display:flex;align-items:center;flex-wrap:wrap;gap:10px;min-width:0}
.mining-controls strong,.mining-controls button,.mining-controls a{white-space:nowrap}
.mining-controls a,.mining-more{font-size:13px;text-decoration:none;color:var(--text-muted,#9bb0c4)}
.mining-more{background:transparent;border:0;cursor:pointer;padding:6px}
.mining-more:hover,.mining-controls a:hover{color:var(--text);background:#419bec23}
@media(max-width:720px){.mining-controls{gap:8px}}
</style>
