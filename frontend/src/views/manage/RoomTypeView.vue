<script setup>
import { computed, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'

import {
  amenities as amenitiesApi,
  refreshRoomData,
  roomKeys,
  roomTypeAmenities as assignmentsApi,
  roomTypes as roomTypesApi,
  rooms as roomsApi,
} from '@/api/rooms'
import ModalForm from '@/components/ModalForm.vue'
import RoomTypeFields from '@/components/RoomTypeFields.vue'
import { useRecordDialog } from '@/composables/useRecordDialog'

const props = defineProps({ id: { type: String, required: true } })
const router = useRouter()
const queryClient = useQueryClient()
const typeId = computed(() => Number(props.id))

// the list is cached and shared with the other manager pages, so read this type from it
const {
  data: roomTypes,
  error,
  isPending,
} = useQuery({ queryKey: roomKeys.roomTypes, queryFn: roomTypesApi.list })
const roomType = computed(() => roomTypes.value?.find((type) => type.id === typeId.value))

const { data: amenities } = useQuery({ queryKey: roomKeys.amenities, queryFn: amenitiesApi.list })
const { data: assignments } = useQuery({
  queryKey: roomKeys.roomTypeAmenities,
  queryFn: assignmentsApi.list,
})
const { data: rooms } = useQuery({ queryKey: roomKeys.rooms, queryFn: roomsApi.list })

const myAssignments = computed(() =>
  (assignments.value ?? []).filter((assignment) => assignment.room_type === typeId.value),
)
const roomCount = computed(
  () => (rooms.value ?? []).filter((room) => room.room_type === typeId.value).length,
)

// ---- details ----

const detailsOf = (type) => ({
  name: type.name,
  description: type.description,
  max_guests: type.max_guests,
  base_price: type.base_price,
})
// null until the room type loads
const details = ref(null)
const detailsDirty = computed(
  () =>
    Boolean(details.value && roomType.value) &&
    JSON.stringify(details.value) !== JSON.stringify(detailsOf(roomType.value)),
)
// refill from the server unless the manager is mid-edit
watch(
  roomType,
  (type) => {
    if (type && !detailsDirty.value) details.value = detailsOf(type)
  },
  { immediate: true },
)

const detailsSaved = ref(false)
const {
  mutate: saveDetails,
  isPending: savingDetails,
  error: detailsError,
} = useMutation({
  mutationFn: () => roomTypesApi.update(typeId.value, details.value),
  onSuccess: async (saved) => {
    details.value = detailsOf(saved)
    detailsSaved.value = true
    await refreshRoomData(queryClient)
  },
})

const remove = useRecordDialog(roomTypesApi, {
  blank: () => ({}),
  onSaved: () => router.push({ name: 'manage-room-types' }),
})

// ---- amenities ----

const byNumber = (a, b) => a - b
const assignedIds = () => myAssignments.value.map((assignment) => assignment.amenity).sort(byNumber)
// the checked amenity ids; null until the assignments load
const checked = ref(null)
const amenitiesDirty = computed(
  () =>
    checked.value !== null &&
    JSON.stringify([...checked.value].sort(byNumber)) !== JSON.stringify(assignedIds()),
)
watch(
  myAssignments,
  () => {
    if (assignments.value && !amenitiesDirty.value) checked.value = assignedIds()
  },
  { immediate: true },
)

const amenitiesSaved = ref(false)
const {
  mutate: saveAmenities,
  isPending: savingAmenities,
  error: amenitiesError,
} = useMutation({
  // only the assignments that changed are added or removed
  mutationFn: () => {
    const wanted = new Set(checked.value)
    const added = checked.value.filter((id) => !assignedIds().includes(id))
    const removed = myAssignments.value.filter((assignment) => !wanted.has(assignment.amenity))
    return Promise.all([
      ...added.map((amenityId) =>
        assignmentsApi.create({ room_type_id: typeId.value, amenity_id: amenityId }),
      ),
      ...removed.map((assignment) => assignmentsApi.remove(assignment.id)),
    ])
  },
  onSuccess: () => (amenitiesSaved.value = true),
  // some changes may have gone through before one failed, so reload either way
  onSettled: () => refreshRoomData(queryClient),
})
</script>

<template>
  <div class="flex flex-col gap-6">
    <RouterLink :to="{ name: 'manage-room-types' }" class="link w-fit link-primary">
      ← All room types
    </RouterLink>

    <p v-if="isPending" class="flex items-center gap-2">
      <span class="loading loading-sm loading-spinner"></span> Loading…
    </p>
    <div v-else-if="error" role="alert" class="alert alert-error alert-soft">
      {{ error.message }}
    </div>
    <div v-else-if="!roomType" role="alert" class="alert alert-error alert-soft">
      This room type could not be found.
    </div>
    <template v-else>
      <form class="card bg-base-100 shadow-sm" @submit.prevent="saveDetails()">
        <div class="card-body gap-4">
          <h2 class="card-title text-2xl">{{ roomType.name }}</h2>
          <RoomTypeFields v-model="details" />
          <div v-if="detailsError" role="alert" class="alert alert-error alert-soft">
            {{ detailsError.message }}
          </div>
          <div class="card-actions items-center justify-between">
            <button
              type="button"
              class="btn btn-outline btn-error"
              @click="remove.openDelete(roomType)"
            >
              Delete Room Type
            </button>
            <div class="flex items-center gap-3">
              <span v-if="detailsSaved && !detailsDirty" role="status" class="text-success"
                >Saved.</span
              >
              <button
                type="submit"
                class="btn btn-primary"
                :disabled="!detailsDirty || savingDetails"
              >
                {{ savingDetails ? 'Saving…' : 'Save Changes' }}
              </button>
            </div>
          </div>
        </div>
      </form>

      <form class="card bg-base-100 shadow-sm" @submit.prevent="saveAmenities()">
        <div class="card-body gap-4">
          <h2 class="card-title">Amenities</h2>
          <p v-if="amenities?.length === 0" class="text-base-content/70">
            No amenities yet. Add them on the
            <RouterLink :to="{ name: 'manage-amenities' }" class="link link-primary">
              Amenities
            </RouterLink>
            tab.
          </p>
          <div v-else-if="checked" class="grid gap-2 sm:grid-cols-2">
            <label v-for="amenity in amenities" :key="amenity.id" class="flex items-center gap-2">
              <input v-model="checked" type="checkbox" class="checkbox" :value="amenity.id" />
              {{ amenity.name }}
            </label>
          </div>
          <div v-if="amenitiesError" role="alert" class="alert alert-error alert-soft">
            {{ amenitiesError.message }}
          </div>
          <div class="card-actions items-center justify-end">
            <span v-if="amenitiesSaved && !amenitiesDirty" role="status" class="text-success"
              >Saved.</span
            >
            <button
              type="submit"
              class="btn btn-primary"
              :disabled="!amenitiesDirty || savingAmenities"
            >
              {{ savingAmenities ? 'Saving…' : 'Save Amenities' }}
            </button>
          </div>
        </div>
      </form>

      <section class="card bg-base-100 shadow-sm">
        <div class="card-body flex-row flex-wrap items-center justify-between gap-2">
          <p>{{ roomCount }} {{ roomCount === 1 ? 'room' : 'rooms' }} of this type.</p>
          <RouterLink
            :to="{ name: 'manage-rooms', query: { type: roomType.id } }"
            class="btn btn-outline btn-sm"
          >
            Manage Rooms
          </RouterLink>
        </div>
      </section>
    </template>

    <ModalForm
      v-if="remove.dialog"
      title="Delete this room type?"
      submit-label="Delete Room Type"
      pending-label="Deleting…"
      danger
      :pending="remove.isPending"
      :error="remove.error"
      @submit="remove.submit()"
      @close="remove.close()"
    >
      <p>
        {{ roomType.name }} will be removed. A room type that still has rooms or bookings can't be
        deleted.
      </p>
    </ModalForm>
  </div>
</template>
