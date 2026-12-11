from rest_framework import serializers

from booking import services
from booking.models import Booking


class BookingSerializer(serializers.ModelSerializer):
    """ Room, price and status are set by the server. """

    class Meta:
        model = Booking
        fields = ["id", "guest", "room", "room_type", "check_in", "check_out", "num_guests",
                  "total_price", "status", "created_at", "updated_at", "cancelled_at"]
        read_only_fields = ["guest", "room", "total_price", "status",
                            "created_at", "updated_at", "cancelled_at"]
        validators = []

    def create(self, validated_data):
        """ Create the booking through the booking service. """
        try:
            return services.create_booking(
                guest=validated_data["guest"],
                room_type=validated_data["room_type"],
                check_in=validated_data["check_in"],
                check_out=validated_data["check_out"],
                num_guests=validated_data["num_guests"],
            )
        except services.BookingError as exc:
            raise serializers.ValidationError({"detail": str(exc)}) from exc

    def update(self, instance, validated_data):
        """ Booking changes are not supported yet. """
        raise NotImplementedError("Booking changes are not supported yet.")
