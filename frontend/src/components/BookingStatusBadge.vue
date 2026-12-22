<script setup>
defineProps({
  /** 'pending', 'confirmed' or 'cancelled' */
  status: { type: String, required: true },
})

const STATUSES = {
  pending: { label: 'Awaiting payment', badge: 'badge-warning' },
  confirmed: { label: 'Confirmed', badge: 'badge-success' },
  cancelled: { label: 'Cancelled', badge: 'badge-neutral' },
}
</script>

<template>
  <span class="badge" :class="STATUSES[status]?.badge">
    {{ STATUSES[status]?.label ?? status }}
  </span>
</template>
