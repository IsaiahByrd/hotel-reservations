from django.conf import settings
from rest_framework import serializers

from .models import Payment, PaymentMethod


class CreatePaymentIntentSerializer(serializers.Serializer):
    """ Validate the booking to pay for; amounts are always calculated server-side. """

    booking_id = serializers.IntegerField(min_value=1)


class PaymentMethodSerializer(serializers.ModelSerializer):
    """ Display-only fields of a saved payment method; Stripe IDs stay server-side. """

    class Meta:
        model = PaymentMethod
        fields = ["id", "card_brand", "last_four", "exp_month", "exp_year", "is_default", "created_at"]


class TransactionFilterSerializer(serializers.Serializer):
    """ Optional filters for the transaction history; dates match the day a payment started. """

    status = serializers.ChoiceField(choices=Payment.Status.choices, required=False)
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)

    def validate(self, attrs):
        if "date_from" in attrs and "date_to" in attrs and attrs["date_to"] < attrs["date_from"]:
            raise serializers.ValidationError({"detail": "End date cannot be before start date."})
        return attrs


class TransactionSerializer(serializers.ModelSerializer):
    """ One payment in the administrators' transaction history. Card fields are display-only. """

    # guest, booking and card are kept as null when deleted, so the history survives
    guest_username = serializers.CharField(source="guest.username", read_only=True, allow_null=True)
    guest_name = serializers.CharField(source="guest.get_full_name", read_only=True, allow_null=True)
    card_brand = serializers.CharField(source="payment_method.card_brand", read_only=True, allow_null=True)
    last_four = serializers.CharField(source="payment_method.last_four", read_only=True, allow_null=True)
    currency = serializers.SerializerMethodField()
    # annotated by services.list_transactions
    refunded = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    receipt_url = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = ["id", "created_at", "booking", "guest_username", "guest_name", "amount", "currency",
                  "status", "refunded", "card_brand", "last_four", "receipt_url", "stripe_payment_intent_id"]
        read_only_fields = fields

    def get_currency(self, payment) -> str:
        return settings.STRIPE_CURRENCY.upper()

    def get_receipt_url(self, payment) -> str | None:
        """ Stripe's receipt page; uses the prefetched receipts. """
        receipts = payment.receipt_set.all()
        return receipts[0].receipt_url if receipts else None
