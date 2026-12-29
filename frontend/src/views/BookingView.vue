<script setup>
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'

import { cancelBooking, getBooking } from '@/api/bookings'
import { getRoomType } from '@/api/rooms'
import BookingStatusBadge from '@/components/BookingStatusBadge.vue'
import { useAuthStore } from '@/stores/auth'
import { canChangeBooking } from '@/utils/bookingPolicy'
import { formatDate, formatPrice } from '@/utils/roomSearch'

const props = defineProps({ id: { type: String, required: true } })
const queryClient = useQueryClient()
const auth = useAuthStore()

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

// administrators can open any guest's booking
const isSomeoneElses = computed(
  () => Boolean(booking.value) && booking.value.guest !== auth.user?.id,
)

// cancelling and changing follow the same policy
const canChange = computed(() => Boolean(booking.value) && canChangeBooking(booking.value))

const confirmingCancel = ref(false)

const {
  mutate: cancel,
  isPending: cancelling,
  error: cancelError,
  reset: resetCancel,
} = useMutation({
  mutationFn: () => cancelBooking(props.id),
  onSuccess: (cancelled) => {
    queryClient.setQueryData(['bookings', props.id], cancelled)
    queryClient.invalidateQueries({ queryKey: ['bookings', 'list'] })
    // the dates are free again
    queryClient.invalidateQueries({ queryKey: ['room-search'] })
    confirmingCancel.value = false
  },
  // the booking may have changed since it loaded, e.g. cancelled in another tab
  onError: () => queryClient.invalidateQueries({ queryKey: ['bookings', props.id] }),
})

function closeCancel() {
  confirmingCancel.value = false
  resetCancel()
}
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
          <BookingStatusBadge :status="booking.status" />
        </div>
        <div v-if="booking.status === 'pending'" role="status" class="alert alert-info alert-soft">
          Your room is being held. Online payment is coming soon; unpaid bookings are released after
          a short time.
        </div>
        <dl class="grid grid-cols-[max-content_1fr] gap-x-8 gap-y-2">
          <template v-if="isSomeoneElses">
            <dt class="text-base-content/70">Guest</dt>
            <dd class="font-medium">
              {{ booking.guest_name || booking.guest_username }}
              <span v-if="booking.guest_name" class="font-normal text-base-content/70">
                ({{ booking.guest_username }})
              </span>
            </dd>
          </template>
          <dt class="text-base-content/70">Room</dt>
          <dd class="font-medium">
            {{ roomType?.name ?? '…' }}
            <span v-if="isSomeoneElses" class="font-normal text-base-content/70">
              · Room {{ booking.room_number }}
            </span>
          </dd>
          <dt class="text-base-content/70">Check-in</dt>
          <dd>{{ formatDate(booking.check_in) }}</dd>
          <dt class="text-base-content/70">Check-out</dt>
          <dd>{{ formatDate(booking.check_out) }}</dd>
          <dt class="text-base-content/70">Guests</dt>
          <dd>{{ booking.num_guests }}</dd>
          <dt class="text-base-content/70">Total</dt>
          <dd class="font-bold">{{ formatPrice(booking.total_price) }}</dd>
        </dl>
        <div v-if="canChange" class="flex flex-wrap gap-2">
          <RouterLink :to="{ name: 'change-booking', params: { id } }" class="btn btn-primary">
            Change Booking
          </RouterLink>
          <button type="button" class="btn btn-outline btn-error" @click="confirmingCancel = true">
            Cancel Booking
          </button>
        </div>
        <div class="card-actions border-t border-base-300 pt-4">
          <RouterLink
            v-if="isSomeoneElses"
            :to="{ name: 'dashboard-bookings' }"
            class="btn btn-ghost"
          >
            All Bookings
          </RouterLink>
          <template v-else>
            <RouterLink :to="{ name: 'my-bookings' }" class="btn btn-ghost">My Bookings</RouterLink>
            <RouterLink :to="{ name: 'search' }" class="btn btn-ghost"
              >Find Another Room</RouterLink
            >
          </template>
        </div>
      </template>
    </div>

    <div
      v-if="confirmingCancel"
      class="modal-open modal"
      role="dialog"
      aria-modal="true"
      aria-labelledby="cancel-title"
    >
      <div class="modal-box flex flex-col gap-4">
        <h2 id="cancel-title" class="text-lg font-bold">Cancel this booking?</h2>
        <p>
          {{ roomType?.name ?? 'Your room' }}, {{ formatDate(booking.check_in) }} to
          {{ formatDate(booking.check_out) }}.
        </p>
        <p v-if="booking.status === 'confirmed'">
          You'll get a full refund of {{ formatPrice(booking.total_price) }}.
        </p>
        <p v-else>You haven't paid for this booking, so nothing will be charged.</p>
        <div v-if="cancelError" role="alert" class="alert alert-error alert-soft">
          {{ cancelError.message }}
        </div>
        <div class="modal-action mt-0">
          <button type="button" class="btn btn-ghost" :disabled="cancelling" @click="closeCancel">
            Keep Booking
          </button>
          <button type="button" class="btn btn-error" :disabled="cancelling" @click="cancel()">
            {{ cancelling ? 'Cancelling…' : 'Cancel Booking' }}
          </button>
        </div>
      </div>
    </div>
  </section>
</template>
