from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from decimal import Decimal
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient, APITestCase
from rooms.models import Room, RoomType

from booking import services
from booking.models import Booking
from booking.serializers import BookingSerializer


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


class ModifyBookingServiceTest(BookingTestData):

    def setUp(self):
        self.booking = self.book(days_from_now(10), days_from_now(12), room=self.other_room)

    def test_new_dates_keep_room_and_update_price(self):
        services.modify_booking(self.booking, check_in=days_from_now(11), check_out=days_from_now(14))
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.check_in, days_from_now(11))
        self.assertEqual(self.booking.check_out, days_from_now(14))
        self.assertEqual(self.booking.room, self.other_room)
        self.assertEqual(self.booking.total_price, Decimal("300.00"))

    def test_new_room_type_changes_room_and_price(self):
        booking = services.modify_booking(self.booking, room_type=self.suite, num_guests=4)
        self.assertEqual(booking.room, self.suite_room)
        self.assertEqual(booking.total_price, Decimal("500.00"))

    def test_moves_to_another_room_when_current_is_taken(self):
        self.book(days_from_now(12), days_from_now(15), room=self.other_room)
        booking = services.modify_booking(self.booking, check_out=days_from_now(14))
        self.assertEqual(booking.room, self.room)

    def test_unavailable_dates_leave_booking_unchanged(self):
        self.book(days_from_now(12), days_from_now(15), room=self.room)
        self.book(days_from_now(12), days_from_now(15), room=self.other_room)
        with self.assertRaises(services.RoomUnavailable):
            services.modify_booking(self.booking, check_out=days_from_now(14))
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.check_out, days_from_now(12))
        self.assertEqual(self.booking.room, self.other_room)

    def test_guest_count_change_keeps_price(self):
        RoomType.objects.filter(pk=self.double.pk).update(base_price=Decimal("500.00"))
        booking = services.modify_booking(self.booking, num_guests=2)
        self.assertEqual(booking.num_guests, 2)
        self.assertEqual(booking.total_price, Decimal("100.00"))

    def test_rejects_cancelled_booking(self):
        services.cancel_booking(self.booking)
        with self.assertRaisesMessage(services.BookingError, "Cancelled bookings"):
            services.modify_booking(self.booking, num_guests=2)

    def test_rejects_stay_that_already_started(self):
        booking = self.book(days_from_now(-1), days_from_now(2))
        with self.assertRaisesMessage(services.BookingError, "already started"):
            services.modify_booking(booking, check_out=days_from_now(3))

    def test_only_administrator_changes_paid_booking_on_check_in_day(self):
        booking = self.book(days_from_now(0), days_from_now(1), status=Booking.Status.CONFIRMED)
        new_dates = {"check_in": days_from_now(20), "check_out": days_from_now(21)}
        with self.assertRaisesMessage(services.BookingError, "check-in day"):
            services.modify_booking(booking, **new_dates)
        booking = services.modify_booking(booking, by_admin=True, **new_dates)
        self.assertEqual(booking.check_in, days_from_now(20))

    def test_unpaid_booking_can_change_on_check_in_day(self):
        booking = self.book(days_from_now(0), days_from_now(1))
        booking = services.modify_booking(booking, check_out=days_from_now(2))
        self.assertEqual(booking.check_out, days_from_now(2))

    def test_paid_booking_can_only_change_when_price_stays_the_same(self):
        Booking.objects.filter(pk=self.booking.pk).update(
            status=Booking.Status.CONFIRMED, total_price=Decimal("200.00")
        )
        booking = services.modify_booking(
            self.booking, check_in=days_from_now(20), check_out=days_from_now(22)
        )
        self.assertEqual(booking.check_in, days_from_now(20))
        with self.assertRaisesMessage(services.BookingError, "paid booking"):
            services.modify_booking(self.booking, check_out=days_from_now(25))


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

    def test_guest_can_cancel_on_check_in_day(self):
        booking = self.book(days_from_now(0), days_from_now(2))
        self.assertEqual(services.cancel_booking(booking).status, Booking.Status.CANCELLED)

    def test_only_administrator_cancels_after_check_in_day(self):
        booking = self.book(days_from_now(-1), days_from_now(2))
        with self.assertRaisesMessage(services.BookingError, "already started"):
            services.cancel_booking(booking)
        booking = services.cancel_booking(booking, by_admin=True)
        self.assertEqual(booking.status, Booking.Status.CANCELLED)

    def test_only_paid_bookings_before_check_in_day_are_refundable(self):
        cases = [
            (1, Booking.Status.CONFIRMED, True),
            (0, Booking.Status.CONFIRMED, False),
            (-1, Booking.Status.CONFIRMED, False),
            (1, Booking.Status.PENDING, False),
            (1, Booking.Status.CANCELLED, False),
        ]
        for days, status, expected in cases:
            with self.subTest(days=days, status=status):
                booking = Booking(check_in=days_from_now(days), status=status)
                self.assertEqual(services.is_refundable(booking), expected)


class AvailableRoomTypesTest(BookingTestData):

    def test_filters_by_guest_count(self):
        types = services.available_room_types(days_from_now(10), days_from_now(12), num_guests=3)
        self.assertQuerySetEqual(types, [self.suite])

    def test_excludes_types_with_no_free_room(self):
        self.book(days_from_now(10), days_from_now(12), room=self.room)
        self.book(days_from_now(10), days_from_now(12), room=self.other_room)
        types = services.available_room_types(days_from_now(10), days_from_now(12), num_guests=1)
        self.assertQuerySetEqual(types, [self.suite])


class ListBookingsTest(BookingTestData):

    def setUp(self):
        self.past = self.book(days_from_now(-5), days_from_now(-1))
        self.leaving_today = self.book(days_from_now(-1), days_from_now(0))
        self.next_week = self.book(days_from_now(7), days_from_now(9))
        self.next_month = self.book(days_from_now(30), days_from_now(32))
        self.cancelled = self.book(
            days_from_now(14), days_from_now(16), status=Booking.Status.CANCELLED
        )

    def test_upcoming_is_soonest_first_without_cancelled(self):
        self.assertQuerySetEqual(
            services.list_bookings(when="upcoming"),
            [self.leaving_today, self.next_week, self.next_month],
        )

    def test_past_includes_cancelled(self):
        self.assertQuerySetEqual(services.list_bookings(when="past"), [self.cancelled, self.past])

    def test_no_filter_returns_everything(self):
        self.assertEqual(services.list_bookings().count(), 5)

    def test_filters_by_status(self):
        self.assertQuerySetEqual(services.list_bookings(status="cancelled"), [self.cancelled])

    def test_filters_by_room_number(self):
        other = self.book(days_from_now(7), days_from_now(9), room=self.other_room)
        self.assertQuerySetEqual(services.list_bookings(room_number="102"), [other])

    def test_date_range_keeps_stays_that_touch_it(self):
        bookings = services.list_bookings(date_from=days_from_now(8), date_to=days_from_now(14))
        self.assertQuerySetEqual(bookings, [self.cancelled, self.next_week])

    def test_search_matches_name_username_or_email(self):
        jane = get_user_model().objects.create_user(
            username="jsmith", email="js@hotel.test", password="pw",
            first_name="Jane", last_name="Smith",
        )
        Booking.objects.filter(pk=self.next_week.pk).update(guest=jane)
        for text in ("jane", "Jane Smith", "jsmith", "hotel.test"):
            with self.subTest(text=text):
                self.assertQuerySetEqual(services.list_bookings(search=text), [self.next_week])
        self.assertQuerySetEqual(services.list_bookings(search="Jane Jones"), [])

    def test_sorts_by_price(self):
        Booking.objects.filter(pk=self.next_week.pk).update(total_price=Decimal("900.00"))
        self.assertEqual(services.list_bookings(sort="-total_price").first(), self.next_week)
        self.assertEqual(services.list_bookings(sort="total_price").last(), self.next_week)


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


class BookingApiTests(APITestCase):

    def setUp(self):
        user_model = get_user_model()
        self.guest = user_model.objects.create_user(
            username="guest", email="guest@example.com", password="pw"
        )
        self.other_guest = user_model.objects.create_user(
            username="other", email="other@example.com", password="pw"
        )
        self.admin = user_model.objects.create_user(
            username="admin", email="admin@example.com", password="pw"
        )
        self.no_group = user_model.objects.create_user(
            username="nogroup", email="nogroup@example.com", password="pw"
        )
        guest_group, _ = Group.objects.get_or_create(name="Guest")
        admin_group, _ = Group.objects.get_or_create(name="Administrator")
        self.guest.groups.add(guest_group)
        self.other_guest.groups.add(guest_group)
        self.admin.groups.add(admin_group)

        self.room_type = RoomType.objects.create(
            name="Double", description="", max_guests=2, base_price=Decimal("100.00")
        )
        Room.objects.create(room_type=self.room_type, room_number="101", available=True)

    def payload(self, **overrides):
        data = {
            "room_type": self.room_type.pk,
            "check_in": days_from_now(10).isoformat(),
            "check_out": days_from_now(12).isoformat(),
            "num_guests": 2,
        }
        data.update(overrides)
        return data

    def create_as(self, user):
        self.client.force_authenticate(user)
        response = self.client.post("/api/v1/bookings/", self.payload(), format="json")
        self.assertEqual(response.status_code, 201, response.data)
        return response.data["id"]

    def test_guest_creates_booking(self):
        self.client.force_authenticate(self.guest)
        response = self.client.post("/api/v1/bookings/", self.payload(), format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["guest"], self.guest.pk)
        self.assertEqual(response.data["status"], "pending")
        self.assertEqual(response.data["total_price"], "200.00")

    def test_logged_out_user_cannot_book(self):
        response = self.client.post("/api/v1/bookings/", self.payload(), format="json")
        self.assertEqual(response.status_code, 401)

    def test_user_without_role_cannot_book(self):
        self.client.force_authenticate(self.no_group)
        response = self.client.post("/api/v1/bookings/", self.payload(), format="json")
        self.assertEqual(response.status_code, 403)

    def test_rule_violation_returns_400_with_detail(self):
        self.client.force_authenticate(self.guest)
        response = self.client.post(
            "/api/v1/bookings/", self.payload(num_guests=3), format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("at most 2 guests", str(response.data["detail"]))

    def test_no_rooms_left_returns_400(self):
        self.create_as(self.guest)
        self.client.force_authenticate(self.other_guest)
        response = self.client.post("/api/v1/bookings/", self.payload(), format="json")
        self.assertEqual(response.status_code, 400)

    def test_guest_cancels_own_booking(self):
        booking_id = self.create_as(self.guest)
        response = self.client.post(f"/api/v1/bookings/{booking_id}/cancel/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "cancelled")
        self.assertIsNotNone(response.data["cancelled_at"])

    def test_guest_cannot_cancel_someone_elses_booking(self):
        booking_id = self.create_as(self.guest)
        self.client.force_authenticate(self.other_guest)
        response = self.client.post(f"/api/v1/bookings/{booking_id}/cancel/")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(Booking.objects.get(pk=booking_id).status, Booking.Status.PENDING)

    def test_administrator_cancels_any_booking(self):
        booking_id = self.create_as(self.guest)
        self.client.force_authenticate(self.admin)
        response = self.client.post(f"/api/v1/bookings/{booking_id}/cancel/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "cancelled")

    def test_only_administrator_cancels_started_stay(self):
        booking_id = self.create_as(self.guest)
        Booking.objects.filter(pk=booking_id).update(check_in=days_from_now(-1))
        response = self.client.post(f"/api/v1/bookings/{booking_id}/cancel/")
        self.assertEqual(response.status_code, 400)
        self.client.force_authenticate(self.admin)
        response = self.client.post(f"/api/v1/bookings/{booking_id}/cancel/")
        self.assertEqual(response.status_code, 200)

    def test_booking_shows_if_it_is_refundable(self):
        booking_id = self.create_as(self.guest)
        url = f"/api/v1/bookings/{booking_id}/"
        self.assertIs(self.client.get(url).data["refundable"], False)
        Booking.objects.filter(pk=booking_id).update(status=Booking.Status.CONFIRMED)
        self.assertIs(self.client.get(url).data["refundable"], True)

    def test_cancelling_twice_returns_400(self):
        booking_id = self.create_as(self.guest)
        self.client.post(f"/api/v1/bookings/{booking_id}/cancel/")
        response = self.client.post(f"/api/v1/bookings/{booking_id}/cancel/")
        self.assertEqual(response.status_code, 400)

    def test_cancel_missing_booking_returns_404(self):
        self.client.force_authenticate(self.guest)
        response = self.client.post("/api/v1/bookings/9999/cancel/")
        self.assertEqual(response.status_code, 404)

    def test_guest_lists_only_own_bookings(self):
        own_id = self.create_as(self.guest)
        Room.objects.create(room_type=self.room_type, room_number="102", available=True)
        self.create_as(self.other_guest)
        self.client.force_authenticate(self.guest)
        response = self.client.get("/api/v1/bookings/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([b["id"] for b in response.data], [own_id])

    def test_administrator_lists_all_bookings(self):
        self.create_as(self.guest)
        Room.objects.create(room_type=self.room_type, room_number="102", available=True)
        self.create_as(self.other_guest)
        self.client.force_authenticate(self.admin)
        response = self.client.get("/api/v1/bookings/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 2)

    def test_list_includes_guest_and_room_names_in_one_query(self):
        self.guest.first_name, self.guest.last_name = "Ada", "Lovelace"
        self.guest.save()
        self.create_as(self.guest)
        Room.objects.create(room_type=self.room_type, room_number="102", available=True)
        self.create_as(self.other_guest)
        self.client.force_authenticate(self.admin)

        with CaptureQueriesContext(connection) as queries:
            response = self.client.get("/api/v1/bookings/", {"sort": "created_at"})
        # the names are joined into the bookings query, not fetched once per booking
        self.assertEqual(sum("booking_booking" in query["sql"] for query in queries), 1)

        first = response.data[0]
        self.assertEqual(
            (first["guest_username"], first["guest_name"], first["room_number"], first["room_type_name"]),
            ("guest", "Ada Lovelace", "101", "Double"),
        )
        self.assertEqual(response.data[1]["guest_name"], "")

    def test_list_filters_by_upcoming_or_past(self):
        booking_id = self.create_as(self.guest)
        upcoming = self.client.get("/api/v1/bookings/", {"when": "upcoming"})
        past = self.client.get("/api/v1/bookings/", {"when": "past"})
        self.assertEqual([b["id"] for b in upcoming.data], [booking_id])
        self.assertEqual(past.data, [])

    def test_administrator_combines_filters(self):
        self.create_as(self.guest)
        room = Room.objects.create(room_type=self.room_type, room_number="102", available=True)
        booking_id = self.create_as(self.other_guest)
        self.client.force_authenticate(self.admin)
        response = self.client.get("/api/v1/bookings/", {
            "search": "other",
            "room_number": room.room_number,
            "status": "pending",
            "date_from": days_from_now(11).isoformat(),
            "date_to": days_from_now(11).isoformat(),
            "sort": "-total_price",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual([b["id"] for b in response.data], [booking_id])

    def test_guest_cannot_find_other_guests_with_search(self):
        self.create_as(self.guest)
        self.client.force_authenticate(self.other_guest)
        response = self.client.get("/api/v1/bookings/", {"search": "guest"})
        self.assertEqual(response.data, [])

    def test_list_with_bad_filters_returns_400(self):
        self.client.force_authenticate(self.admin)
        bad_filters = [
            {"when": "someday"},
            {"status": "lost"},
            {"sort": "guest__password"},
            {"date_from": "soon"},
            {"date_from": "2027-01-05", "date_to": "2027-01-01"},
        ]
        for params in bad_filters:
            with self.subTest(params=params):
                response = self.client.get("/api/v1/bookings/", params)
                self.assertEqual(response.status_code, 400)

    def test_guest_views_own_booking(self):
        booking_id = self.create_as(self.guest)
        response = self.client.get(f"/api/v1/bookings/{booking_id}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["id"], booking_id)

    def test_guest_cannot_view_someone_elses_booking(self):
        booking_id = self.create_as(self.guest)
        self.client.force_authenticate(self.other_guest)
        response = self.client.get(f"/api/v1/bookings/{booking_id}/")
        self.assertEqual(response.status_code, 404)

    def test_guest_changes_own_booking(self):
        booking_id = self.create_as(self.guest)
        response = self.client.patch(f"/api/v1/bookings/{booking_id}/", {
            "check_out": days_from_now(13).isoformat(),
            "total_price": "0.01",
            "status": "confirmed",
        }, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["total_price"], "300.00")
        self.assertEqual(response.data["status"], "pending")

    def test_guest_cannot_change_someone_elses_booking(self):
        booking_id = self.create_as(self.guest)
        self.client.force_authenticate(self.other_guest)
        response = self.client.patch(f"/api/v1/bookings/{booking_id}/", {"num_guests": 1}, format="json")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(Booking.objects.get(pk=booking_id).num_guests, 2)

    def test_administrator_changes_any_booking(self):
        booking_id = self.create_as(self.guest)
        self.client.force_authenticate(self.admin)
        response = self.client.patch(f"/api/v1/bookings/{booking_id}/", {"num_guests": 1}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["num_guests"], 1)
        self.assertEqual(response.data["guest"], self.guest.pk)

    def test_change_that_breaks_a_rule_returns_400(self):
        booking_id = self.create_as(self.guest)
        response = self.client.patch(f"/api/v1/bookings/{booking_id}/", {"num_guests": 3}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("at most 2 guests", str(response.data["detail"]))

    def search(self, **overrides):
        params = {
            "check_in": days_from_now(10).isoformat(),
            "check_out": days_from_now(12).isoformat(),
            "num_guests": 2,
        }
        params.update(overrides)
        return self.client.get("/api/v1/bookings/search/", params)

    def test_search_returns_free_room_types_with_price(self):
        self.client.force_authenticate(self.guest)
        response = self.search()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], self.room_type.pk)
        self.assertEqual(response.data[0]["total_price"], "200.00")

    def test_search_skips_fully_booked_room_types(self):
        self.create_as(self.guest)
        response = self.search()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

    def test_search_skips_room_types_too_small(self):
        self.client.force_authenticate(self.guest)
        response = self.search(num_guests=3)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

    def test_search_with_bad_dates_returns_400(self):
        self.client.force_authenticate(self.guest)
        response = self.search(check_out=days_from_now(9).isoformat())
        self.assertEqual(response.status_code, 400)

    def test_search_ignores_the_booking_being_changed(self):
        booking_id = self.create_as(self.guest)
        later = {"check_in": days_from_now(11).isoformat(), "check_out": days_from_now(13).isoformat()}
        self.assertEqual(self.search(**later).data, [])
        response = self.search(**later, booking=booking_id)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([room_type["id"] for room_type in response.data], [self.room_type.pk])

    def test_search_with_another_guests_booking_returns_404(self):
        booking_id = self.create_as(self.guest)
        self.client.force_authenticate(self.other_guest)
        response = self.search(booking=booking_id)
        self.assertEqual(response.status_code, 404)

    def test_search_with_missing_params_returns_400(self):
        self.client.force_authenticate(self.guest)
        response = self.client.get("/api/v1/bookings/search/")
        self.assertEqual(response.status_code, 400)


class ConcurrentBookingTest(TransactionTestCase):

    def setUp(self):
        guest_group, _ = Group.objects.get_or_create(name="Guest")
        self.guests = []
        for name in ("first", "second"):
            guest = get_user_model().objects.create_user(
                username=name, email=f"{name}@example.com", password="pw"
            )
            guest.groups.add(guest_group)
            self.guests.append(guest)
        self.room_type = RoomType.objects.create(
            name="Double", description="", max_guests=2, base_price=Decimal("100.00")
        )
        Room.objects.create(room_type=self.room_type, room_number="101", available=True)

    def book_last_room(self, guest):
        client = APIClient()
        client.force_authenticate(guest)
        try:
            return client.post("/api/v1/bookings/", {
                "room_type": self.room_type.pk,
                "check_in": days_from_now(10).isoformat(),
                "check_out": days_from_now(12).isoformat(),
                "num_guests": 2,
            }, format="json")
        finally:
            connection.close()

    def move_to_last_room(self, booking):
        client = APIClient()
        client.force_authenticate(booking.guest)
        try:
            return client.patch(f"/api/v1/bookings/{booking.pk}/", {
                "check_in": days_from_now(10).isoformat(),
                "check_out": days_from_now(12).isoformat(),
            }, format="json")
        finally:
            connection.close()

    def run_together(self, *requests):
        """ Run two requests that both see the last room as free before either saves. """
        both_saw_free_room = Barrier(2, timeout=10)
        find_rooms = services.available_rooms

        def find_rooms_then_wait(*args, **kwargs):
            rooms = list(find_rooms(*args, **kwargs))
            self.assertEqual(len(rooms), 1)
            both_saw_free_room.wait()
            return rooms

        with (
            patch("booking.services.available_rooms", find_rooms_then_wait),
            ThreadPoolExecutor(max_workers=2) as pool,
        ):
            futures = [pool.submit(func, arg) for func, arg in requests]
            return [future.result().status_code for future in futures]

    def test_only_one_of_two_simultaneous_bookings_succeeds(self):
        first, second = self.guests
        statuses = self.run_together((self.book_last_room, first), (self.book_last_room, second))
        self.assertEqual(sorted(statuses), [201, 400])
        self.assertEqual(Booking.objects.count(), 1)

    def test_only_one_of_simultaneous_change_and_booking_succeeds(self):
        first, second = self.guests
        booking = services.create_booking(
            first, self.room_type, days_from_now(20), days_from_now(22), num_guests=2
        )
        statuses = self.run_together((self.move_to_last_room, booking), (self.book_last_room, second))
        self.assertIn(statuses, [[200, 400], [400, 201]])
        self.assertEqual(
            services.overlapping_bookings(days_from_now(10), days_from_now(12)).count(), 1
        )
