from django.urls import path

from . import views


urlpatterns = [
    path("", views.list_or_create_bookings, name="booking"),
    path("search/", views.search_room_types, name="booking-search"),
    path("<int:pk>/", views.manage_booking_details, name="booking-details"),
    path("<int:pk>/cancel/", views.cancel_booking, name="booking-cancel"),
]
