from rest_framework import serializers

from booking import services
from booking.models import Booking
from rooms.models import RoomType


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


class BookingListFilterSerializer(serializers.Serializer):
    """ Optional filter for the bookings list. """

    when = serializers.ChoiceField(choices=["upcoming", "past"], required=False)


class AvailabilitySearchSerializer(serializers.Serializer):
    """ Dates and guest count for a room search. """

    check_in = serializers.DateField()
    check_out = serializers.DateField()
    num_guests = serializers.IntegerField(min_value=1)

    def validate(self, attrs):
        if attrs["check_out"] <= attrs["check_in"]:
            raise serializers.ValidationError({"detail": "Check-out date must be after check-in date."})
        return attrs


class AvailableRoomTypeSerializer(serializers.ModelSerializer):
    """ A room type with the total price for the searched stay. """

    total_price = serializers.SerializerMethodField()

    class Meta:
        model = RoomType
        fields = ["id", "name", "description", "base_price", "max_guests", "total_price"]

    def get_total_price(self, room_type):
        price = services.calculate_price(room_type, self.context["check_in"], self.context["check_out"])
        return f"{price:.2f}"
