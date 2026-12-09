from django.urls import path

from . import views


urlpatterns = [
    path("<int:room_num>/", views.search_room, name="search-room-num"),
    path("dashboard/", views.view_all_rooms, name="dashboard"),
    path("", views.create_room, name="create-room")
]