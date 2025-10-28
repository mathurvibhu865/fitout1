from rest_framework.exceptions import ValidationError as DRFValidationError
from django.db import connections

class RouterTenantContextMixin:
    """
    Adds support for tenant-based DB alias resolution.
    """
    def _alias(self):
        request = getattr(self, 'request', None)
        if request is None:
            raise DRFValidationError("Request not found in context.")
        
        alias = request.headers.get("X-Tenant-Alias")
        if not alias:
            raise DRFValidationError("Tenant alias missing in headers (X-Tenant-Alias).")
        return alias


class TenantSerializerContextMixin:
    """
    Injects tenant alias into serializer context.
    """
    def get_serializer_context(self):
        context = super().get_serializer_context()
        alias = getattr(self, "_alias", lambda: None)()
        if alias:
            context["alias"] = alias
        return context


class _TenantDBMixin:
    """
    Base mixin for handling multi-tenant DB queries.
    """
    def get_queryset(self):
        alias = self._alias()
        if alias not in connections:
            raise DRFValidationError(f"Database alias '{alias}' not found.")
        return super().get_queryset().using(alias)
