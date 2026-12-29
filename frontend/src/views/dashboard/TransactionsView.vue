<script setup>
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import { useMutation, useQuery } from '@tanstack/vue-query'

import { exportTransactions, listTransactions, TRANSACTION_FILTERS } from '@/api/payments'
import { useUrlFilters } from '@/composables/useUrlFilters'
import { PAYMENT_STATUSES } from '@/utils/paymentStatus'
import { formatDateTime, formatPrice } from '@/utils/roomSearch'

const { applied, form, apply, clear } = useUrlFilters(TRANSACTION_FILTERS)

const {
  data: transactions,
  error,
  isFetching,
  isPending,
} = useQuery({
  queryKey: computed(() => ['transactions', applied.value]),
  queryFn: () => listTransactions(applied.value),
})

// totals for the rows shown, counted in cents so they add up exactly
const cents = (amount) => Math.round(Number(amount) * 100)
const totals = computed(() => {
  const rows = transactions.value ?? []
  const collected = rows
    .filter((row) => row.status === 'succeeded')
    .reduce((sum, row) => sum + cents(row.amount), 0)
  const refunded = rows.reduce((sum, row) => sum + cents(row.refunded), 0)
  return { collected: collected / 100, refunded: refunded / 100, net: (collected - refunded) / 100 }
})

const card = (row) => (row.card_brand ? `${row.card_brand} •••• ${row.last_four}` : '—')

// exports what the table shows: the filters in the URL, not unsaved edits in the form
const {
  mutate: download,
  isPending: downloading,
  error: downloadError,
} = useMutation({ mutationFn: () => exportTransactions(applied.value) })
</script>

<template>
  <div class="flex flex-col gap-4">
    <form class="card bg-base-100 shadow-sm" @submit.prevent="apply">
      <div class="card-body grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">Status</span>
          <select v-model="form.status" class="select w-full">
            <option value="">Any status</option>
            <option v-for="(status, value) in PAYMENT_STATUSES" :key="value" :value="value">
              {{ status.label }}
            </option>
          </select>
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">From</span>
          <input v-model="form.date_from" type="date" class="input w-full" />
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">To</span>
          <input
            v-model="form.date_to"
            type="date"
            class="input w-full"
            :min="form.date_from || undefined"
          />
        </label>
        <div class="flex items-end gap-2">
          <button type="button" class="btn btn-ghost" @click="clear">Clear</button>
          <button type="submit" class="btn btn-primary">Search</button>
        </div>
      </div>
    </form>

    <p v-if="isPending" class="flex items-center gap-2">
      <span class="loading loading-sm loading-spinner"></span> Loading…
    </p>
    <div v-else-if="error" role="alert" class="alert alert-error alert-soft">
      {{ error.message }}
    </div>
    <template v-else>
      <div class="stats stats-vertical bg-base-100 shadow-sm sm:stats-horizontal">
        <div class="stat">
          <div class="stat-title">Collected</div>
          <div class="stat-value text-2xl">{{ formatPrice(totals.collected) }}</div>
          <div class="stat-desc">Successful payments</div>
        </div>
        <div class="stat">
          <div class="stat-title">Refunded</div>
          <div class="stat-value text-2xl">{{ formatPrice(totals.refunded) }}</div>
        </div>
        <div class="stat">
          <div class="stat-title">Net</div>
          <div class="stat-value text-2xl">{{ formatPrice(totals.net) }}</div>
        </div>
      </div>

      <div class="flex flex-wrap items-center justify-between gap-2">
        <p class="flex items-center gap-2 text-sm text-base-content/70" role="status">
          {{ transactions.length }} {{ transactions.length === 1 ? 'payment' : 'payments' }}
          <span v-if="isFetching" class="loading loading-xs loading-spinner"></span>
        </p>
        <button
          type="button"
          class="btn btn-outline btn-sm"
          :disabled="downloading || transactions.length === 0"
          @click="download()"
        >
          {{ downloading ? 'Exporting…' : 'Export CSV' }}
        </button>
      </div>
      <div v-if="downloadError" role="alert" class="alert alert-error alert-soft">
        {{ downloadError.message }}
      </div>

      <p v-if="transactions.length === 0" class="text-base-content/70">
        No payments match these filters.
      </p>
      <div v-else class="overflow-x-auto rounded-box bg-base-100 shadow-sm">
        <table class="table">
          <thead>
            <tr>
              <th>Date</th>
              <th>Guest</th>
              <th>Booking</th>
              <th>Status</th>
              <th class="text-right">Amount</th>
              <th class="text-right">Refunded</th>
              <th>Card</th>
              <th><span class="sr-only">Receipt</span></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in transactions" :key="row.id">
              <td class="whitespace-nowrap">{{ formatDateTime(row.created_at) }}</td>
              <td>
                <div class="font-medium">
                  {{ row.guest_name || row.guest_username || 'Deleted account' }}
                </div>
                <div v-if="row.guest_name" class="text-sm text-base-content/70">
                  {{ row.guest_username }}
                </div>
              </td>
              <td>
                <RouterLink
                  v-if="row.booking"
                  :to="{ name: 'booking', params: { id: row.booking } }"
                  class="link link-primary"
                >
                  #{{ row.booking }}
                </RouterLink>
                <span v-else>—</span>
              </td>
              <td>
                <span class="badge" :class="PAYMENT_STATUSES[row.status]?.badge">
                  {{ PAYMENT_STATUSES[row.status]?.label ?? row.status }}
                </span>
              </td>
              <td class="text-right">{{ formatPrice(row.amount) }}</td>
              <td class="text-right">
                {{ Number(row.refunded) > 0 ? formatPrice(row.refunded) : '—' }}
              </td>
              <td class="whitespace-nowrap capitalize">{{ card(row) }}</td>
              <td>
                <a
                  v-if="row.receipt_url"
                  :href="row.receipt_url"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="link link-primary"
                >
                  Receipt
                </a>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </div>
</template>
