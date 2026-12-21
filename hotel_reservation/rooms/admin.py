from django.contrib import admin

from .models import Amenity, Room, RoomType, RoomTypeAmenity, RoomTypePrice

admin.site.register([Room, RoomType, Amenity, RoomTypeAmenity, RoomTypePrice])