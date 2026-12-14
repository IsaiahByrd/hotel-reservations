<script setup>
import { RouterLink, RouterView } from 'vue-router'
</script>

<template>
  <header>
    <RouterLink to="/">Hotel Reservations</RouterLink>
  </header>
  <main>
    <RouterView />
  </main>
</template>

<style>
body {
  margin: 0;
  font-family: system-ui, sans-serif;
}
</style>

<style scoped>
header {
  padding: 1rem;
  border-bottom: 1px solid #ddd;
}

header a {
  color: inherit;
  font-weight: bold;
  text-decoration: none;
}
</style>
