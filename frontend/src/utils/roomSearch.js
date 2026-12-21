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

const usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })

/**
 * Formats an API price such as "300.00" as "$300.00".
 * @param {string} amount
 * @returns {string}
 */
export function formatPrice(amount) {
  return usd.format(Number(amount))
}
