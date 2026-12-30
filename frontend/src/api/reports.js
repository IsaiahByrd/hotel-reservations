/**
 * Report API calls.
 * @module api/reports
 */
import { apiDownload, apiRequest, queryString } from '@/api/client'

/**
 * @typedef {object} ReportTotals
 * @property {number} nights_booked room nights in confirmed bookings
 * @property {number} nights_available rooms × days
 * @property {number} occupancy percent of available nights booked, e.g. 62.5
 * @property {string} revenue successful payments minus successful refunds, e.g. "450.00"
 */

/**
 * @typedef {ReportTotals & {period_start: string, period_end: string}} ReportRow one day, week
 *   or month; the first and last are cut to the requested dates
 */

/** @typedef {{rows: ReportRow[], totals: ReportTotals}} Report */

/** The report's query parameters. */
export const REPORT_FILTERS = Object.freeze(['start', 'end', 'period'])

/** How rows can be grouped, as `{value: label}`. */
export const REPORT_PERIODS = Object.freeze({ day: 'Day', week: 'Week', month: 'Month' })

const pick = (filters) =>
  queryString(Object.fromEntries(REPORT_FILTERS.map((name) => [name, filters[name]])))

/**
 * Occupancy and revenue between two dates. Administrators only.
 * @param {{start: string, end: string, period: string}} filters YYYY-MM-DD dates (both
 *   included) and 'day', 'week' or 'month'
 * @returns {Promise<Report>}
 */
export function getReport(filters) {
  return apiRequest(`/api/v1/reports/?${pick(filters)}`)
}

/**
 * Downloads the same report as a CSV file. Administrators only.
 * @param {{start: string, end: string, period: string}} filters
 * @returns {Promise<void>}
 */
export function exportReport(filters) {
  return apiDownload(`/api/v1/reports/export/?${pick(filters)}`, 'occupancy-and-revenue.csv')
}
