# api/urls.py
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework.authtoken.views import obtain_auth_token


from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .views import (
    RegisterDBByClientAPIView,
    FitoutRequestViewSet,
    FitoutDeviationLogViewSet,
    FitoutTypeViewSet,
    FlatTypeViewSet,
    FitoutTypeLogViewSet,
    WorkCategoryViewSet,
    SubCategoryViewSet,
    AnnexureViewSet,
    FitoutAnnexureAssociationViewSet,
    StateViewSet,
    StatusViewSet,
    DeviationStatusViewSet,
    FitoutGuideViewSet,
    PaymentModeViewSet,
    FitoutChecklistViewSet,
    ChecklistQuestionViewSet,
    QuestionOptionViewSet,
    FitoutRequestUploadedDocumentViewSet,
    FitoutRequestStatusLogViewSet,
    FitoutReviewLogViewSet,
    ChecklistAnswerViewSet,
)

router = DefaultRouter()
router.register(r'fitout-requests', FitoutRequestViewSet, basename='fitout-request')
router.register(r'fitout-deviations', FitoutDeviationLogViewSet, basename='fitout-deviation')
router.register(r'fitout-types', FitoutTypeViewSet, basename='fitout-type')
router.register(r'flat-types', FlatTypeViewSet, basename='flat-type')
router.register(r'fitout-type-logs', FitoutTypeLogViewSet, basename='fitout-type-log')
router.register(r'work-categories', WorkCategoryViewSet, basename='work-category')
router.register(r'sub-categories', SubCategoryViewSet, basename='sub-category')
router.register(r'annexures', AnnexureViewSet, basename='annexure')
router.register(r'fitout-annexure-association', FitoutAnnexureAssociationViewSet, basename='fitout-annexure-association')
router.register(r'states', StateViewSet, basename='state')
router.register(r'statuses', StatusViewSet, basename='status')
router.register(r'deviation-statuses', DeviationStatusViewSet, basename='deviation-status')
router.register(r'fitout-guides', FitoutGuideViewSet, basename='fitout-guide')
router.register(r'payment-modes', PaymentModeViewSet, basename='payment-mode')
router.register(r'fitout-checklists', FitoutChecklistViewSet, basename='fitout-checklist')
router.register(r'checklist-questions', ChecklistQuestionViewSet, basename='checklist-question')
router.register(r'question-options', QuestionOptionViewSet, basename='question-option')
router.register(r'uploaded-documents', FitoutRequestUploadedDocumentViewSet, basename='uploaded-document')
router.register(r'status-logs', FitoutRequestStatusLogViewSet, basename='status-log')
router.register(r'fitout-deviation-logs', FitoutDeviationLogViewSet, basename='fitout-deviation-log')
router.register(r'review-logs', FitoutReviewLogViewSet, basename='review-log')
router.register(r'checklist-answers', ChecklistAnswerViewSet, basename='checklist-answer')



urlpatterns = [
    path("register-db/", RegisterDBByClientAPIView.as_view(), name="register-db"),
    path('api/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),
    
    path("auth/login/", obtain_auth_token, name="api_token_auth"),
    path("", include(router.urls)),
]
