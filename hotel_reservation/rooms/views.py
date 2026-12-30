from accounts.permissions import IsAdministrator, IsManager
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.status import HTTP_200_OK, HTTP_201_CREATED, HTTP_204_NO_CONTENT

from . import services
from .permissions import CanManageRooms


def _request_context(request):
    return {"request": request}


def _is_staff(request):
    """ Managers and administrators see every room, even if they're also in the Guest group. """
    return any(
        permission().has_permission(request, None)
        for permission in (IsManager, IsAdministrator, IsAdminUser)
    )


@api_view(["GET", "POST"])
@permission_classes([CanManageRooms])
def list_or_create_rooms(request):
    """ List rooms or create one. Optional filtering by availability for staff. """

    context = _request_context(request)
    if request.method == "GET":
        is_guest = not _is_staff(request)

        if is_guest:
            rooms = services.list_rooms(context=context)
        else:
            available = request.query_params.get("available") # optional param to view open/closed rooms
            room_num = request.query_params.get("num") # optional param to view a room on room_number
            if available is not None:
                available = available.lower() == "true"

            rooms = services.list_rooms(available=available, room_num=room_num, guest=False, context=context)

        return Response(rooms, status=HTTP_200_OK)
    else: # POST
        room = services.create_room(request.data, context=context)
        return Response(room, status=HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([CanManageRooms])
def add_rooms(request):
    """ Add rooms on a floor; they get the floor's lowest free numbers. """

    rooms = services.add_rooms(request.data, context=_request_context(request))
    return Response(rooms, status=HTTP_201_CREATED)


@api_view(["GET", "PUT", "PATCH", "DELETE"])
@permission_classes([CanManageRooms])
def manage_room_details(request, pk: int):
    """ View or manage a room by its room number. """

    context = _request_context(request)
    if request.method == "GET":
        is_guest = not _is_staff(request)
        room = services.get_room(pk, guest=is_guest, context=context)
        return Response(room, status=HTTP_200_OK)
    elif request.method == "DELETE":
        services.delete_room(pk)
        return Response(status=HTTP_204_NO_CONTENT)
    else: # PUT or PATCH
        room = services.update_room(
            pk,
            request.data,
            partial=request.method == "PATCH",
            context=context,
        )
        return Response(room, status=HTTP_200_OK)


@api_view(["GET", "POST"])
@permission_classes([CanManageRooms])
def list_or_create_room_types(request):
    """ List room types or create one. """

    context = _request_context(request)
    if request.method == "GET":
        room_types = services.list_room_types(context=context)
        return Response(room_types, status=HTTP_200_OK)

    room_type = services.create_room_type(request.data, context=context)
    return Response(room_type, status=HTTP_201_CREATED)


@api_view(["GET", "PUT", "PATCH", "DELETE"])
@permission_classes([CanManageRooms])
def manage_room_type_details(request, pk: int):
    """ View, update, or delete a room type. """

    context = _request_context(request)
    if request.method == "GET":
        room_type = services.get_room_type(pk, context=context)
        return Response(room_type, status=HTTP_200_OK)
    elif request.method == "DELETE":
        services.delete_room_type(pk)
        return Response(status=HTTP_204_NO_CONTENT)
    else: # PUT or PATCH
        room_type = services.update_room_type(
            pk,
            request.data,
            partial=request.method == "PATCH",
            context=context,
        )
        return Response(room_type, status=HTTP_200_OK)


@api_view(["GET", "POST"])
@permission_classes([CanManageRooms])
def list_or_create_amenities(request):
    """ List amenities or create one. """

    if request.method == "GET":
        return Response(services.list_amenities(), status=HTTP_200_OK)
    else: # POST
        amenity = services.create_amenity(request.data)
        return Response(amenity, status=HTTP_201_CREATED)


@api_view(["GET", "PUT", "PATCH", "DELETE"])
@permission_classes([CanManageRooms])
def manage_amenity_details(request, pk: int):
    """ View, update, or delete an amenity. """

    if request.method == "GET":
        return Response(services.get_amenity(pk), status=HTTP_200_OK)
    elif request.method == "DELETE":
        services.delete_amenity(pk)
        return Response(status=HTTP_204_NO_CONTENT)
    else: # PUT or PATCH
        amenity = services.update_amenity(
            pk,
            request.data,
            partial=request.method == "PATCH",
        )
        return Response(amenity, status=HTTP_200_OK)


@api_view(["GET", "POST"])
@permission_classes([CanManageRooms])
def list_or_assign_room_type_amenities(request):
    """ List room-type amenity assignments or create one. """

    if request.method == "GET":
        assignments = services.list_room_type_amenities()
        return Response(assignments, status=HTTP_200_OK)
    else: # POST
        assignment = services.create_room_type_amenity(request.data)
        return Response(assignment, status=HTTP_201_CREATED)


@api_view(["GET", "PUT", "PATCH", "DELETE"])
@permission_classes([CanManageRooms])
def manage_room_type_amenity_details(request, pk: int):
    """ View, update, or delete a room-type amenity assignment. """

    if request.method == "GET":
        assignment = services.get_room_type_amenity(pk)
        return Response(assignment, status=HTTP_200_OK)
    elif request.method == "DELETE":
        services.delete_room_type_amenity(pk)
        return Response(status=HTTP_204_NO_CONTENT)
    else:
        assignment = services.update_room_type_amenity(
            pk,
            request.data,
            partial=request.method == "PATCH",
        )
        return Response(assignment, status=HTTP_200_OK)


@api_view(["GET", "POST"])
@permission_classes([CanManageRooms])
def list_or_assign_room_type_prices(request):
    """ List room-type prices or assign one. """

    if request.method == "GET":
        prices = services.list_room_type_prices()
        return Response(prices, status=HTTP_200_OK)
    else: # POST
        price = services.create_room_type_price(request.data)
        return Response(price, status=HTTP_201_CREATED)


@api_view(["GET", "PUT", "PATCH", "DELETE"])
@permission_classes([CanManageRooms])
def manage_room_type_price_details(request, pk: int):
    """ View, update, or delete a room-type price. """

    if request.method == "GET":
        price = services.get_room_type_price(pk)
        return Response(price, status=HTTP_200_OK)
    elif request.method == "DELETE":
        services.delete_room_type_price(pk)
        return Response(status=HTTP_204_NO_CONTENT)
    else: # PUT or PATCH
        price = services.update_room_type_price(
            pk,
            request.data,
            partial=request.method == "PATCH",
        )
        return Response(price, status=HTTP_200_OK)
