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
  <section class="card mx-auto max-w-lg bg-base-100 shadow-md">
    <div class="card-body gap-4">
      <h1 class="card-title text-2xl">My account</h1>
      <p v-if="isPending" class="flex items-center gap-2">
        <span class="loading loading-sm loading-spinner"></span> Loading…
      </p>
      <div v-else-if="error" role="alert" class="alert alert-error alert-soft">
        {{ error.message }}
      </div>
      <dl v-else class="grid grid-cols-[max-content_1fr] gap-x-8 gap-y-2">
        <dt class="text-base-content/70">Name</dt>
        <dd>{{ data.user.first_name }} {{ data.user.last_name }}</dd>
        <dt class="text-base-content/70">Username</dt>
        <dd>{{ data.user.username }}</dd>
        <dt class="text-base-content/70">Email</dt>
        <dd>{{ data.user.email }}</dd>
      </dl>
    </div>
  </section>
</template>
