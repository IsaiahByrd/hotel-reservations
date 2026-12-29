<script setup>
import { computed, reactive, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { useQuery } from '@tanstack/vue-query'

import { BOOKING_FILTERS, searchBookings } from '@/api/bookings'
import BookingStatusBadge from '@/components/BookingStatusBadge.vue'
import { BOOKING_STATUSES } from '@/utils/bookingStatus'
import { formatDate, formatPrice } from '@/utils/roomSearch'

const route = useRoute()
const router = useRouter()

const SORTS = [
  { value: '', label: 'Check-in, latest first' },
  { value: 'check_in', label: 'Check-in, earliest first' },
  { value: '-created_at', label: 'Booked, newest first' },
  { value: 'created_at', label: 'Booked, oldest first' },
  { value: '-total_price', label: 'Total, highest first' },
  { value: 'total_price', label: 'Total, lowest first' },
]

// the filters live in the URL so a filtered view can be bookmarked or shared
const applied = computed(() =>
  Object.fromEntries(BOOKING_FILTERS.map((name) => [name, String(route.query[name] ?? '')])),
)
const form = reactive({ ...applied.value })
// the back button changes the URL, so refill the form from it
watch(applied, (filters) => Object.assign(form, filters))

function apply() {
  router.push({ query: Object.fromEntries(Object.entries(form).filter(([, value]) => value)) })
}
function clear() {
  router.push({ query: {} })
}

const {
  data: bookings,
  error,
  isFetching,
  isPending,
} = useQuery({
  queryKey: computed(() => ['bookings', 'list', 'all', applied.value]),
  queryFn: () => searchBookings(applied.value),
})
</script>

<template>
  <div class="flex flex-col gap-4">
    <form class="card bg-base-100 shadow-sm" @submit.prevent="apply">
      <div class="card-body grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <label class="flex flex-col gap-1 sm:col-span-2">
          <span class="text-sm font-medium">Guest</span>
          <input
            v-model.trim="form.search"
            type="search"
            class="input w-full"
            placeholder="Name, username or email"
          />
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">Room number</span>
          <input v-model.trim="form.room_number" class="input w-full" maxlength="10" />
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">Status</span>
          <select v-model="form.status" class="select w-full">
            <option value="">Any status</option>
            <option v-for="(status, value) in BOOKING_STATUSES" :key="value" :value="value">
              {{ status.label }}
            </option>
          </select>
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">Staying from</span>
          <input v-model="form.date_from" type="date" class="input w-full" />
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">Staying until</span>
          <input
            v-model="form.date_to"
            type="date"
            class="input w-full"
            :min="form.date_from || undefined"
          />
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">Sort by</span>
          <select v-model="form.sort" class="select w-full">
            <option v-for="sort in SORTS" :key="sort.value" :value="sort.value">
              {{ sort.label }}
            </option>
          </select>
        </label>
        <div class="flex items-end gap-2 sm:col-span-2 lg:col-span-2 lg:justify-end">
          <button type="button" class="btn btn-ghost" @click="clear">Clear</button>
          <button type="submit" class="btn btn-primary">Search</button>
        </div>
      </div>
    </form>

    <p v-if="isPending" class="flex items-center gap-2">
      <span class="loading loading-sm loading-spinner"></span> Loading…
    </p>
    <div v-else-if="error" role="alert" class="alert alert-error alert-soft">
      {{ error.message }}
    </div>
    <p v-else-if="bookings.length === 0" class="text-base-content/70">
      No bookings match these filters.
    </p>
    <template v-else>
      <p class="flex items-center gap-2 text-sm text-base-content/70" role="status">
        {{ bookings.length }} {{ bookings.length === 1 ? 'booking' : 'bookings' }}
        <span v-if="isFetching" class="loading loading-xs loading-spinner"></span>
      </p>
      <div class="overflow-x-auto rounded-box bg-base-100 shadow-sm">
        <table class="table">
          <thead>
            <tr>
              <th>Booking</th>
              <th>Guest</th>
              <th>Room</th>
              <th>Stay</th>
              <th>Status</th>
              <th class="text-right">Total</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="booking in bookings" :key="booking.id">
              <td>
                <RouterLink
                  :to="{ name: 'booking', params: { id: booking.id } }"
                  class="link font-medium link-primary"
                >
                  #{{ booking.id }}
                </RouterLink>
              </td>
              <td>
                <div class="font-medium">{{ booking.guest_name || booking.guest_username }}</div>
                <div v-if="booking.guest_name" class="text-sm text-base-content/70">
                  {{ booking.guest_username }}
                </div>
              </td>
              <td>
                <div class="font-medium">{{ booking.room_number }}</div>
                <div class="text-sm text-base-content/70">{{ booking.room_type_name }}</div>
              </td>
              <td class="whitespace-nowrap">
                {{ formatDate(booking.check_in) }}<br />→ {{ formatDate(booking.check_out) }}
              </td>
              <td><BookingStatusBadge :status="booking.status" /></td>
              <td class="text-right">{{ formatPrice(booking.total_price) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </div>
</template>
