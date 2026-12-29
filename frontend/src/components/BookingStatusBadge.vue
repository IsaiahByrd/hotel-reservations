<script setup>
import { BOOKING_STATUSES } from '@/utils/bookingStatus'

defineProps({
  /** 'pending', 'confirmed' or 'cancelled' */
  status: { type: String, required: true },
})
</script>

<template>
  <span class="badge" :class="BOOKING_STATUSES[status]?.badge">
    {{ BOOKING_STATUSES[status]?.label ?? status }}
  </span>
</template>
