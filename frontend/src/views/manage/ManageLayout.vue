<script setup>
import { RouterView } from 'vue-router'

import PageTabs from '@/components/PageTabs.vue'

const tabs = [
  { name: 'manage-room-types', label: 'Room Types' },
  { name: 'manage-rooms', label: 'Rooms' },
  { name: 'manage-amenities', label: 'Amenities' },
]
</script>

<template>
  <section class="flex flex-col gap-6">
    <h1 class="text-3xl font-bold">Manage hotel</h1>
    <PageTabs :tabs="tabs" />
    <RouterView />
  </section>
</template>
