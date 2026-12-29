<script setup>
import { computed, reactive, ref } from 'vue'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'

import { searchUsers, setUserRole } from '@/api/accounts'
import { useUrlFilters } from '@/composables/useUrlFilters'
import { ROLES, useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const queryClient = useQueryClient()
const { applied, form, apply, clear } = useUrlFilters(['search'])

const {
  data: users,
  error,
  isFetching,
  isPending,
} = useQuery({
  queryKey: computed(() => ['users', 'list', applied.value.search]),
  queryFn: () => searchUsers(applied.value.search),
})

// highest first, so a user left in several groups shows the role that counts
const ROLE_ORDER = [ROLES.ADMINISTRATOR, ROLES.MANAGER, ROLES.GUEST]
const currentRole = (user) => ROLE_ORDER.find((role) => user.groups.includes(role)) ?? ''

// the role picked in each row, by user id, until it's saved
const picked = reactive({})
const roleOf = (user) => picked[user.id] ?? currentRole(user)
const isChanged = (user) => !(user.groups.length === 1 && user.groups[0] === roleOf(user))
const isYou = (user) => user.id === auth.user?.id

const savedId = ref(null)
const {
  mutate: save,
  isPending: saving,
  error: saveError,
} = useMutation({
  mutationFn: (user) => setUserRole(user.id, roleOf(user)),
  onSuccess: (updated) => {
    // swap the row in every cached list, so it doesn't flash the old role while refetching
    queryClient.setQueriesData({ queryKey: ['users', 'list'] }, (list) =>
      list?.map((user) => (user.id === updated.id ? updated : user)),
    )
    delete picked[updated.id]
    savedId.value = updated.id
  },
})
</script>

<template>
  <div class="flex flex-col gap-4">
    <form class="card bg-base-100 shadow-sm" @submit.prevent="apply">
      <div class="card-body flex-row flex-wrap items-end gap-4">
        <label class="flex min-w-64 flex-1 flex-col gap-1">
          <span class="text-sm font-medium">User</span>
          <input
            v-model="form.search"
            type="search"
            class="input w-full"
            placeholder="Name, username or email"
          />
        </label>
        <div class="flex gap-2">
          <button type="button" class="btn btn-ghost" @click="clear">Clear</button>
          <button type="submit" class="btn btn-primary">Search</button>
        </div>
      </div>
    </form>

    <p class="text-sm text-base-content/70">
      Each user has one role. A change applies to their next request; they see their new pages after
      reloading.
    </p>

    <p v-if="isPending" class="flex items-center gap-2">
      <span class="loading loading-sm loading-spinner"></span> Loading…
    </p>
    <div v-else-if="error" role="alert" class="alert alert-error alert-soft">
      {{ error.message }}
    </div>
    <template v-else>
      <p class="flex items-center gap-2 text-sm text-base-content/70" role="status">
        {{ users.length }} {{ users.length === 1 ? 'user' : 'users' }}
        <span v-if="isFetching" class="loading loading-xs loading-spinner"></span>
      </p>
      <div v-if="saveError" role="alert" class="alert alert-error alert-soft">
        {{ saveError.message }}
      </div>

      <p v-if="users.length === 0" class="text-base-content/70">No users match this search.</p>
      <div v-else class="overflow-x-auto rounded-box bg-base-100 shadow-sm">
        <table class="table">
          <thead>
            <tr>
              <th>User</th>
              <th>Email</th>
              <th>Role</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="user in users" :key="user.id">
              <td>
                <div class="font-medium">
                  {{ [user.first_name, user.last_name].join(' ').trim() || user.username }}
                  <span v-if="isYou(user)" class="badge badge-ghost badge-sm">You</span>
                </div>
                <div class="text-sm text-base-content/70">{{ user.username }}</div>
              </td>
              <td>{{ user.email }}</td>
              <td>
                <div class="flex items-center gap-2">
                  <select
                    class="select select-sm w-40"
                    :aria-label="`Role for ${user.username}`"
                    :value="roleOf(user)"
                    :disabled="isYou(user)"
                    :title="isYou(user) ? 'You can\'t change your own role.' : undefined"
                    @change="picked[user.id] = $event.target.value"
                  >
                    <option v-if="!currentRole(user)" value="" disabled>No role</option>
                    <option v-for="role in ROLES" :key="role" :value="role">{{ role }}</option>
                  </select>
                  <button
                    v-if="!isYou(user)"
                    type="button"
                    class="btn btn-primary btn-sm"
                    :disabled="saving || !roleOf(user) || !isChanged(user)"
                    @click="save(user)"
                  >
                    Save
                  </button>
                  <span
                    v-if="savedId === user.id && !isChanged(user)"
                    class="text-sm text-success"
                    role="status"
                  >
                    Saved.
                  </span>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </div>
</template>
