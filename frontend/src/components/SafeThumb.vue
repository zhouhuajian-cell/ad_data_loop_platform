<script setup lang="ts">
import { ref, watch } from "vue";

const props = defineProps<{
  src: string;
  alt?: string;
  label?: string;
  fit?: "contain" | "cover";
}>();

const failed = ref(false);
const loaded = ref(false);

watch(
  () => props.src,
  () => {
    failed.value = false;
    loaded.value = false;
  }
);
</script>

<template>
  <div class="safe-thumb" :class="{ loaded }">
    <img
      v-if="!failed && src"
      :src="src"
      :alt="alt || label || ''"
      loading="lazy"
      decoding="async"
      :style="{ objectFit: fit || 'contain' }"
      @load="loaded = true"
      @error="failed = true"
    />
    <div v-else class="safe-thumb-fallback" :title="label || alt || '暂无预览'">
      <span>{{ (label || alt || "ASSET").slice(0, 10) }}</span>
    </div>
  </div>
</template>
