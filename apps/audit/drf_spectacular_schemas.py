from drf_spectacular.utils import extend_schema, OpenApiParameter
from drf_spectacular.types import OpenApiTypes
from .serializers import AuditLogSerializer

audit_log_list_schema = extend_schema(
    summary="List audit logs",
    description="Returns a paginated list of audit log entries. Requires a valid JWT Bearer token.",
    parameters=[
        OpenApiParameter("email", OpenApiTypes.STR, description="Filter by email address"),
        OpenApiParameter("event", OpenApiTypes.STR, description="Filter by event type"),
        OpenApiParameter("from_date", OpenApiTypes.DATETIME, description="Filter logs from this datetime"),
        OpenApiParameter("to_date", OpenApiTypes.DATETIME, description="Filter logs up to this datetime"),
    ],
    responses={200: AuditLogSerializer(many=True)},
)