<script setup>
import { ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import GoogleSignInButton from '@/components/GoogleSignInButton.vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const identifier = ref('')
const password = ref('')
const error = ref('')
const submitting = ref(false)

/** Goes back to the page that asked for a login, or home. */
function goToRedirect() {
  // only follow redirects within this site
  const redirect = route.query.redirect
  const isLocal =
    typeof redirect === 'string' && redirect.startsWith('/') && !redirect.startsWith('//')
  router.push(isLocal ? redirect : { name: 'home' })
}

async function submit() {
  error.value = ''
  submitting.value = true
  try {
    await auth.login(identifier.value.trim(), password.value)
    goToRedirect()
  } catch (e) {
    error.value = e.message
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <section class="card mx-auto max-w-sm bg-base-100 shadow-md">
    <div class="card-body gap-4">
      <h1 class="card-title text-2xl">Log in</h1>
      <form class="flex flex-col gap-4" @submit.prevent="submit">
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">Username or email</span>
          <input v-model="identifier" class="input w-full" autocomplete="username" required />
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">Password</span>
          <input
            v-model="password"
            type="password"
            class="input w-full"
            autocomplete="current-password"
            required
          />
        </label>
        <div v-if="error" role="alert" class="alert alert-error alert-soft">{{ error }}</div>
        <button type="submit" class="btn w-full btn-primary" :disabled="submitting">
          {{ submitting ? 'Logging In…' : 'Log In' }}
        </button>
      </form>
      <GoogleSignInButton @signed-in="goToRedirect" />
      <p class="text-center text-sm">
        No account yet?
        <RouterLink :to="{ name: 'register' }" class="link link-primary">Register</RouterLink>
      </p>
    </div>
  </section>
</template>
