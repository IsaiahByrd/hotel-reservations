---
paths:
  - "hotel_reservation/booking/**/*.py"
  - "hotel_reservation/payment/**/*.py"
---

# Booking and payment safeguards

Keep these behaviors through every edit and merge. A merge once dropped the row lock and `by_admin` from `cancel_booking`.

## Locking

- Before changing a booking's or payment's state, fetch it again with `select_for_update()` inside `transaction.atomic()`. The instance passed in may be out of date.
- `save_in_free_room` locks the room so simultaneous bookings take turns.
- `save_in_free_room` finds the `exclude_overlapping_bookings` constraint by name in the database error. Renaming the constraint breaks the retry with another room.

## Cancellation and refunds

- Guests can't cancel a paid booking on or after check-in day. Administrators can (`by_admin=True`), but without a refund.
- `cancel_booking` raises `PaymentError` after its transaction commits. Raising it inside would roll back the record of the failed refund, and the retry would reuse the old idempotency key.

## Stripe

- Every Stripe create call passes an `idempotency_key`. A refund retry needs a new key, or Stripe replays the earlier failure.
- The webhook verifies Stripe's signature before reading the event.
- Stripe can deliver the same event more than once. A repeat must not refund or confirm anything again.
- `configure_stripe()` accepts only `sk_test_` keys. Don't loosen this.
- Never log or return card details or customer data beyond the display fields in `PaymentMethodSerializer`.
- Tests mock every Stripe call; none use the network.
