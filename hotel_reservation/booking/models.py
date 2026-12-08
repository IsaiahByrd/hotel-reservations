from django.contrib.auth.models import User
from django.db import models

from rooms.models import Room

class Booking(models.Model):
    guest = models.ForeignKey(User, on_delete=models.CASCADE)
    room = models.ForeignKey(Room, on_delete=models.CASCADE)
    check_in = models.DateField()
    check_out = models.DateField()
    num_guests = models.IntegerField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(check_out__gt=models.F("check_in")),
                name="check_out_after_check_in",
                violation_error_message="Check out date must be after check in date."
            ),
            models.UniqueConstraint(
                name="unique_booking_dates",
                fields=["room", "check_in", "check_out"],
                violation_error_message="Booking dates must be unique."
            )
        ]