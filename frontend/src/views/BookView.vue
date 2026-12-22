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
    queryClient.invalidateQueries({ queryKey: ['bookings', 'list'] })
    // replace, so the back button can't return here and book twice
    router.replace({ name: 'booking', params: { id: created.id } })
  },
  // the room may have just been taken, so refresh what's available
  onError: () => queryClient.invalidateQueries({ queryKey: ['room-search'] }),
})
</script>

<template>
  <section class="card mx-auto max-w-lg bg-base-100 shadow-md">
    <div class="card-body gap-4">
      <h1 class="card-title text-2xl">Review your booking</h1>

      <template v-if="!choice">
        <p>This booking link is incomplete.</p>
        <RouterLink :to="{ name: 'search' }" class="link link-primary"
          >Search for a room</RouterLink
        >
      </template>
      <p v-else-if="checking" class="flex items-center gap-2">
        <span class="loading loading-sm loading-spinner"></span> Checking availability…
      </p>
      <div v-else-if="searchError" role="alert" class="alert alert-error alert-soft">
        {{ searchError.message }}
      </div>
      <template v-else-if="!roomType">
        <div role="alert" class="alert alert-warning alert-soft">
          Sorry, this room is no longer available for these dates.
        </div>
        <RouterLink :to="backToSearch" class="link link-primary">Back to search results</RouterLink>
      </template>
      <template v-else>
        <dl class="grid grid-cols-[max-content_1fr] gap-x-8 gap-y-2">
          <dt class="text-base-content/70">Room</dt>
          <dd class="font-medium">{{ roomType.name }}</dd>
          <dt class="text-base-content/70">Check-in</dt>
          <dd>{{ formatDate(choice.checkIn) }}</dd>
          <dt class="text-base-content/70">Check-out</dt>
          <dd>{{ formatDate(choice.checkOut) }}</dd>
          <dt class="text-base-content/70">Guests</dt>
          <dd>{{ choice.guests }}</dd>
          <dt class="text-base-content/70">Total</dt>
          <dd>
            <span class="font-bold">{{ formatPrice(roomType.total_price) }}</span> for {{ nights }}
            {{ nights === 1 ? 'night' : 'nights' }}
          </dd>
        </dl>
        <p class="text-sm text-base-content/70">
          We'll hold this room for a short time while you pay.
        </p>
        <div v-if="bookingError" role="alert" class="alert alert-error alert-soft">
          {{ bookingError.message }}
        </div>
        <div class="card-actions items-center justify-between">
          <RouterLink :to="backToSearch" class="btn btn-ghost">Back to search results</RouterLink>
          <button type="button" class="btn btn-primary" :disabled="booking" @click="confirm()">
            {{ booking ? 'Booking…' : 'Confirm Booking' }}
          </button>
        </div>
      </template>
    </div>
  </section>
</template>
