from accounts.permissions import IsAdministrator
from django.http import Http404
from payment import services as payment_services
from payment.views import PaymentProviderUnavailable, PaymentServiceUnavailable
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.status import HTTP_200_OK, HTTP_201_CREATED

from . import services
from .permissions import CanBook
from .serializers import (
    AvailabilitySearchSerializer,
    AvailableRoomTypeSerializer,
    BookingListFilterSerializer,
    BookingSerializer,
)


def _is_admin(request):
    return IsAdministrator().has_permission(request=request, view=None)


def _get_visible_booking(request, pk: int):
    """ Get a booking the user owns, or any booking for administrators. """
    booking = services.get_booking(pk)
    if booking.guest != request.user and not _is_admin(request):
        raise Http404
    return booking


@api_view(["GET", "POST"])
@permission_classes([CanBook])
def list_or_create_bookings(request):
    """ List the user's bookings (all bookings for administrators) or book a room. """

    if request.method == "GET":
        filters = BookingListFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        guest = None if _is_admin(request) else request.user
        bookings = services.list_bookings(guest=guest, **filters.validated_data)
        return Response(BookingSerializer(bookings, many=True).data, status=HTTP_200_OK)

    serializer = BookingSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    serializer.save(guest=request.user)
    return Response(serializer.data, status=HTTP_201_CREATED)


@api_view(["GET", "PATCH"])
@permission_classes([CanBook])
def manage_booking_details(request, pk: int):
    """ View or change a booking. Guests can only access their own. """

    booking = _get_visible_booking(request, pk)
    if request.method == "GET":
        return Response(BookingSerializer(booking).data, status=HTTP_200_OK)

    serializer = BookingSerializer(booking, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save(by_admin=_is_admin(request))
    return Response(serializer.data, status=HTTP_200_OK)


@api_view(["POST"])
@permission_classes([CanBook])
def cancel_booking(request, pk: int):
    """ Cancel a booking. Guests can only cancel their own. """

    booking = _get_visible_booking(request, pk)
    try:
        booking = services.cancel_booking(booking, by_admin=_is_admin(request))
    except services.BookingError as exc:
        raise ValidationError({"detail": str(exc)}) from exc
    except payment_services.PaymentConfigurationError as exc:
        raise PaymentServiceUnavailable(str(exc)) from exc
    except payment_services.PaymentProviderError as exc:
        raise PaymentProviderUnavailable(str(exc)) from exc

    return Response(BookingSerializer(booking).data, status=HTTP_200_OK)


@api_view(["GET"])
@permission_classes([CanBook])
def search_room_types(request):
    """ Room types with a free room for the given dates and guest count, ignoring the booking being changed. """

    search = AvailabilitySearchSerializer(data=request.query_params)
    search.is_valid(raise_exception=True)
    stay = dict(search.validated_data)
    booking_id = stay.pop("booking", None)
    ignore = _get_visible_booking(request, booking_id) if booking_id is not None else None
    room_types = services.available_room_types(**stay, ignore=ignore)
    data = AvailableRoomTypeSerializer(room_types, many=True, context=stay).data
    return Response(data, status=HTTP_200_OK)
