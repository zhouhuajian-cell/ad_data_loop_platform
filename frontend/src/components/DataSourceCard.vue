<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { normalizeDisplayPath, useUiStore } from "../stores/ui";
import { useTasksStore } from "../stores/tasks";
import SvgIcon from "./SvgIcon.vue";

const props = defineProps<{
  module: "tsr" | "obj" | "gnd";
  modelValue: string;
  country: string;
}>();

const emit = defineEmits<{
  (e: "update:modelValue", v: string): void;
  (e: "update:country", v: string): void;
  (e: "checked", result: any | null): void;
}>();

const ui = useUiStore();
const tasksStore = useTasksStore();

const sourceTab = ref<"server" | "history">("server");
const checking = ref(false);
const checkError = ref("");
const checkResult = ref<any | null>(null);
const checkCache = new Map<string, any>();

const pathConversion = computed(() => normalizeDisplayPath(props.modelValue));

const recentForModule = computed(() =>
  ui.recentPaths.filter((p) => p.module === props.module || props.module === "tsr").slice(0, 4)
);

const historyPaths = computed(() => {
  const modUp = props.module.toUpperCase();
  const seen = new Set<string>();
  const list: Array<{ path: string; job: string; label: string; country: string; frames: number }> = [];
  for (const t of tasksStore.tasks) {
    if (t.module !== modUp || !t.source || seen.has(t.source)) continue;
    if (t.source.startsWith("/data/render")) continue;
    seen.add(t.source);
    list.push({
      path: t.source,
      job: t.job,
      label: t.displayName,
      country: t.country,
      frames: t.frames || t.n || 0,
    });
    if (list.length >= 12) break;
  }
  return list;
});

// Invalidate stale check result whenever path or module changes
watch(
  () => [props.modelValue, props.module],
  () => {
    const key = `${props.module}:${props.modelValue.trim()}`;
    const cached = checkCache.get(key) || null;
    checkResult.value = cached;
    checkError.value = "";
    emit("checked", cached);
  }
);

function pickPath(p: string, cc?: string) {
  emit("update:modelValue", p);
  if (cc) emit("update:country", cc);
  sourceTab.value = "server";
}

function applyConvertedPath() {
  if (pathConversion.value.converted) {
    emit("update:modelValue", pathConversion.value.normalized);
  }
}

async function runCheck() {
  const raw = props.modelValue.trim();
  if (!raw) {
    checkError.value = "请输入服务器挂载目录或 Windows 网络共享路径";
    return;
  }
  const key = `${props.module}:${raw}`;
  checking.value = true;
  checkError.value = "";
  try {
    let data: any;
    if (props.module === "tsr") {
      const r = await fetch(`/api/tsr/path_info?path=${encodeURIComponent(raw)}`, { cache: "no-store" });
      data = await r.json();
      if (!r.ok || !data.ok) throw new Error(data.error || `HTTP ${r.status}`);
    } else {
      const r = await fetch("/api/taskclip/inspect", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path: raw, module: props.module }),
      });
      data = await r.json();
      if (!r.ok || !data.ok) throw new Error(data.error || `HTTP ${r.status}`);
    }
    checkResult.value = data;
    checkCache.set(key, data);
    if (data.country) {
      emit("update:country", String(data.country).toUpperCase());
    }
    ui.rememberPath({
      path: data.path || raw,
      label: `${data.dir_name || (data.path || raw).split("/").pop() || "数据集"}`,
      module: props.module,
      country: data.country || props.country,
      frames: data.images ?? data.frames,
    });
    emit("checked", data);
  } catch (e) {
    checkResult.value = null;
    checkError.value = String((e as Error).message || e);
    emit("checked", null);
  } finally {
    checking.value = false;
  }
}

defineExpose({ runCheck });
</script>

<template>
  <section class="panel ds-card">
    <div class="panel-head-row">
      <h2>① 数据来源</h2>
      <div class="seg-mini">
        <button type="button" :class="{ active: sourceTab === 'server' }" @click="sourceTab = 'server'">
          服务器目录
        </button>
        <button
          type="button"
          :class="{ active: sourceTab === 'history' }"
          @click="sourceTab = 'history'; if (!tasksStore.initialized) tasksStore.fetchAll(true)"
        >
          历史任务复用
        </button>
      </div>
    </div>

    <template v-if="sourceTab === 'server'">
      <label class="field-label">数据路径</label>
      <div class="path-row">
        <input
          :value="modelValue"
          :placeholder="
            module === 'tsr'
              ? '例如 /mnt/to_label_new/05_tlts/待送标/result/芬兰(FI)-已仿真/day_2212'
              : '例如 /mnt/done_data_new/18_bev-obj/02_overseas/RU/03_comp/...'
          "
          @input="emit('update:modelValue', ($event.target as HTMLInputElement).value)"
          @keydown.enter.prevent="runCheck"
        />
        <button type="button" class="btn secondary" :disabled="checking" @click="runCheck">
          <SvgIcon name="search" :size="14" />
          <span>{{ checking ? "扫描中…" : "检查数据" }}</span>
        </button>
      </div>

      <div v-if="pathConversion.converted" class="path-convert-hint">
        <span>已识别 Windows 共享路径 → <code>{{ pathConversion.normalized }}</code></span>
        <button type="button" class="link-btn" @click="applyConvertedPath">替换为挂载路径</button>
      </div>

      <div v-if="recentForModule.length" class="recent-paths">
        <span class="muted">最近使用：</span>
        <button
          v-for="rp in recentForModule"
          :key="rp.path"
          type="button"
          class="chip-btn"
          :title="rp.path"
          @click="pickPath(rp.path, rp.country)"
        >
          {{ rp.label }}<template v-if="rp.frames"> · {{ rp.frames }}</template>
        </button>
      </div>
    </template>

    <div v-else class="history-picker">
      <div v-if="!historyPaths.length" class="muted" style="padding: 12px 0">
        暂无可复用的历史 {{ module.toUpperCase() }} 数据路径，请直接输入服务器目录。
      </div>
      <button
        v-for="hp in historyPaths"
        :key="hp.path"
        type="button"
        class="history-path-item"
        @click="pickPath(hp.path, hp.country)"
      >
        <div class="hp-top">
          <strong>{{ hp.label }}</strong>
          <span class="badge neutral">{{ hp.country || "—" }} · {{ hp.frames }} 帧</span>
        </div>
        <div class="mono muted truncate">{{ hp.path }}</div>
      </button>
    </div>

    <div v-if="checkError" class="alert-box danger" style="margin-top: 10px">
      <SvgIcon name="alert" :size="15" />
      <span>{{ checkError }}</span>
    </div>

    <div v-if="checkResult" class="check-card">
      <div class="check-head">
        <span class="check-ok"><SvgIcon name="check" :size="15" /> 数据检查通过</span>
        <span class="mono muted">{{ checkResult.dir_name || checkResult.camera || "已就绪" }}</span>
      </div>
      <div class="check-metrics">
        <div>
          <span>{{ module === "tsr" ? "原始图片" : "有效序列帧" }}</span>
          <b>{{ (checkResult.images ?? checkResult.frames ?? 0).toLocaleString() }} 张</b>
        </div>
        <div>
          <span>国家 / 地区</span>
          <b>{{ checkResult.country || country || "手动指定" }}</b>
        </div>
        <div v-if="checkResult.camera">
          <span>前向相机</span>
          <b class="mono">{{ checkResult.camera }}</b>
        </div>
        <div v-if="checkResult.calibration">
          <span>标定 / 点云同步</span>
          <b class="mono">{{ checkResult.max_time_offset_ms }} ms</b>
        </div>
      </div>
      <div class="mono muted truncate" style="margin-top: 6px" :title="checkResult.path">
        解析路径：{{ checkResult.path }}
      </div>
    </div>

    <div class="country-inline-row">
      <label class="field-label" style="margin: 0">国家 / 地区</label>
      <div class="country-quick">
        <input
          class="small-input mono"
          maxlength="2"
          :value="country"
          placeholder="FI"
          @input="emit('update:country', ($event.target as HTMLInputElement).value.toUpperCase())"
        />
        <button
          v-for="cc in ['FI', 'CN', 'TH', 'RU', 'DE']"
          :key="cc"
          type="button"
          class="chip-btn"
          :class="{ active: country.toUpperCase() === cc }"
          @click="emit('update:country', cc)"
        >
          {{ cc }}
        </button>
      </div>
    </div>
  </section>
</template>
