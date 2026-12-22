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
 * @typedef {object} Booking
 * @property {number} id
 * @property {number} guest id of the user who booked
 * @property {number} room_type room type id
 * @property {string} check_in YYYY-MM-DD
 * @property {string} check_out YYYY-MM-DD
 * @property {number} num_guests
 * @property {string} total_price e.g. "300.00"
 * @property {'pending'|'confirmed'|'cancelled'} status pending until paid
 * @property {boolean} refundable whether cancelling now would give a refund
 */

/**
 * TanStack Query key for a room search, shared so the booking page reuses search results.
 * @param {{checkIn: string, checkOut: string, guests: number} | null} search
 * @param {number|string} [bookingId] the booking being changed, if any
 */
export const roomSearchKey = (search, bookingId) =>
  bookingId === undefined ? ['room-search', search] : ['room-search', search, String(bookingId)]

/**
 * Finds room types with a free room for the given stay.
 * @param {{checkIn: string, checkOut: string, guests: number, bookingId?: number|string}} search
 *   dates as YYYY-MM-DD; bookingId is a booking being changed, whose own room counts as free
 * @returns {Promise<AvailableRoomType[]>} cheapest first
 */
export function searchAvailableRoomTypes({ checkIn, checkOut, guests, bookingId }) {
  const params = new URLSearchParams({
    check_in: checkIn,
    check_out: checkOut,
    num_guests: String(guests),
  })
  if (bookingId !== undefined) params.set('booking', String(bookingId))
  return apiRequest(`/api/v1/bookings/search/?${params}`)
}

/**
 * Books a room of the given type. The booking stays pending, holding the room, until it's paid.
 * @param {{roomTypeId: number, checkIn: string, checkOut: string, guests: number}} stay
 * @returns {Promise<Booking>}
 * @throws {ApiError} e.g. when the last room was just taken
 */
export function createBooking({ roomTypeId, checkIn, checkOut, guests }) {
  return apiRequest('/api/v1/bookings/', {
    method: 'POST',
    body: { room_type: roomTypeId, check_in: checkIn, check_out: checkOut, num_guests: guests },
  })
}

/**
 * Gets one of the user's bookings.
 * @param {number} id
 * @returns {Promise<Booking>}
 */
export function getBooking(id) {
  return apiRequest(`/api/v1/bookings/${id}/`)
}

/**
 * Lists bookings: the user's own, or every guest's for administrators.
 * @param {'upcoming'|'past'} when past includes cancelled bookings
 * @returns {Promise<Booking[]>} upcoming soonest first, past most recent first
 */
export function listBookings(when) {
  return apiRequest(`/api/v1/bookings/?${new URLSearchParams({ when })}`)
}

/**
 * Cancels a booking; the server refunds it if it was paid and the policy allows.
 * @param {number} id
 * @returns {Promise<Booking>} the cancelled booking
 */
export function cancelBooking(id) {
  return apiRequest(`/api/v1/bookings/${id}/cancel/`, { method: 'POST' })
}

/**
 * Changes a booking's room type, dates or guest count. The server moves it to another free room
 * if needed and recalculates the price.
 * @param {number|string} id
 * @param {{roomTypeId: number, checkIn: string, checkOut: string, guests: number}} stay
 * @returns {Promise<Booking>} the changed booking
 * @throws {ApiError} e.g. when the new dates were just taken
 */
export function changeBooking(id, { roomTypeId, checkIn, checkOut, guests }) {
  return apiRequest(`/api/v1/bookings/${id}/`, {
    method: 'PATCH',
    body: { room_type: roomTypeId, check_in: checkIn, check_out: checkOut, num_guests: guests },
  })
}
