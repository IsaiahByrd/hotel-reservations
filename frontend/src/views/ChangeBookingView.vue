<script setup>
import { computed, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'

import { changeBooking, getBooking, roomSearchKey, searchAvailableRoomTypes } from '@/api/bookings'
import { getRoomType } from '@/api/rooms'
import RoomTypeResult from '@/components/RoomTypeResult.vue'
import StayForm from '@/components/StayForm.vue'
import { canChangeBooking } from '@/utils/bookingPolicy'
import { formatDate, formatPrice, nightsBetween, parseSearchQuery } from '@/utils/roomSearch'

const props = defineProps({ id: { type: String, required: true } })
const route = useRoute()
const router = useRouter()
const queryClient = useQueryClient()

const {
  data: booking,
  error: bookingError,
  isPending: loadingBooking,
} = useQuery({
  queryKey: computed(() => ['bookings', props.id]),
  queryFn: () => getBooking(props.id),
})

const { data: currentRoomType } = useQuery({
  queryKey: computed(() => ['room-types', booking.value?.room_type]),
  queryFn: () => getRoomType(booking.value.room_type),
  enabled: computed(() => Boolean(booking.value)),
})

const currentStay = computed(
  () =>
    booking.value && {
      checkIn: booking.value.check_in,
      checkOut: booking.value.check_out,
      guests: booking.value.num_guests,
    },
)

// a new search lives in the URL like on the search page; until then, show options for the current stay
const stay = computed(() => parseSearchQuery(route.query) ?? currentStay.value ?? null)

function submit({ checkIn, checkOut, guests }) {
  router.push({ query: { check_in: checkIn, check_out: checkOut, guests: String(guests) } })
}

const {
  data: roomTypes,
  error: searchError,
  isFetching: searching,
} = useQuery({
  queryKey: computed(() => roomSearchKey(stay.value, props.id)),
  // the booking's own room counts as free, so it can keep it on overlapping dates
  queryFn: () => searchAvailableRoomTypes({ ...stay.value, bookingId: props.id }),
  enabled: computed(
    () => stay.value !== null && Boolean(booking.value) && canChangeBooking(booking.value),
  ),
})

const nights = computed(() =>
  stay.value ? nightsBetween(stay.value.checkIn, stay.value.checkOut) : 0,
)

/** "$150.00 more", "$75.00 less" or "Same price", compared with what the booking costs now. */
function priceChange(roomType) {
  const difference = Number(roomType.total_price) - Number(booking.value.total_price)
  if (difference > 0) return `${formatPrice(difference)} more`
  if (difference < 0) return `${formatPrice(-difference)} less`
  return 'Same price'
}

function isUnchanged(roomType) {
  const { checkIn, checkOut, guests } = stay.value
  const now = currentStay.value
  return (
    roomType.id === booking.value.room_type &&
    checkIn === now.checkIn &&
    checkOut === now.checkOut &&
    guests === now.guests
  )
}

// the room type picked in the results, waiting for confirmation
const chosen = ref(null)

const {
  mutate: save,
  isPending: saving,
  error: saveError,
  reset: resetSave,
} = useMutation({
  mutationFn: () => changeBooking(props.id, { roomTypeId: chosen.value.id, ...stay.value }),
  onSuccess: (changed) => {
    queryClient.setQueryData(['bookings', props.id], changed)
    queryClient.invalidateQueries({ queryKey: ['bookings', 'list'] })
    queryClient.invalidateQueries({ queryKey: ['room-search'] })
    // replace, so the back button doesn't return to the old choices
    router.replace({ name: 'booking', params: { id: props.id } })
  },
  // the room may have just been taken, so refresh what's available
  onError: () => queryClient.invalidateQueries({ queryKey: ['room-search'] }),
})

function closeConfirm() {
  chosen.value = null
  resetSave()
}
</script>

<template>
  <section class="flex flex-col gap-6">
    <p v-if="loadingBooking" class="flex items-center gap-2">
      <span class="loading loading-sm loading-spinner"></span> Loading…
    </p>
    <div v-else-if="bookingError" role="alert" class="alert alert-error alert-soft">
      {{ bookingError.message }}
    </div>
    <template v-else-if="!canChangeBooking(booking)">
      <h1 class="text-3xl font-bold">Change booking #{{ booking.id }}</h1>
      <p>This booking can no longer be changed.</p>
      <RouterLink :to="{ name: 'booking', params: { id } }" class="btn w-fit btn-ghost">
        Back to Booking
      </RouterLink>
    </template>
    <template v-else>
      <div class="flex flex-col gap-1">
        <h1 class="text-3xl font-bold">Change booking #{{ booking.id }}</h1>
        <p class="text-base-content/70">
          Now: {{ currentRoomType?.name ?? 'Room' }}, {{ formatDate(booking.check_in) }} to
          {{ formatDate(booking.check_out) }}, {{ booking.num_guests }}
          {{ booking.num_guests === 1 ? 'guest' : 'guests' }},
          {{ formatPrice(booking.total_price) }}
        </p>
      </div>

      <StayForm :stay="stay" @search="submit" />

      <p v-if="searching" class="flex items-center gap-2">
        <span class="loading loading-sm loading-spinner"></span> Searching…
      </p>
      <div v-else-if="searchError" role="alert" class="alert alert-error alert-soft">
        {{ searchError.message }}
      </div>
      <p v-else-if="roomTypes?.length === 0" class="text-base-content/70">
        No rooms are available for those dates. Try different dates or fewer guests.
      </p>
      <ul v-else-if="roomTypes" class="flex flex-col gap-4">
        <li v-for="roomType in roomTypes" :key="roomType.id">
          <RoomTypeResult :room-type="roomType" :nights="nights">
            <template #badge>
              <span v-if="roomType.id === booking.room_type" class="badge badge-info">
                Current room
              </span>
            </template>
            <template #note>
              <span class="block text-sm font-medium">{{ priceChange(roomType) }}</span>
            </template>
            <button
              type="button"
              class="btn btn-primary"
              :disabled="isUnchanged(roomType)"
              @click="chosen = roomType"
            >
              {{ isUnchanged(roomType) ? 'Your Current Booking' : 'Choose This Room' }}
            </button>
          </RoomTypeResult>
        </li>
      </ul>

      <RouterLink :to="{ name: 'booking', params: { id } }" class="btn w-fit btn-ghost">
        Back to Booking
      </RouterLink>
    </template>

    <div
      v-if="chosen"
      class="modal-open modal"
      role="dialog"
      aria-modal="true"
      aria-labelledby="change-title"
    >
      <div class="modal-box flex flex-col gap-4">
        <h2 id="change-title" class="text-lg font-bold">Save these changes?</h2>
        <table class="table">
          <thead>
            <tr>
              <th></th>
              <th>Now</th>
              <th>New</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <th>Room</th>
              <td>{{ currentRoomType?.name ?? 'Room' }}</td>
              <td>{{ chosen.name }}</td>
            </tr>
            <tr>
              <th>Check-in</th>
              <td>{{ formatDate(booking.check_in) }}</td>
              <td>{{ formatDate(stay.checkIn) }}</td>
            </tr>
            <tr>
              <th>Check-out</th>
              <td>{{ formatDate(booking.check_out) }}</td>
              <td>{{ formatDate(stay.checkOut) }}</td>
            </tr>
            <tr>
              <th>Guests</th>
              <td>{{ booking.num_guests }}</td>
              <td>{{ stay.guests }}</td>
            </tr>
            <tr>
              <th>Total</th>
              <td>{{ formatPrice(booking.total_price) }}</td>
              <td class="font-bold">{{ formatPrice(chosen.total_price) }}</td>
            </tr>
          </tbody>
        </table>
        <div v-if="saveError" role="alert" class="alert alert-error alert-soft">
          {{ saveError.message }}
        </div>
        <div class="modal-action mt-0">
          <button type="button" class="btn btn-ghost" :disabled="saving" @click="closeConfirm">
            Keep Current Booking
          </button>
          <button type="button" class="btn btn-primary" :disabled="saving" @click="save()">
            {{ saving ? 'Saving…' : 'Save Changes' }}
          </button>
        </div>
      </div>
    </div>
  </section>
</template>
