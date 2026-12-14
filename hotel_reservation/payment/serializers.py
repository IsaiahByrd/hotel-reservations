from rest_framework import serializers

from .models import PaymentMethod


class CreatePaymentIntentSerializer(serializers.Serializer):
    """ Validate the booking to pay for; amounts are always calculated server-side. """

    booking_id = serializers.IntegerField(min_value=1)


class PaymentMethodSerializer(serializers.ModelSerializer):
    """ Display-only fields of a saved payment method; Stripe IDs stay server-side. """

    class Meta:
        model = PaymentMethod
        fields = ["id", "card_brand", "last_four", "exp_month", "exp_year", "is_default", "created_at"]
