<script setup lang="ts">
import { onMounted, onUnmounted } from "vue";
import SvgIcon from "./SvgIcon.vue";

const props = defineProps<{
  open: boolean;
  title: string;
  subtitle?: string;
  width?: string;
  center?: boolean;
}>();

const emit = defineEmits<{
  (e: "close"): void;
}>();

function onKey(ev: KeyboardEvent) {
  if (ev.key === "Escape" && props.open) {
    emit("close");
  }
}

onMounted(() => window.addEventListener("keydown", onKey));
onUnmounted(() => window.removeEventListener("keydown", onKey));
</script>

<template>
  <Teleport to="body">
    <Transition name="drawer-fade">
      <div v-if="open" class="drawer-backdrop" :class="{ 'is-center': center }" @click.self="emit('close')">
        <aside class="drawer-panel" :style="{ width: width || '540px' }">
          <header class="drawer-header">
            <div class="drawer-title-wrap">
              <h3>{{ title }}</h3>
              <p v-if="subtitle" class="muted mono">{{ subtitle }}</p>
            </div>
            <div class="drawer-head-actions">
              <slot name="actions" />
              <button class="icon-btn" title="关闭 (Esc)" @click="emit('close')">
                <SvgIcon name="close" :size="16" />
              </button>
            </div>
          </header>
          <div class="drawer-body">
            <slot />
          </div>
          <footer v-if="$slots.footer" class="drawer-footer">
            <slot name="footer" />
          </footer>
        </aside>
      </div>
    </Transition>
  </Teleport>
</template>
