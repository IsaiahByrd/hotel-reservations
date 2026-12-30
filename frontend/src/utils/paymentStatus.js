/**
 * How payment statuses are shown.
 * @module utils/paymentStatus
 */

/** Each Stripe PaymentIntent status's label and daisyUI badge class, in the order filters list them. */
export const PAYMENT_STATUSES = Object.freeze({
  succeeded: { label: 'Succeeded', badge: 'badge-success' },
  failed: { label: 'Failed', badge: 'badge-error' },
  processing: { label: 'Processing', badge: 'badge-info' },
  requires_action: { label: 'Needs action', badge: 'badge-warning' },
  requires_payment_method: { label: 'Not paid yet', badge: 'badge-ghost' },
  requires_confirmation: { label: 'Not confirmed', badge: 'badge-ghost' },
  cancelled: { label: 'Cancelled', badge: 'badge-neutral' },
})
