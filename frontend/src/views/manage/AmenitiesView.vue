<script setup>
import { useQuery } from '@tanstack/vue-query'

import { amenities as amenitiesApi, roomKeys } from '@/api/rooms'
import ModalForm from '@/components/ModalForm.vue'
import { useRecordDialog } from '@/composables/useRecordDialog'

const {
  data: amenities,
  error,
  isPending,
} = useQuery({ queryKey: roomKeys.amenities, queryFn: amenitiesApi.list })

const amenity = useRecordDialog(amenitiesApi, {
  blank: () => ({ name: '', description: '' }),
  toForm: (record) => ({ name: record.name, description: record.description }),
})
</script>

<template>
  <div class="flex flex-col gap-4">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <p class="text-base-content/70">
        Features such as Wi-Fi or a sea view. Assign them on each room type's page.
      </p>
      <button type="button" class="btn btn-primary" @click="amenity.openCreate()">
        Add Amenity
      </button>
    </div>

    <p v-if="isPending" class="flex items-center gap-2">
      <span class="loading loading-sm loading-spinner"></span> Loading…
    </p>
    <div v-else-if="error" role="alert" class="alert alert-error alert-soft">
      {{ error.message }}
    </div>
    <p v-else-if="amenities.length === 0" class="text-base-content/70">No amenities yet.</p>
    <div v-else class="overflow-x-auto rounded-box bg-base-100 shadow-sm">
      <table class="table">
        <thead>
          <tr>
            <th>Name</th>
            <th>Description</th>
            <th><span class="sr-only">Actions</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in amenities" :key="row.id">
            <td class="font-medium">{{ row.name }}</td>
            <td>{{ row.description }}</td>
            <td class="flex justify-end gap-1">
              <button type="button" class="btn btn-ghost btn-xs" @click="amenity.openEdit(row)">
                Edit
              </button>
              <button
                type="button"
                class="btn text-error btn-ghost btn-xs"
                @click="amenity.openDelete(row)"
              >
                Delete
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <ModalForm
      v-if="amenity.dialog?.mode === 'delete'"
      :title="`Delete ${amenity.dialog.record.name}?`"
      submit-label="Delete Amenity"
      pending-label="Deleting…"
      danger
      :pending="amenity.isPending"
      :error="amenity.error"
      @submit="amenity.submit()"
      @close="amenity.close()"
    >
      <p>It will also be removed from every room type that has it.</p>
    </ModalForm>
    <ModalForm
      v-else-if="amenity.dialog"
      :title="amenity.dialog.mode === 'create' ? 'Add amenity' : 'Edit amenity'"
      :submit-label="amenity.dialog.mode === 'create' ? 'Add Amenity' : 'Save Changes'"
      :pending="amenity.isPending"
      :error="amenity.error"
      @submit="amenity.submit()"
      @close="amenity.close()"
    >
      <label class="flex flex-col gap-1">
        <span class="text-sm font-medium">Name</span>
        <input v-model="amenity.dialog.form.name" class="input w-full" maxlength="50" required />
      </label>
      <label class="flex flex-col gap-1">
        <span class="text-sm font-medium">Description</span>
        <textarea
          v-model="amenity.dialog.form.description"
          class="textarea w-full"
          rows="3"
          required
        ></textarea>
      </label>
    </ModalForm>
  </div>
</template>
