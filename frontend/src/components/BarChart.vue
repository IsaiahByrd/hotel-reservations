<script setup>
import { computed } from 'vue'

const props = defineProps({
  /** shown above the chart and read out by screen readers */
  title: { type: String, required: true },
  /** `{key, label, value, valueLabel}` per bar, in order; `valueLabel` is the formatted value */
  bars: { type: Array, required: true },
  /** the value at the top of the chart */
  max: { type: Number, required: true },
  /** the label for `max`, e.g. "100%" */
  maxLabel: { type: String, required: true },
})

// a negative value (more refunded than paid) draws as no bar; its tooltip shows the real value
const height = (value) => `${(Math.min(Math.max(value, 0), props.max) / props.max) * 100}%`

const first = computed(() => props.bars[0])
const last = computed(() => props.bars.at(-1))
</script>

<template>
  <figure class="flex flex-col gap-3 rounded-box bg-base-100 p-6 shadow-sm">
    <figcaption class="font-medium">{{ title }}</figcaption>
    <div class="grid grid-cols-[auto_1fr] gap-x-2 gap-y-1">
      <div
        class="flex h-40 flex-col justify-between text-right text-xs text-base-content/70"
        aria-hidden="true"
      >
        <span class="-translate-y-1/2">{{ maxLabel }}</span>
        <span class="translate-y-1/2">0</span>
      </div>
      <div
        role="group"
        :aria-label="title"
        class="flex h-40 min-w-0 flex-1 items-end gap-0.5 border-t border-b border-t-base-200 border-b-base-300"
      >
        <div
          v-for="bar in bars"
          :key="bar.key"
          tabindex="0"
          class="tooltip flex h-full min-w-0 flex-1 items-end justify-center rounded-sm focus-visible:outline-2 focus-visible:outline-primary"
          :data-tip="`${bar.label}: ${bar.valueLabel}`"
          :aria-label="`${bar.label}: ${bar.valueLabel}`"
        >
          <div
            class="w-full max-w-6 rounded-t bg-primary"
            :style="{ height: height(bar.value) }"
          ></div>
        </div>
      </div>
      <div
        v-if="first"
        class="col-start-2 flex justify-between text-xs text-base-content/70"
        aria-hidden="true"
      >
        <span>{{ first.label }}</span>
        <span v-if="bars.length > 1">{{ last.label }}</span>
      </div>
    </div>
  </figure>
</template>
