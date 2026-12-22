<script setup>
import { computed } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { useQuery } from '@tanstack/vue-query'

import { listBookings } from '@/api/bookings'
import { listRoomTypes } from '@/api/rooms'
import BookingStatusBadge from '@/components/BookingStatusBadge.vue'
import { useAuthStore } from '@/stores/auth'
import { formatDate, formatPrice } from '@/utils/roomSearch'

const auth = useAuthStore()
const route = useRoute()

// the tab lives in the URL so the back button and bookmarks keep it
const when = computed(() => (route.query.when === 'past' ? 'past' : 'upcoming'))

const {
  data: bookings,
  error,
  isPending,
} = useQuery({
  queryKey: computed(() => ['bookings', 'list', when.value]),
  queryFn: () => listBookings(when.value),
})

// administrators get every guest's bookings; this page only shows their own
const myBookings = computed(() => bookings.value?.filter((b) => b.guest === auth.user.id))

// bookings only carry the room type's id, so look the names up in one request
const { data: roomTypes } = useQuery({ queryKey: ['room-types'], queryFn: listRoomTypes })
const roomTypeNames = computed(
  () => new Map((roomTypes.value ?? []).map((roomType) => [roomType.id, roomType.name])),
)
</script>

<template>
  <section class="flex flex-col gap-6">
    <h1 class="text-3xl font-bold">My bookings</h1>

    <div role="tablist" class="tabs-box tabs w-fit gap-2">
      <RouterLink
        role="tab"
        class="tab"
        :class="{ 'tab-active': when === 'upcoming' }"
        :to="{ query: {} }"
      >
        Upcoming
      </RouterLink>
      <RouterLink
        role="tab"
        class="tab"
        :class="{ 'tab-active': when === 'past' }"
        :to="{ query: { when: 'past' } }"
      >
        Past
      </RouterLink>
    </div>

    <p v-if="isPending" class="flex items-center gap-2">
      <span class="loading loading-sm loading-spinner"></span> Loading…
    </p>
    <div v-else-if="error" role="alert" class="alert alert-error alert-soft">
      {{ error.message }}
    </div>
    <div v-else-if="myBookings.length === 0" class="flex flex-col items-start gap-4">
      <template v-if="when === 'upcoming'">
        <p class="text-base-content/70">You have no upcoming bookings.</p>
        <RouterLink :to="{ name: 'search' }" class="btn btn-primary">Find a Room</RouterLink>
      </template>
      <p v-else class="text-base-content/70">You have no past or cancelled bookings.</p>
    </div>
    <ul v-else class="flex flex-col gap-4">
      <li v-for="booking in myBookings" :key="booking.id" class="card bg-base-100 shadow-sm">
        <div class="card-body gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div class="flex flex-col gap-1">
            <div class="flex flex-wrap items-center gap-2">
              <h2 class="card-title">{{ roomTypeNames.get(booking.room_type) ?? 'Room' }}</h2>
              <BookingStatusBadge :status="booking.status" />
            </div>
            <p>{{ formatDate(booking.check_in) }} → {{ formatDate(booking.check_out) }}</p>
            <p class="text-sm text-base-content/70">
              {{ booking.num_guests }} {{ booking.num_guests === 1 ? 'guest' : 'guests' }} ·
              {{ formatPrice(booking.total_price) }}
            </p>
          </div>
          <RouterLink
            :to="{ name: 'booking', params: { id: booking.id } }"
            class="btn shrink-0 btn-outline"
          >
            View Booking
          </RouterLink>
        </div>
      </li>
    </ul>
  </section>
</template>
