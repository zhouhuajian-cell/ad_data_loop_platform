<script setup lang="ts">
import { useUiStore } from "../stores/ui";
import SvgIcon from "./SvgIcon.vue";

const ui = useUiStore();
</script>

<template>
  <Teleport to="body">
    <div class="toast-stack" aria-live="polite">
      <TransitionGroup name="toast-slide">
        <div
          v-for="t in ui.toasts"
          :key="t.id"
          class="toast-item"
          :class="t.kind"
          @click="ui.dismissToast(t.id)"
        >
          <SvgIcon :name="t.kind === 'error' ? 'alert' : 'check'" :size="15" />
          <span>{{ t.message }}</span>
        </div>
      </TransitionGroup>
    </div>
  </Teleport>
</template>
