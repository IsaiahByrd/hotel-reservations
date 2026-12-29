<script setup>
import { useId } from 'vue'

defineProps({
  title: { type: String, required: true },
  submitLabel: { type: String, required: true },
  pendingLabel: { type: String, default: 'Saving…' },
  pending: { type: Boolean, default: false },
  /** the failed request's ApiError, shown above the buttons */
  error: { type: Object, default: null },
  /** red submit button, for deleting */
  danger: { type: Boolean, default: false },
})
const emit = defineEmits(['submit', 'close'])

const titleId = useId()
</script>

<template>
  <div class="modal-open modal" role="dialog" aria-modal="true" :aria-labelledby="titleId">
    <form class="modal-box flex flex-col gap-4" @submit.prevent="emit('submit')">
      <h2 :id="titleId" class="text-lg font-bold">{{ title }}</h2>
      <slot />
      <div v-if="error" role="alert" class="alert alert-error alert-soft">
        {{ error.message }}
      </div>
      <div class="modal-action mt-0">
        <button type="button" class="btn btn-ghost" :disabled="pending" @click="emit('close')">
          Cancel
        </button>
        <button
          type="submit"
          class="btn"
          :class="danger ? 'btn-error' : 'btn-primary'"
          :disabled="pending"
        >
          {{ pending ? pendingLabel : submitLabel }}
        </button>
      </div>
    </form>
  </div>
</template>
