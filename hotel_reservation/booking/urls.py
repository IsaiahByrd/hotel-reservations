from django.urls import path

from . import views


urlpatterns = [
    path("", views.create_booking, name="booking"),
    path("<int:pk>/cancel/", views.cancel_booking, name="booking-cancel"),
]
