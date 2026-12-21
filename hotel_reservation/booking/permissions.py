from accounts.permissions import IsAdministrator, IsGuest, IsManager
from rest_framework.permissions import BasePermission


class CanBook(BasePermission):
    """ Allow bookings for guests, managers and administrators. """

    def has_permission(self, request, view):
        return any(
            permission().has_permission(request, view)
            for permission in (IsGuest, IsManager, IsAdministrator)
        )
