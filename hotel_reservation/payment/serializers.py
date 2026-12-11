from rest_framework import serializers


class CreatePaymentIntentSerializer(serializers.Serializer):
    """ Validate the booking to pay for; amounts are always calculated server-side. """

    booking_id = serializers.IntegerField(min_value=1)
