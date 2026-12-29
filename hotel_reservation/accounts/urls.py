from django.urls import path

from .views import UserCreateView, UserDetailView, UserListView, UserRoleView

app_name = "accounts"

urlpatterns = [
    path("register/", UserCreateView.as_view(), name="register"),
    path("users/", UserListView.as_view(), name="user-list"),
    path("users/<int:user_id>/", UserDetailView.as_view(), name="user-detail"),
    path("users/<int:user_id>/role/", UserRoleView.as_view(), name="user-role"),
]
