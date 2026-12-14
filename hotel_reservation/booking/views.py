from django.http import Http404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.status import HTTP_200_OK, HTTP_201_CREATED

from accounts.permissions import IsAdministrator
from payment import services as payment_services
from payment.views import PaymentProviderUnavailable, PaymentServiceUnavailable
from . import services
from .permissions import CanBook
from .serializers import BookingSerializer


@api_view(["POST"])
@permission_classes([CanBook])
def create_booking(request):
    """ Book a room of the requested type for the logged-in user. """

    serializer = BookingSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    serializer.save(guest=request.user)
    return Response(serializer.data, status=HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([CanBook])
def cancel_booking(request, pk: int):
    """ Cancel a booking. Guests can only cancel their own. """

    booking = services.get_booking(pk)
    is_admin = IsAdministrator().has_permission(request=request, view=None)
    if booking.guest != request.user and not is_admin:
        raise Http404

    try:
        booking = services.cancel_booking(booking)
    except services.BookingError as exc:
        raise ValidationError({"detail": str(exc)}) from exc
    except payment_services.PaymentConfigurationError as exc:
        raise PaymentServiceUnavailable(str(exc)) from exc
    except payment_services.PaymentProviderError as exc:
        raise PaymentProviderUnavailable(str(exc)) from exc

    return Response(BookingSerializer(booking).data, status=HTTP_200_OK)
