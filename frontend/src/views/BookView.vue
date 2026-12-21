<script setup>
import { computed } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'

import { createBooking, roomSearchKey, searchAvailableRoomTypes } from '@/api/bookings'
import { formatDate, formatPrice, nightsBetween, parseBookingQuery } from '@/utils/roomSearch'

const route = useRoute()
const router = useRouter()
const queryClient = useQueryClient()

// the choice lives in the URL so it survives a reload or logging in again
const choice = computed(() => parseBookingQuery(route.query))
const search = computed(() => {
  if (!choice.value) return null
  const { checkIn, checkOut, guests } = choice.value
  return { checkIn, checkOut, guests }
})

// shares the search page's cache, but still refetches so availability is current
const {
  data: roomTypes,
  error: searchError,
  isPending: checking,
} = useQuery({
  queryKey: computed(() => roomSearchKey(search.value)),
  queryFn: () => searchAvailableRoomTypes(search.value),
  enabled: computed(() => search.value !== null),
})

const roomType = computed(() => roomTypes.value?.find((r) => r.id === choice.value.roomTypeId))
const nights = computed(() =>
  search.value ? nightsBetween(search.value.checkIn, search.value.checkOut) : 0,
)
const backToSearch = computed(() => {
  const { check_in, check_out, guests } = route.query
  return { name: 'search', query: { check_in, check_out, guests } }
})

const {
  mutate: confirm,
  isPending: booking,
  error: bookingError,
} = useMutation({
  mutationFn: () => createBooking(choice.value),
  onSuccess: (created) => {
    queryClient.invalidateQueries({ queryKey: ['room-search'] })
    // replace, so the back button can't return here and book twice
    router.replace({ name: 'booking', params: { id: created.id } })
  },
  // the room may have just been taken, so refresh what's available
  onError: () => queryClient.invalidateQueries({ queryKey: ['room-search'] }),
})
</script>

<template>
  <section class="form-page">
    <h1>Review your booking</h1>

    <template v-if="!choice">
      <p>This booking link is incomplete.</p>
      <RouterLink :to="{ name: 'search' }">Search for a room</RouterLink>
    </template>
    <p v-else-if="checking">Checking availability…</p>
    <p v-else-if="searchError" class="form-error" role="alert">{{ searchError.message }}</p>
    <template v-else-if="!roomType">
      <p>Sorry, this room is no longer available for these dates.</p>
      <RouterLink :to="backToSearch">Back to search results</RouterLink>
    </template>
    <template v-else>
      <dl class="details">
        <dt>Room</dt>
        <dd>{{ roomType.name }}</dd>
        <dt>Check-in</dt>
        <dd>{{ formatDate(choice.checkIn) }}</dd>
        <dt>Check-out</dt>
        <dd>{{ formatDate(choice.checkOut) }}</dd>
        <dt>Guests</dt>
        <dd>{{ choice.guests }}</dd>
        <dt>Total</dt>
        <dd>
          {{ formatPrice(roomType.total_price) }} for {{ nights }}
          {{ nights === 1 ? 'night' : 'nights' }}
        </dd>
      </dl>
      <p>We'll hold this room for a short time while you pay.</p>
      <p v-if="bookingError" class="form-error" role="alert">{{ bookingError.message }}</p>
      <div class="actions">
        <button type="button" :disabled="booking" @click="confirm()">
          {{ booking ? 'Booking…' : 'Confirm Booking' }}
        </button>
        <RouterLink :to="backToSearch">Back to search results</RouterLink>
      </div>
    </template>
  </section>
</template>

<style scoped>
.details dt {
  font-weight: bold;
}

.details dd {
  margin: 0 0 0.75rem;
}

.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 1rem;
  align-items: center;
}

.actions button {
  padding: 0.75rem 1.5rem;
  font-size: 1rem;
}
</style>
