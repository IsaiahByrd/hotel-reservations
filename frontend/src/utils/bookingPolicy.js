/**
 * What a guest may do with a booking, mirroring the API's rules so the UI only offers what works.
 * The API still enforces them.
 * @module utils/bookingPolicy
 */
import { todayISO } from '@/utils/roomSearch'

/**
 * Whether a guest can still cancel or change a booking: unpaid ones until check-in day,
 * paid ones only while they'd still be refunded (before check-in day).
 * @param {import('@/api/bookings').Booking} booking
 * @returns {boolean}
 */
export function canChangeBooking({ status, check_in, refundable }) {
  if (status === 'pending') return check_in >= todayISO()
  return status === 'confirmed' && refundable
}
