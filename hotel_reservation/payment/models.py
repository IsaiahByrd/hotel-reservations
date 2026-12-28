from booking.models import Booking
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class StripeCustomer(models.Model):
    """ Represents a Stripe customer associated with a user. Each user can have only one Stripe customer. """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    customer_id = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                name="unique_stripe_customer_per_user",
                violation_error_message="A user can only have one Stripe customer."
            )
        ]


class PaymentMethod(models.Model):
    """ Represents a saved payment method for a user. Each payment method is associated with a Stripe customer. """
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    stripe_customer = models.ForeignKey(StripeCustomer, on_delete=models.CASCADE)
    stripe_payment_method_id = models.CharField(max_length=255, unique=True)
    card_brand = models.CharField(max_length=30, null=True)
    last_four = models.CharField(max_length=4, null=True)
    exp_month = models.SmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(12)], null=True)
    exp_year = models.SmallIntegerField(validators=[MinValueValidator(0), MaxValueValidator(99)], null=True)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)


class Payment(models.Model):
    """ Represents a payment attempt for a booking. Each payment is associated with a booking and a user. """
    class Status(models.TextChoices):
        # mostly taken from Stripe docs on payment intents
        REQUIRES_PAYMENT_METHOD = "requires_payment_method", "Requires payment method"
        REQUIRES_CONFIRMATION = "requires_confirmation", "Requires confirmation"
        REQUIRES_ACTION = "requires_action", "Requires action"
        PROCESSING = "processing", "Processing"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    # still keep payment history if a guest or booking is deleted
    guest = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    booking = models.ForeignKey(Booking, on_delete=models.SET_NULL, null=True)
    payment_method = models.ForeignKey(PaymentMethod, on_delete=models.SET_NULL, null=True)
    idempotency_key = models.CharField(max_length=255, unique=True)
    stripe_payment_intent_id = models.CharField(max_length=255, unique=True, null=True, blank=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.REQUIRES_PAYMENT_METHOD)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gte=0),
                name="payment_amount_non_negative",
                violation_error_message="Amount cannot be negative."
            )
        ]


class Refund(models.Model):
    class Status(models.TextChoices):
        PROCESSING = "processing", "Processing"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    payment = models.ForeignKey(Payment, on_delete=models.CASCADE)
    stripe_refund_id = models.CharField(max_length=255, unique=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    reason = models.CharField(max_length=200, null=True)
    status = models.CharField(max_length=20, choices=Status.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gte=0),
                name="refund_amount_non_negative",
                violation_error_message="Amount cannot be negative."
            )
        ]


class Receipt(models.Model):
    payment = models.ForeignKey(Payment, on_delete=models.CASCADE)
    receipt_id = models.CharField(max_length=255)
    receipt_url = models.TextField() # Stripe receipt url
    created_at = models.DateTimeField(auto_now_add=True)
