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
  <section class="form-page">
    <h1>Log in</h1>
    <form class="form" @submit.prevent="submit">
      <label>
        Username or email
        <input v-model="identifier" autocomplete="username" required />
      </label>
      <label>
        Password
        <input v-model="password" type="password" autocomplete="current-password" required />
      </label>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <button type="submit" :disabled="submitting">
        {{ submitting ? 'Logging In…' : 'Log In' }}
      </button>
    </form>
    <GoogleSignInButton @signed-in="goToRedirect" />
    <p>No account yet? <RouterLink :to="{ name: 'register' }">Register</RouterLink></p>
  </section>
</template>
