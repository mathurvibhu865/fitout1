from django.db import models
from django.utils import timezone
from django.utils.text import  slugify
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.postgres.fields import ArrayField
from django.db.models import JSONField


# ---------------- Base (with soft delete + audit) ----------------
class ActiveManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class DeletedManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=True)


class BaseModel(models.Model):
    id = models.BigAutoField(primary_key=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    created_by_id = models.BigIntegerField(null=True, blank=True)
    updated_by_id = models.BigIntegerField(null=True, blank=True)

    is_active = models.BooleanField(default=True)

    # soft-delete
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by_id = models.BigIntegerField(null=True, blank=True)

    objects = ActiveManager()
    deleted_objects = DeletedManager()
    all_objects = models.Manager()

    class Meta:
        abstract = True
        ordering = ['-created_at']


    def delete(self, using=None, keep_parents=False, user_id=None):
        self.is_deleted = True
        self.deleted_at = timezone.now()
        if user_id:
            self.deleted_by_id = user_id
        self.save(
            update_fields=["is_deleted", "deleted_at", "deleted_by_id", "updated_at"]
        )

    def hard_delete(self, using=None, keep_parents=False):
        super().delete(using=using, keep_parents=keep_parents)

import os
import uuid
from datetime import datetime

def unique_annexure_upload_path(instance, filename): #userupload path for annexure files
    ext = filename.split('.')[-1]
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    unique_id = uuid.uuid4().hex[:6]
    base_name = f"{instance.fitout_request.id}_{instance.annexure.annexure_name}_{timestamp}_{unique_id}"
    safe_name = base_name.replace(" ", "_").lower()
    return os.path.join("fitout_request_documents", f"{safe_name}.{ext}")


def unique_checklist_photo_path(instance, filename): #admin upload path for checklist answer photos
    ext = filename.split('.')[-1]
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    unique_id = uuid.uuid4().hex[:6]
    base_name = f"req{instance.fitout_request.id}_q{instance.question.id}_{timestamp}_{unique_id}"
    safe_name = base_name.replace(" ", "_").lower()
    return os.path.join("checklist_answers/photos/", f"{safe_name}.{ext}")

# ---------------- Core Fitout Models ----------------

class FitoutType(BaseModel):
    name = models.CharField(max_length=100)
    # code = models.SlugField(max_length=100, unique=True, blank=True)

    # def save(self, *args, **kwargs):
    #     if not self.code:
    #         self.code = slugify(self.name)
    #     super().save(*args, **kwargs)

    def __str__(self):
        return self.name
    
class FlatType(BaseModel):
    name = models.CharField(max_length=100)
    # code = models.SlugField(max_length=100, unique=True, blank=True)

    # def save(self, *args, **kwargs):
    #     if not self.code:
    #         self.code = slugify(self.name)
    #     super().save(*args, **kwargs)

    def __str__(self):
        return self.name
    
class FitoutTypeLog(models.Model): #holds price info for fitout types
    # --- Basic Fitout Type Details ---
    fitout_name = models.CharField(max_length=100)
    fitout_type = models.ForeignKey(FitoutType, on_delete=models.CASCADE, related_name="logs")
    flat_type = models.ForeignKey(FlatType, on_delete=models.CASCADE, related_name="logs")
    flat_type_name = models.CharField(max_length=100)
    base_price = models.DecimalField(max_digits=10, decimal_places=2)
    
    def save(self, *args, **kwargs):
        if self.flat_type and not self.flat_type_name:
            self.flat_type_name = self.flat_type.name
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.fitout_name} ({self.flat_type_name})"   
    

class WorkCategory(BaseModel):
    
    name = models.CharField(max_length=100)
    # code = models.SlugField(max_length=100, unique=True, blank=True)

    # def save(self, *args, **kwargs):
    #     if not self.code:
    #         self.code = slugify(self.name)
    #     super().save(*args, **kwargs)
    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

class SubCategory(BaseModel):
    WorkCategory  = models.ForeignKey(WorkCategory, on_delete=models.CASCADE, related_name="subcategories")
    name = models.CharField(max_length=100)
    # code = models.SlugField(max_length=100, unique=True, blank=True)

    # def save(self, *args, **kwargs):
    #     if not self.code:
    #         self.code = slugify(self.name)
    #     super().save(*args, **kwargs)

    class Meta:
       ordering = ['name']

    
    def __str__(self):
        return f"{self.WorkCategory.name} - {self.name}"
    
    
class Annexure(BaseModel): #Annexure names like annexure 1, annexure 2
    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name

class FitoutAnnexureAssociation(BaseModel): # Annexure linked to category and subcategory and uploaded file
    fitout_type = models.ForeignKey(FitoutType, on_delete=models.CASCADE, related_name="associations")
    fitout_type_name = models.CharField(max_length=100, blank=True)
    WorkCategory = models.ForeignKey(WorkCategory, on_delete=models.CASCADE, related_name="associations")
    WorkCategory_name = models.CharField(max_length=100, blank=True)
    sub_category = models.ForeignKey(SubCategory, on_delete=models.CASCADE, related_name="associations")
    sub_category_name = models.CharField(max_length=100, null=True, blank=True)
    annexure = models.ForeignKey(Annexure, on_delete=models.CASCADE, related_name="associations")
    annexure_name = models.CharField(max_length=100, null=True, blank=True)
    file_upload = models.FileField(upload_to="annexures/files/", unique=False)  # uploaded annexure file
    
    def save(self, *args, **kwargs):
        if self.fitout_type and not self.fitout_type_name:
            self.fitout_type_name = self.fitout_type.name
        if self.WorkCategory and not self.WorkCategory_name:
            self.WorkCategory_name = self.WorkCategory.name
        if self.sub_category and not self.sub_category_name:
            self.sub_category_name = self.sub_category.name
        if self.annexure and not self.annexure_name:
            self.annexure_name = self.annexure.name

        super().save(*args, **kwargs)   
    
    def __str__(self):
        return f"Association: {self.fitout_type_name} - {self.WorkCategory_name}"
    
class State(BaseModel):
    name = models.CharField(max_length=100, unique=True)
    # code = models.SlugField(max_length=100, unique=True, blank=True)

    # def save(self, *args, **kwargs):
    #     if not self.code:
    #         self.code = slugify(self.name)
    #     super().save(*args, **kwargs)

    def __str__(self):
        return self.name

class AbstractStatus(BaseModel):
    name = models.CharField(max_length=50, unique=True)
    state_type = models.ForeignKey(State, on_delete=models.SET_NULL, null=True)
    state_name = models.CharField(max_length=100, blank=True)
    order = models.IntegerField()
    color = models.CharField(max_length=7, default="#F75E5E")

    class Meta:
        abstract = True
        ordering = ['order']

    def save(self, *args, **kwargs):
        if self.state_type:
            self.state_name = self.state_type.name
        super().save(*args, **kwargs)

class Status(AbstractStatus):
    pass

class DeviationStatus(AbstractStatus):
    pass
  
    
class FitoutGuide(BaseModel):
    fitout_type = models.ForeignKey(FitoutType, on_delete=models.CASCADE, related_name="guides")
    fitout_type_name = models.CharField(max_length=100)
    file = models.FileField(upload_to="fitout_guides/")  # uploaded guide file
    
    def save(self, *args, **kwargs):
        if self.fitout_type and not self.fitout_type_name:
            self.fitout_type_name = self.fitout_type.name
        super().save(*args, **kwargs)

    def __str__(self):
        return self.fitout_type_name 
    
class PaymentMode(BaseModel):
    name = models.CharField(max_length=50, unique=True)
    description = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name    

# ---------------- Checklist Models ----------------
class FitoutChecklist(BaseModel):
    name = models.CharField(unique=True, max_length=255)
    WorkCategory = models.ForeignKey(WorkCategory, on_delete=models.CASCADE, related_name="fitout_checklists")
    sub_category = models.ForeignKey("SubCategory", on_delete=models.CASCADE, related_name="fitout_checklists")
    WorkCategory_name = models.CharField(max_length=100, blank=True)
    sub_category_name = models.CharField(max_length=100, blank=True)
    
    def __str__(self):
        return f"{self.name} - ({'Active' if self.is_active else 'Inactive'})"


class ChecklistQuestion(BaseModel):
    class AnswerType(models.TextChoices):
        TEXT = "text", "Text"
        YES_NO = "yes_no", "Yes/No"
        MULTIPLE_CHOICE = "multiple_choice", "Multiple Choice"

    checklist = models.ForeignKey(FitoutChecklist, on_delete=models.CASCADE, related_name="questions")
    question_text = models.TextField()
    answer_type = models.CharField(max_length=20, choices=AnswerType.choices, default=AnswerType.TEXT)
    is_mandatory = models.BooleanField(default=False)

    def __str__(self):
        return f"Q: {self.question_text[:50]}.."


class QuestionOption(BaseModel):
    question = models.ForeignKey(ChecklistQuestion, on_delete=models.CASCADE, related_name="options")
    option_text = models.CharField(max_length=255)
    is_correct = models.BooleanField(default=False)

    def __str__(self):
        return self.option_text

class FitoutRequest(BaseModel):
    tower_id = models.BigIntegerField(null=True, blank=True)
    floor_id = models.BigIntegerField(null=True, blank=True)
    flat_id = models.BigIntegerField(null=True, blank=True)
    user_id = models.BigIntegerField(null=True, blank=True)
    tower_name = models.CharField(max_length=100, default="")
    flat_name = models.CharField(max_length=100, default="")
    floor_name = models.CharField(max_length=100, default="")
    user_name = models.CharField(max_length=100, default="")
    contractor_name = models.CharField(max_length=100, blank=True, null=True)
    contractor_mobile = models.CharField(max_length=15, blank=True, null=True)
    refund_date = models.DateField(blank=True, null=True)
    requested_date = models.DateField(blank=True, null=True)
    expiry_date = models.DateField(blank=True, null=True)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    description = models.TextField(blank=True, null=True)
    WorkCategory = models.ManyToManyField(WorkCategory, related_name="fitout_requests_multi", blank=True)
    sub_categories = models.ManyToManyField(SubCategory, related_name="fitout_requests_multi", blank=True)
    WorkCategory_name = models.CharField(max_length=100, blank=True)
    sub_category_name = models.CharField(max_length=100, blank=True)
    fitout_type = models.ForeignKey(FitoutType, on_delete=models.SET_NULL, null=True, blank=True, related_name="fitout_requests")
    fitout_type_name = models.CharField(max_length=100, blank=True)
    
    # Dynamic status field
    status = models.ForeignKey(Status, on_delete=models.SET_NULL, null=True, related_name="fitout_requests")
    payment_mode = models.ForeignKey("PaymentMode", on_delete=models.SET_NULL, null=True, blank=True, related_name="fitout_requests")
    
    def __str__(self):
        return f"FitOutRequest {self.id} - Tower {self.tower_id} - Flat {self.flat_id}" 
 
class FitoutRequestUploadedDocument(BaseModel):
    fitout_request = models.ForeignKey(FitoutRequest, on_delete=models.CASCADE, related_name="uploaded_documents")
    annexure = models.ForeignKey(FitoutAnnexureAssociation, on_delete=models.CASCADE, related_name="uploaded_documents")
    document_name = models.CharField(max_length=255)
    document_file = models.FileField(upload_to=unique_annexure_upload_path, unique=False)
    
    class Meta:
        unique_together = ("fitout_request", "annexure")

    def __str__(self):
        return f"Document: {self.document_name} for Request {self.fitout_request.id}" 
 
class FitoutRequestStatusLog(BaseModel):
    fitout_request = models.ForeignKey(FitoutRequest, on_delete=models.CASCADE, related_name="status_logs")
    previous_status = models.ForeignKey(Status, on_delete=models.SET_NULL, null=True, related_name="+")
    new_status = models.ForeignKey(Status, on_delete=models.SET_NULL, null=True, related_name="+")
    changed_by = models.CharField(max_length=100, help_text="Admin or user who changed the status")
    changed_on = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Status change for Request {self.fitout_request.id}: {self.previous_status} → {self.new_status}"

class FitoutDeviationLog(BaseModel):
    fitout_request = models.ForeignKey("FitoutRequest", on_delete=models.CASCADE, related_name="deviations")
    fitout_type_name = models.CharField(max_length=100)
    flat_type_name = models.CharField(max_length=100, blank=True, null=True)
    WorkCategory_name = models.CharField(max_length=100, blank=True, null=True)
    sub_category_name = models.CharField(max_length=100, blank=True, null=True)

    checklist_item = models.CharField(max_length=255, help_text="Checklist item that was violated.")
    expected_answer = models.TextField(help_text="Expected compliance or answer.")
    actual_observation = models.TextField(help_text="What was actually found during inspection.")
    remarks = models.TextField(blank=True, help_text="Supervisor's remarks or notes.")

    def __str__(self):
        return f"Deviation in {self.fitout_request} - {self.checklist_item}"
    
class FitoutReviewLog(BaseModel):
    fitout_request = models.ForeignKey(FitoutRequest, on_delete=models.CASCADE, related_name="review_logs")
    reviewed_by = models.CharField(max_length=100, help_text="Name or ID of the supervisor who conducted the review.")
    reviewed_on = models.DateTimeField(auto_now_add=True)

    checklist_verified = models.BooleanField(default=False, help_text="Indicates whether the checklist was fully followed.")
    documents_complete = models.BooleanField(default=True, help_text="Indicates whether all required documents were present.")
    deviations = models.ManyToManyField(FitoutDeviationLog, blank=True, related_name="review_logs")
    remarks = models.TextField(blank=True, help_text="Supervisor's comments or instructions for the user.")
    status_after_review = models.ForeignKey(Status, on_delete=models.SET_NULL, null=True, related_name="review_status_logs")

    def evaluate_checklist_for_deviations(self):
        violations = []

        answers = ChecklistAnswer.objects.filter(
            fitout_request=self.fitout_request,
            question__answer_type__in=["multiple_choice", "yes_no"]
        )

        for answer in answers:
            if answer.selected_option and not answer.selected_option.is_correct:
                question = answer.question
                violations.append({
                    "question": question,
                    "expected": "Correct option",
                    "actual": answer.selected_option.option_text,
                    "remarks": "Selected option is marked incorrect."
                })

        # Log violations into FitoutDeviationLog
        for v in violations:
            FitoutDeviationLog.objects.create(
                fitout_request=self.fitout_request,
                fitout_type_name = self.fitout_request.status.name if self.fitout_request and self.fitout_request.status else "",
                flat_type_name="",  # Populate if available
                WorkCategory_name=v["question"].checklist.WorkCategory_name,
                sub_category_name=v["question"].checklist.sub_category_name,
                checklist_item=v["question"].question_text,
                expected_answer=v["expected"],
                actual_observation=v["actual"],
                remarks=v["remarks"]
            )

        return len(violations) == 0  # True if no violations
    
    def __str__(self):
        return f"Review for Request {self.fitout_request.id} by {self.reviewed_by}"  

# ---------------- Checklist Answer Storage ----------------
class ChecklistAnswer(BaseModel):
    """Stores answers for each checklist question per request"""
    fitout_request = models.ForeignKey(FitoutRequest, on_delete=models.CASCADE, related_name="checklist_answers")
    question = models.ForeignKey(ChecklistQuestion, on_delete=models.CASCADE, related_name="checklist_answers")
    selected_option = models.ForeignKey(QuestionOption, on_delete=models.CASCADE, related_name="checklist_answers", null=True, blank=True)
    answer_text = models.TextField(blank=True, null=True)
    photo = models.ImageField(upload_to=unique_checklist_photo_path, blank=True, null=True, unique=False)

    class Meta:
        unique_together = ('fitout_request', 'question')

    def __str__(self):
        return f"ChecklistAnswer: {self.question} → {self.fitout_request}"

# ---------------- Signals ----------------
# @receiver(post_save, sender=ChecklistQuestion)
# def create_yes_no_options(sender, instance, created, **kwargs):
#     """Auto-create Yes/No options if answer_type is YES_NO"""
#     if created and instance.answer_type == ChecklistQuestion.AnswerType.YES_NO:
#         if not instance.options.exists():
#             QuestionOption.objects.bulk_create([
#                 QuestionOption(question=instance, option_text="Yes", is_correct=False),
#                 QuestionOption(question=instance, option_text="No", is_correct=False),
#             ])
            
# @receiver(post_save, sender=FitoutChecklist)
# def update_checklist_names_in_questions(sender, instance, **kwargs):
#     """Update WorkCategory_name and sub_category_name in related questions"""
#     WorkCategory_name = instance.WorkCategory.name if instance.WorkCategory else ""
#     sub_category_name = instance.sub_category.name if instance.sub_category else ""
#     instance.WorkCategory_name = WorkCategory_name
#     instance.sub_category_name = sub_category_name
#     instance.save(update_fields=["WorkCategory_name", "sub_category_name"])   
    
# @receiver(post_save, sender=FitoutType)
# def create_fitout_type_log(sender, instance, created, **kwargs):
#     """Create a FitoutTypeLog entry whenever a FitoutType is created."""
#     if created:
#         FitoutTypeLog.objects.create(
#             fitout_name=instance.name,
#             fitout_type=instance,
#         )