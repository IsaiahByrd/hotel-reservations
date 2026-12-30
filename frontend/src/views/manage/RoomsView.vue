<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'

import {
  addRooms,
  refreshRoomData,
  roomKeys,
  roomTypes as roomTypesApi,
  rooms as roomsApi,
} from '@/api/rooms'
import ModalForm from '@/components/ModalForm.vue'
import { useRecordDialog } from '@/composables/useRecordDialog'

const route = useRoute()
const router = useRouter()
const queryClient = useQueryClient()

const {
  data: rooms,
  error,
  isPending,
} = useQuery({ queryKey: roomKeys.rooms, queryFn: roomsApi.list })
const { data: roomTypes } = useQuery({ queryKey: roomKeys.roomTypes, queryFn: roomTypesApi.list })
const typeNames = computed(
  () => new Map((roomTypes.value ?? []).map((type) => [type.id, type.name])),
)

// the type filter lives in the URL, so a room type's page can link straight to its rooms
const typeFilter = computed({
  get: () => (route.query.type ? Number(route.query.type) : ''),
  set: (type) => router.replace({ query: type ? { type } : {} }),
})
const shownRooms = computed(() =>
  (rooms.value ?? [])
    .filter((room) => !typeFilter.value || room.room_type === typeFilter.value)
    .sort((a, b) => a.room_number.localeCompare(b.room_number, undefined, { numeric: true })),
)

const {
  mutate: toggleAvailable,
  isPending: toggling,
  error: toggleError,
  variables: togglingRoom,
} = useMutation({
  mutationFn: (room) => roomsApi.update(room.id, { available: !room.available }),
  onSettled: () => refreshRoomData(queryClient),
})

// a typed room number only works when adding one room, and then the floor isn't needed
const isOneRoom = (form) => Number(form.count) === 1
const hasTypedNumber = (form) => isOneRoom(form) && Boolean(form.room_number)

// adding one room with a typed number uses it; otherwise the API picks the floor's free numbers
const roomDialogApi = {
  ...roomsApi,
  create: ({ count, floor, room_number, ...fields }) =>
    hasTypedNumber({ count, room_number })
      ? roomsApi.create({ ...fields, room_number }).then((created) => [created])
      : addRooms({ ...fields, floor, count }),
}

// the numbers of the rooms just added, to confirm them
const added = ref([])

const room = useRecordDialog(roomDialogApi, {
  blank: () => ({
    room_type_id: typeFilter.value || '',
    count: 1,
    floor: 1,
    room_number: '',
    available: true,
  }),
  toForm: (record) => ({
    room_number: record.room_number,
    room_type_id: record.room_type,
    available: record.available,
  }),
  onSaved: (saved, mode) => {
    added.value = mode === 'create' ? saved.map((created) => created.room_number) : []
  },
})
</script>

<template>
  <div class="flex flex-col gap-4">
    <div class="flex flex-wrap items-end justify-between gap-2">
      <label class="flex flex-col gap-1">
        <span class="text-sm font-medium">Room type</span>
        <select v-model="typeFilter" class="select">
          <option value="">All room types</option>
          <option v-for="type in roomTypes" :key="type.id" :value="type.id">
            {{ type.name }}
          </option>
        </select>
      </label>
      <button type="button" class="btn btn-primary" @click="room.openCreate()">Add Rooms</button>
    </div>
    <p class="text-sm text-base-content/70">
      Unavailable rooms (for example, under repair) can't be booked.
    </p>

    <div v-if="added.length" role="status" class="alert alert-success alert-soft">
      Added {{ added.length === 1 ? 'room' : 'rooms' }} {{ added.join(', ') }}.
    </div>
    <div v-if="toggleError" role="alert" class="alert alert-error alert-soft">
      {{ toggleError.message }}
    </div>

    <p v-if="isPending" class="flex items-center gap-2">
      <span class="loading loading-sm loading-spinner"></span> Loading…
    </p>
    <div v-else-if="error" role="alert" class="alert alert-error alert-soft">
      {{ error.message }}
    </div>
    <p v-else-if="shownRooms.length === 0" class="text-base-content/70">No rooms yet.</p>
    <div v-else class="overflow-x-auto rounded-box bg-base-100 shadow-sm">
      <table class="table">
        <thead>
          <tr>
            <th>Room</th>
            <th>Type</th>
            <th>Available</th>
            <th><span class="sr-only">Actions</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in shownRooms" :key="row.id">
            <td class="font-medium">{{ row.room_number }}</td>
            <td>{{ typeNames.get(row.room_type) ?? '…' }}</td>
            <td>
              <input
                type="checkbox"
                class="toggle toggle-success"
                :checked="row.available"
                :disabled="toggling && togglingRoom?.id === row.id"
                :aria-label="`Room ${row.room_number} available`"
                @change="toggleAvailable(row)"
              />
            </td>
            <td class="flex justify-end gap-1">
              <button type="button" class="btn btn-ghost btn-xs" @click="room.openEdit(row)">
                Edit
              </button>
              <button
                type="button"
                class="btn text-error btn-ghost btn-xs"
                @click="room.openDelete(row)"
              >
                Delete
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <ModalForm
      v-if="room.dialog?.mode === 'delete'"
      :title="`Delete room ${room.dialog.record.room_number}?`"
      submit-label="Delete Room"
      pending-label="Deleting…"
      danger
      :pending="room.isPending"
      :error="room.error"
      @submit="room.submit()"
      @close="room.close()"
    >
      <p>A room with bookings can't be deleted. Turn off Available instead to stop new bookings.</p>
    </ModalForm>
    <ModalForm
      v-else-if="room.dialog?.mode === 'create'"
      title="Add rooms"
      :submit-label="room.dialog.form.count > 1 ? 'Add Rooms' : 'Add Room'"
      :pending="room.isPending"
      :error="room.error"
      @submit="room.submit()"
      @close="room.close()"
    >
      <div class="grid gap-4 sm:grid-cols-2">
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">Room type</span>
          <select v-model="room.dialog.form.room_type_id" class="select w-full" required>
            <option disabled value="">Choose a type</option>
            <option v-for="type in roomTypes" :key="type.id" :value="type.id">
              {{ type.name }}
            </option>
          </select>
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">How many</span>
          <input
            v-model.number="room.dialog.form.count"
            type="number"
            min="1"
            max="99"
            class="input w-full"
            required
            @input="isOneRoom(room.dialog.form) || (room.dialog.form.room_number = '')"
          />
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">Room number (optional)</span>
          <input
            v-model.trim="room.dialog.form.room_number"
            class="input w-full"
            maxlength="10"
            :disabled="!isOneRoom(room.dialog.form)"
            :placeholder="isOneRoom(room.dialog.form) ? 'Next free number' : 'Only for one room'"
          />
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">Floor</span>
          <input
            v-model.number="room.dialog.form.floor"
            type="number"
            min="1"
            max="99"
            class="input w-full"
            required
            :disabled="hasTypedNumber(room.dialog.form)"
          />
        </label>
        <label class="flex items-center gap-2 sm:col-span-2">
          <input v-model="room.dialog.form.available" type="checkbox" class="checkbox" />
          Available for booking
        </label>
      </div>
    </ModalForm>
    <ModalForm
      v-else-if="room.dialog"
      title="Edit room"
      submit-label="Save Changes"
      :pending="room.isPending"
      :error="room.error"
      @submit="room.submit()"
      @close="room.close()"
    >
      <div class="grid gap-4 sm:grid-cols-2">
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">Room number</span>
          <input
            v-model="room.dialog.form.room_number"
            class="input w-full"
            maxlength="10"
            required
          />
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">Room type</span>
          <select v-model="room.dialog.form.room_type_id" class="select w-full" required>
            <option disabled value="">Choose a type</option>
            <option v-for="type in roomTypes" :key="type.id" :value="type.id">
              {{ type.name }}
            </option>
          </select>
        </label>
        <label class="flex items-center gap-2 sm:col-span-2">
          <input v-model="room.dialog.form.available" type="checkbox" class="checkbox" />
          Available for booking
        </label>
      </div>
    </ModalForm>
  </div>
</template>
