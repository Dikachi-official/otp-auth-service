from django.shortcuts import render
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated

from .models import AuditLog
from .serializers import AuditLogSerializer
from .filters import AuditLogFilter
from .drf_spectacular_schemas import audit_log_list_schema


# Create your views here.

class AuditLogListView(ListAPIView):
    '''
    /api/v1/audit/logs
    Will return paginated audit logs. Requires JWT authentication through docs. Supports filtering by: email, event, from_date, to_date
    '''
    permission_classes = [IsAuthenticated]  # Must have valid JWT token
    serializer_class = AuditLogSerializer
    filterset_class = AuditLogFilter
    queryset = AuditLog.objects.all().order_by("-created_at")
    
    @audit_log_list_schema
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)
