<script setup>
import { useQuery } from '@tanstack/vue-query'

import { apiRequest } from '@/api/client'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()

const { data, error, isPending } = useQuery({
  queryKey: ['users', auth.user.id],
  queryFn: () => apiRequest(`/api/v1/accounts/users/${auth.user.id}/`),
})
</script>

<template>
  <section class="form-page">
    <h1>My account</h1>
    <p v-if="isPending">Loading…</p>
    <p v-else-if="error" class="form-error" role="alert">{{ error.message }}</p>
    <dl v-else class="details">
      <dt>Name</dt>
      <dd>{{ data.user.first_name }} {{ data.user.last_name }}</dd>
      <dt>Username</dt>
      <dd>{{ data.user.username }}</dd>
      <dt>Email</dt>
      <dd>{{ data.user.email }}</dd>
    </dl>
  </section>
</template>

<style scoped>
.details dt {
  font-weight: bold;
}

.details dd {
  margin: 0 0 0.75rem;
}
</style>
