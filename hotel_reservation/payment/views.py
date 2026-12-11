import stripe
from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.status import HTTP_201_CREATED

from . import services
from .serializers import CreatePaymentIntentSerializer
from booking.models import Booking


class PaymentServiceUnavailable(APIException):
    """ Return a safe response when Stripe configuration is unavailable. """

    status_code = 503
    default_detail = "Payment service is temporarily unavailable."
    default_code = "payment_service_unavailable"


class PaymentProviderUnavailable(APIException):
    """ Return a safe response for Stripe API failures. """

    status_code = 502
    default_detail = "Stripe could not process the payment request."
    default_code = "stripe_error"


class PaymentConflict(APIException):
    """ Return a conflict when the booking or idempotency key cannot be reused. """

    status_code = 409
    default_detail = "The payment request conflicts with the booking's current state."
    default_code = "payment_conflict"


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def create_payment_intent(request):
    """ Start a payment for the authenticated user's pending booking. """

    serializer = CreatePaymentIntentSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    idempotency_key = request.headers.get("Idempotency-Key", "").strip()
    if not idempotency_key or len(idempotency_key) > 200:
        raise ValidationError("Provide an Idempotency-Key header of at most 200 characters.")

    try:
        result = services.create_payment_intent(
            user=request.user,
            booking_id=serializer.validated_data["booking_id"],
            idempotency_key=idempotency_key,
        )
    except Booking.DoesNotExist as exc:
        raise NotFound("Booking not found.") from exc
    except services.BookingAlreadyPaid as exc:
        raise PaymentConflict(str(exc)) from exc
    except services.PaymentRequestConflict as exc:
        raise PaymentConflict({"idempotency_key": str(exc)}) from exc
    except services.PaymentConfigurationError as exc:
        raise PaymentServiceUnavailable(str(exc)) from exc
    except services.PaymentProviderError as exc:
        raise PaymentProviderUnavailable(str(exc)) from exc
    
    return Response(result, status=HTTP_201_CREATED)


@csrf_exempt
@require_POST
def stripe_webhook(request):
    """ Validate Stripe's signature and apply PaymentIntent lifecycle events. """

    if not settings.STRIPE_WEBHOOK_SECRET:
        return HttpResponse("Webhook is not configured.", status=503)
    
    try:
        event = stripe.Webhook.construct_event(
            request.body,
            request.headers.get("Stripe-Signature", ""),
            settings.STRIPE_WEBHOOK_SECRET,
        )
    except (ValueError, stripe.SignatureVerificationError):
        return HttpResponse("Invalid Stripe webhook.", status=400)

    event_type = event.get("type")
    if event_type in {
        "payment_intent.requires_payment_method",
        "payment_intent.requires_confirmation",
        "payment_intent.requires_action",
        "payment_intent.processing",
        "payment_intent.succeeded",
        "payment_intent.canceled",
        "payment_intent.payment_failed",
    }:
        try:
            services.configure_stripe()
            services.process_payment_intent(
                event["data"]["object"],
                failed=event_type == "payment_intent.payment_failed",
            )
        except services.PaymentConfigurationError:
            return HttpResponse("Payment service is not configured.", status=503)
        except services.PaymentProviderError:
            return HttpResponse("Could not update payment.", status=503)

    return JsonResponse({"received": True})
