from django.db import IntegrityError, transaction
from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework import serializers

from .models import Amenity, Room, RoomType, RoomTypeAmenity, RoomTypePrice
from .serializers import (
    AmenitySerializer,
    RoomBatchSerializer,
    RoomSerializer,
    RoomTypeAmenitySerializer,
    RoomTypePriceSerializer,
    RoomTypeSerializer,
)

# ======================== ROOMS ========================

def list_rooms(
        available: bool | None = None, 
        room_num: str | None = None, 
        guest: bool = True, 
        context: dict | None = None
    ):
    rooms = Room.objects.order_by("id")

    if guest:
        rooms = rooms.filter(available=True)
        return RoomSerializer(rooms, many=True, context=context).data # display only open rooms for guests

    if available is True or available is False: # explicitly covers True or False but not None
        rooms = rooms.filter(available=available)

    if room_num:
        rooms = rooms.filter(room_number=room_num)

    return RoomSerializer(rooms, many=True, context=context).data


def get_room(room_id: int, guest: bool = False, context: dict | None = None):
    room = get_object_or_404(Room, pk=room_id)
    if guest and not room.available:
        raise Http404 # hide rooms that are not available from guests

    return RoomSerializer(room, context=context).data


@transaction.atomic
def create_room(data, context: dict | None = None):
    serializer = RoomSerializer(data=data, context=context)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return serializer.data


@transaction.atomic
def update_room(room_id: int, data, partial=False, context=None):
    room = get_object_or_404(Room, pk=room_id)
    # partial for PATCH if not all fields are present
    serializer = RoomSerializer(room, data=data, partial=partial, context=context)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return serializer.data


def delete_room(room_id: int):
    room = get_object_or_404(Room, pk=room_id)
    room.delete()


def _free_room_numbers(floor: int):
    """ Floor 2's numbers run 201-299; returns the ones no room has yet, lowest first. """
    numbers = [str(floor * 100 + n) for n in range(1, 100)]
    taken = set(Room.objects.filter(room_number__in=numbers).values_list("room_number", flat=True))
    return [number for number in numbers if number not in taken]


def add_rooms(data, context: dict | None = None):
    """ Adds rooms on a floor using its lowest free numbers, so deleted numbers are reused. """
    serializer = RoomBatchSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    floor = serializer.validated_data["floor"]
    count = serializer.validated_data["count"]

    free_numbers = _free_room_numbers(floor)
    if len(free_numbers) < count:
        raise serializers.ValidationError(
            {"count": [f"Floor {floor} only has {len(free_numbers)} free room numbers."]}
        )

    try:
        with transaction.atomic():
            rooms = Room.objects.bulk_create(
                Room(
                    room_type=serializer.validated_data["room_type"],
                    room_number=number,
                    available=serializer.validated_data["available"],
                )
                for number in free_numbers[:count]
            )
    except IntegrityError as exc:
        # someone else took one of these numbers since we looked
        raise serializers.ValidationError(
            {"detail": ["Another room was just added on this floor. Please try again."]}
        ) from exc
    return RoomSerializer(rooms, many=True, context=context).data

# ======================== ROOM TYPES ========================

def list_room_types(context=None):
    return RoomTypeSerializer(
        RoomType.objects.order_by("id"),
        many=True,
        context=context,
    ).data


def get_room_type(room_type_id: int, context=None):
    room_type = get_object_or_404(RoomType, pk=room_type_id)
    return RoomTypeSerializer(room_type, context=context).data


@transaction.atomic
def create_room_type(data, context=None):
    serializer = RoomTypeSerializer(data=data, context=context)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return serializer.data


@transaction.atomic
def update_room_type(room_type_id: int, data, partial=False, context=None):
    room_type = get_object_or_404(RoomType, pk=room_type_id)
    serializer = RoomTypeSerializer(room_type, data=data, partial=partial, context=context)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return serializer.data


def delete_room_type(room_type_id: int):
    room_type = get_object_or_404(RoomType, pk=room_type_id)
    room_type.delete()

# ======================== AMENITIES ========================

def list_amenities():
    return AmenitySerializer(Amenity.objects.order_by("id"), many=True).data


def get_amenity(amenity_id: int):
    amenity = get_object_or_404(Amenity, pk=amenity_id)
    return AmenitySerializer(amenity).data


@transaction.atomic
def create_amenity(data):
    serializer = AmenitySerializer(data=data)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return serializer.data


@transaction.atomic
def update_amenity(amenity_id: int, data, partial=False):
    amenity = get_object_or_404(Amenity, pk=amenity_id)
    serializer = AmenitySerializer(amenity, data=data, partial=partial)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return serializer.data


def delete_amenity(amenity_id: int):
    amenity = get_object_or_404(Amenity, pk=amenity_id)
    amenity.delete()

# ======================== ROOM TYPE AMENITIES ========================

def _validate_room_type_amenity_is_unique(room_type, amenity, exclude_id=None):
    assignments = RoomTypeAmenity.objects.filter(
        room_type=room_type,
        amenity=amenity,
    )

    if exclude_id is not None:
        assignments = assignments.exclude(pk=exclude_id) # find duplicates so exclude the set passed in
    if assignments.exists():
        raise serializers.ValidationError("This amenity is already assigned to this room type.")


def list_room_type_amenities():
    return RoomTypeAmenitySerializer(
        RoomTypeAmenity.objects.order_by("id"),
        many=True,
    ).data


def get_room_type_amenity(assignment_id: int):
    assignment = get_object_or_404(RoomTypeAmenity, pk=assignment_id)
    return RoomTypeAmenitySerializer(assignment).data

@transaction.atomic
def create_room_type_amenity(data):
    serializer = RoomTypeAmenitySerializer(data=data)
    serializer.is_valid(raise_exception=True)

    # extract the model instances to validate against
    room_type = serializer.validated_data["room_type"]
    amenity = serializer.validated_data["amenity"]
    _validate_room_type_amenity_is_unique(room_type, amenity)

    serializer.save()
    return serializer.data


@transaction.atomic
def update_room_type_amenity(assignment_id: int, data, partial=False):
    assignment = get_object_or_404(RoomTypeAmenity, pk=assignment_id)
    serializer = RoomTypeAmenitySerializer(assignment, data=data, partial=partial)
    serializer.is_valid(raise_exception=True)

    room_type = serializer.validated_data.get("room_type", assignment.room_type)
    amenity = serializer.validated_data.get("amenity", assignment.amenity)
    _validate_room_type_amenity_is_unique(room_type, amenity, assignment.pk)

    serializer.save()
    return serializer.data


def delete_room_type_amenity(assignment_id: int):
    assignment = get_object_or_404(RoomTypeAmenity, pk=assignment_id)
    assignment.delete()

# ======================== ROOM TYPE PRICES ========================

def _validate_room_type_price_period(room_type, start_date, end_date, exclude_id=None):
    overlapping_prices = RoomTypePrice.objects.filter(
        room_type=room_type,
        start_date__lt=end_date,
        end_date__gt=start_date,
    )

    if exclude_id is not None:
        overlapping_prices = overlapping_prices.exclude(pk=exclude_id)  # find duplicates so exclude the set passed in
    if overlapping_prices.exists():
        raise serializers.ValidationError("This price period overlaps another period for this room type.")


def list_room_type_prices():
    return RoomTypePriceSerializer(
        RoomTypePrice.objects.order_by("id"),
        many=True,
    ).data


def get_room_type_price(price_id: int):
    price = get_object_or_404(RoomTypePrice, pk=price_id)
    return RoomTypePriceSerializer(price).data


@transaction.atomic
def create_room_type_price(data):
    serializer = RoomTypePriceSerializer(data=data)
    serializer.is_valid(raise_exception=True)

    room_type = serializer.validated_data["room_type"]
    start_date = serializer.validated_data["start_date"]
    end_date = serializer.validated_data["end_date"]
    _validate_room_type_price_period(room_type, start_date, end_date)

    serializer.save()
    return serializer.data


@transaction.atomic
def update_room_type_price(price_id: int, data, partial=False):
    price = get_object_or_404(RoomTypePrice, pk=price_id)
    serializer = RoomTypePriceSerializer(price, data=data, partial=partial)
    serializer.is_valid(raise_exception=True)

    room_type = serializer.validated_data.get("room_type", price.room_type)
    start_date = serializer.validated_data.get("start_date", price.start_date)
    end_date = serializer.validated_data.get("end_date", price.end_date)
    _validate_room_type_price_period(room_type, start_date, end_date, exclude_id=price.pk)

    serializer.save()
    return serializer.data


def delete_room_type_price(price_id: int):
    price = get_object_or_404(RoomTypePrice, pk=price_id)
    price.delete()
