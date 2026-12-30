from accounts.permissions import IsAdministrator, IsManager
from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from .models import Amenity, Room, RoomType, RoomTypeAmenity, RoomTypePrice


class RoomTypeSerializer(serializers.ModelSerializer):
    max_guests = serializers.IntegerField(min_value=1)
    base_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=0)

    class Meta:
        model = RoomType
        fields = ["id", "name", "description", "base_price", "max_guests"]

    def get_fields(self):
        # only allow managers/admins to see base price
        fields = super().get_fields()
        request = self.context.get("request")
        if request is None or not (
            IsManager().has_permission(request, self)
            or IsAdministrator().has_permission(request, self)
            or getattr(request.user, "is_staff", False)
        ):
            fields.pop("base_price")
        return fields


class RoomSerializer(serializers.ModelSerializer):
    room_number = serializers.CharField(
        max_length=10,
        validators=[UniqueValidator(Room.objects.all(), message="Another room already has this number.")],
    )
    room_type = serializers.PrimaryKeyRelatedField(read_only=True)
    room_type_id = serializers.PrimaryKeyRelatedField( # separate to accept a room_type id in POST requests
        queryset=RoomType.objects.all(),
        source='room_type',
        write_only=True
    )

    class Meta:
        model = Room
        fields = ["id", "room_number", "room_type", "room_type_id", "available"]


class RoomBatchSerializer(serializers.Serializer):
    """ Rooms to add on one floor; the service picks their numbers. """

    room_type_id = serializers.PrimaryKeyRelatedField(queryset=RoomType.objects.all(), source="room_type")
    floor = serializers.IntegerField(min_value=1, max_value=99)
    count = serializers.IntegerField(min_value=1, max_value=99)
    available = serializers.BooleanField(default=True)


class AmenitySerializer(serializers.ModelSerializer):
    class Meta:
        model = Amenity
        fields = ["id", "name", "description"]


class RoomTypeAmenitySerializer(serializers.ModelSerializer):
    room_type = serializers.PrimaryKeyRelatedField(read_only=True)
    room_type_id = serializers.PrimaryKeyRelatedField(
        queryset=RoomType.objects.all(),
        source="room_type",
        write_only=True,
    )

    amenity = serializers.PrimaryKeyRelatedField(read_only=True)
    amenity_id = serializers.PrimaryKeyRelatedField(
        queryset=Amenity.objects.all(),
        source="amenity",
        write_only=True,
    )

    class Meta:
        model = RoomTypeAmenity
        fields = ["id", "room_type", "room_type_id", "amenity", "amenity_id"]
        validators = []


class RoomTypePriceSerializer(serializers.ModelSerializer):
    room_type = serializers.PrimaryKeyRelatedField(read_only=True)
    room_type_id = serializers.PrimaryKeyRelatedField(
        queryset=RoomType.objects.all(),
        source="room_type",
        write_only=True,
    )

    price_per_night = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=0)

    class Meta:
        model = RoomTypePrice
        fields = [
            "id",
            "room_type",
            "room_type_id",
            "price_per_night",
            "start_date",
            "end_date",
            "created_at",
        ]
        read_only_fields = ["created_at"]

    def validate(self, attrs):
        start_date = attrs.get("start_date", getattr(self.instance, "start_date", None))
        end_date = attrs.get("end_date", getattr(self.instance, "end_date", None))
        if start_date is not None and end_date is not None and end_date <= start_date:
            raise serializers.ValidationError("End date must be after start date.")

        return attrs