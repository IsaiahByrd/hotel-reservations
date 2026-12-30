/**
 * Helpers for the room search page.
 * @module utils/roomSearch
 */

const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/

/**
 * Reads a search from the page's URL query, so searches can be bookmarked and shared.
 * @param {Record<string, unknown>} query the route's query, e.g. `{check_in, check_out, guests}`
 * @returns {{checkIn: string, checkOut: string, guests: number} | null} null if anything is missing or malformed
 */
export function parseSearchQuery(query) {
  const { check_in: checkIn, check_out: checkOut } = query
  const guests = Number(query.guests)
  if (typeof checkIn !== 'string' || !ISO_DATE.test(checkIn)) return null
  if (typeof checkOut !== 'string' || !ISO_DATE.test(checkOut)) return null
  if (!Number.isInteger(guests) || guests < 1) return null
  return { checkIn, checkOut, guests }
}

/**
 * Reads a booking choice from the URL: a search plus the chosen room type, so the choice
 * survives a reload or having to log in again.
 * @param {Record<string, unknown>} query e.g. `{room_type, check_in, check_out, guests}`
 * @returns {{roomTypeId: number, checkIn: string, checkOut: string, guests: number} | null}
 */
export function parseBookingQuery(query) {
  const search = parseSearchQuery(query)
  const roomTypeId = Number(query.room_type)
  if (!search || !Number.isInteger(roomTypeId) || roomTypeId < 1) return null
  return { ...search, roomTypeId }
}

/**
 * Today's date in the user's time zone.
 * @returns {string} YYYY-MM-DD
 */
export function todayISO() {
  const now = new Date()
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10)
}

/**
 * Nights between two dates.
 * @param {string} checkIn YYYY-MM-DD
 * @param {string} checkOut YYYY-MM-DD
 * @returns {number}
 */
export function nightsBetween(checkIn, checkOut) {
  return Math.round((Date.parse(checkOut) - Date.parse(checkIn)) / 86_400_000)
}

const longDate = new Intl.DateTimeFormat('en-US', {
  weekday: 'short',
  month: 'short',
  day: 'numeric',
  year: 'numeric',
  timeZone: 'UTC',
})

/**
 * Formats an API date such as "2027-01-10" as "Sun, Jan 10, 2027".
 * @param {string} isoDate YYYY-MM-DD
 * @returns {string}
 */
export function formatDate(isoDate) {
  // dates are parsed as UTC midnight, so format in UTC to keep the same day
  return longDate.format(Date.parse(isoDate))
}

/**
 * Moves a date by a number of days.
 * @param {string} isoDate YYYY-MM-DD
 * @param {number} days negative to go back
 * @returns {string} YYYY-MM-DD
 */
export function addDays(isoDate, days) {
  const date = new Date(Date.parse(isoDate))
  date.setUTCDate(date.getUTCDate() + days)
  return date.toISOString().slice(0, 10)
}

const dateTime = new Intl.DateTimeFormat('en-US', { dateStyle: 'medium', timeStyle: 'short' })

/**
 * Formats an API timestamp such as "2026-12-29T15:45:00Z" in the user's time zone, as
 * "Dec 29, 2026, 3:45 PM".
 * @param {string} isoDateTime
 * @returns {string}
 */
export function formatDateTime(isoDateTime) {
  return dateTime.format(new Date(isoDateTime))
}

const usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })

/**
 * Formats an API price such as "300.00" as "$300.00".
 * @param {string} amount
 * @returns {string}
 */
export function formatPrice(amount) {
  return usd.format(Number(amount))
}
