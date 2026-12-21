/**
 * Booking-related API calls.
 * @module api/bookings
 */
import { apiRequest } from '@/api/client'

/**
 * @typedef {object} AvailableRoomType
 * @property {number} id
 * @property {string} name
 * @property {string} description
 * @property {string} base_price nightly price, e.g. "150.00"
 * @property {number} max_guests
 * @property {string} total_price price for the whole stay, e.g. "300.00"
 */

/**
 * Finds room types with a free room for the given stay.
 * @param {{checkIn: string, checkOut: string, guests: number}} search dates as YYYY-MM-DD
 * @returns {Promise<AvailableRoomType[]>} cheapest first
 */
export function searchAvailableRoomTypes({ checkIn, checkOut, guests }) {
  const params = new URLSearchParams({
    check_in: checkIn,
    check_out: checkOut,
    num_guests: String(guests),
  })
  return apiRequest(`/api/v1/bookings/search/?${params}`)
}
