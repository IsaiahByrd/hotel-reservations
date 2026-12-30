<script setup>
import { RouterView } from 'vue-router'

import PageTabs from '@/components/PageTabs.vue'

const tabs = [
  { name: 'dashboard-bookings', label: 'Bookings' },
  { name: 'dashboard-transactions', label: 'Transactions' },
  { name: 'dashboard-reports', label: 'Reports' },
  { name: 'dashboard-users', label: 'Users' },
]
</script>

<template>
  <section class="flex flex-col gap-6">
    <h1 class="text-3xl font-bold">Dashboard</h1>
    <PageTabs :tabs="tabs" />
    <RouterView />
  </section>
</template>
