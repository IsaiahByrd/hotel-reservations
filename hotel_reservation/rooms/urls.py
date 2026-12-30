from django.urls import path

from . import views

urlpatterns = [
    path("", views.list_or_create_rooms, name="room"),
    path("bulk/", views.add_rooms, name="room-bulk"),
    path("types/", views.list_or_create_room_types, name="room-type"),
    path("types/<int:pk>/", views.manage_room_type_details, name="room-type-details"),
    path("amenities/", views.list_or_create_amenities, name="amenity"),
    path("amenities/<int:pk>/", views.manage_amenity_details, name="amenity-details"),
    path("types/amenities/", views.list_or_assign_room_type_amenities, name="room-type-amenity"),
    path("types/amenities/<int:pk>/", views.manage_room_type_amenity_details, name="room-type-amenity-details"),
    path("types/prices/", views.list_or_assign_room_type_prices, name="room-type-price"),
    path("types/prices/<int:pk>/", views.manage_room_type_price_details, name="room-type-price-details"),
    path("<int:pk>/", views.manage_room_details, name="room-details"),
]