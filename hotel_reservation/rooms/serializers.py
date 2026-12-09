from rest_framework import serializers

from .models import Room, RoomType


class RoomTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = RoomType
        fields = ["id", "name", "description", "base_price", "max_guests"]


class RoomSerializer(serializers.ModelSerializer):
    room_type = RoomTypeSerializer(read_only=True)

    room_type_id = serializers.PrimaryKeyRelatedField( # separate to accept a room_type id in POST requests
        queryset=RoomType.objects.all(),
        source='room_type',
        write_only=True
    )

    class Meta:
        model = Room
        fields = ["id", "room_number", "room_type", "room_type_id", "available"]