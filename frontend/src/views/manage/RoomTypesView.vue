<script setup>
import { computed } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { useQuery } from '@tanstack/vue-query'

import { roomKeys, roomTypes as roomTypesApi, rooms as roomsApi } from '@/api/rooms'
import ModalForm from '@/components/ModalForm.vue'
import RoomTypeFields from '@/components/RoomTypeFields.vue'
import { useRecordDialog } from '@/composables/useRecordDialog'
import { formatPrice } from '@/utils/roomSearch'

const router = useRouter()

const {
  data: roomTypes,
  error,
  isPending,
} = useQuery({ queryKey: roomKeys.roomTypes, queryFn: roomTypesApi.list })
const { data: rooms } = useQuery({ queryKey: roomKeys.rooms, queryFn: roomsApi.list })

const roomCounts = computed(() => {
  const counts = new Map()
  for (const room of rooms.value ?? [])
    counts.set(room.room_type, (counts.get(room.room_type) ?? 0) + 1)
  return counts
})

// a new type goes straight to its page to add amenities and prices
const create = useRecordDialog(roomTypesApi, {
  blank: () => ({ name: '', description: '', max_guests: 2, base_price: '' }),
  onSaved: (created) => router.push({ name: 'manage-room-type', params: { id: created.id } }),
})
</script>

<template>
  <div class="flex flex-col gap-4">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <p class="text-base-content/70">The kinds of room guests book. Prices are per night.</p>
      <button type="button" class="btn btn-primary" @click="create.openCreate()">
        Add Room Type
      </button>
    </div>

    <p v-if="isPending" class="flex items-center gap-2">
      <span class="loading loading-sm loading-spinner"></span> Loading…
    </p>
    <div v-else-if="error" role="alert" class="alert alert-error alert-soft">
      {{ error.message }}
    </div>
    <p v-else-if="roomTypes.length === 0" class="text-base-content/70">No room types yet.</p>
    <div v-else class="overflow-x-auto rounded-box bg-base-100 shadow-sm">
      <table class="table">
        <thead>
          <tr>
            <th>Name</th>
            <th>Max guests</th>
            <th>Base price</th>
            <th>Rooms</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="roomType in roomTypes" :key="roomType.id">
            <td>
              <RouterLink
                :to="{ name: 'manage-room-type', params: { id: roomType.id } }"
                class="link font-medium link-primary"
              >
                {{ roomType.name }}
              </RouterLink>
            </td>
            <td>{{ roomType.max_guests }}</td>
            <td>{{ formatPrice(roomType.base_price) }}</td>
            <td>{{ roomCounts.get(roomType.id) ?? 0 }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <ModalForm
      v-if="create.dialog"
      title="Add room type"
      submit-label="Add Room Type"
      :pending="create.isPending"
      :error="create.error"
      @submit="create.submit()"
      @close="create.close()"
    >
      <RoomTypeFields v-model="create.dialog.form" />
    </ModalForm>
  </div>
</template>
