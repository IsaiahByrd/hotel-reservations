from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateRangeField, RangeOperators
from django.db import models

from rooms.models import Room, RoomType

class Booking(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED = "cancelled", "Cancelled"

    guest = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    # prevent deleting a room/room type if a booking exists
    room = models.ForeignKey(Room, on_delete=models.PROTECT)
    room_type = models.ForeignKey(RoomType, on_delete=models.PROTECT)
    check_in = models.DateField()
    check_out = models.DateField()
    num_guests = models.IntegerField()
    total_price = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    # metadata for tracking
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    cancelled_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                # hotels operate on nights so a check-out day can be on the same day as another booking's check-in
                condition=models.Q(check_out__gte=models.F("check_in")),
                name="check_out_after_check_in",
                violation_error_message="Check out date must be on or after check in date."
            ),
            models.UniqueConstraint(
                name="unique_booking_dates",
                fields=["room", "check_in", "check_out"],
                violation_error_message="Booking dates must be unique."
            ),
            models.CheckConstraint(
                condition=models.Q(total_price__gte=0),
                name="total_price_non_negative",
                violation_error_message="Price cannot be negative."
            ),
            models.CheckConstraint(
                condition=models.Q(num_guests__gt=0),
                name="num_guests_one_or_more",
                violation_error_message="Booking must be for at least one guest."
            ),
            # utilize postgres GIST to exclude overlapping bookings that normal constraint wouldn't catch
            # e.g. 12/10/26 - 12/15/26 wouldn't exclude 12/11/26 - 12/14/26 with just a unique constraint
            ExclusionConstraint(
                name="exclude_overlapping_bookings",
                expressions=[
                    (models.F("room"), RangeOperators.EQUAL),
                    (
                        models.Func(
                            models.F("check_in"),
                            models.F("check_out"),
                            models.Value("[)"),
                            function="DATERANGE",
                            output_field=DateRangeField()
                        ),
                        RangeOperators.OVERLAPS
                    )
                ],
                condition=~models.Q(status="cancelled")
            )
        ]