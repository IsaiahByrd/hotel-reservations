<script setup>
import { RouterLink, useRoute } from 'vue-router'

defineProps({
  /** `{name, label}` per tab; `name` is the route the tab opens */
  tabs: { type: Array, required: true },
})

const route = useRoute()

// a page under a tab (e.g. one room type) sets meta.tab to keep that tab active
const isActive = (tab) => route.name === tab.name || route.meta.tab === tab.name
</script>

<template>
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
</template>
