<script setup>
import { formatPrice } from '@/utils/roomSearch'

defineProps({
  /** a room type from the search, with total_price for the stay */
  roomType: { type: Object, required: true },
  nights: { type: Number, required: true },
})
</script>

<template>
  <div class="card bg-base-100 shadow-sm">
    <div class="card-body gap-4 sm:flex-row sm:items-center sm:justify-between">
      <div class="flex flex-col gap-1">
        <div class="flex flex-wrap items-center gap-2">
          <h2 class="card-title">{{ roomType.name }}</h2>
          <slot name="badge" />
        </div>
        <p>{{ roomType.description }}</p>
        <p class="text-sm text-base-content/70">Sleeps up to {{ roomType.max_guests }}</p>
      </div>
      <div class="flex shrink-0 flex-col gap-2 sm:items-end">
        <p class="sm:text-right">
          <span class="text-xl font-bold">{{ formatPrice(roomType.total_price) }}</span>
          for {{ nights }} {{ nights === 1 ? 'night' : 'nights' }}
          <span class="block text-sm text-base-content/70">
            {{ formatPrice(roomType.base_price) }} per night
          </span>
          <slot name="note" />
        </p>
        <!-- the action button -->
        <slot />
      </div>
    </div>
  </div>
</template>
