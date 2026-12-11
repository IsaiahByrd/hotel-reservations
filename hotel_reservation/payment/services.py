import stripe
from decimal import Decimal
from django.conf import settings
from django.db import transaction

from booking.models import Booking
from payment.models import Payment, Receipt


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


STATUS_MAP = {
    "requires_payment_method": Payment.Status.REQUIRES_PAYMENT_METHOD,
    "requires_confirmation": Payment.Status.REQUIRES_CONFIRMATION,
    "requires_action": Payment.Status.REQUIRES_ACTION,
    "processing": Payment.Status.PROCESSING,
    "succeeded": Payment.Status.SUCCEEDED,
    "canceled": Payment.Status.CANCELLED,
}


def configure_stripe() -> None:
    """ Configure Stripe and reject live-mode credentials. """

    secret_key = settings.STRIPE_SECRET_KEY
    if not secret_key:
        raise PaymentConfigurationError("Stripe payments are not configured.")
    if not secret_key.startswith("sk_test_"):
        raise PaymentConfigurationError("Only Stripe test-mode keys are accepted.")
    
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
                intent = stripe.PaymentIntent.retrieve(payment.stripe_payment_intent_id)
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
            intent = stripe.PaymentIntent.create(
                amount=int(amount * 100),
                currency=settings.STRIPE_CURRENCY,
                automatic_payment_methods={"enabled": True},
                metadata={"payment_id": str(payment.pk), "booking_id": str(booking.pk)},
                idempotency_key=scoped_key,
            )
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
    if status == Payment.Status.SUCCEEDED:
        charge = intent.get("latest_charge")
        if isinstance(charge, str):
            try:
                charge = stripe.Charge.retrieve(charge)
            except stripe.StripeError as exc:
                raise PaymentProviderError("Could not retrieve the Stripe receipt.") from exc
        if not charge:
            raise PaymentProviderError("Stripe did not provide a receipt for the successful payment.")
        receipt_id = charge.get("id")
        receipt_url = charge.get("receipt_url")
        if not receipt_id or not receipt_url:
            raise PaymentProviderError("Stripe did not provide a receipt for the successful payment.")
        receipt_data = (receipt_id, receipt_url)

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
        if receipt_data:
            Receipt.objects.get_or_create(
                payment=payment,
                receipt_id=receipt_data[0],
                defaults={"receipt_url": receipt_data[1]},
            )
