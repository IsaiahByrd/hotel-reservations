from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateRangeField, RangeOperators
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
                name="base_price_non_negative",
                violation_error_message="Price cannot be negative."
            ),
            models.CheckConstraint(
                condition=models.Q(max_guests__gt=0),
                name="max_guests_one_or_more",
                violation_error_message="Must accommodate at least one guest."
            )
        ]


class Amenity(models.Model):
    name = models.CharField(max_length=50)
    description = models.TextField()


class RoomTypeAmenity(models.Model):
    """ Many-to-many junction table for assigning amenities to different room types. """

    room_type = models.ForeignKey(RoomType, on_delete=models.CASCADE)
    amenity = models.ForeignKey(Amenity, on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                name="unique_amenities_per_room",
                fields=["room_type", "amenity"],
                violation_error_message="A room type cannot have duplicates of an amenity."
            )
        ]


class RoomTypePrice(models.Model):
    """ Stores date-specific/seasonal pricing additions to the base price. """

    room_type = models.ForeignKey(RoomType, on_delete=models.CASCADE)
    price_per_night = models.DecimalField(max_digits=10, decimal_places=2)
    start_date = models.DateField()
    end_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True) # metadata to help organize created pricings

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(price_per_night__gte=0),
                name="price_per_night_non_negative",
                violation_error_message="Price cannot be negative."
            ),
            models.CheckConstraint(
                condition=models.Q(end_date__gt=models.F("start_date")),
                name="end_date_after_start_date",
                violation_error_message="End date must be after start date."
            ),
            ExclusionConstraint(
                name="exclude_overlapping_room_type_prices",
                expressions=[
                    (models.F("room_type"), RangeOperators.EQUAL),
                    (
                        models.Func(
                            models.F("start_date"),
                            models.F("end_date"),
                            models.Value("[)"),
                            function="DATERANGE",
                            output_field=DateRangeField()
                        ),
                        RangeOperators.OVERLAPS
                    )
                ]
            )
        ]


class Room(models.Model):
    room_type = models.ForeignKey(RoomType, on_delete=models.PROTECT)
    room_number = models.CharField(max_length=10, unique=True)
    available = models.BooleanField()
