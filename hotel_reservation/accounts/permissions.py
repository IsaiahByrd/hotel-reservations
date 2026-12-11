from rest_framework import permissions


class IsGuest(permissions.BasePermission):
    """ Enforces permissions for users in the 'Guest' group. """

    def has_permission(self, request, view):
        # check that the user is logged in first
        if not request.user or not request.user.is_authenticated:
            return False

        # check if user is in the 'Guest' group
        return request.user.groups.filter(name="Guest").exists()

    def has_object_permission(self, request, view, obj):
        # guests can only access their own account
        return obj.user == request.user


class IsManager(permissions.BasePermission):
    """ Enforces permissions for users in the 'Manager' group. """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        return request.user.groups.filter(name="Manager").exists()

    def has_object_permission(self, request, view, obj):
        return True # hotel managers have access to guest info as well


class IsAdministrator(permissions.BasePermission):
    """ Enforces permissions for users in the 'Administrator' group. """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        return request.user.groups.filter(name="Administrator").exists()

    def has_object_permission(self, request, view, obj):
        return True