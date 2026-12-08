from django.db import models


class RoomType(models.Model):
    name = models.CharField(max_length=50)
    description = models.TextField()
    max_guests = models.IntegerField()
    base_price = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(base_price__gte=0),
                name="price_non_negative",
                violation_error_message="Price cannot be negative."
            ),
            models.CheckConstraint(
                condition=models.Q(max_guests__gt=0),
                name="max_guests_one_or_more",
                violation_error_message="Max guests must be one or more."
            )
        ]


class Room(models.Model):
    room_type = models.ForeignKey(RoomType, on_delete=models.CASCADE)
    room_number = models.CharField(max_length=10)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    available = models.BooleanField()
