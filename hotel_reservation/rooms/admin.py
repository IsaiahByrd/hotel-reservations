from django.contrib import admin

from .models import Room, RoomType, Amenity, RoomTypeAmenity, RoomTypePrice


admin.site.register([Room, RoomType, Amenity, RoomTypeAmenity, RoomTypePrice])