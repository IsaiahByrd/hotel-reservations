<script setup>
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'

import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

async function logout() {
  await auth.logout()
  router.push({ name: 'home' })
}
</script>

<template>
  <header class="navbar flex-wrap gap-2 bg-base-100 px-4 shadow-sm">
    <div class="flex-1">
      <RouterLink to="/" class="px-2 text-xl font-semibold">Hotel Reservations</RouterLink>
    </div>
    <nav class="flex flex-wrap items-center gap-1">
      <template v-if="auth.isLoggedIn">
        <RouterLink :to="{ name: 'search' }" class="btn btn-ghost btn-sm" active-class="btn-active">
          Find a Room
        </RouterLink>
        <RouterLink
          :to="{ name: 'my-bookings' }"
          class="btn btn-ghost btn-sm"
          active-class="btn-active"
        >
          My Bookings
        </RouterLink>
        <RouterLink
          v-if="auth.isManager"
          :to="{ name: 'manage' }"
          class="btn btn-ghost btn-sm"
          :class="{ 'btn-active': route.path.startsWith('/manage') }"
        >
          Manage
        </RouterLink>
        <RouterLink
          v-if="auth.isAdmin"
          :to="{ name: 'dashboard' }"
          class="btn btn-ghost btn-sm"
          :class="{ 'btn-active': route.path.startsWith('/dashboard') }"
        >
          Dashboard
        </RouterLink>
        <RouterLink
          :to="{ name: 'account' }"
          class="btn btn-ghost btn-sm"
          active-class="btn-active"
        >
          {{ auth.user.username }}
        </RouterLink>
        <button type="button" class="btn btn-outline btn-sm" @click="logout">Log Out</button>
      </template>
      <template v-else>
        <RouterLink :to="{ name: 'login' }" class="btn btn-ghost btn-sm" active-class="btn-active">
          Log In
        </RouterLink>
        <RouterLink :to="{ name: 'register' }" class="btn btn-sm btn-primary">Register</RouterLink>
      </template>
    </nav>
  </header>
  <main class="mx-auto max-w-5xl px-4 py-8">
    <RouterView />
  </main>
</template>
