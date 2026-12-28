<script setup>
import { ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { useAuthStore } from '@/stores/auth'
import { loginRedirect } from '@/utils/redirect'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const code = ref('')
const error = ref('')
const submitting = ref(false)

async function submit() {
  error.value = ''
  submitting.value = true
  try {
    await auth.verifyEmail(code.value.trim())
    router.push(loginRedirect(route.query))
  } catch (e) {
    error.value = e.message
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <section class="form-page">
    <h1>Verify your email</h1>
    <p>We sent a code to your email address. Enter it within 15 minutes to finish logging in.</p>
    <form class="form" @submit.prevent="submit">
      <label>
        Verification code
        <input v-model="code" autocomplete="one-time-code" required />
      </label>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <button type="submit" :disabled="submitting">
        {{ submitting ? 'Verifying…' : 'Verify Email' }}
      </button>
    </form>
    <p>
      No code?
      <RouterLink :to="{ name: 'login', query: route.query }">Log in again</RouterLink> to get a new
      one.
    </p>
  </section>
</template>
