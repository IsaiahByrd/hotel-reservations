<script setup>
/** the room type form's fields: name, description, max_guests and base_price */
const form = defineModel({ type: Object, required: true })
</script>

<template>
  <div class="grid gap-4 sm:grid-cols-2">
    <label class="flex flex-col gap-1 sm:col-span-2">
      <span class="text-sm font-medium">Name</span>
      <input v-model="form.name" class="input w-full" maxlength="50" required />
    </label>
    <label class="flex flex-col gap-1 sm:col-span-2">
      <span class="text-sm font-medium">Description</span>
      <textarea v-model="form.description" class="textarea w-full" rows="3" required></textarea>
    </label>
    <label class="flex flex-col gap-1">
      <span class="text-sm font-medium">Max guests</span>
      <input v-model="form.max_guests" type="number" class="input w-full" min="1" required />
    </label>
    <label class="flex flex-col gap-1">
      <span class="text-sm font-medium">Base price per night ($)</span>
      <input
        v-model="form.base_price"
        type="number"
        class="input w-full"
        min="0"
        step="0.01"
        required
      />
    </label>
  </div>
</template>
