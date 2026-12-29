<script setup>
import { RouterLink, RouterView, useRoute } from 'vue-router'

const route = useRoute()

const tabs = [
  { name: 'manage-room-types', label: 'Room Types' },
  { name: 'manage-rooms', label: 'Rooms' },
  { name: 'manage-amenities', label: 'Amenities' },
]

// a room type's own page sets meta.tab so the Room Types tab stays active
const isActive = (tab) => route.name === tab.name || route.meta.tab === tab.name
</script>

<template>
  <section class="flex flex-col gap-6">
    <h1 class="text-3xl font-bold">Manage hotel</h1>
    <nav role="tablist" class="tabs-box tabs w-fit gap-2">
      <RouterLink
        v-for="tab in tabs"
        :key="tab.name"
        role="tab"
        class="tab"
        :class="{ 'tab-active': isActive(tab) }"
        :to="{ name: tab.name }"
      >
        {{ tab.label }}
      </RouterLink>
    </nav>
    <RouterView />
  </section>
</template>
