from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.status import HTTP_200_OK

from . import services
from accounts.permissions import IsGuest, IsManager, IsAdministrator


# GET /api/v1/rooms/search/
@api_view(["GET"])
@permission_classes([IsGuest])
def search_rooms(request):
    """ Guest view to search all available rooms. """
    return JsonResponse(services.search_rooms(), HTTP_200_OK)


# GET /api/v1/rooms/search/{num}
@api_view(["GET"])
@permission_classes([IsGuest])
def search_room(request, room_num: int):
    """ Guest view to search a specific room. """
    return JsonResponse(services.search_rooms(room_num), HTTP_200_OK)


# GET /api/v1/rooms/dashboard/
@api_view(["GET"])
@permission_classes([IsManager])
def view_all_rooms(request):
    """ Hotel Manager view for viewing or filtering on all open or closed rooms. """
    # optional filter for only the open rooms; true for open, false for occupied, unset for all rooms
    available = request.query_params.get("available")
    return JsonResponse(services.search_rooms(available), HTTP_200_OK)
