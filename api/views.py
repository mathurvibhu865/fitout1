from django.forms import ValidationError
from django.shortcuts import render

# Create your views here.
import json
import logging
from django.db.models import Q, Count, Sum, Min

import os
import traceback
from io import StringIO
from datetime import timedelta

from django.conf import settings
from django.core.management import call_command
from django.db import connections, transaction, IntegrityError
from django.db.models import Q, Count, Sum
from django.utils import timezone
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework import viewsets, status, filters, exceptions, generics, permissions
from rest_framework.decorators import action
from rest_framework.parsers import JSONParser, MultiPartParser, FormParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.pagination import PageNumberPagination
from fitout.db_router import set_current_tenant
from .utils import ensure_alias_for_client
from .serializers import PaymentModeSerializer


from rest_framework import status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import JSONParser, MultiPartParser, FormParser
from django.db import transaction
from datetime import datetime
from django.utils import timezone
from django.db.models import Q
from rest_framework import generics, permissions, filters, exceptions
from django_filters.rest_framework import DjangoFilterBackend
from .serializers import FitoutTypeSerializer

from rest_framework.decorators import action



logger = logging.getLogger("fitout.api")
tax_logger = logging.getLogger("asset.taxonomy")
bundle_logger = logging.getLogger("asset.bundle")



# # -------------------------------------------------------------------
# # Tenant helpers
# # -------------------------------------------------------------------
def _get_tenant_from_request(request):
    tenant = getattr(request.user, "tenant", None)
    if not tenant:
        # Fallback: read from header
        alias = request.headers.get("X-Tenant-Alias")
        if alias:
            tenant = {"alias": alias}
    return tenant

def _ensure_alias_ready(tenant: dict) -> str:
    if not tenant or "alias" not in tenant:
        raise exceptions.AuthenticationFailed("Tenant alias missing in token.")
    alias = tenant["alias"]

    if alias not in settings.DATABASES:
        if tenant.get("client_username"):
            ensure_alias_for_client(client_username=tenant["client_username"])
        elif tenant.get("client_id"):
            ensure_alias_for_client(client_id=int(tenant["client_id"]))
        elif alias.startswith("client_"):
            ensure_alias_for_client(client_id=int(alias.split("_", 1)[1]))
        else:
            raise exceptions.APIException("Unable to resolve tenant DB.")
    return alias


class RouterTenantContextMixin(APIView):
    """Ensure DB router knows the tenant BEFORE any serializer/query runs."""
    def initial(self, request, *args, **kwargs):
        alias = _ensure_alias_ready(_get_tenant_from_request(request))
        set_current_tenant(alias)
        return super().initial(request, *args, **kwargs)

    def finalize_response(self, request, response, *args, **kwargs):
        try:
            return super().finalize_response(request, response, *args, **kwargs)
        finally:
            set_current_tenant(None)


class TenantSerializerContextMixin:
    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        alias = _ensure_alias_ready(_get_tenant_from_request(self.request))
        ctx["alias"] = alias
        ctx["request"] = self.request
        return ctx


class _TenantDBMixin:
    def _alias(self) -> str:
        return _ensure_alias_ready(_get_tenant_from_request(self.request))


from rest_framework import viewsets, filters
from rest_framework.permissions import IsAuthenticated
from django.db import transaction, IntegrityError
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import ValidationError as DRFValidationError
from django_filters.rest_framework import DjangoFilterBackend

from .models import (
    FitoutType, FlatType, FitoutTypeLog, WorkCategory, SubCategory, Annexure,
    FitoutAnnexureAssociation, State, Status, DeviationStatus, FitoutGuide,
    PaymentMode, FitoutChecklist, ChecklistQuestion, QuestionOption,
    FitoutRequest, FitoutRequestUploadedDocument, FitoutRequestStatusLog,
    FitoutDeviationLog, FitoutReviewLog, ChecklistAnswer
)

from .serializers import (
    FitoutTypeSerializer, FitoutTypeLogSerializer, FlatTypeSerializer, WorkCategorySerializer, SubCategorySerializer,
    AnnexureSerializer, FitoutAnnexureAssociationSerializer,
    StateSerializer, StatusSerializer, DeviationStatusSerializer, FitoutGuideSerializer,
    PaymentModeSerializer, FitoutChecklistSerializer, ChecklistQuestionSerializer,
    QuestionOptionSerializer, FitoutRequestSerializer, FitoutRequestUploadedDocumentSerializer,
    FitoutRequestStatusLogSerializer, FitoutDeviationLogSerializer, FitoutReviewLogSerializer,
    ChecklistAnswerSerializer
)

from .pagination import StandardResultsSetPagination

# from .mixins import RouterTenantContextMixin, TenantSerializerContextMixin, _TenantDBMixin



# ---------------------- BASE CLASS ----------------------

class TenantBaseViewSet(RouterTenantContextMixin, TenantSerializerContextMixin, _TenantDBMixin, viewsets.ModelViewSet):
    """
    Common base ViewSet with tenant-aware DB alias handling and atomic ops.
    """

    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]

    def get_queryset(self):
        alias = self._alias()
        if not alias:
            raise DRFValidationError("Tenant DB alias missing.")
        return self.queryset.using(alias).all()

    def perform_create(self, serializer):
        alias = self._alias()
        try:
            with transaction.atomic(using=alias):
                serializer.save()
        except DjangoValidationError as e:
            raise DRFValidationError(e.message_dict)
        except IntegrityError as e:
            raise DRFValidationError(str(e))

    def perform_update(self, serializer):
        alias = self._alias()
        try:
            with transaction.atomic(using=alias):
                serializer.save()
        except DjangoValidationError as e:
            raise DRFValidationError(e.message_dict)
        except IntegrityError as e:
            raise DRFValidationError(str(e))

    def perform_destroy(self, instance):
        alias = self._alias()
        try:
            with transaction.atomic(using=alias):
                instance.delete(using=alias)
        except IntegrityError as e:
            raise DRFValidationError(str(e))
        
        
class RegisterDBByClientAPIView(APIView):
    authentication_classes = []
    permission_classes = []
    parser_classes = [JSONParser]

    def post(self, request):
        client_id = (request.data or {}).get("client_id")
        client_username = (request.data or {}).get("client_username")

        if not client_id and not client_username:
            return Response({"detail": "Provide client_id or client_username."}, status=400)

        try:
            alias = ensure_alias_for_client(
                client_id=int(client_id) if str(client_id).isdigit() else None,
                client_username=client_username if not client_id else None,
            )

            if settings.DEBUG or str(os.getenv("ASSET_AUTO_MIGRATE", "0")) == "1":
                out = StringIO()
                call_command("migrate", "api", database=alias, interactive=False, verbosity=1, stdout=out)
                logger.info("Migrated app 'api' on %s\n%s", alias, out.getvalue())

            try:
                connections[alias].close()
            except Exception:
                pass

            return Response({"detail": "Alias ready", "alias": alias}, status=201)

        except Exception as e:
            logger.exception("RegisterDBByClient failed")
            return Response({"detail": str(e)}, status=400)
        
        
        
class FitoutTypeViewSet(
    RouterTenantContextMixin,
    TenantSerializerContextMixin,
    _TenantDBMixin,
    viewsets.ModelViewSet
):
    serializer_class = FitoutTypeSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["name"]
    search_fields = ["name"]
    ordering_fields = ["name", "id"]

    def get_queryset(self):
        alias = self._alias()  # Now _alias() is available from _TenantDBMixin
        return FitoutType.objects.using(alias).all().order_by("name", "id")
    

# ---------------- FlatType ----------------
class FlatTypeViewSet(
    RouterTenantContextMixin,
    TenantSerializerContextMixin,
    _TenantDBMixin,
    viewsets.ModelViewSet,
):
    serializer_class = FlatTypeSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["name"]
    search_fields = ["name"]
    ordering_fields = ["name", "id"]

    def get_queryset(self):
        alias = self._alias()  # ✅ uses tenant alias method
        return FlatType.objects.using(alias).all().order_by("name", "id")
    
# ---------------- FitoutTypeLog ----------------
class FitoutTypeLogViewSet(
    RouterTenantContextMixin,
    TenantSerializerContextMixin,
    _TenantDBMixin,
    viewsets.ModelViewSet
):
    serializer_class = FitoutTypeLogSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["fitout_type", "flat_type"]
    search_fields = ["fitout_name", "flat_type_name"]
    ordering_fields = ["fitout_name", "id"]

    def get_queryset(self):
        alias = self._alias()  # ✅ use _alias() from mixins
        return FitoutTypeLog.objects.using(alias).all().order_by("fitout_name", "id")


# ---------------- WorkCategory ----------------
class WorkCategoryViewSet(
    RouterTenantContextMixin,
    TenantSerializerContextMixin,
    _TenantDBMixin,
    viewsets.ModelViewSet
):
    """
    ViewSet for managing Work Categories.
    Uses tenant-based DB routing and supports filtering, searching, and ordering.
    """

    serializer_class = WorkCategorySerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]

    # ✅ Define which fields can be filtered, searched, and ordered
    filterset_fields = ["name"]
    search_fields = ["name"]
    ordering_fields = ["name", "id"]

    def get_queryset(self):
        alias = self._alias()  # ✅ use tenant alias from _TenantDBMixin
        return WorkCategory.objects.using(alias).all().order_by("name", "id")

# ---------------- SubCategory ----------------

class SubCategoryViewSet(
    RouterTenantContextMixin,
    TenantSerializerContextMixin,
    _TenantDBMixin,
    viewsets.ModelViewSet
):
    """
    ViewSet for managing SubCategories.
    Uses tenant-based DB routing and supports filtering, searching, and ordering.
    """

    serializer_class = SubCategorySerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]

    # ✅ allow filtering, searching, and ordering
    filterset_fields = ["WorkCategory", "name"]
    search_fields = ["name", "WorkCategory__name"]
    ordering_fields = ["name", "id"]

    def get_queryset(self):
        alias = self._alias()  # ✅ from _TenantDBMixin
        return SubCategory.objects.using(alias).select_related("WorkCategory").all().order_by("name", "id")
# ---------------- Annexure ----------------
class AnnexureViewSet(
    RouterTenantContextMixin,
    TenantSerializerContextMixin,
    _TenantDBMixin,
    viewsets.ModelViewSet
):
    """
    ViewSet for managing Annexures.
    Uses tenant-based DB routing and supports filtering, searching, and ordering.
    """

    serializer_class = AnnexureSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]

    # ✅ Allow filtering, searching, and ordering
    filterset_fields = ["name"]
    search_fields = ["name"]
    ordering_fields = ["name", "id"]

    def get_queryset(self):
        alias = self._alias()  # ✅ from _TenantDBMixin
        return Annexure.objects.using(alias).all().order_by("name", "id")


# ---------------- FitoutAnnexureAssociation ----------------
class FitoutAnnexureAssociationViewSet(
    RouterTenantContextMixin, TenantSerializerContextMixin, _TenantDBMixin, viewsets.ModelViewSet
):
    """Manage associations between FitoutType, WorkCategory, SubCategory, and Annexure."""
    serializer_class = FitoutAnnexureAssociationSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]

    filterset_fields = ['fitout_type', 'WorkCategory', 'sub_category', 'annexure']
    search_fields = ['fitout_type_name', 'WorkCategory_name', 'sub_category_name', 'annexure_name']
    ordering_fields = ['fitout_type_name', 'id']

    def get_queryset(self):
        alias = self._alias()
        return FitoutAnnexureAssociation.objects.using(alias).select_related(
            'fitout_type', 'WorkCategory', 'sub_category', 'annexure'
        ).all().order_by('id')


# ---------------- State ----------------
class StateViewSet(
    RouterTenantContextMixin, TenantSerializerContextMixin, _TenantDBMixin, viewsets.ModelViewSet
):
    """Manage all States."""
    serializer_class = StateSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]

    filterset_fields = ['name']
    search_fields = ['name']
    ordering_fields = ['id', 'name']

    def get_queryset(self):
        alias = self._alias()
        return State.objects.using(alias).all().order_by('name')



# ---------------- Status ----------------
class StatusViewSet(
    RouterTenantContextMixin, TenantSerializerContextMixin, _TenantDBMixin, viewsets.ModelViewSet
):
    """Manage general Fitout statuses."""
    serializer_class = StatusSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]

    filterset_fields = ['name', 'state_type']
    search_fields = ['name', 'state_name']
    ordering_fields = ['order', 'name']

    def get_queryset(self):
        alias = self._alias()
        return Status.objects.using(alias).select_related('state_type').all().order_by('order')


# ---------------- DeviationStatus ----------------
class DeviationStatusViewSet(
    RouterTenantContextMixin, TenantSerializerContextMixin, _TenantDBMixin, viewsets.ModelViewSet
):
    """Manage statuses for deviations."""
    serializer_class = DeviationStatusSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]

    filterset_fields = ['name', 'state_type']
    search_fields = ['name', 'state_name']
    ordering_fields = ['order', 'name']

    def get_queryset(self):
        alias = self._alias()
        return DeviationStatus.objects.using(alias).select_related('state_type').all().order_by('order')


# ---------------- FitoutGuide ----------------
class FitoutGuideViewSet(
    RouterTenantContextMixin, TenantSerializerContextMixin, _TenantDBMixin, viewsets.ModelViewSet
):
    """Manage Fitout Guides uploaded for each Fitout Type."""
    serializer_class = FitoutGuideSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]

    filterset_fields = ['fitout_type']
    search_fields = ['fitout_type_name']
    ordering_fields = ['fitout_type_name', 'id']

    def get_queryset(self):
        alias = self._alias()
        return FitoutGuide.objects.using(alias).select_related('fitout_type').all().order_by('fitout_type_name')

# ---------------- PaymentMode ----------------
class PaymentModeViewSet(
    RouterTenantContextMixin, TenantSerializerContextMixin, _TenantDBMixin, viewsets.ModelViewSet
):
    """Manage Payment Modes."""
    serializer_class = PaymentModeSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]

    filterset_fields = ['is_active']
    search_fields = ['name', 'description']
    ordering_fields = ['name', 'id']

    def get_queryset(self):
        alias = self._alias()
        return PaymentMode.objects.using(alias).all().order_by('name')


# ---------------- FitoutChecklist ----------------
class FitoutChecklistViewSet(
    RouterTenantContextMixin, TenantSerializerContextMixin, _TenantDBMixin, viewsets.ModelViewSet
):
    """Manage Fitout Checklists."""
    serializer_class = FitoutChecklistSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]

    filterset_fields = ['WorkCategory', 'sub_category', 'is_active']
    search_fields = ['name', 'WorkCategory_name', 'sub_category_name']
    ordering_fields = ['name', 'id']

    def get_queryset(self):
        alias = self._alias()
        return FitoutChecklist.objects.using(alias).select_related('WorkCategory', 'sub_category').all().order_by('name')


# ---------------- ChecklistQuestion ----------------
class ChecklistQuestionViewSet(
    RouterTenantContextMixin, TenantSerializerContextMixin, _TenantDBMixin, viewsets.ModelViewSet
):
    """Manage questions inside a Fitout Checklist."""
    serializer_class = ChecklistQuestionSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]

    filterset_fields = ['checklist', 'answer_type', 'is_mandatory']
    search_fields = ['question_text', 'checklist__name']
    ordering_fields = ['id']

    def get_queryset(self):
        alias = self._alias()
        return ChecklistQuestion.objects.using(alias).select_related('checklist').all().order_by('id')

# ---------------- QuestionOption ----------------
class QuestionOptionViewSet(
    RouterTenantContextMixin, TenantSerializerContextMixin, _TenantDBMixin, viewsets.ModelViewSet
):
    """Manage answer options for checklist questions."""
    serializer_class = QuestionOptionSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]

    filterset_fields = ['question']
    search_fields = ['option_text', 'question__question_text']
    ordering_fields = ['id']

    def get_queryset(self):
        alias = self._alias()
        return QuestionOption.objects.using(alias).select_related('question').all().order_by('id')


# ---------------- FitoutRequest ----------------
class FitoutRequestViewSet(
    RouterTenantContextMixin, TenantSerializerContextMixin, _TenantDBMixin, viewsets.ModelViewSet
):
    """Manage Fitout Requests."""
    serializer_class = FitoutRequestSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]

    filterset_fields = ['fitout_type', 'status', 'payment_mode']
    search_fields = ['tower_name', 'flat_name', 'user_name', 'fitout_type_name', 'status__name']
    ordering_fields = ['id', 'requested_date', 'expiry_date']

    def get_queryset(self):
        alias = self._alias()
        return FitoutRequest.objects.using(alias).select_related(
            'fitout_type', 'status', 'payment_mode'
        ).prefetch_related('WorkCategory', 'sub_categories').all().order_by('-id')


# ---------------- FitoutRequestUploadedDocument ----------------
class FitoutRequestUploadedDocumentViewSet(
    RouterTenantContextMixin, TenantSerializerContextMixin, _TenantDBMixin, viewsets.ModelViewSet
):
    """Manage documents uploaded for Fitout Requests."""
    serializer_class = FitoutRequestUploadedDocumentSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]

    filterset_fields = ['fitout_request', 'annexure']
    search_fields = ['document_name', 'fitout_request__id']
    ordering_fields = ['id']

    def get_queryset(self):
        alias = self._alias()
        return FitoutRequestUploadedDocument.objects.using(alias).select_related(
            'fitout_request', 'annexure'
        ).all().order_by('id')


# ---------------- FitoutRequestStatusLog ----------------
class FitoutRequestStatusLogViewSet(
    RouterTenantContextMixin, TenantSerializerContextMixin, _TenantDBMixin, viewsets.ModelViewSet
):
    """Track status changes of Fitout Requests."""
    serializer_class = FitoutRequestStatusLogSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]

    filterset_fields = ['fitout_request', 'previous_status', 'new_status']
    search_fields = ['changed_by', 'fitout_request__id']
    ordering_fields = ['changed_on']

    def get_queryset(self):
        alias = self._alias()
        return FitoutRequestStatusLog.objects.using(alias).select_related(
            'fitout_request', 'previous_status', 'new_status'
        ).all().order_by('-changed_on')

# ---------------- FitoutDeviationLog ----------------
class FitoutDeviationLogViewSet(
    RouterTenantContextMixin, TenantSerializerContextMixin, _TenantDBMixin, viewsets.ModelViewSet
):
    """Manage deviation logs found during inspections."""
    serializer_class = FitoutDeviationLogSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]

    filterset_fields = ['fitout_request', 'fitout_type_name', 'WorkCategory_name']
    search_fields = ['checklist_item', 'actual_observation', 'remarks']
    ordering_fields = ['id']

    def get_queryset(self):
        alias = self._alias()
        return FitoutDeviationLog.objects.using(alias).select_related('fitout_request').all().order_by('id')

# ---------------- FitoutReviewLog ----------------
class FitoutReviewLogViewSet(
    RouterTenantContextMixin, TenantSerializerContextMixin, _TenantDBMixin, viewsets.ModelViewSet
):
    """Manage Fitout Review logs."""
    serializer_class = FitoutReviewLogSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]

    filterset_fields = ['fitout_request', 'status_after_review']
    search_fields = ['reviewed_by', 'remarks']
    ordering_fields = ['reviewed_on']

    def get_queryset(self):
        alias = self._alias()
        return FitoutReviewLog.objects.using(alias).select_related(
            'fitout_request', 'status_after_review'
        ).prefetch_related('deviations').all().order_by('-reviewed_on')


# ---------------- ChecklistAnswer ----------------
class ChecklistAnswerViewSet(
    RouterTenantContextMixin, TenantSerializerContextMixin, _TenantDBMixin, viewsets.ModelViewSet
):
    """Manage answers for each checklist question."""
    serializer_class = ChecklistAnswerSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]

    filterset_fields = ['fitout_request', 'question']
    search_fields = ['answer_text', 'question__question_text']
    ordering_fields = ['id']

    def get_queryset(self):
        alias = self._alias()
        return ChecklistAnswer.objects.using(alias).select_related(
            'fitout_request', 'question', 'selected_option'
        ).all().order_by('id')

        
        
