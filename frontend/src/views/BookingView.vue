<script setup>
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import { useQuery } from '@tanstack/vue-query'

import { getBooking } from '@/api/bookings'
import { getRoomType } from '@/api/rooms'
import { formatDate, formatPrice } from '@/utils/roomSearch'

const props = defineProps({ id: { type: String, required: true } })

const STATUS_LABELS = {
  pending: 'Awaiting payment',
  confirmed: 'Confirmed',
  cancelled: 'Cancelled',
}

const STATUS_BADGES = {
  pending: 'badge-warning',
  confirmed: 'badge-success',
  cancelled: 'badge-neutral',
}

const {
  data: booking,
  error,
  isPending,
} = useQuery({
  queryKey: computed(() => ['bookings', props.id]),
  queryFn: () => getBooking(props.id),
})

// the booking only has the room type's id, so fetch its name
const { data: roomType } = useQuery({
  queryKey: computed(() => ['room-types', booking.value?.room_type]),
  queryFn: () => getRoomType(booking.value.room_type),
  enabled: computed(() => Boolean(booking.value)),
})
</script>

<template>
  <section class="card mx-auto max-w-lg bg-base-100 shadow-md">
    <div class="card-body gap-4">
      <p v-if="isPending" class="flex items-center gap-2">
        <span class="loading loading-sm loading-spinner"></span> Loading…
      </p>
      <div v-else-if="error" role="alert" class="alert alert-error alert-soft">
        {{ error.message }}
      </div>
      <template v-else>
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h1 class="card-title text-2xl">Booking #{{ booking.id }}</h1>
          <span class="badge" :class="STATUS_BADGES[booking.status]">
            {{ STATUS_LABELS[booking.status] ?? booking.status }}
          </span>
        </div>
        <div v-if="booking.status === 'pending'" role="status" class="alert alert-info alert-soft">
          Your room is being held. Online payment is coming soon; unpaid bookings are released after
          a short time.
        </div>
        <dl class="grid grid-cols-[max-content_1fr] gap-x-8 gap-y-2">
          <dt class="text-base-content/70">Room</dt>
          <dd class="font-medium">{{ roomType?.name ?? '…' }}</dd>
          <dt class="text-base-content/70">Check-in</dt>
          <dd>{{ formatDate(booking.check_in) }}</dd>
          <dt class="text-base-content/70">Check-out</dt>
          <dd>{{ formatDate(booking.check_out) }}</dd>
          <dt class="text-base-content/70">Guests</dt>
          <dd>{{ booking.num_guests }}</dd>
          <dt class="text-base-content/70">Total</dt>
          <dd class="font-bold">{{ formatPrice(booking.total_price) }}</dd>
        </dl>
        <div class="card-actions">
          <RouterLink :to="{ name: 'search' }" class="btn btn-ghost">Find Another Room</RouterLink>
        </div>
      </template>
    </div>
  </section>
</template>
