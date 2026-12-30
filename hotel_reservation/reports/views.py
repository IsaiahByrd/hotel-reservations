import csv

from accounts.permissions import IsAdministrator
from django.http import HttpResponse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from . import services
from .serializers import ReportQuerySerializer, ReportSerializer

# the CSV columns each row shares with the totals
TOTAL_COLUMNS = ["nights_booked", "nights_available", "occupancy", "revenue"]


def _report(request) -> dict:
    """ The serialized report for the request's ``start``, ``end`` and ``period``. """
    query = ReportQuerySerializer(data=request.query_params)
    query.is_valid(raise_exception=True)
    return ReportSerializer(services.occupancy_and_revenue(**query.validated_data)).data


@api_view(["GET"])
@permission_classes([IsAdministrator])
def occupancy_and_revenue(request):
    """ Occupancy and revenue by day, week or month between two dates, for administrators. """

    return Response(_report(request))


@api_view(["GET"])
@permission_classes([IsAdministrator])
def export_occupancy_and_revenue(request):
    """ The same report as a CSV file, ending with a totals row. """

    report = _report(request)
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="occupancy-and-revenue.csv"'
    writer = csv.writer(response)
    writer.writerow(["period_start", "period_end", *TOTAL_COLUMNS])
    for row in report["rows"]:
        writer.writerow([row["period_start"], row["period_end"], *(row[column] for column in TOTAL_COLUMNS)])
    writer.writerow(["Total", "", *(report["totals"][column] for column in TOTAL_COLUMNS)])
    return response
