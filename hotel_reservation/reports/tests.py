from datetime import date, datetime
from decimal import Decimal

from booking.models import Booking
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from payment.models import Payment, Refund
from rest_framework.test import APIClient
from rooms.models import Room, RoomType

from reports import services


def at_noon(day: date):
    return timezone.make_aware(datetime(day.year, day.month, day.day, 12))


class ReportTestData(TestCase):
    """ Two rooms in March 2026 (March 2 is a Monday):

    - confirmed stay A fills room 1 on the nights of March 2, 3 and 4;
    - confirmed stay B fills room 2 on the nights of March 4 and 5;
    - a cancelled and a pending booking, which don't count;
    - $300 paid on March 2, $200 paid on March 4, $50 refunded on March 5,
      plus a failed payment and a failed refund, which don't count.
    """

    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.guest = user_model.objects.create_user(username="guest", email="guest@example.com", password="pw")
        cls.guest.groups.add(Group.objects.get_or_create(name="Guest")[0])
        cls.manager = user_model.objects.create_user(username="manager", email="manager@example.com", password="pw")
        cls.manager.groups.add(Group.objects.get_or_create(name="Manager")[0])
        cls.admin = user_model.objects.create_user(username="admin", email="admin@example.com", password="pw")
        cls.admin.groups.add(Group.objects.get_or_create(name="Administrator")[0])

        room_type = RoomType.objects.create(name="Double", description="", max_guests=2, base_price=Decimal(100))
        room_1 = Room.objects.create(room_type=room_type, room_number="101", available=True)
        room_2 = Room.objects.create(room_type=room_type, room_number="102", available=True)

        def stay(room, check_in, check_out, status):
            return Booking.objects.create(
                guest=cls.guest, room=room, room_type=room_type, num_guests=1, total_price=Decimal(100),
                check_in=check_in, check_out=check_out, status=status,
            )

        stay_a = stay(room_1, date(2026, 3, 2), date(2026, 3, 5), Booking.Status.CONFIRMED)
        stay_b = stay(room_2, date(2026, 3, 4), date(2026, 3, 6), Booking.Status.CONFIRMED)
        stay(room_2, date(2026, 3, 2), date(2026, 3, 3), Booking.Status.CANCELLED)
        stay(room_2, date(2026, 3, 7), date(2026, 3, 8), Booking.Status.PENDING)

        def payment(key, booking, amount, status, day):
            made = Payment.objects.create(
                guest=cls.guest, booking=booking, idempotency_key=key, stripe_payment_intent_id=f"pi_{key}",
                amount=Decimal(amount), status=status,
            )
            Payment.objects.filter(pk=made.pk).update(created_at=at_noon(day))
            return made

        paid_a = payment("a", stay_a, 300, Payment.Status.SUCCEEDED, date(2026, 3, 2))
        payment("a-failed", stay_a, 300, Payment.Status.FAILED, date(2026, 3, 2))
        payment("b", stay_b, 200, Payment.Status.SUCCEEDED, date(2026, 3, 4))

        for refund_id, amount, status in (("re_1", 50, Refund.Status.SUCCEEDED), ("re_2", 25, Refund.Status.FAILED)):
            refund = Refund.objects.create(
                payment=paid_a, stripe_refund_id=refund_id, amount=Decimal(amount), status=status
            )
            Refund.objects.filter(pk=refund.pk).update(created_at=at_noon(date(2026, 3, 5)))


class OccupancyAndRevenueServiceTest(ReportTestData):

    @staticmethod
    def summary(report):
        return [
            (row["period_start"], row["period_end"], row["nights_booked"], row["nights_available"],
             row["occupancy"], row["revenue"])
            for row in report["rows"]
        ]

    def test_by_day(self):
        report = services.occupancy_and_revenue(date(2026, 3, 2), date(2026, 3, 5), "day")

        self.assertEqual(self.summary(report), [
            (date(2026, 3, 2), date(2026, 3, 2), 1, 2, 50.0, Decimal("300.00")),
            (date(2026, 3, 3), date(2026, 3, 3), 1, 2, 50.0, Decimal("0.00")),
            (date(2026, 3, 4), date(2026, 3, 4), 2, 2, 100.0, Decimal("200.00")),
            (date(2026, 3, 5), date(2026, 3, 5), 1, 2, 50.0, Decimal("-50.00")),
        ])
        self.assertEqual(report["totals"], {
            "nights_booked": 5, "nights_available": 8, "occupancy": 62.5, "revenue": Decimal("450.00"),
        })

    def test_by_week_cuts_the_edge_weeks_to_the_dates_asked_for(self):
        # March 1 is a Sunday, so it ends the week before
        report = services.occupancy_and_revenue(date(2026, 3, 1), date(2026, 3, 10), "week")

        self.assertEqual(self.summary(report), [
            (date(2026, 3, 1), date(2026, 3, 1), 0, 2, 0.0, Decimal("0.00")),
            (date(2026, 3, 2), date(2026, 3, 8), 5, 14, 35.7, Decimal("450.00")),
            (date(2026, 3, 9), date(2026, 3, 10), 0, 4, 0.0, Decimal("0.00")),
        ])

    def test_by_month(self):
        report = services.occupancy_and_revenue(date(2026, 2, 27), date(2026, 3, 31), "month")

        self.assertEqual(self.summary(report), [
            (date(2026, 2, 27), date(2026, 2, 28), 0, 4, 0.0, Decimal("0.00")),
            (date(2026, 3, 1), date(2026, 3, 31), 5, 62, 8.1, Decimal("450.00")),
        ])

    def test_a_hotel_with_no_rooms_reports_zero_occupancy(self):
        Booking.objects.all().delete()
        Room.objects.all().delete()

        report = services.occupancy_and_revenue(date(2026, 3, 2), date(2026, 3, 2))

        self.assertEqual(report["totals"]["occupancy"], 0.0)


class ReportApiTest(ReportTestData):

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def test_administrator_gets_the_report(self):
        response = self.client.get(reverse("report"), {"start": "2026-03-02", "end": "2026-03-08", "period": "week"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["rows"], [{
            "nights_booked": 5, "nights_available": 14, "occupancy": 35.7, "revenue": "450.00",
            "period_start": "2026-03-02", "period_end": "2026-03-08",
        }])
        self.assertEqual(response.data["totals"]["revenue"], "450.00")

    def test_period_defaults_to_day(self):
        response = self.client.get(reverse("report"), {"start": "2026-03-02", "end": "2026-03-03"})

        self.assertEqual(len(response.data["rows"]), 2)

    def test_bad_queries_return_400(self):
        bad_queries = [
            {},
            {"start": "2026-03-02"},
            {"start": "2026-03-05", "end": "2026-03-02"},
            {"start": "2026-03-02", "end": "2026-03-05", "period": "year"},
            {"start": "2020-01-01", "end": "2026-01-01"},
        ]
        for query in bad_queries:
            with self.subTest(query):
                self.assertEqual(self.client.get(reverse("report"), query).status_code, 400)

    def test_only_administrators_see_reports(self):
        query = {"start": "2026-03-02", "end": "2026-03-05"}
        for user in (self.guest, self.manager):
            self.client.force_authenticate(user)
            with self.subTest(user.username):
                self.assertEqual(self.client.get(reverse("report"), query).status_code, 403)
                self.assertEqual(self.client.get(reverse("report-export"), query).status_code, 403)

    def test_exports_the_report_as_csv_with_totals(self):
        response = self.client.get(reverse("report-export"), {"start": "2026-03-04", "end": "2026-03-05"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertIn('filename="occupancy-and-revenue.csv"', response["Content-Disposition"])
        self.assertEqual(response.content.decode().splitlines(), [
            "period_start,period_end,nights_booked,nights_available,occupancy,revenue",
            "2026-03-04,2026-03-04,2,2,100.0,200.00",
            "2026-03-05,2026-03-05,1,2,50.0,-50.00",
            "Total,,3,4,75.0,150.00",
        ])
