from django.db import IntegrityError
from django.db.models.deletion import ProtectedError
from django.http import Http404, JsonResponse
from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.utils.deprecation import MiddlewareMixin
from rest_framework.exceptions import APIException, ValidationError


class RoomConstraintErrorMiddleware(MiddlewareMixin):
    """Return consistent JSON errors for the rooms API."""

    messages = {
        "unique_amenities_per_room": "This amenity is already assigned to this room type.",
        "exclude_overlapping_room_type_prices": "This price period overlaps another period for this room type.",
    }

    def process_exception(self, request, error):
        if not request.path.startswith("/api/v1/rooms/"):
            return None

        if isinstance(error, IntegrityError):
            cause = error.__cause__
            diagnostic = getattr(cause, "diag", None)
            constraint_name = getattr(diagnostic, "constraint_name", None)
            message = self.messages.get(constraint_name)
            if message is None:
                return None

            return JsonResponse({"detail": message}, status=400)

        if isinstance(error, Http404):
            return JsonResponse({"detail": "Not found."}, status=404)

        if isinstance(error, ValidationError):
            return JsonResponse(error.detail, status=error.status_code)

        if isinstance(error, ProtectedError):
            return JsonResponse(
                {"detail": "This record is still referenced and cannot be deleted."},
                status=409
            )

        if isinstance(error, DjangoPermissionDenied):
            return JsonResponse(
                {"detail": "You do not have permission to perform this action."},
                status=403
            )

        if isinstance(error, APIException):
            return JsonResponse({"detail": error.detail}, status=error.status_code)

        return None

    def process_response(self, request, response):
        if request.path.startswith("/api/v1/rooms/") and response.status_code == 404:
            return JsonResponse({"detail": "Not found."}, status=404)
        
        return response
