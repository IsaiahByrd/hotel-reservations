<script setup>
import { computed } from 'vue'
import { useMutation, useQuery } from '@tanstack/vue-query'

import { exportReport, getReport, REPORT_FILTERS, REPORT_PERIODS } from '@/api/reports'
import BarChart from '@/components/BarChart.vue'
import { useUrlFilters } from '@/composables/useUrlFilters'
import { addDays, formatPrice, todayISO } from '@/utils/roomSearch'

// the last 13 weeks unless the URL says otherwise
const today = todayISO()
const { applied, form, apply, clear } = useUrlFilters(REPORT_FILTERS, {
  start: addDays(today, -90),
  end: today,
  period: 'week',
})

const {
  data: report,
  error,
  isFetching,
  isPending,
} = useQuery({
  queryKey: computed(() => ['report', applied.value]),
  queryFn: () => getReport(applied.value),
})

const percent = new Intl.NumberFormat('en-US', { style: 'percent', maximumFractionDigits: 1 })
const formatOccupancy = (occupancy) => percent.format(occupancy / 100)
const wholeDollars = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  maximumFractionDigits: 0,
})

const shortDate = new Intl.DateTimeFormat('en-US', {
  month: 'short',
  day: 'numeric',
  year: 'numeric',
  timeZone: 'UTC',
})
const monthName = new Intl.DateTimeFormat('en-US', {
  month: 'long',
  year: 'numeric',
  timeZone: 'UTC',
})

// a whole month reads as "March 2026"; a day as "Mar 2, 2026"; anything else as a date range
function periodLabel(row) {
  const start = Date.parse(row.period_start)
  const end = Date.parse(row.period_end)
  if (start === end) return shortDate.format(start)
  const wholeMonth = row.period_start.endsWith('-01') && addDays(row.period_end, 1).endsWith('-01')
  return wholeMonth ? monthName.format(start) : shortDate.formatRange(start, end)
}

// the smallest 1, 2 or 5 × 10ⁿ at or above the highest value, so the top line is a round number
function roundUp(value) {
  if (value <= 0) return 1
  const power = 10 ** Math.floor(Math.log10(value))
  return [1, 2, 5, 10].map((step) => step * power).find((top) => top >= value)
}

const rows = computed(() =>
  (report.value?.rows ?? []).map((row) => ({ ...row, label: periodLabel(row) })),
)

const occupancyBars = computed(() =>
  rows.value.map((row) => ({
    key: row.period_start,
    label: row.label,
    value: row.occupancy,
    valueLabel: formatOccupancy(row.occupancy),
  })),
)

const revenueBars = computed(() =>
  rows.value.map((row) => ({
    key: row.period_start,
    label: row.label,
    value: Number(row.revenue),
    valueLabel: formatPrice(row.revenue),
  })),
)
const revenueMax = computed(() => roundUp(Math.max(...revenueBars.value.map((bar) => bar.value))))

// exports what the page shows: the filters in the URL, not unsaved edits in the form
const {
  mutate: download,
  isPending: downloading,
  error: downloadError,
} = useMutation({ mutationFn: () => exportReport(applied.value) })
</script>

<template>
  <div class="flex flex-col gap-4">
    <form class="card bg-base-100 shadow-sm" @submit.prevent="apply">
      <div class="card-body grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">From</span>
          <input v-model="form.start" type="date" class="input w-full" required />
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">To</span>
          <input
            v-model="form.end"
            type="date"
            class="input w-full"
            :min="form.start || undefined"
            required
          />
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">Group by</span>
          <select v-model="form.period" class="select w-full">
            <option v-for="(label, value) in REPORT_PERIODS" :key="value" :value="value">
              {{ label }}
            </option>
          </select>
        </label>
        <div class="flex items-end gap-2">
          <button type="button" class="btn btn-ghost" @click="clear">Reset</button>
          <button type="submit" class="btn btn-primary">Show Report</button>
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
      <div class="flex flex-wrap items-end justify-between gap-4">
        <div class="stats stats-vertical bg-base-100 shadow-sm sm:stats-horizontal">
          <div class="stat">
            <div class="stat-title">Occupancy</div>
            <div class="stat-value text-2xl">{{ formatOccupancy(report.totals.occupancy) }}</div>
            <div class="stat-desc">
              {{ report.totals.nights_booked }} of {{ report.totals.nights_available }} room nights
            </div>
          </div>
          <div class="stat">
            <div class="stat-title">Revenue</div>
            <div class="stat-value text-2xl">{{ formatPrice(report.totals.revenue) }}</div>
            <div class="stat-desc">Payments minus refunds</div>
          </div>
        </div>
        <div class="flex items-center gap-2">
          <span v-if="isFetching" class="loading loading-xs loading-spinner" role="status">
            <span class="sr-only">Updating…</span>
          </span>
          <button
            type="button"
            class="btn btn-outline btn-sm"
            :disabled="downloading"
            @click="download()"
          >
            {{ downloading ? 'Exporting…' : 'Export CSV' }}
          </button>
        </div>
      </div>
      <div v-if="downloadError" role="alert" class="alert alert-error alert-soft">
        {{ downloadError.message }}
      </div>

      <div class="grid gap-4 lg:grid-cols-2">
        <BarChart title="Occupancy" :bars="occupancyBars" :max="100" max-label="100%" />
        <BarChart
          title="Revenue"
          :bars="revenueBars"
          :max="revenueMax"
          :max-label="wholeDollars.format(revenueMax)"
        />
      </div>

      <div class="overflow-x-auto rounded-box bg-base-100 shadow-sm">
        <table class="table">
          <thead>
            <tr>
              <th>Period</th>
              <th class="text-right">Nights Booked</th>
              <th class="text-right">Nights Available</th>
              <th class="text-right">Occupancy</th>
              <th class="text-right">Revenue</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in rows" :key="row.period_start">
              <td class="whitespace-nowrap">{{ row.label }}</td>
              <td class="text-right">{{ row.nights_booked }}</td>
              <td class="text-right">{{ row.nights_available }}</td>
              <td class="text-right">{{ formatOccupancy(row.occupancy) }}</td>
              <td class="text-right">{{ formatPrice(row.revenue) }}</td>
            </tr>
          </tbody>
          <tfoot>
            <tr>
              <th>Total</th>
              <th class="text-right">{{ report.totals.nights_booked }}</th>
              <th class="text-right">{{ report.totals.nights_available }}</th>
              <th class="text-right">{{ formatOccupancy(report.totals.occupancy) }}</th>
              <th class="text-right">{{ formatPrice(report.totals.revenue) }}</th>
            </tr>
          </tfoot>
        </table>
      </div>
    </template>
  </div>
</template>
