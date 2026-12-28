<script setup>
import { reactive, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import GoogleSignInButton from '@/components/GoogleSignInButton.vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()

const details = reactive({ first_name: '', last_name: '', username: '', email: '', password: '' })
const error = ref('')
const submitting = ref(false)

async function submit() {
  error.value = ''
  submitting.value = true
  try {
    const loggedIn = await auth.register({
      ...details,
      username: details.username.trim(),
      email: details.email.trim(),
    })
    router.push({ name: loggedIn ? 'home' : 'verify-email' })
  } catch (e) {
    error.value = e.message
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <section class="form-page">
    <h1>Create an account</h1>
    <form class="form" @submit.prevent="submit">
      <label>
        First name
        <input v-model="details.first_name" autocomplete="given-name" required />
      </label>
      <label>
        Last name
        <input v-model="details.last_name" autocomplete="family-name" required />
      </label>
      <label>
        Username
        <input v-model="details.username" autocomplete="username" minlength="3" required />
      </label>
      <label>
        Email
        <input v-model="details.email" type="email" autocomplete="email" required />
      </label>
      <label>
        Password
        <input v-model="details.password" type="password" autocomplete="new-password" required />
      </label>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <button type="submit" :disabled="submitting">
        {{ submitting ? 'Creating Account…' : 'Create Account' }}
      </button>
    </form>
    <GoogleSignInButton text="signup_with" @signed-in="router.push({ name: 'home' })" />
    <p>Already have an account? <RouterLink :to="{ name: 'login' }">Log in</RouterLink></p>
  </section>
</template>
