from datetime import datetime
from enum import StrEnum

from django.db.models import Count, Q
from django.db.models.functions import ExtractDay, ExtractHour, ExtractMonth

from apps.appointments.models import Appointment, Status
from apps.businesses.models import Business
from apps.common.dates import BUSINESS_ZONE


class Grouping(StrEnum):
    HOUR = "HOUR"
    DAY = "DAY"
    MONTH = "MONTH"


POSITION = {
    Grouping.HOUR: ExtractHour,
    Grouping.DAY: ExtractDay,
    Grouping.MONTH: ExtractMonth,
}
STATUSES = ("completed", "pending", "canceled")


def summarize(business: Business, *, since: datetime, until: datetime, grouping: str) -> dict:
    """Appointments by status, in total and by hour, day or month of Bogota."""
    counts = {name: Count("id", filter=Q(status=Status[name.upper()])) for name in STATUSES}
    series = list(
        Appointment.objects.filter(business=business, start__gte=since, start__lt=until)
        .annotate(position=POSITION[Grouping(grouping)]("start", tzinfo=BUSINESS_ZONE))
        .values("position")
        .annotate(**counts)
        .order_by("position")
    )
    totals = {name: sum(point[name] for point in series) for name in STATUSES}
    return {"totals": {"booked": sum(totals.values()), **totals}, "series": series}
