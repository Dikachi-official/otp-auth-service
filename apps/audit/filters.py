import django_filters
from .models import AuditLog


class AuditLogFilter(django_filters.FilterSet):
    email = django_filters.CharFilter(lookup_expr="icontains", help_text="Filter by email (partial match)")
    event = django_filters.CharFilter(help_text="Filter by event type e.g. OTP_REQUESTED")
    # Date range filters: from=2026-start & to = 2026-12-31
    from_date = django_filters.DateTimeFilter(field_name="created_at", lookup_expr="gte", label="From date")
    to_date = django_filters.DateTimeFilter(field_name="created_at", lookup_expr="lte", label="To date")

    class Meta:
        model = AuditLog
        fields = ["email", "event", "from_date", "to_date"]