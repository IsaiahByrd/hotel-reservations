<script setup>
import { reactive, ref, watch } from 'vue'

import { todayISO } from '@/utils/roomSearch'

const props = defineProps({
  /** dates and guests to show, e.g. from the URL; null leaves the form as it is */
  stay: { type: Object, default: null },
})
const emit = defineEmits(['search'])

const form = reactive({ checkIn: '', checkOut: '', guests: 1 })
const formError = ref('')
const today = todayISO()

// keep the form in step with the page (back button, opened links)
watch(
  () => props.stay,
  (value) => {
    if (value) Object.assign(form, value)
  },
  { immediate: true },
)

function submit() {
  if (form.checkOut <= form.checkIn) {
    formError.value = 'Check-out must be after check-in.'
    return
  }
  formError.value = ''
  emit('search', { ...form })
}
</script>

<template>
  <div class="flex flex-col gap-4">
    <form class="card bg-base-100 shadow-sm" @submit.prevent="submit">
      <div class="card-body grid gap-4 sm:grid-cols-[1fr_1fr_8rem_auto] sm:items-end">
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">Check-in</span>
          <input v-model="form.checkIn" type="date" class="input w-full" :min="today" required />
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">Check-out</span>
          <input
            v-model="form.checkOut"
            type="date"
            class="input w-full"
            :min="form.checkIn || today"
            required
          />
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">Guests</span>
          <input
            v-model.number="form.guests"
            type="number"
            class="input w-full"
            min="1"
            max="20"
            required
          />
        </label>
        <button type="submit" class="btn btn-primary">Search</button>
      </div>
    </form>
    <div v-if="formError" role="alert" class="alert alert-error alert-soft">{{ formError }}</div>
  </div>
</template>
