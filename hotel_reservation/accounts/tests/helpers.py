from datetime import date
from decimal import Decimal

from booking.models import Booking
from rooms.models import Room, RoomType


def build_registration_payload(**overrides):
    """ returns valid registration data, with any fields replaced by overrides """
    return {
        "username": "jdoe",
        "email": "jdoe@example.com",
        "first_name": "Jane",
        "last_name": "Doe",
        "password": "Tr1cky-Harbor-Lantern",
        **overrides,
    }


def create_booking_for(guest):
    """ creates a room type, room and booking for the guest, so deleting them is blocked by PROTECT """
    room_type = RoomType.objects.create(
        name="Standard", description="", max_guests=2, base_price=Decimal("100.00")
    )
    room = Room.objects.create(room_type=room_type, room_number="101", available=True)
    return Booking.objects.create(
        guest=guest, room=room, room_type=room_type,
        check_in=date(2027, 1, 1), check_out=date(2027, 1, 3),
        num_guests=1, total_price=Decimal("200.00"),
    )
