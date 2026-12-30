""" Occupancy and revenue over time, grouped by day, week or month. """

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from booking.models import Booking
from django.db.models import Sum
from django.db.models.functions import TruncDate
from payment.models import Payment, Refund
from rooms.models import Room

PERIODS = ("day", "week", "month")
# about two years of days, so one request stays quick
MAX_DAYS = 731


def period_start(day: date, period: str) -> date:
    """ The first day of the day, week or month containing ``day``; weeks start on Monday. """
    if period == "week":
        return day - timedelta(days=day.weekday())
    if period == "month":
        return day.replace(day=1)
    return day


def _days(first: date, last: date):
    """ Every date from ``first`` to ``last``, inclusive. """
    return (first + timedelta(days=n) for n in range((last - first).days + 1))


def _booked_rooms_by_night(start: date, end: date) -> dict[date, int]:
    """ How many rooms confirmed bookings fill on each night from ``start`` to ``end``. """
    nights = defaultdict(int)
    stays = Booking.objects.filter(
        status=Booking.Status.CONFIRMED, check_in__lte=end, check_out__gt=start
    ).values_list("check_in", "check_out")
    for check_in, check_out in stays:
        # a stay fills the nights from check-in up to the night before check-out
        for night in _days(max(check_in, start), min(check_out - timedelta(days=1), end)):
            nights[night] += 1
    return nights


def _amounts_by_day(model, status: str, start: date, end: date) -> dict[date, Decimal]:
    """ The total ``amount`` of a model's rows with ``status``, by the local day each was made. """
    rows = (
        model.objects.filter(status=status, created_at__date__range=(start, end))
        .annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(total=Sum("amount"))
    )
    return {row["day"]: row["total"] for row in rows}


def _percent(part: int, whole: int) -> float:
    return round(100 * part / whole, 1) if whole else 0.0


def occupancy_and_revenue(start: date, end: date, period: str = "day") -> dict:
    """ Occupancy and revenue for each day, week or month from ``start`` to ``end``.

    Occupancy is the room-nights filled by confirmed bookings divided by the room-nights
    available: every room times the nights in the period. Rooms marked unavailable still
    count, because the app doesn't record when they were out of service. Revenue is
    successful payments minus successful refunds, on the day each was made, so a refund
    can make a period's revenue negative. Periods at either edge are cut to the dates asked for.

    Args:
        start: the first night included.
        end: the last night included.
        period: ``"day"``, ``"week"`` (Monday to Sunday) or ``"month"``.

    Returns:
        ``{"rows": [...], "totals": {...}}``. Each row has ``period_start``, ``period_end``,
        ``nights_booked``, ``nights_available``, ``occupancy`` (a percentage) and ``revenue``;
        the totals have the same fields except the dates.
    """
    rooms = Room.objects.count()
    booked = _booked_rooms_by_night(start, end)
    paid = _amounts_by_day(Payment, Payment.Status.SUCCEEDED, start, end)
    refunded = _amounts_by_day(Refund, Refund.Status.SUCCEEDED, start, end)

    periods = {}
    for day in _days(start, end):
        row = periods.setdefault(period_start(day, period), {
            "period_start": day,
            "nights_booked": 0,
            "nights_available": 0,
            "revenue": Decimal("0.00"),
        })
        row["period_end"] = day
        row["nights_booked"] += booked.get(day, 0)
        row["nights_available"] += rooms
        row["revenue"] += paid.get(day, 0) - refunded.get(day, 0)

    rows = list(periods.values())
    for row in rows:
        row["occupancy"] = _percent(row["nights_booked"], row["nights_available"])
    nights_booked = sum(row["nights_booked"] for row in rows)
    nights_available = sum(row["nights_available"] for row in rows)
    totals = {
        "nights_booked": nights_booked,
        "nights_available": nights_available,
        "occupancy": _percent(nights_booked, nights_available),
        "revenue": sum((row["revenue"] for row in rows), Decimal("0.00")),
    }
    return {"rows": rows, "totals": totals}
