<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'

import { accountKey, getAccount, updateAccount } from '@/api/accounts'
import { listRoomTypes } from '@/api/rooms'
import { useAuthStore } from '@/stores/auth'
import { todayISO } from '@/utils/roomSearch'

const auth = useAuthStore()
const queryClient = useQueryClient()
const userId = auth.user.id
const today = todayISO()

const {
  data: account,
  error,
  isPending,
} = useQuery({ queryKey: accountKey(userId), queryFn: () => getAccount(userId) })

const { data: roomTypes } = useQuery({ queryKey: ['room-types'], queryFn: listRoomTypes })

/** Trims text; blank optional fields become null, since the API rejects empty strings for them. */
function orNull(value) {
  const trimmed = typeof value === 'string' ? value.trim() : value
  return trimmed === '' ? null : trimmed
}

/**
 * One card's form: filled from the account, saved on its own.
 * @param {(account: object) => object} read the card's fields from a loaded account
 * @param {(form: object) => object} toPatch the PATCH body for the card's fields
 */
function useAccountSection(read, toPatch) {
  const form = reactive({})
  const original = ref('')
  const saved = ref(false)
  const dirty = computed(() => JSON.stringify(form) !== original.value)

  function fill(source) {
    const fields = read(source)
    Object.assign(form, fields)
    original.value = JSON.stringify(fields)
  }

  // refill when the account loads or another card saves, without losing unsaved edits here
  watch(
    account,
    (value) => {
      if (value && (!original.value || !dirty.value)) fill(value)
    },
    { immediate: true },
  )

  const { mutate, isPending, error } = useMutation({
    mutationFn: () => updateAccount(userId, toPatch(form)),
    onMutate: () => (saved.value = false),
    onSuccess: (updated) => {
      fill(updated)
      queryClient.setQueryData(accountKey(userId), updated)
      saved.value = true
    },
  })

  return reactive({ form, dirty, saved, saving: isPending, error, save: () => mutate() })
}

const personal = useAccountSection(
  ({ user, profile }) => ({
    first_name: user.first_name,
    last_name: user.last_name,
    email: user.email,
    phone_number: profile?.phone_number ?? '',
    date_of_birth: profile?.date_of_birth ?? '',
  }),
  (form) => ({
    user: {
      first_name: form.first_name.trim(),
      last_name: form.last_name.trim(),
      email: form.email.trim(),
    },
    profile: { phone_number: orNull(form.phone_number), date_of_birth: orNull(form.date_of_birth) },
  }),
)

const ADDRESS_FIELDS = ['address', 'city', 'state', 'postal_code', 'country']

const address = useAccountSection(
  ({ profile }) => Object.fromEntries(ADDRESS_FIELDS.map((f) => [f, profile?.[f] ?? ''])),
  (form) => ({ profile: Object.fromEntries(ADDRESS_FIELDS.map((f) => [f, orNull(form[f])])) }),
)

const preferences = useAccountSection(
  ({ preferences }) => {
    const saved = preferences?.preferences ?? {}
    return {
      preferred_room_type: saved.preferred_room_type ?? '',
      floor: saved.floor ?? 'any',
      special_requests: saved.special_requests ?? '',
    }
  },
  (form) => ({
    preferences: {
      // keep any preferences this page doesn't manage
      preferences: {
        ...account.value.preferences?.preferences,
        preferred_room_type: form.preferred_room_type === '' ? null : form.preferred_room_type,
        floor: form.floor,
        special_requests: form.special_requests.trim(),
      },
    },
  }),
)
</script>

<template>
  <section class="mx-auto flex max-w-2xl flex-col gap-6">
    <h1 class="text-3xl font-bold">My account</h1>

    <p v-if="isPending" class="flex items-center gap-2">
      <span class="loading loading-sm loading-spinner"></span> Loading…
    </p>
    <div v-else-if="error" role="alert" class="alert alert-error alert-soft">
      {{ error.message }}
    </div>
    <template v-else>
      <form class="card bg-base-100 shadow-sm" @submit.prevent="personal.save()">
        <div class="card-body gap-4">
          <h2 class="card-title">Personal details</h2>
          <p class="text-sm text-base-content/70">
            Username: <span class="font-medium text-base-content">{{ account.user.username }}</span>
          </p>
          <div class="grid gap-4 sm:grid-cols-2">
            <label class="flex flex-col gap-1">
              <span class="text-sm font-medium">First name</span>
              <input
                v-model="personal.form.first_name"
                class="input w-full"
                autocomplete="given-name"
                required
              />
            </label>
            <label class="flex flex-col gap-1">
              <span class="text-sm font-medium">Last name</span>
              <input
                v-model="personal.form.last_name"
                class="input w-full"
                autocomplete="family-name"
                required
              />
            </label>
            <label class="flex flex-col gap-1 sm:col-span-2">
              <span class="text-sm font-medium">Email</span>
              <input
                v-model="personal.form.email"
                type="email"
                class="input w-full"
                autocomplete="email"
                required
              />
            </label>
            <label class="flex flex-col gap-1">
              <span class="text-sm font-medium">Phone</span>
              <input
                v-model="personal.form.phone_number"
                type="tel"
                class="input w-full"
                autocomplete="tel"
                maxlength="20"
              />
            </label>
            <label class="flex flex-col gap-1">
              <span class="text-sm font-medium">Date of birth</span>
              <input
                v-model="personal.form.date_of_birth"
                type="date"
                class="input w-full"
                :max="today"
              />
            </label>
          </div>
          <div v-if="personal.error" role="alert" class="alert alert-error alert-soft">
            {{ personal.error.message }}
          </div>
          <div class="card-actions items-center justify-end">
            <span v-if="personal.saved && !personal.dirty" role="status" class="text-success">
              Saved.
            </span>
            <button
              type="submit"
              class="btn btn-primary"
              :disabled="!personal.dirty || personal.saving"
            >
              {{ personal.saving ? 'Saving…' : 'Save Changes' }}
            </button>
          </div>
        </div>
      </form>

      <form class="card bg-base-100 shadow-sm" @submit.prevent="address.save()">
        <div class="card-body gap-4">
          <h2 class="card-title">Address</h2>
          <div class="grid gap-4 sm:grid-cols-2">
            <label class="flex flex-col gap-1 sm:col-span-2">
              <span class="text-sm font-medium">Street address</span>
              <input
                v-model="address.form.address"
                class="input w-full"
                autocomplete="street-address"
                maxlength="200"
              />
            </label>
            <label class="flex flex-col gap-1">
              <span class="text-sm font-medium">City</span>
              <input
                v-model="address.form.city"
                class="input w-full"
                autocomplete="address-level2"
                maxlength="200"
              />
            </label>
            <label class="flex flex-col gap-1">
              <span class="text-sm font-medium">State</span>
              <input
                v-model="address.form.state"
                class="input w-full"
                autocomplete="address-level1"
                maxlength="20"
              />
            </label>
            <label class="flex flex-col gap-1">
              <span class="text-sm font-medium">Postal code</span>
              <input
                v-model="address.form.postal_code"
                class="input w-full"
                autocomplete="postal-code"
                maxlength="20"
              />
            </label>
            <label class="flex flex-col gap-1">
              <span class="text-sm font-medium">Country</span>
              <input
                v-model="address.form.country"
                class="input w-full"
                autocomplete="country-name"
                maxlength="50"
              />
            </label>
          </div>
          <div v-if="address.error" role="alert" class="alert alert-error alert-soft">
            {{ address.error.message }}
          </div>
          <div class="card-actions items-center justify-end">
            <span v-if="address.saved && !address.dirty" role="status" class="text-success">
              Saved.
            </span>
            <button
              type="submit"
              class="btn btn-primary"
              :disabled="!address.dirty || address.saving"
            >
              {{ address.saving ? 'Saving…' : 'Save Changes' }}
            </button>
          </div>
        </div>
      </form>

      <form class="card bg-base-100 shadow-sm" @submit.prevent="preferences.save()">
        <div class="card-body gap-4">
          <h2 class="card-title">Preferences</h2>
          <div class="grid gap-4 sm:grid-cols-2">
            <label class="flex flex-col gap-1">
              <span class="text-sm font-medium">Preferred room type</span>
              <select v-model="preferences.form.preferred_room_type" class="select w-full">
                <option value="">No preference</option>
                <option v-for="roomType in roomTypes" :key="roomType.id" :value="roomType.id">
                  {{ roomType.name }}
                </option>
              </select>
            </label>
            <label class="flex flex-col gap-1">
              <span class="text-sm font-medium">Floor</span>
              <select v-model="preferences.form.floor" class="select w-full">
                <option value="any">No preference</option>
                <option value="low">Lower floor</option>
                <option value="high">Higher floor</option>
              </select>
            </label>
            <label class="flex flex-col gap-1 sm:col-span-2">
              <span class="text-sm font-medium">Special requests</span>
              <textarea
                v-model="preferences.form.special_requests"
                class="textarea w-full"
                rows="3"
                maxlength="500"
                placeholder="e.g. quiet room, extra pillows"
              ></textarea>
            </label>
          </div>
          <div v-if="preferences.error" role="alert" class="alert alert-error alert-soft">
            {{ preferences.error.message }}
          </div>
          <div class="card-actions items-center justify-end">
            <span v-if="preferences.saved && !preferences.dirty" role="status" class="text-success">
              Saved.
            </span>
            <button
              type="submit"
              class="btn btn-primary"
              :disabled="!preferences.dirty || preferences.saving"
            >
              {{ preferences.saving ? 'Saving…' : 'Save Changes' }}
            </button>
          </div>
        </div>
      </form>
    </template>
  </section>
</template>
