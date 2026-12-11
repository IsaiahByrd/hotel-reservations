from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from booking import services
from booking.models import Booking
from booking.serializers import BookingSerializer
from rest_framework.exceptions import ValidationError
from rooms.models import Room, RoomType


def days_from_now(n):
    return timezone.localdate() + timedelta(days=n)


class BookingTestData(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.guest = get_user_model().objects.create_user(
            username="guest", email="guest@example.com", password="pw"
        )
        cls.double = RoomType.objects.create(
            name="Double", description="", max_guests=2, base_price=Decimal("100.00")
        )
        cls.suite = RoomType.objects.create(
            name="Suite", description="", max_guests=4, base_price=Decimal("250.00")
        )
        cls.room = Room.objects.create(room_type=cls.double, room_number="101", available=True)
        cls.other_room = Room.objects.create(room_type=cls.double, room_number="102", available=True)
        cls.suite_room = Room.objects.create(room_type=cls.suite, room_number="201", available=True)

    def book(self, check_in, check_out, room=None, status=Booking.Status.PENDING):
        room = room or self.room
        return Booking.objects.create(
            guest=self.guest,
            room=room,
            room_type=room.room_type,
            check_in=check_in,
            check_out=check_out,
            num_guests=1,
            total_price=Decimal("100.00"),
            status=status,
        )


class NoOverlappingBookingsTest(BookingTestData):
    def test_overlapping_dates_same_room_rejected(self):
        self.book(date(2027, 1, 1), date(2027, 1, 5))
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.book(date(2027, 1, 3), date(2027, 1, 7))

    def test_back_to_back_stays_allowed(self):
        self.book(date(2027, 1, 1), date(2027, 1, 5))
        self.book(date(2027, 1, 5), date(2027, 1, 8))

    def test_same_dates_different_room_allowed(self):
        self.book(date(2027, 1, 1), date(2027, 1, 5))
        self.book(date(2027, 1, 1), date(2027, 1, 5), room=self.other_room)

    def test_cancelled_booking_frees_the_dates(self):
        self.book(date(2027, 1, 1), date(2027, 1, 5), status=Booking.Status.CANCELLED)
        self.book(date(2027, 1, 1), date(2027, 1, 5))


class CreateBookingServiceTest(BookingTestData):

    def create(self, room_type=None, check_in=None, check_out=None, num_guests=2):
        return services.create_booking(
            guest=self.guest,
            room_type=room_type or self.double,
            check_in=check_in or days_from_now(10),
            check_out=check_out or days_from_now(13),
            num_guests=num_guests,
        )

    def test_creates_pending_booking_with_price_for_each_night(self):
        booking = self.create()
        self.assertEqual(booking.status, Booking.Status.PENDING)
        self.assertEqual(booking.room_type, self.double)
        self.assertEqual(booking.total_price, Decimal("300.00"))  # 3 nights x 100

    def test_assigns_next_free_room_when_first_is_taken(self):
        self.book(days_from_now(10), days_from_now(13), room=self.room)
        self.assertEqual(self.create().room, self.other_room)

    def test_skips_rooms_marked_unavailable(self):
        Room.objects.filter(pk=self.room.pk).update(available=False)
        self.assertEqual(self.create().room, self.other_room)

    def test_raises_room_unavailable_when_all_rooms_taken(self):
        self.book(days_from_now(10), days_from_now(13), room=self.room)
        self.book(days_from_now(11), days_from_now(12), room=self.other_room)
        with self.assertRaises(services.RoomUnavailable):
            self.create()

    def test_rejects_too_many_guests(self):
        with self.assertRaisesMessage(services.BookingError, "at most 2 guests"):
            self.create(num_guests=3)

    def test_rejects_check_out_not_after_check_in(self):
        with self.assertRaises(services.BookingError):
            self.create(check_in=days_from_now(5), check_out=days_from_now(5))

    def test_rejects_check_in_in_the_past(self):
        with self.assertRaises(services.BookingError):
            self.create(check_in=days_from_now(-1), check_out=days_from_now(2))


class CancelBookingServiceTest(BookingTestData):

    def test_cancel_sets_status_and_time_and_frees_dates(self):
        booking = self.book(days_from_now(10), days_from_now(13))
        services.cancel_booking(booking)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CANCELLED)
        self.assertIsNotNone(booking.cancelled_at)
        self.book(days_from_now(10), days_from_now(13))

    def test_cannot_cancel_twice(self):
        booking = self.book(days_from_now(10), days_from_now(13), status=Booking.Status.CANCELLED)
        with self.assertRaises(services.BookingError):
            services.cancel_booking(booking)


class AvailableRoomTypesTest(BookingTestData):

    def test_filters_by_guest_count(self):
        types = services.available_room_types(days_from_now(10), days_from_now(12), num_guests=3)
        self.assertQuerySetEqual(types, [self.suite])

    def test_excludes_types_with_no_free_room(self):
        self.book(days_from_now(10), days_from_now(12), room=self.room)
        self.book(days_from_now(10), days_from_now(12), room=self.other_room)
        types = services.available_room_types(days_from_now(10), days_from_now(12), num_guests=1)
        self.assertQuerySetEqual(types, [self.suite])


class BookingSerializerTest(BookingTestData):

    def payload(self, **overrides):
        data = {
            "room_type": self.double.pk,
            "check_in": days_from_now(10).isoformat(),
            "check_out": days_from_now(12).isoformat(),
            "num_guests": 2,
        }
        data.update(overrides)
        return data

    def test_valid_payload_creates_booking_with_server_chosen_fields(self):
        serializer = BookingSerializer(data=self.payload(total_price="0.01", status="confirmed"))
        self.assertTrue(serializer.is_valid(), serializer.errors)
        booking = serializer.save(guest=self.guest)
        self.assertEqual(booking.total_price, Decimal("200.00"))
        self.assertEqual(booking.status, Booking.Status.PENDING)
        self.assertEqual(serializer.data["room"], self.room.pk)

    def test_rule_violation_becomes_validation_error(self):
        serializer = BookingSerializer(data=self.payload(num_guests=5))
        self.assertTrue(serializer.is_valid(), serializer.errors)
        with self.assertRaisesMessage(ValidationError, "at most 2 guests"):
            serializer.save(guest=self.guest)

    def test_missing_fields_invalid(self):
        serializer = BookingSerializer(data={})
        self.assertFalse(serializer.is_valid())
        self.assertEqual(
            set(serializer.errors), {"room_type", "check_in", "check_out", "num_guests"}
        )
