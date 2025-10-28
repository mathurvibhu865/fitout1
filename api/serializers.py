from rest_framework import serializers
from rest_framework.validators import UniqueTogetherValidator, UniqueValidator

from .models import (
    FitoutType,
    FlatType,
    FitoutTypeLog,
    State,
    Status,
    DeviationStatus,
    WorkCategory,
    SubCategory,
    Annexure,
    FitoutAnnexureAssociation,
    FitoutGuide,
    PaymentMode,
    FitoutChecklist,
    ChecklistQuestion,
    QuestionOption,
    FitoutRequest,
    FitoutRequestUploadedDocument,
    FitoutRequestStatusLog,
    FitoutDeviationLog,
    FitoutReviewLog,
    ChecklistAnswer,
)


# ---------------- Alias Serializer Base ----------------
class AliasContextMin:
    """Ensures the database alias is present in the serializer context."""
    @property
    def alias(self) -> str:
        alias = self.context.get('alias')
        if not alias:
            raise RuntimeError("Serializer context missing 'alias'.")
        return alias


class AliasModelSerializer(AliasContextMin, serializers.ModelSerializer):
    """
    Custom ModelSerializer that routes unique validators
    to the correct database alias.
    """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for v in self.validators:
            if isinstance(v, (UniqueTogetherValidator, UniqueValidator)) and getattr(v, 'queryset', None) is not None:
                v.queryset = v.queryset.using(self.alias)
        
        for field in self.fields.values():
            for val in getattr(field, "validators", []):
                if isinstance(val, UniqueValidator) and getattr(val, "queryset", None) is not None:
                    val.queryset = val.queryset.using(self.alias)



class AliasModelSerializer(serializers.ModelSerializer):
    """A generic base serializer that other serializers can extend"""
    pass

class FitoutTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = FitoutType
        fields = ['id', 'name']


class FlatTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = FlatType
        fields = ['id', 'name']


class FitoutTypeLogSerializer(serializers.ModelSerializer):
    fitout_type_name = serializers.CharField(read_only=True)
    flat_type_name = serializers.CharField(read_only=True)

    class Meta:
        model = FitoutTypeLog
        fields = ['id', 'fitout_name', 'fitout_type', 'fitout_type_name', 'flat_type', 'flat_type_name', 'base_price']


class WorkCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkCategory
        fields = ['id', 'name']


class SubCategorySerializer(serializers.ModelSerializer):
    WorkCategory_name = serializers.CharField(source='WorkCategory.name', read_only=True)

    class Meta:
        model = SubCategory
        fields = ['id', 'WorkCategory', 'WorkCategory_name', 'name']


class AnnexureSerializer(serializers.ModelSerializer):
    class Meta:
        model = Annexure
        fields = ['id', 'name']

class FitoutAnnexureAssociationSerializer(serializers.ModelSerializer):
    fitout_type_name = serializers.CharField(read_only=True)
    WorkCategory_name = serializers.CharField(read_only=True)
    sub_category_name = serializers.CharField(read_only=True)
    annexure_name = serializers.CharField(read_only=True)

    class Meta:
        model = FitoutAnnexureAssociation
        fields = [
            'id', 'fitout_type', 'fitout_type_name', 'WorkCategory', 'WorkCategory_name',
            'sub_category', 'sub_category_name', 'annexure', 'annexure_name', 'file_upload'
        ]


class FitoutGuideSerializer(serializers.ModelSerializer):
    fitout_type_name = serializers.CharField(read_only=True)

    class Meta:
        model = FitoutGuide
        fields = ['id', 'fitout_type', 'fitout_type_name', 'file']


class PaymentModeSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentMode
        fields = ['id', 'name', 'description', 'is_active']


# ---------------- Checklist Models ----------------
class ChecklistQuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChecklistQuestion
        fields = ['id', 'checklist', 'question_text', 'answer_type', 'is_mandatory']


class QuestionOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuestionOption
        fields = ['id', 'question', 'option_text', 'is_correct']


class FitoutChecklistSerializer(serializers.ModelSerializer):
    WorkCategory_name = serializers.CharField(read_only=True)
    sub_category_name = serializers.CharField(read_only=True)

    class Meta:
        model = FitoutChecklist
        fields = ['id', 'name', 'WorkCategory', 'WorkCategory_name', 'sub_category', 'sub_category_name']


# ---------------- FitoutRequest Related Models ----------------
class FitoutRequestUploadedDocumentSerializer(serializers.ModelSerializer):
    annexure_name = serializers.CharField(source='annexure.annexure_name', read_only=True)

    class Meta:
        model = FitoutRequestUploadedDocument
        fields = ['id', 'fitout_request', 'annexure', 'annexure_name', 'document_name', 'document_file']


class FitoutRequestSerializer(serializers.ModelSerializer):
    fitout_type_name = serializers.CharField(read_only=True)
    WorkCategory_name = serializers.CharField(read_only=True)
    sub_category_name = serializers.CharField(read_only=True)
    status_name = serializers.CharField(source='status.name', read_only=True)
    uploaded_documents = FitoutRequestUploadedDocumentSerializer(many=True, read_only=True)

    class Meta:
        model = FitoutRequest
        fields = [
            'id', 'tower_id', 'floor_id', 'flat_id', 'user_id',
            'tower_name', 'flat_name', 'floor_name', 'user_name',
            'contractor_name', 'contractor_mobile',
            'refund_date', 'requested_date', 'expiry_date',
            'total_amount', 'amount_paid', 'description',
            'WorkCategory', 'sub_categories', 'WorkCategory_name', 'sub_category_name',
            'fitout_type', 'fitout_type_name', 'status', 'status_name', 'payment_mode',
            'uploaded_documents'
        ]


class FitoutRequestStatusLogSerializer(serializers.ModelSerializer):
    previous_status_name = serializers.CharField(source='previous_status.name', read_only=True)
    new_status_name = serializers.CharField(source='new_status.name', read_only=True)

    class Meta:
        model = FitoutRequestStatusLog
        fields = ['id', 'fitout_request', 'previous_status', 'previous_status_name',
                  'new_status', 'new_status_name', 'changed_by', 'changed_on']


class FitoutDeviationLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = FitoutDeviationLog
        fields = [
            'id', 'fitout_request', 'fitout_type_name', 'flat_type_name',
            'WorkCategory_name', 'sub_category_name', 'checklist_item',
            'expected_answer', 'actual_observation', 'remarks'
        ]


class FitoutReviewLogSerializer(serializers.ModelSerializer):
    deviations = FitoutDeviationLogSerializer(many=True, read_only=True)
    status_after_review_name = serializers.CharField(source='status_after_review.name', read_only=True)

    class Meta:
        model = FitoutReviewLog
        fields = [
            'id', 'fitout_request', 'reviewed_by', 'reviewed_on',
            'checklist_verified', 'documents_complete', 'deviations', 'remarks', 'status_after_review', 'status_after_review_name'
        ]
        
class StateSerializer(serializers.ModelSerializer):
    class Meta:
        model = State
        fields = ['id', 'name']  
        
        
class StatusSerializer(serializers.ModelSerializer):
    class Meta:
        model = Status
        fields = ['id', 'name', 'state_type', 'state_name', 'order', 'color']  


class DeviationStatusSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeviationStatus
        fields = ['id', 'name', 'state_type', 'state_name', 'order', 'color']                     


# ---------------- Checklist Answers ----------------
class ChecklistAnswerSerializer(serializers.ModelSerializer):
    selected_option_text = serializers.CharField(source='selected_option.option_text', read_only=True)

    class Meta:
        model = ChecklistAnswer
        fields = ['id', 'fitout_request', 'question', 'selected_option', 'selected_option_text', 'answer_text', 'photo']