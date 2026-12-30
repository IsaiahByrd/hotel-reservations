/**
 * How booking statuses are shown.
 * @module utils/bookingStatus
 */

/** Each status's label and daisyUI badge class, in the order filters list them. */
export const BOOKING_STATUSES = Object.freeze({
  pending: { label: 'Awaiting payment', badge: 'badge-warning' },
  confirmed: { label: 'Confirmed', badge: 'badge-success' },
  cancelled: { label: 'Cancelled', badge: 'badge-neutral' },
})
