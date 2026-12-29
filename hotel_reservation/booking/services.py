from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from payment.services import PaymentError, refund_booking_payment
from rooms.models import Room, RoomType

from booking.models import Booking


class BookingError(Exception):
    """ A booking rule was broken. """


class RoomUnavailable(BookingError):
    """ No room of the requested type is free. """


def overlapping_bookings(check_in: date, check_out: date):
    """ Non-cancelled bookings that overlap the given dates. """
    return Booking.objects.exclude(status=Booking.Status.CANCELLED).filter(
        check_in__lt=check_out, check_out__gt=check_in
    )


def available_rooms(room_type: RoomType, check_in: date, check_out: date, ignore: Booking | None = None):
    """ Free rooms of a room type for the given dates, optionally ignoring one booking. """
    taken = overlapping_bookings(check_in, check_out)
    if ignore is not None:
        taken = taken.exclude(pk=ignore.pk)
    return (
        Room.objects.filter(room_type=room_type, available=True)
        .exclude(id__in=taken.values("room_id"))
        .order_by("room_number")
    )


def available_room_types(check_in: date, check_out: date, num_guests: int, ignore: Booking | None = None):
    """ Room types that fit the guests and have a free room for the given dates, optionally ignoring one booking. """
    taken = overlapping_bookings(check_in, check_out)
    if ignore is not None:
        taken = taken.exclude(pk=ignore.pk)
    free_room = Room.objects.filter(room_type=OuterRef("pk"), available=True).exclude(
        id__in=taken.values("room_id")
    )
    return (
        RoomType.objects.filter(max_guests__gte=num_guests)
        .filter(Exists(free_room))
        .order_by("base_price", "id")
    )


def calculate_price(room_type: RoomType, check_in: date, check_out: date) -> Decimal:
    """ Base price times the number of nights. """
    nights = (check_out - check_in).days
    return room_type.base_price * nights


def validate_stay(room_type: RoomType, check_in: date, check_out: date, num_guests: int) -> None:
    """ Check dates and guest count. """
    if check_out <= check_in:
        raise BookingError("Check-out date must be after check-in date.")
    if check_in < timezone.localdate():
        raise BookingError("Check-in date cannot be in the past.")
    if num_guests < 1:
        raise BookingError("A booking must be for at least one guest.")
    if num_guests > room_type.max_guests:
        raise BookingError(f"{room_type.name} rooms hold at most {room_type.max_guests} guests.")


def before_check_in_day(booking: Booking) -> bool:
    """ True until the day before check-in. """
    return timezone.localdate() < booking.check_in


def is_refundable(booking: Booking) -> bool:
    """ Paid bookings get a full refund if cancelled before check-in day. """
    return booking.status == Booking.Status.CONFIRMED and before_check_in_day(booking)


def save_in_free_room(booking: Booking, rooms) -> Booking:
    """ Save the booking in the first of the given rooms that is still free. """
    for room in rooms:
        booking.room = room
        try:
            with transaction.atomic():
                # lock the room so simultaneous bookings take turns
                Room.objects.select_for_update().get(pk=room.pk)
                booking.save()
                return booking
        except IntegrityError as exc:
            if "exclude_overlapping_bookings" not in str(exc):
                raise
            # room was just taken, try the next one

    raise RoomUnavailable(f"No {booking.room_type.name} rooms are available for those dates.")


def create_booking(guest, room_type: RoomType, check_in: date, check_out: date, num_guests: int) -> Booking:
    """ Create a pending booking in the first free room of the room type. """
    validate_stay(room_type, check_in, check_out, num_guests)
    booking = Booking(
        guest=guest,
        room_type=room_type,
        check_in=check_in,
        check_out=check_out,
        num_guests=num_guests,
        total_price=calculate_price(room_type, check_in, check_out),
    )
    return save_in_free_room(booking, available_rooms(room_type, check_in, check_out))


@transaction.atomic
def modify_booking(booking: Booking, by_admin: bool = False, **changes) -> Booking:
    """ Change a booking's dates, room type or guest count. """
    # lock the booking so it can't be paid or cancelled midway
    booking = Booking.objects.select_for_update().get(pk=booking.pk)
    if booking.status == Booking.Status.CANCELLED:
        raise BookingError("Cancelled bookings cannot be changed.")
    if booking.check_in < timezone.localdate():
        raise BookingError("This stay has already started.")
    # stops guests moving a stay to get a refund they no longer qualify for
    is_paid = booking.status == Booking.Status.CONFIRMED
    if is_paid and not by_admin and not before_check_in_day(booking):
        raise BookingError("Paid bookings cannot be changed on check-in day.")

    old_stay = (booking.room_type, booking.check_in, booking.check_out)
    for field, value in changes.items():
        setattr(booking, field, value)
    new_stay = (booking.room_type, booking.check_in, booking.check_out)
    validate_stay(*new_stay, booking.num_guests)

    if new_stay == old_stay:
        booking.save()
        return booking

    price = calculate_price(*new_stay)
    if is_paid and price != booking.total_price:
        raise BookingError("Changing the price of a paid booking is not supported yet.")
    booking.total_price = price

    # keep the same room if it is free
    rooms = available_rooms(*new_stay, ignore=booking)
    rooms = sorted(rooms, key=lambda room: room.pk != booking.room_id)
    return save_in_free_room(booking, rooms)


def filter_bookings(bookings, search=None, room_number=None, status=None, date_from=None, date_to=None):
    """ Narrow bookings by guest name, username or email, room, status or dates. """
    for word in (search or "").split():
        bookings = bookings.filter(
            Q(guest__first_name__icontains=word)
            | Q(guest__last_name__icontains=word)
            | Q(guest__username__icontains=word)
            | Q(guest__email__icontains=word)
        )
    if room_number:
        bookings = bookings.filter(room__room_number=room_number)
    if status:
        bookings = bookings.filter(status=status)
    # keep any stay that touches the date range
    if date_from:
        bookings = bookings.filter(check_out__gte=date_from)
    if date_to:
        bookings = bookings.filter(check_in__lte=date_to)
    return bookings


def list_bookings(guest=None, when=None, sort=None, **filters):
    """ Bookings by check-in date unless sorted, optionally for one guest and filtered. """
    # the serializer shows guest, room and room type names
    bookings = Booking.objects.select_related("guest", "room", "room_type").order_by("-check_in", "-id")
    if guest is not None:
        bookings = bookings.filter(guest=guest)

    # cancelled bookings count as past
    is_past = Q(check_out__lt=timezone.localdate()) | Q(status=Booking.Status.CANCELLED)
    if when == "upcoming":
        bookings = bookings.exclude(is_past).order_by("check_in", "id")
    elif when == "past":
        bookings = bookings.filter(is_past)

    if sort:
        bookings = bookings.order_by(sort, "id")
    return filter_bookings(bookings, **filters)


def get_booking(pk: int) -> Booking:
    """ Get a booking by id or raise a 404. """
    return get_object_or_404(Booking, pk=pk)


def cancel_booking(booking: Booking, by_admin: bool = False) -> Booking:
    """ Cancel a booking, refund or void its payment, and free its dates; raises payment.services.PaymentError. """
    with transaction.atomic():
        # lock the booking so it can't be paid, changed or cancelled twice midway
        booking = Booking.objects.select_for_update().get(pk=booking.pk)
        if booking.status == Booking.Status.CANCELLED:
            raise BookingError("This booking is already cancelled.")
        if booking.check_in < timezone.localdate() and not by_admin:
            raise BookingError("This stay has already started.")
        is_paid = booking.status == Booking.Status.CONFIRMED
        if is_paid and not by_admin and not before_check_in_day(booking):
            raise BookingError("Paid bookings can't be cancelled on or after check-in day.")

        try:
            # administrators can cancel paid bookings late, but without a refund
            if not is_paid or is_refundable(booking):
                refund_booking_payment(booking)
        except PaymentError as exc:
            # raised after the transaction commits, so failed refund attempts stay recorded for retries
            payment_error = exc
        else:
            booking.status = Booking.Status.CANCELLED
            booking.cancelled_at = timezone.now()
            booking.save(update_fields=["status", "cancelled_at", "updated_at"])
            return booking

    raise payment_error
