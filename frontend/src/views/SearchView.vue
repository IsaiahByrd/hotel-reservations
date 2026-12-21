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
  <section class="search-page">
    <h1>Find a room</h1>

    <form class="form search-form" @submit.prevent="submit">
      <label>
        Check-in
        <input v-model="form.checkIn" type="date" :min="today" required />
      </label>
      <label>
        Check-out
        <input v-model="form.checkOut" type="date" :min="form.checkIn || today" required />
      </label>
      <label>
        Guests
        <input v-model.number="form.guests" type="number" min="1" max="20" required />
      </label>
      <button type="submit">Search</button>
    </form>
    <p v-if="formError" class="form-error" role="alert">{{ formError }}</p>

    <p v-if="!search">Choose your dates to see which rooms are available.</p>
    <p v-else-if="isFetching">Searching…</p>
    <p v-else-if="error" class="form-error" role="alert">{{ error.message }}</p>
    <p v-else-if="roomTypes?.length === 0">
      No rooms are available for those dates. Try different dates or fewer guests.
    </p>
    <ul v-else-if="roomTypes" class="results">
      <li v-for="roomType in roomTypes" :key="roomType.id" class="result">
        <h2>{{ roomType.name }}</h2>
        <p>{{ roomType.description }}</p>
        <p>Sleeps up to {{ roomType.max_guests }}</p>
        <p class="price">
          <strong>{{ formatPrice(roomType.total_price) }}</strong>
          for {{ nights }} {{ nights === 1 ? 'night' : 'nights' }} ({{
            formatPrice(roomType.base_price)
          }}
          per night)
        </p>
        <RouterLink :to="bookingLink(roomType)" class="button-link">Book This Room</RouterLink>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.search-page {
  max-width: 48rem;
  margin: 2rem auto;
  padding: 0 1rem;
}

.search-form {
  flex-direction: row;
  flex-wrap: wrap;
  align-items: flex-end;
}

.search-form label {
  flex: 1 1 10rem;
}

.results {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  padding: 0;
  list-style: none;
}

.result {
  padding: 1rem;
  border: 1px solid #ddd;
  border-radius: 4px;
}

.result h2 {
  margin-top: 0;
}

.price {
  margin-bottom: 0;
}
</style>
