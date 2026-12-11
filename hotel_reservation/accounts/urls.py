from django.urls import path

from .views import UserCreateView, UserDetailView

app_name = "accounts"

urlpatterns = [
    path("register/", UserCreateView.as_view(), name="register"),
    path("users/<int:user_id>/", UserDetailView.as_view(), name="user-detail"),
]
