from datetime import timedelta
from decimal import Decimal
from io import StringIO
from unittest.mock import patch

import stripe
from booking.models import Booking
from booking.services import cancel_booking
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient
from rooms.models import Room, RoomType

from payment.models import Payment, PaymentMethod, Receipt, Refund, StripeCustomer
from payment.serializers import TransactionSerializer


@override_settings(STRIPE_SECRET_KEY="sk_test_unit_test", STRIPE_CURRENCY="usd")
class PaymentEndpointTests(TestCase):
    """Payment endpoint coverage using mocked Stripe API calls."""

    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.guest = user_model.objects.create_user(
            username="payment-guest",
            email="payment-guest@example.com",
            password="test-password",
        )
        cls.other_guest = user_model.objects.create_user(
            username="other-payment-guest",
            email="other-payment-guest@example.com",
            password="test-password",
        )
        cls.room_type = RoomType.objects.create(
            name="Payment room",
            description="",
            max_guests=2,
            base_price=Decimal("125.00"),
        )
        cls.room = Room.objects.create(
            room_type=cls.room_type,
            room_number="PAY-1",
            available=True,
        )

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.guest)
        today = timezone.localdate()
        self.booking = Booking.objects.create(
            guest=self.guest,
            room=self.room,
            room_type=self.room_type,
            check_in=today + timedelta(days=10),
            check_out=today + timedelta(days=12),
            num_guests=2,
            total_price=Decimal("250.00"),
        )

    @patch("payment.services.stripe.Customer.create")
    @patch("payment.services.stripe.PaymentIntent.create")
    def test_creates_payment_intent_using_booking_amount_and_idempotency(self, create_intent, create_customer):
        create_customer.return_value = stripe.StripeObject.construct_from({"id": "cus_test_123"}, "sk_test_unit_test")
        create_intent.return_value = stripe.StripeObject.construct_from({
            "id": "pi_test_123",
            "client_secret": "pi_test_123_secret_value",
            "status": "requires_payment_method",
        }, "sk_test_unit_test")

        response = self.client.post(
            reverse("payment-intent"),
            {"booking_id": self.booking.pk},
            format="json",
            HTTP_IDEMPOTENCY_KEY="request-123",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["amount"], "250.00")
        self.assertEqual(response.data["payment_intent_id"], "pi_test_123")
        self.assertEqual(response.data["client_secret"], "pi_test_123_secret_value")
        create_intent.assert_called_once()
        self.assertEqual(create_intent.call_args.kwargs["amount"], 25000)
        self.assertEqual(create_intent.call_args.kwargs["idempotency_key"], f"user-{self.guest.pk}:request-123")
        self.assertEqual(Payment.objects.get().booking, self.booking)
        self.assertEqual(create_intent.call_args.kwargs["customer"], "cus_test_123")
        self.assertEqual(StripeCustomer.objects.get(user=self.guest).customer_id, "cus_test_123")

    @patch("payment.services.stripe.PaymentIntent.create")
    @patch("payment.services.stripe.PaymentIntent.retrieve")
    def test_reuses_existing_intent_for_same_booking(self, retrieve_intent, create_intent):
        Payment.objects.create(
            guest=self.guest,
            booking=self.booking,
            idempotency_key=f"user-{self.guest.pk}:first-request",
            stripe_payment_intent_id="pi_existing",
            amount=self.booking.total_price,
            status=Payment.Status.REQUIRES_ACTION,
        )
        retrieve_intent.return_value = stripe.StripeObject.construct_from({
            "id": "pi_existing",
            "client_secret": "pi_existing_secret",
            "status": "requires_action",
        }, "sk_test_unit_test")

        response = self.client.post(
            reverse("payment-intent"),
            {"booking_id": self.booking.pk},
            format="json",
            HTTP_IDEMPOTENCY_KEY="second-request",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["payment_intent_id"], "pi_existing")
        retrieve_intent.assert_called_once_with("pi_existing")
        create_intent.assert_not_called()

    def test_cannot_pay_another_users_booking(self):
        self.client.force_authenticate(self.other_guest)
        response = self.client.post(
            reverse("payment-intent"),
            {"booking_id": self.booking.pk},
            format="json",
            HTTP_IDEMPOTENCY_KEY="not-owned",
        )
        self.assertEqual(response.status_code, 404)

    @override_settings(STRIPE_WEBHOOK_SECRET="whsec_test")
    @patch("payment.views.stripe.Webhook.construct_event")
    @patch("payment.services.stripe.Charge.retrieve")
    def test_success_webhook_confirms_booking_and_saves_receipt(self, retrieve_charge, construct_event):
        payment = Payment.objects.create(
            guest=self.guest,
            booking=self.booking,
            idempotency_key=f"user-{self.guest.pk}:webhook-payment",
            stripe_payment_intent_id="pi_webhook",
            amount=self.booking.total_price,
            status=Payment.Status.PROCESSING,
        )
        retrieve_charge.return_value = stripe.StripeObject.construct_from({
            "id": "ch_test_123",
            "receipt_url": "https://stripe.test/receipt",
        }, "sk_test_unit_test")
        construct_event.return_value = stripe.StripeObject.construct_from({
            "type": "payment_intent.succeeded",
            "data": {
                "object": {
                    "id": "pi_webhook",
                    "status": "succeeded",
                    "latest_charge": "ch_test_123",
                }
            },
        }, "sk_test_unit_test")

        response = self.client.post(
            reverse("stripe-webhook"),
            data="{}",
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE="signature",
        )

        self.assertEqual(response.status_code, 200)
        payment.refresh_from_db()
        self.booking.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.SUCCEEDED)
        self.assertEqual(self.booking.status, Booking.Status.CONFIRMED)
        self.assertEqual(Receipt.objects.get(payment=payment).receipt_url, "https://stripe.test/receipt")


    def _payment(self, status, intent_id="pi_test"):
        return Payment.objects.create(
            guest=self.guest,
            booking=self.booking,
            idempotency_key=f"user-{self.guest.pk}:{intent_id}",
            stripe_payment_intent_id=intent_id,
            amount=self.booking.total_price,
            status=status,
        )

    @patch("payment.services.stripe.Refund.create")
    def test_cancelling_paid_booking_refunds_it_once(self, create_refund):
        payment = self._payment(Payment.Status.SUCCEEDED)
        create_refund.return_value = stripe.StripeObject.construct_from({"id": "re_test", "status": "pending"}, "sk_test_unit_test")

        cancel_booking(self.booking)

        refund = Refund.objects.get(payment=payment)
        self.assertEqual(refund.amount, Decimal("250.00"))
        self.assertEqual(refund.status, Refund.Status.PROCESSING)
        self.assertEqual(create_refund.call_args.kwargs["payment_intent"], "pi_test")
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.CANCELLED)

    @patch("payment.services.stripe.PaymentIntent.cancel")
    def test_cancelling_unpaid_booking_voids_open_intent(self, cancel_intent):
        payment = self._payment(Payment.Status.REQUIRES_PAYMENT_METHOD)

        cancel_booking(self.booking)

        cancel_intent.assert_called_once_with("pi_test")
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.CANCELLED)
        self.assertFalse(Refund.objects.exists())

    @patch("payment.services.stripe.Refund.create")
    def test_refund_failure_keeps_booking_active(self, create_refund):
        import stripe
        from django.contrib.auth.models import Group
        self.guest.groups.add(Group.objects.get_or_create(name="Guest")[0])
        self._payment(Payment.Status.SUCCEEDED)
        create_refund.side_effect = stripe.APIConnectionError("down")

        response = self.client.post(reverse("booking-cancel", args=[self.booking.pk]))

        self.assertEqual(response.status_code, 502)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.PENDING)

    @override_settings(STRIPE_WEBHOOK_SECRET="whsec_test")
    @patch("payment.views.stripe.Webhook.construct_event")
    def test_refund_webhook_updates_status(self, construct_event):
        payment = self._payment(Payment.Status.SUCCEEDED)
        Refund.objects.create(
            payment=payment, stripe_refund_id="re_hook", amount=payment.amount, status=Refund.Status.PROCESSING
        )
        construct_event.return_value = stripe.StripeObject.construct_from({
            "type": "refund.updated",
            "data": {"object": {"id": "re_hook", "status": "succeeded"}},
        }, "sk_test_unit_test")

        response = self.client.post(
            reverse("stripe-webhook"), data="{}", content_type="application/json", HTTP_STRIPE_SIGNATURE="sig"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Refund.objects.get(stripe_refund_id="re_hook").status, Refund.Status.SUCCEEDED)

    @patch("payment.services.stripe.Refund.create")
    @patch("payment.services.stripe.Charge.retrieve")
    def test_success_after_cancellation_saves_card_and_refunds(self, retrieve_charge, create_refund):
        from payment.services import process_payment_intent
        payment = self._payment(Payment.Status.PROCESSING)
        StripeCustomer.objects.create(user=self.guest, customer_id="cus_test")
        Booking.objects.filter(pk=self.booking.pk).update(status=Booking.Status.CANCELLED)
        retrieve_charge.return_value = stripe.StripeObject.construct_from({
            "id": "ch_test",
            "receipt_url": "https://stripe.test/receipt",
            "payment_method": "pm_test",
            "payment_method_details": {
                "type": "card",
                "card": {"brand": "visa", "last4": "4242", "exp_month": 12, "exp_year": 2030},
            },
        }, "sk_test_unit_test")
        create_refund.return_value = stripe.StripeObject.construct_from({"id": "re_late", "status": "succeeded"}, "sk_test_unit_test")

        process_payment_intent(
            {"id": "pi_test", "status": "succeeded", "latest_charge": "ch_test", "customer": "cus_test"}
        )

        method = PaymentMethod.objects.get(stripe_payment_method_id="pm_test")
        self.assertEqual((method.last_four, method.exp_year), ("4242", 30))
        payment.refresh_from_db()
        self.assertEqual(payment.payment_method, method)
        self.assertEqual(Refund.objects.get(payment=payment).status, Refund.Status.SUCCEEDED)

    @patch("payment.services.stripe.PaymentMethod.detach")
    def test_lists_and_deletes_only_own_payment_methods(self, detach):
        own_customer = StripeCustomer.objects.create(user=self.guest, customer_id="cus_own")
        other_customer = StripeCustomer.objects.create(user=self.other_guest, customer_id="cus_other")
        own = PaymentMethod.objects.create(
            user=self.guest, stripe_customer=own_customer, stripe_payment_method_id="pm_own", last_four="4242"
        )
        other = PaymentMethod.objects.create(
            user=self.other_guest, stripe_customer=other_customer, stripe_payment_method_id="pm_other"
        )

        listed = self.client.get(reverse("payment-methods"))
        self.assertEqual([row["id"] for row in listed.data], [own.pk])
        self.assertNotIn("stripe_payment_method_id", listed.data[0])

        self.assertEqual(self.client.delete(reverse("payment-method-detail", args=[other.pk])).status_code, 404)
        self.assertEqual(self.client.delete(reverse("payment-method-detail", args=[own.pk])).status_code, 204)
        detach.assert_called_once_with("pm_own")
        self.assertFalse(PaymentMethod.objects.filter(pk=own.pk).exists())

    @override_settings(BOOKING_HOLD_MINUTES=15)
    def test_release_expired_holds_cancels_only_stale_pending_bookings(self):
        Booking.objects.filter(pk=self.booking.pk).update(created_at=timezone.now() - timedelta(minutes=30))
        today = timezone.localdate()
        fresh = Booking.objects.create(
            guest=self.guest, room=self.room, room_type=self.room_type,
            check_in=today + timedelta(days=20), check_out=today + timedelta(days=21),
            num_guests=1, total_price=Decimal("125.00"),
        )

        call_command("release_expired_holds", stdout=StringIO())

        self.booking.refresh_from_db()
        fresh.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.CANCELLED)
        self.assertEqual(fresh.status, Booking.Status.PENDING)

    @override_settings(BOOKING_HOLD_MINUTES=15)
    @patch("payment.services.stripe.Charge.retrieve")
    @patch("payment.services.stripe.PaymentIntent.retrieve")
    def test_release_expired_holds_confirms_paid_booking_with_missed_webhook(self, retrieve_intent, retrieve_charge):
        payment = self._payment(Payment.Status.REQUIRES_PAYMENT_METHOD)
        Booking.objects.filter(pk=self.booking.pk).update(created_at=timezone.now() - timedelta(minutes=30))
        retrieve_intent.return_value = stripe.StripeObject.construct_from(
            {"id": "pi_test", "status": "succeeded", "latest_charge": "ch_missed"}, "sk_test_unit_test"
        )
        retrieve_charge.return_value = stripe.StripeObject.construct_from(
            {"id": "ch_missed", "receipt_url": "https://stripe.test/receipt"}, "sk_test_unit_test"
        )

        call_command("release_expired_holds", stdout=StringIO())

        self.booking.refresh_from_db()
        payment.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.CONFIRMED)
        self.assertEqual(payment.status, Payment.Status.SUCCEEDED)
        self.assertTrue(Receipt.objects.filter(payment=payment).exists())

    @patch("payment.services.stripe.Refund.create")
    @patch("payment.services.stripe.Charge.retrieve")
    def test_second_successful_intent_on_paid_booking_is_refunded(self, retrieve_charge, create_refund):
        from payment.services import process_payment_intent
        self._payment(Payment.Status.SUCCEEDED, intent_id="pi_first")
        duplicate = self._payment(Payment.Status.PROCESSING, intent_id="pi_second")
        Booking.objects.filter(pk=self.booking.pk).update(status=Booking.Status.CONFIRMED)
        retrieve_charge.return_value = stripe.StripeObject.construct_from(
            {"id": "ch_second", "receipt_url": "https://stripe.test/receipt"}, "sk_test_unit_test"
        )
        create_refund.return_value = stripe.StripeObject.construct_from(
            {"id": "re_duplicate", "status": "succeeded"}, "sk_test_unit_test"
        )

        process_payment_intent({"id": "pi_second", "status": "succeeded", "latest_charge": "ch_second"})

        self.assertEqual(create_refund.call_args.kwargs["payment_intent"], "pi_second")
        self.assertTrue(Refund.objects.filter(payment=duplicate).exists())

    @patch("payment.services.stripe.Refund.create")
    def test_failed_refund_keeps_booking_active(self, create_refund):
        from payment.services import PaymentProviderError
        self._payment(Payment.Status.SUCCEEDED)
        create_refund.return_value = stripe.StripeObject.construct_from(
            {"id": "re_failed", "status": "failed"}, "sk_test_unit_test"
        )

        with self.assertRaises(PaymentProviderError):
            cancel_booking(self.booking)

        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.PENDING)
        # the failed attempt must stay recorded so a retry uses a new idempotency key
        self.assertEqual(Refund.objects.get().status, Refund.Status.FAILED)

    def test_confirmed_booking_cannot_be_cancelled_after_check_in(self):
        from booking.services import BookingError
        Booking.objects.filter(pk=self.booking.pk).update(
            status=Booking.Status.CONFIRMED, check_in=timezone.localdate(), check_out=timezone.localdate() + timedelta(days=1)
        )
        self.booking.refresh_from_db()

        with self.assertRaises(BookingError):
            cancel_booking(self.booking)

    @patch("payment.services.stripe.Charge.retrieve")
    @patch("payment.services.stripe.Refund.create")
    def test_administrator_cancels_paid_booking_on_check_in_day_without_refund(self, create_refund, retrieve_charge):
        from payment.services import process_payment_intent
        self._payment(Payment.Status.PROCESSING)
        retrieve_charge.return_value = stripe.StripeObject.construct_from(
            {"id": "ch_test", "receipt_url": "https://stripe.test/receipt"}, "sk_test_unit_test"
        )
        intent = {"id": "pi_test", "status": "succeeded", "latest_charge": "ch_test"}
        process_payment_intent(intent)
        Booking.objects.filter(pk=self.booking.pk).update(
            status=Booking.Status.CONFIRMED, check_in=timezone.localdate()
        )

        booking = cancel_booking(self.booking, by_admin=True)

        self.assertEqual(booking.status, Booking.Status.CANCELLED)
        # Stripe can deliver the same webhook again after the cancellation
        process_payment_intent(intent)
        create_refund.assert_not_called()

    @patch("payment.services.stripe.PaymentMethod.detach")
    def test_deletes_payment_method_already_detached_on_stripe(self, detach):
        customer = StripeCustomer.objects.create(user=self.guest, customer_id="cus_own")
        method = PaymentMethod.objects.create(
            user=self.guest, stripe_customer=customer, stripe_payment_method_id="pm_gone"
        )
        detach.side_effect = stripe.InvalidRequestError("not attached", param="payment_method")

        response = self.client.delete(reverse("payment-method-detail", args=[method.pk]))

        self.assertEqual(response.status_code, 204)
        self.assertFalse(PaymentMethod.objects.filter(pk=method.pk).exists())


@override_settings(STRIPE_CURRENCY="usd")
class TransactionHistoryTests(TestCase):
    """ Administrators' transaction history and its CSV export; no Stripe calls are made. """

    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.admin = user_model.objects.create_user(username="admin", email="admin@example.com", password="pw")
        cls.admin.groups.add(Group.objects.get_or_create(name="Administrator")[0])
        cls.manager = user_model.objects.create_user(username="manager", email="manager@example.com", password="pw")
        cls.manager.groups.add(Group.objects.get_or_create(name="Manager")[0])
        cls.guest = user_model.objects.create_user(
            username="ada", email="ada@example.com", password="pw", first_name="Ada", last_name="Lovelace"
        )
        cls.guest.groups.add(Group.objects.get_or_create(name="Guest")[0])

        room_type = RoomType.objects.create(name="Double", description="", max_guests=2, base_price=Decimal(100))
        room = Room.objects.create(room_type=room_type, room_number="101", available=True)
        today = timezone.localdate()
        cls.booking = Booking.objects.create(
            guest=cls.guest, room=room, room_type=room_type, num_guests=2, total_price=Decimal("200.00"),
            check_in=today + timedelta(days=5), check_out=today + timedelta(days=7),
        )
        card = PaymentMethod.objects.create(
            user=cls.guest,
            stripe_customer=StripeCustomer.objects.create(user=cls.guest, customer_id="cus_1"),
            stripe_payment_method_id="pm_1", card_brand="visa", last_four="4242", exp_month=12, exp_year=30,
        )
        cls.failed = Payment.objects.create(
            guest=cls.guest, booking=cls.booking, idempotency_key="k1", stripe_payment_intent_id="pi_failed",
            amount=Decimal("200.00"), status=Payment.Status.FAILED,
        )
        cls.paid = Payment.objects.create(
            guest=cls.guest, booking=cls.booking, payment_method=card, idempotency_key="k2",
            stripe_payment_intent_id="pi_paid", amount=Decimal("200.00"), status=Payment.Status.SUCCEEDED,
        )
        Receipt.objects.create(payment=cls.paid, receipt_id="ch_1", receipt_url="https://pay.stripe.com/r/1")
        # only refunds that went through count toward the amount refunded
        Refund.objects.create(payment=cls.paid, stripe_refund_id="re_1", amount=Decimal("200.00"),
                              status=Refund.Status.SUCCEEDED)
        Refund.objects.create(payment=cls.paid, stripe_refund_id="re_2", amount=Decimal("50.00"),
                              status=Refund.Status.FAILED)
        Payment.objects.filter(pk=cls.failed.pk).update(created_at=timezone.now() - timedelta(days=3))

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def test_lists_every_payment_newest_first_with_card_receipt_and_refunds(self):
        response = self.client.get(reverse("transactions"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["id"] for row in response.data], [self.paid.pk, self.failed.pk])
        paid = response.data[0]
        self.assertEqual(paid["guest_username"], "ada")
        self.assertEqual(paid["guest_name"], "Ada Lovelace")
        self.assertEqual(paid["booking"], self.booking.pk)
        self.assertEqual((paid["amount"], paid["currency"], paid["refunded"]), ("200.00", "USD", "200.00"))
        self.assertEqual((paid["card_brand"], paid["last_four"]), ("visa", "4242"))
        self.assertEqual(paid["receipt_url"], "https://pay.stripe.com/r/1")
        failed = response.data[1]
        self.assertEqual((failed["status"], failed["refunded"]), ("failed", "0.00"))
        self.assertIsNone(failed["card_brand"])
        self.assertIsNone(failed["receipt_url"])

    def test_filters_by_status_and_date(self):
        response = self.client.get(reverse("transactions"), {"status": "failed"})
        self.assertEqual([row["id"] for row in response.data], [self.failed.pk])

        today = timezone.localdate().isoformat()
        response = self.client.get(reverse("transactions"), {"date_from": today, "date_to": today})
        self.assertEqual([row["id"] for row in response.data], [self.paid.pk])

    def test_bad_filters_return_400(self):
        for bad in ({"status": "lost"}, {"date_from": "soon"}, {"date_from": "2027-01-02", "date_to": "2027-01-01"}):
            with self.subTest(bad):
                self.assertEqual(self.client.get(reverse("transactions"), bad).status_code, 400)

    def test_only_administrators_see_transactions(self):
        for user in (self.guest, self.manager):
            self.client.force_authenticate(user)
            with self.subTest(user.username):
                self.assertEqual(self.client.get(reverse("transactions")).status_code, 403)
                self.assertEqual(self.client.get(reverse("transactions-export")).status_code, 403)

    def test_exports_the_filtered_history_as_csv(self):
        response = self.client.get(reverse("transactions-export"), {"status": "succeeded"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertIn('filename="transactions.csv"', response["Content-Disposition"])
        lines = response.content.decode().splitlines()
        self.assertEqual(lines[0], ",".join(TransactionSerializer.Meta.fields))
        self.assertEqual(len(lines), 2)
        self.assertIn(",ada,Ada Lovelace,200.00,USD,succeeded,200.00,visa,4242,https://pay.stripe.com/r/1,pi_paid", lines[1])

    def test_csv_neutralizes_formulas_typed_by_guests(self):
        self.guest.first_name = "=HYPERLINK(evil)"
        self.guest.save()

        response = self.client.get(reverse("transactions-export"), {"status": "succeeded"})

        self.assertIn("'=HYPERLINK(evil) Lovelace", response.content.decode())
