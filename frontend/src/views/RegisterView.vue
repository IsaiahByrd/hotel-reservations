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
    await auth.register({
      ...details,
      username: details.username.trim(),
      email: details.email.trim(),
    })
    router.push({ name: 'home' })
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
      <h1 class="card-title text-2xl">Create an account</h1>
      <form class="flex flex-col gap-4" @submit.prevent="submit">
        <div class="grid grid-cols-2 gap-4">
          <label class="flex flex-col gap-1">
            <span class="text-sm font-medium">First name</span>
            <input
              v-model="details.first_name"
              class="input w-full"
              autocomplete="given-name"
              required
            />
          </label>
          <label class="flex flex-col gap-1">
            <span class="text-sm font-medium">Last name</span>
            <input
              v-model="details.last_name"
              class="input w-full"
              autocomplete="family-name"
              required
            />
          </label>
        </div>
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">Username</span>
          <input
            v-model="details.username"
            class="input w-full"
            autocomplete="username"
            minlength="3"
            required
          />
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">Email</span>
          <input
            v-model="details.email"
            type="email"
            class="input w-full"
            autocomplete="email"
            required
          />
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">Password</span>
          <input
            v-model="details.password"
            type="password"
            class="input w-full"
            autocomplete="new-password"
            required
          />
        </label>
        <div v-if="error" role="alert" class="alert alert-error alert-soft">{{ error }}</div>
        <button type="submit" class="btn w-full btn-primary" :disabled="submitting">
          {{ submitting ? 'Creating Account…' : 'Create Account' }}
        </button>
      </form>
      <GoogleSignInButton text="signup_with" @signed-in="router.push({ name: 'home' })" />
      <p class="text-center text-sm">
        Already have an account?
        <RouterLink :to="{ name: 'login' }" class="link link-primary">Log in</RouterLink>
      </p>
    </div>
  </section>
</template>
