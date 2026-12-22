<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { useQuery } from '@tanstack/vue-query'

import { roomSearchKey, searchAvailableRoomTypes } from '@/api/bookings'
import { formatPrice, nightsBetween, parseSearchQuery, todayISO } from '@/utils/roomSearch'

const route = useRoute()
const router = useRouter()

// the URL is the source of truth, so searches can be bookmarked and shared
const search = computed(() => parseSearchQuery(route.query))

const form = reactive({ checkIn: '', checkOut: '', guests: 1 })
const formError = ref('')
const today = todayISO()

// keep the form in step with the URL (back button, opened links)
watch(
  search,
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
  router.push({
    query: { check_in: form.checkIn, check_out: form.checkOut, guests: String(form.guests) },
  })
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
      <li v-for="roomType in roomTypes" :key="roomType.id" class="card bg-base-100 shadow-sm">
        <div class="card-body gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div class="flex flex-col gap-1">
            <h2 class="card-title">{{ roomType.name }}</h2>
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
            </p>
            <RouterLink :to="bookingLink(roomType)" class="btn btn-primary">
              Book This Room
            </RouterLink>
          </div>
        </div>
      </li>
    </ul>
  </section>
</template>
