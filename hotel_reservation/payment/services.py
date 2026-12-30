import logging
from decimal import Decimal

import stripe
from booking.models import Booking
from django.conf import settings
from django.db import transaction
from django.db.models import F, Q, Sum

from payment.models import Payment, PaymentMethod, Receipt, Refund, StripeCustomer


class PaymentError(Exception):
    """ Base error for payment business or provider failures. """


class PaymentConfigurationError(PaymentError):
    """ Stripe is not configured for test-mode payments. """


class PaymentProviderError(PaymentError):
    """ Stripe could not complete a payment operation. """


class BookingAlreadyPaid(PaymentError):
    """ The booking already has a successful payment. """


class PaymentRequestConflict(PaymentError):
    """ An idempotency key was reused for a different booking. """


logger = logging.getLogger(__name__)

# Stripe amounts for these currencies have no minor unit, so amount * 100 would overcharge
ZERO_DECIMAL_CURRENCIES = {
    "bif", "clp", "djf", "gnf", "jpy", "kmf", "krw", "mga", "pyg", "rwf", "ugx", "vnd", "vuv", "xaf", "xof", "xpf",
}

STATUS_MAP = {
    "requires_payment_method": Payment.Status.REQUIRES_PAYMENT_METHOD,
    "requires_confirmation": Payment.Status.REQUIRES_CONFIRMATION,
    "requires_action": Payment.Status.REQUIRES_ACTION,
    "processing": Payment.Status.PROCESSING,
    "succeeded": Payment.Status.SUCCEEDED,
    "canceled": Payment.Status.CANCELLED,
}

REFUND_STATUS_MAP = {
    "pending": Refund.Status.PROCESSING,
    "requires_action": Refund.Status.PROCESSING,
    "succeeded": Refund.Status.SUCCEEDED,
    "failed": Refund.Status.FAILED,
    "canceled": Refund.Status.CANCELLED,
}


def configure_stripe() -> None:
    """ Configure Stripe and reject live-mode credentials. """

    secret_key = settings.STRIPE_SECRET_KEY
    if not secret_key:
        raise PaymentConfigurationError("Stripe payments are not configured.")
    if not secret_key.startswith("sk_test_"):
        raise PaymentConfigurationError("Only Stripe test-mode keys are accepted.")
    if settings.STRIPE_CURRENCY.lower() in ZERO_DECIMAL_CURRENCIES:
        raise PaymentConfigurationError(
            f"Zero-decimal currency {settings.STRIPE_CURRENCY} is not supported; amounts are sent in cents."
        )
    
    stripe.api_key = secret_key


def _payment_intent_status(intent) -> str:
    """ Translate a Stripe PaymentIntent status to a local payment status. """

    status = STATUS_MAP.get(intent.get("status"))
    if status is None:
        raise PaymentProviderError("Stripe returned an unsupported payment status.")
    
    return status


def _payment_response(payment: Payment, intent) -> dict:
    """ Build the client response without exposing card or customer data. """

    client_secret = intent.get("client_secret")
    if not client_secret:
        raise PaymentProviderError("Stripe did not return a client secret.")
    
    return {
        "payment_id": payment.pk,
        "payment_intent_id": payment.stripe_payment_intent_id,
        "client_secret": client_secret,
        "amount": str(payment.amount),
        "currency": settings.STRIPE_CURRENCY,
        "status": payment.status,
    }


def create_payment_intent(*, user, booking_id: int, idempotency_key: str) -> dict:
    """ Create or reuse one Stripe PaymentIntent for a user's pending booking. """

    configure_stripe()
    scoped_key = f"user-{user.pk}:{idempotency_key}"
    provider_error = None

    with transaction.atomic():
        booking = Booking.objects.select_for_update().get(pk=booking_id, guest=user)

        if booking.status != Booking.Status.PENDING:
            raise BookingAlreadyPaid("Only pending bookings can be paid.")

        payment = Payment.objects.select_for_update().filter(idempotency_key=scoped_key).first()
        if payment and payment.booking_id != booking.pk:
            raise PaymentRequestConflict("This idempotency key was used for another booking.")

        if not payment:
            payment = Payment.objects.select_for_update().filter(
                booking=booking,
                stripe_payment_intent_id__isnull=False,
            ).exclude(status=Payment.Status.CANCELLED).order_by("-created_at").first()

        if payment and payment.stripe_payment_intent_id:
            if payment.status == Payment.Status.SUCCEEDED:
                raise BookingAlreadyPaid("This booking has already been paid.")
            
            try:
                intent = stripe.PaymentIntent.retrieve(payment.stripe_payment_intent_id).to_dict()
            except stripe.StripeError as exc:
                raise PaymentProviderError("Could not retrieve the existing Stripe payment.") from exc
            
            payment.status = _payment_intent_status(intent)
            payment.save(update_fields=["status"])
            return _payment_response(payment, intent)

        if not payment:
            payment = Payment.objects.create(
                guest=user,
                booking=booking,
                idempotency_key=scoped_key,
                amount=Decimal(booking.total_price),
                status=Payment.Status.REQUIRES_PAYMENT_METHOD,
            )

        amount = payment.amount
        payment.status = Payment.Status.REQUIRES_PAYMENT_METHOD
        payment.save(update_fields=["status"])

        try:
            customer = get_or_create_stripe_customer(user)
            intent = stripe.PaymentIntent.create(
                amount=int(amount * 100),
                currency=settings.STRIPE_CURRENCY,
                customer=customer.customer_id,
                # saves the card or wallet to the customer so guests can manage it later
                setup_future_usage="on_session",
                automatic_payment_methods={"enabled": True},
                metadata={"payment_id": str(payment.pk), "booking_id": str(booking.pk)},
                idempotency_key=scoped_key,
            ).to_dict()
        except stripe.StripeError as exc:
            payment.status = Payment.Status.FAILED
            payment.save(update_fields=["status"])
            provider_error = exc
        else:
            if not intent.get("id") or not intent.get("client_secret"):
                payment.status = Payment.Status.FAILED
                payment.save(update_fields=["status"])
                provider_error = PaymentProviderError("Stripe returned an incomplete payment intent.")
            else:
                payment.stripe_payment_intent_id = intent.get("id")
                payment.status = _payment_intent_status(intent)
                payment.save(update_fields=["stripe_payment_intent_id", "status"])

    if provider_error:
        if isinstance(provider_error, PaymentProviderError):
            raise provider_error
        raise PaymentProviderError("Stripe could not create the payment. Please try again.") from provider_error
    
    return _payment_response(payment, intent)


def process_payment_intent(intent, *, failed: bool = False) -> None:
    """ Persist a verified Stripe PaymentIntent update and confirm a paid booking. """
    
    intent_id = intent.get("id")
    status = Payment.Status.FAILED if failed else STATUS_MAP.get(intent.get("status"))
    if not intent_id or not status:
        return

    receipt_data = None
    method_data = None
    if status == Payment.Status.SUCCEEDED:
        charge = intent.get("latest_charge")
        if isinstance(charge, str):
            try:
                charge = stripe.Charge.retrieve(charge).to_dict()
            except stripe.StripeError as exc:
                raise PaymentProviderError("Could not retrieve the Stripe receipt.") from exc
        if not charge:
            raise PaymentProviderError("Stripe did not provide a receipt for the successful payment.")
        receipt_id = charge.get("id")
        receipt_url = charge.get("receipt_url")
        if not receipt_id or not receipt_url:
            raise PaymentProviderError("Stripe did not provide a receipt for the successful payment.")
        receipt_data = (receipt_id, receipt_url)
        method_data = _payment_method_details(charge, intent.get("customer"))

    refund_needed = False
    with transaction.atomic():
        payment = Payment.objects.select_for_update().filter(
            stripe_payment_intent_id=intent_id
        ).first()
        if not payment:
            return
        if (
            payment.status in (Payment.Status.SUCCEEDED, Payment.Status.CANCELLED)
            and payment.status != status
        ):
            return
        payment.status = status
        payment.save(update_fields=["status"])
        if status == Payment.Status.SUCCEEDED and payment.booking_id:
            booking = Booking.objects.select_for_update().get(pk=payment.booking_id)
            if booking.status == Booking.Status.PENDING:
                booking.status = Booking.Status.CONFIRMED
                booking.save(update_fields=["status", "updated_at"])
            # the hold expired or the guest cancelled while the payment was in flight,
            # or another PaymentIntent already paid this booking (a double charge)
            paid_by_other_payment = Payment.objects.filter(
                booking_id=booking.pk, status=Payment.Status.SUCCEEDED
            ).exclude(pk=payment.pk).exists()
            # paid before the cancellation: cancel_booking already decided on the refund, so a
            # repeated webhook must not refund a late administrator cancellation
            paid_before_cancelling = Receipt.objects.filter(
                payment=payment, created_at__lt=F("payment__booking__cancelled_at")
            ).exists()
            paid_after_cancelling = booking.status == Booking.Status.CANCELLED and not paid_before_cancelling
            refund_needed = paid_after_cancelling or paid_by_other_payment
        if receipt_data:
            Receipt.objects.get_or_create(
                payment=payment,
                receipt_id=receipt_data[0],
                defaults={"receipt_url": receipt_data[1]},
            )
        if method_data:
            _save_payment_method(payment, method_data)

    # call Stripe outside the row locks
    if refund_needed:
        refund_payment(payment)


def _payment_method_details(charge, customer_id) -> dict | None:
    """ Pull the display-only card fields off a charge; card numbers never reach us. """

    payment_method_id = charge.get("payment_method")
    if not payment_method_id or not customer_id:
        return None

    details = charge.get("payment_method_details") or {}
    card = details.get("card") or {}
    exp_year = card.get("exp_year")
    return {
        "customer_id": customer_id,
        "stripe_payment_method_id": payment_method_id,
        "card_brand": card.get("brand") or details.get("type"),
        "last_four": card.get("last4"),
        "exp_month": card.get("exp_month"),
        # the model stores two-digit years
        "exp_year": exp_year % 100 if exp_year else None,
    }


def _save_payment_method(payment: Payment, method_data: dict) -> None:
    """ Store the payment method used for a payment and link it to the payment. """

    stripe_customer = StripeCustomer.objects.filter(
        customer_id=method_data["customer_id"], user=payment.guest
    ).first()
    if not stripe_customer:
        return

    method, _ = PaymentMethod.objects.update_or_create(
        stripe_payment_method_id=method_data["stripe_payment_method_id"],
        defaults={
            "user": payment.guest,
            "stripe_customer": stripe_customer,
            "card_brand": method_data["card_brand"],
            "last_four": method_data["last_four"],
            "exp_month": method_data["exp_month"],
            "exp_year": method_data["exp_year"],
        },
    )
    payment.payment_method = method
    payment.save(update_fields=["payment_method"])


def get_or_create_stripe_customer(user) -> StripeCustomer:
    """ Return the user's Stripe customer, creating it on first payment; raises stripe.StripeError. """

    existing = StripeCustomer.objects.filter(user=user).order_by("created_at").first()
    if existing:
        return existing

    customer = stripe.Customer.create(
        email=user.email,
        metadata={"user_id": str(user.pk)},
        idempotency_key=f"customer-user-{user.pk}",
    )
    # a concurrent request may have saved the same customer first; the unique constraint keeps one row
    stripe_customer, _ = StripeCustomer.objects.get_or_create(
        user=user, defaults={"customer_id": customer["id"]}
    )
    return stripe_customer


def detach_payment_method(*, user, payment_method_id: int) -> None:
    """ Remove a saved payment method from Stripe and from the user's account. """

    method = PaymentMethod.objects.get(pk=payment_method_id, user=user)
    configure_stripe()
    try:
        stripe.PaymentMethod.detach(method.stripe_payment_method_id)
    except stripe.InvalidRequestError as exc:
        # already detached or deleted on Stripe, so only the local row is left to remove
        logger.warning("Payment method %s was not attached on Stripe: %s", method.pk, exc)
    except stripe.StripeError as exc:
        raise PaymentProviderError(
            f"Stripe could not remove payment method {method.pk}."
        ) from exc
    method.delete()


def _refund_status(refund) -> str:
    """ Translate a Stripe Refund status to a local refund status. """

    status = REFUND_STATUS_MAP.get(refund.get("status"))
    if status is None:
        raise PaymentProviderError(f"Stripe returned an unsupported refund status: {refund.get('status')}.")

    return status


def refund_payment(payment: Payment) -> Refund:
    """ Fully refund a succeeded payment, at most once per payment. """

    existing = Refund.objects.filter(payment=payment).exclude(
        status__in=[Refund.Status.FAILED, Refund.Status.CANCELLED]
    ).first()
    if existing:
        return existing

    configure_stripe()
    # a new key per retry, so a failed refund isn't replayed from Stripe's idempotency cache
    earlier_attempts = Refund.objects.filter(payment=payment).count()
    try:
        refund = stripe.Refund.create(
            payment_intent=payment.stripe_payment_intent_id,
            metadata={"payment_id": str(payment.pk)},
            idempotency_key=f"refund-payment-{payment.pk}-{earlier_attempts}",
        ).to_dict()
    except stripe.StripeError as exc:
        raise PaymentProviderError(f"Stripe could not refund payment {payment.pk}.") from exc

    if not refund.get("id"):
        raise PaymentProviderError(f"Stripe returned an incomplete refund for payment {payment.pk}.")

    # a replayed idempotency key returns the same refund, so don't insert it twice
    local_refund, _ = Refund.objects.get_or_create(
        stripe_refund_id=refund.get("id"),
        defaults={
            "payment": payment,
            "amount": payment.amount,
            "status": _refund_status(refund),
        },
    )
    if local_refund.status in (Refund.Status.FAILED, Refund.Status.CANCELLED):
        raise PaymentProviderError(
            f"Stripe refund {local_refund.stripe_refund_id} for payment {payment.pk} did not go through."
        )
    return local_refund


def refund_booking_payment(booking: Booking) -> list[Refund]:
    """ Refund every succeeded payment of a booking, or cancel its unpaid PaymentIntents so they can't be charged later. """

    payments = Payment.objects.filter(booking=booking, stripe_payment_intent_id__isnull=False)
    paid_payments = list(payments.filter(status=Payment.Status.SUCCEEDED))
    if paid_payments:
        return [refund_payment(paid) for paid in paid_payments]

    # failed intents stay open on Stripe and could still be retried, so cancel those too
    open_payments = list(payments.exclude(status=Payment.Status.CANCELLED))
    if open_payments:
        configure_stripe()
    for payment in open_payments:
        try:
            stripe.PaymentIntent.cancel(payment.stripe_payment_intent_id)
        except stripe.StripeError as exc:
            raise PaymentProviderError(
                f"Stripe could not cancel the open payment {payment.pk}."
            ) from exc
        payment.status = Payment.Status.CANCELLED
        payment.save(update_fields=["status"])

    return []


def sync_booking_payments(booking: Booking) -> None:
    """ Pull the live status of a booking's open PaymentIntents from Stripe, in case a webhook was missed. """

    open_payments = list(
        Payment.objects.filter(booking=booking, stripe_payment_intent_id__isnull=False)
        .exclude(status__in=[Payment.Status.SUCCEEDED, Payment.Status.CANCELLED])
    )
    if open_payments:
        configure_stripe()
    for payment in open_payments:
        try:
            intent = stripe.PaymentIntent.retrieve(payment.stripe_payment_intent_id).to_dict()
        except stripe.StripeError as exc:
            raise PaymentProviderError(
                f"Could not check the Stripe status of payment {payment.pk}."
            ) from exc
        process_payment_intent(intent)


def process_refund(refund) -> None:
    """ Persist a verified Stripe Refund status update. """

    status = REFUND_STATUS_MAP.get(refund.get("status"))
    if not refund.get("id") or not status:
        return
    # shortcut: refunds made outside this API (e.g. the Dashboard) have no local row and are ignored
    Refund.objects.filter(stripe_refund_id=refund.get("id")).update(status=status)


def list_transactions(*, status=None, date_from=None, date_to=None):
    """ Every payment, newest first, with its guest, card, receipt and amount refunded so far.

    Args:
        status: only payments with this ``Payment.Status``.
        date_from: only payments started on or after this date.
        date_to: only payments started on or before this date.
    """
    payments = (
        Payment.objects.select_related("guest", "payment_method")
        .prefetch_related("receipt_set")
        .annotate(refunded=Sum(
            "refund__amount",
            filter=Q(refund__status=Refund.Status.SUCCEEDED),
            default=Decimal(0),
        ))
        .order_by("-created_at", "-id")
    )
    if status:
        payments = payments.filter(status=status)
    if date_from:
        payments = payments.filter(created_at__date__gte=date_from)
    if date_to:
        payments = payments.filter(created_at__date__lte=date_to)
    return payments
