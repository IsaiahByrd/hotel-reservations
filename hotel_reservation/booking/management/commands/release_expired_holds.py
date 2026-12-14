""" Django management command to release expired booking holds """

from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from booking.models import Booking
from booking.services import BookingError, cancel_booking
from payment.models import Payment
from payment.services import PaymentError, sync_booking_payments


class Command(BaseCommand):
    """ Cancel pending bookings whose payment hold has expired. """

    help = "Release rooms held by unpaid bookings older than BOOKING_HOLD_MINUTES."

    def handle(self, *args, **options):
        # shortcut: polled by cron, so holds release up to one cron interval late
        # cutoff is the oldest booking that is still valid, so any booking older than that is expired
        cutoff = timezone.now() - timedelta(minutes=settings.BOOKING_HOLD_MINUTES)
        expired_bookings = Booking.objects.filter(status=Booking.Status.PENDING, created_at__lt=cutoff)

        released_count = 0
        for booking in expired_bookings:
            try:
                # a missed webhook could leave a paid booking looking unpaid, so ask Stripe first
                sync_booking_payments(booking)
                booking.refresh_from_db()
                still_processing = booking.payment_set.filter(status=Payment.Status.PROCESSING).exists()
                # paid, or a payment Stripe is still processing that may succeed: leave it to the webhook
                if booking.status != Booking.Status.PENDING or still_processing:
                    continue
                cancel_booking(booking)
            except (BookingError, PaymentError) as exc:
                # keep going so one Stripe failure doesn't block every other hold
                self.stderr.write(f"Could not release booking {booking.pk}: {exc}")
                continue
            released_count += 1

        self.stdout.write(f"Released {released_count} expired booking hold(s).")
