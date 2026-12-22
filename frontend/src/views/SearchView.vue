<script setup>
import { computed } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { useQuery } from '@tanstack/vue-query'

import { roomSearchKey, searchAvailableRoomTypes } from '@/api/bookings'
import RoomTypeResult from '@/components/RoomTypeResult.vue'
import StayForm from '@/components/StayForm.vue'
import { nightsBetween, parseSearchQuery } from '@/utils/roomSearch'

const route = useRoute()
const router = useRouter()

// the URL is the source of truth, so searches can be bookmarked and shared
const search = computed(() => parseSearchQuery(route.query))

function submit({ checkIn, checkOut, guests }) {
  router.push({ query: { check_in: checkIn, check_out: checkOut, guests: String(guests) } })
}

const {
  data: roomTypes,
  error,
  isFetching,
} = useQuery({
  queryKey: computed(() => roomSearchKey(search.value)),
  queryFn: () => searchAvailableRoomTypes(search.value),
  enabled: computed(() => search.value !== null),
})

/** Link to the booking page for a room type, carrying the search along. */
function bookingLink(roomType) {
  return { name: 'book', query: { ...route.query, room_type: String(roomType.id) } }
}

const nights = computed(() =>
  search.value ? nightsBetween(search.value.checkIn, search.value.checkOut) : 0,
)
</script>

<template>
  <section class="flex flex-col gap-6">
    <h1 class="text-3xl font-bold">Find a room</h1>

    <StayForm :stay="search" @search="submit" />

    <p v-if="!search" class="text-base-content/70">
      Choose your dates to see which rooms are available.
    </p>
    <p v-else-if="isFetching" class="flex items-center gap-2">
      <span class="loading loading-sm loading-spinner"></span> Searching…
    </p>
    <div v-else-if="error" role="alert" class="alert alert-error alert-soft">
      {{ error.message }}
    </div>
    <p v-else-if="roomTypes?.length === 0" class="text-base-content/70">
      No rooms are available for those dates. Try different dates or fewer guests.
    </p>
    <ul v-else-if="roomTypes" class="flex flex-col gap-4">
      <li v-for="roomType in roomTypes" :key="roomType.id">
        <RoomTypeResult :room-type="roomType" :nights="nights">
          <RouterLink :to="bookingLink(roomType)" class="btn btn-primary">
            Book This Room
          </RouterLink>
        </RoomTypeResult>
      </li>
    </ul>
  </section>
</template>
