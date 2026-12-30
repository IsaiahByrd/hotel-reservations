from rest_framework import serializers

from . import services


class ReportQuerySerializer(serializers.Serializer):
    """ The dates and grouping of a report; both dates are included. """

    start = serializers.DateField()
    end = serializers.DateField()
    period = serializers.ChoiceField(choices=services.PERIODS, default="day")

    def validate(self, attrs):
        days = (attrs["end"] - attrs["start"]).days + 1
        if days < 1:
            raise serializers.ValidationError({"detail": "End date cannot be before start date."})
        if days > services.MAX_DAYS:
            raise serializers.ValidationError(
                {"detail": f"A report can cover at most {services.MAX_DAYS} days."}
            )
        return attrs


class ReportTotalsSerializer(serializers.Serializer):
    """ Totals for the whole report. """

    nights_booked = serializers.IntegerField()
    nights_available = serializers.IntegerField()
    occupancy = serializers.FloatField(help_text="Percentage of room-nights booked, e.g. 62.5.")
    revenue = serializers.DecimalField(max_digits=12, decimal_places=2)


class ReportRowSerializer(ReportTotalsSerializer):
    """ One day, week or month of the report. """

    period_start = serializers.DateField()
    period_end = serializers.DateField(help_text="The period's last night, included.")


class ReportSerializer(serializers.Serializer):
    """ A report's rows, oldest first, and its totals. """

    rows = ReportRowSerializer(many=True)
    totals = ReportTotalsSerializer()
