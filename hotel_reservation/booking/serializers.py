from rest_framework import serializers
from rooms.models import RoomType

from booking import services
from booking.models import Booking


class BookingSerializer(serializers.ModelSerializer):
    """ Room, price and status are set by the server. """

    refundable = serializers.SerializerMethodField()
    # names for the administrators' bookings table, so it needs no extra requests
    guest_username = serializers.CharField(source="guest.username", read_only=True)
    guest_name = serializers.CharField(source="guest.get_full_name", read_only=True)
    room_number = serializers.CharField(source="room.room_number", read_only=True)
    room_type_name = serializers.CharField(source="room_type.name", read_only=True)

    class Meta:
        model = Booking
        fields = ["id", "guest", "guest_username", "guest_name", "room", "room_number",
                  "room_type", "room_type_name", "check_in", "check_out", "num_guests",
                  "total_price", "status", "refundable", "created_at", "updated_at", "cancelled_at"]
        read_only_fields = ["guest", "room", "total_price", "status",
                            "created_at", "updated_at", "cancelled_at"]
        validators = []

    def get_refundable(self, booking) -> bool:
        """ Whether cancelling now would give a refund. """
        return services.is_refundable(booking)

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
        """ Change the booking through the booking service. """
        try:
            return services.modify_booking(instance, **validated_data)
        except services.BookingError as exc:
            raise serializers.ValidationError({"detail": str(exc)}) from exc


class BookingListFilterSerializer(serializers.Serializer):
    """ Optional filters and sorting for the bookings list. """

    SORT_FIELDS = ["check_in", "-check_in", "total_price", "-total_price", "created_at", "-created_at"]

    when = serializers.ChoiceField(choices=["upcoming", "past"], required=False)
    search = serializers.CharField(required=False)
    room_number = serializers.CharField(required=False)
    status = serializers.ChoiceField(choices=Booking.Status.choices, required=False)
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    sort = serializers.ChoiceField(choices=SORT_FIELDS, required=False)

    def validate(self, attrs):
        if "date_from" in attrs and "date_to" in attrs and attrs["date_to"] < attrs["date_from"]:
            raise serializers.ValidationError({"detail": "End date cannot be before start date."})
        return attrs


class AvailabilitySearchSerializer(serializers.Serializer):
    """ Dates and guest count for a room search, plus the booking being changed, if any. """

    check_in = serializers.DateField()
    check_out = serializers.DateField()
    num_guests = serializers.IntegerField(min_value=1)
    booking = serializers.IntegerField(required=False, help_text="Booking being changed; its own room counts as free.")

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
