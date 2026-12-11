from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from booking.models import Booking
from payment.models import Payment, Receipt
from rooms.models import Room, RoomType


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

    @patch("payment.services.stripe.PaymentIntent.create")
    def test_creates_payment_intent_using_booking_amount_and_idempotency(self, create_intent):
        create_intent.return_value = {
            "id": "pi_test_123",
            "client_secret": "pi_test_123_secret_value",
            "status": "requires_payment_method",
        }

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
        retrieve_intent.return_value = {
            "id": "pi_existing",
            "client_secret": "pi_existing_secret",
            "status": "requires_action",
        }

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
        retrieve_charge.return_value = {
            "id": "ch_test_123",
            "receipt_url": "https://stripe.test/receipt",
        }
        construct_event.return_value = {
            "type": "payment_intent.succeeded",
            "data": {
                "object": {
                    "id": "pi_webhook",
                    "status": "succeeded",
                    "latest_charge": "ch_test_123",
                }
            },
        }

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
