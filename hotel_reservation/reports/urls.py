from django.urls import path

from . import views

urlpatterns = [
    path("", views.occupancy_and_revenue, name="report"),
    path("export/", views.export_occupancy_and_revenue, name="report-export"),
]
