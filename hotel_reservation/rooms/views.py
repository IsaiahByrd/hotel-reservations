from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser
from rest_framework.status import HTTP_200_OK, HTTP_201_CREATED

from . import services
from accounts.permissions import IsGuest, IsManager, IsAdministrator


# GET /api/v1/rooms/dashboard/
@api_view(["GET"])
@permission_classes([IsGuest | IsManager | IsAdministrator | IsAdminUser]) # enforce group permission or admin superuser
def view_all_rooms(request):
    """ View to search all available rooms. """

    is_guest = IsGuest().has_permission(request=request, view=None)

    if is_guest: # Guest access to view open rooms
        return JsonResponse({"rooms": services.search_rooms()}, status=HTTP_200_OK)
    else: # Hotel Manager access to viewing or filtering on all open or closed rooms
        # optional filter for only the open rooms; true for open, false for occupied, unset for all rooms
        available = request.query_params.get("available")
        if available is not None:
            available = available.lower() == "true" # convert from string query param to bool

        return JsonResponse({"rooms": services.search_rooms(available, guest=False)}, status=HTTP_200_OK)


# GET /api/v1/rooms/{num}/
@api_view(["GET"])
@permission_classes([IsGuest | IsManager | IsAdministrator | IsAdminUser])
def search_room(request, room_num: int):
    """ Guest view to search a specific room. """

    return JsonResponse(services.search_room_by_num(room_num), status=HTTP_200_OK)


# POST /api/v1/rooms/
@api_view(["POST"])
@permission_classes([IsManager | IsAdministrator | IsAdminUser])
def create_room(request):
    """ Manager view to create a room. """

    body = request.data
    return JsonResponse(services.create_room(body), status=HTTP_201_CREATED)