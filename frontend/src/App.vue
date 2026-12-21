<script setup>
import { RouterLink, RouterView, useRouter } from 'vue-router'

import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()

async function logout() {
  await auth.logout()
  router.push({ name: 'home' })
}
</script>

<template>
  <header>
    <RouterLink to="/" class="brand">Hotel Reservations</RouterLink>
    <nav v-if="auth.isLoggedIn">
      <RouterLink :to="{ name: 'search' }">Find a Room</RouterLink>
      <RouterLink :to="{ name: 'account' }">{{ auth.user.username }}</RouterLink>
      <button type="button" @click="logout">Log Out</button>
    </nav>
    <nav v-else>
      <RouterLink :to="{ name: 'login' }">Log In</RouterLink>
      <RouterLink :to="{ name: 'register' }">Register</RouterLink>
    </nav>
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

/* plain shared form styles until the component library replaces them */
.form-page {
  max-width: 24rem;
  margin: 2rem auto;
  padding: 0 1rem;
}

.form {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.form label {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.form input {
  padding: 0.5rem;
  font-size: 1rem;
}

.form button {
  padding: 0.75rem;
  font-size: 1rem;
}

.button-link {
  display: inline-block;
  padding: 0.5rem 1rem;
  border: 1px solid #767676;
  border-radius: 2px;
  background: #efefef;
  color: inherit;
  text-decoration: none;
}

.divider {
  text-align: center;
  color: #666;
}

.form-error {
  margin: 0;
  color: #b00020;
}
</style>

<style scoped>
header {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  align-items: center;
  justify-content: space-between;
  padding: 1rem;
  border-bottom: 1px solid #ddd;
}

nav {
  display: flex;
  gap: 1rem;
  align-items: center;
}

a {
  color: inherit;
}

.brand {
  font-weight: bold;
  text-decoration: none;
}
</style>
