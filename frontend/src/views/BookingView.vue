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
  <section class="form-page">
    <p v-if="isPending">Loading…</p>
    <p v-else-if="error" class="form-error" role="alert">{{ error.message }}</p>
    <template v-else>
      <h1>Booking #{{ booking.id }}</h1>
      <p class="status">{{ STATUS_LABELS[booking.status] ?? booking.status }}</p>
      <p v-if="booking.status === 'pending'">
        Your room is being held. Online payment is coming soon; unpaid bookings are released after a
        short time.
      </p>
      <dl class="details">
        <dt>Room</dt>
        <dd>{{ roomType?.name ?? '…' }}</dd>
        <dt>Check-in</dt>
        <dd>{{ formatDate(booking.check_in) }}</dd>
        <dt>Check-out</dt>
        <dd>{{ formatDate(booking.check_out) }}</dd>
        <dt>Guests</dt>
        <dd>{{ booking.num_guests }}</dd>
        <dt>Total</dt>
        <dd>{{ formatPrice(booking.total_price) }}</dd>
      </dl>
      <RouterLink :to="{ name: 'search' }">Find another room</RouterLink>
    </template>
  </section>
</template>

<style scoped>
.status {
  font-weight: bold;
}

.details dt {
  font-weight: bold;
}

.details dd {
  margin: 0 0 0.75rem;
}
</style>
