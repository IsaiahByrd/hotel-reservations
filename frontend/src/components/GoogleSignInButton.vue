<script setup>
import { onMounted, ref } from 'vue'

import { useAuthStore } from '@/stores/auth'

const props = defineProps({
  /** Google's wording: 'signin_with' ("Sign in with Google") or 'signup_with' */
  text: { type: String, default: 'signin_with' },
})
const emit = defineEmits(['signed-in'])

const auth = useAuthStore()
const clientId = import.meta.env.VITE_GOOGLE_CLIENT_ID
const buttonEl = ref(null)
const error = ref('')
const signingIn = ref(false)

async function handleCredential({ credential }) {
  error.value = ''
  signingIn.value = true
  try {
    await auth.loginWithGoogle(credential)
    emit('signed-in')
  } catch (e) {
    error.value = e.message
  } finally {
    signingIn.value = false
  }
}

onMounted(async () => {
  if (!clientId) return
  try {
    await loadGoogleScript()
  } catch {
    error.value = 'Google sign-in could not be loaded. Check your connection and reload the page.'
    return
  }
  window.google.accounts.id.initialize({ client_id: clientId, callback: handleCredential })
  window.google.accounts.id.renderButton(buttonEl.value, {
    theme: 'outline',
    size: 'large',
    text: props.text,
  })
})
</script>

<script>
let scriptPromise = null

/** Loads Google's sign-in script once per page, however many buttons use it. */
function loadGoogleScript() {
  if (window.google?.accounts?.id) return Promise.resolve()
  scriptPromise ??= new Promise((resolve, reject) => {
    const script = document.createElement('script')
    script.src = 'https://accounts.google.com/gsi/client'
    script.async = true
    script.onload = resolve
    script.onerror = () => {
      scriptPromise = null
      reject(new Error('Google sign-in script failed to load'))
    }
    document.head.append(script)
  })
  return scriptPromise
}
</script>

<template>
  <!-- hidden until a Google client ID is configured -->
  <div v-if="clientId" class="google-sign-in">
    <p class="divider">or</p>
    <div ref="buttonEl"></div>
    <p v-if="signingIn">Signing in…</p>
    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
  </div>
</template>

<style scoped>
.google-sign-in {
  display: flex;
  margin-top: 1rem;
  flex-direction: column;
  align-items: center;
  gap: 0.5rem;
}

.google-sign-in p {
  margin: 0;
}
</style>
