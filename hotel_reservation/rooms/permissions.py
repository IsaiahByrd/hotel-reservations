from rest_framework.permissions import SAFE_METHODS, BasePermission, IsAdminUser

from accounts.permissions import IsAdministrator, IsGuest, IsManager


class CanManageRooms(BasePermission):
    """ Allow room data reads for guests and writes to managers/admins. """

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            permission_classes = (IsGuest, IsManager, IsAdministrator, IsAdminUser)
        else:
            permission_classes = (IsManager, IsAdministrator, IsAdminUser)

        return any(
            permission().has_permission(request, view)
            for permission in permission_classes
        )
