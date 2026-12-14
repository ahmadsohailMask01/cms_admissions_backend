from django.db import models
from microservices.authentication.models import Organization
from microservices.entrytest.models import Entry_Test
from microservices.campus.models import Campus
from microservices.form.models import Form
from microservices.degree.models import Program
from microservices.batch.models import Batch
from microservices.quota.models import Quota

# Create your models here.
class Campaign_Type(models.Model):
    name = models.CharField(max_length=50)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    class Meta:
        db_table = 'CampaignTypes'
class Campaign(models.Model):
    name = models.CharField(max_length=50)
    campus = models.ForeignKey(Campus, on_delete=models.SET_NULL,null=True,blank=True)
    batch = models.ForeignKey(Batch, on_delete=models.SET_NULL,null=True,blank=True)
    prospectus_type = models.CharField(max_length=50,null=True,blank=True)
    online_price = models.CharField(max_length=50,null=True,blank=True)
    cash_price = models.CharField(max_length=50,null=True,blank=True)
    start_date = models.DateTimeField()
    end_date = models.DateTimeField()
    max_preferences = models.IntegerField(null=True,blank=True)
    price_per_test = models.CharField(max_length=50,null=True,blank=True)
    extra_price_per_preference = models.CharField(max_length=50,null=True,blank=True)
    included_preferences = models.IntegerField(null=True,blank=True)
    status = models.IntegerField()
    entry_test = models.ForeignKey(Entry_Test, on_delete=models.SET_NULL,null=True,blank=True)
    form = models.ForeignKey(Form, on_delete=models.SET_NULL,null=True,blank=True)
    organization = models.ForeignKey(Organization, on_delete=models.SET_NULL,null=True,blank=True)
    is_admission_open = models.IntegerField(default=0)
    description = models.TextField(null=True, blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'Campaigns'

class Campaign_Sessions(models.Model):
    campaign_id = models.ForeignKey(Campaign, on_delete=models.CASCADE)
    session_id = models.ForeignKey(Batch, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'CampaignSessions'
        
class Campaign_Program(models.Model):
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE)
    program = models.ForeignKey(Program, on_delete=models.CASCADE)
    test_required = models.IntegerField(default=1)
    seats = models.IntegerField(default=0)
    is_active = models.IntegerField(default=1)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE,null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'Campaign_Programs'

class CampaingProgramCriteria(models.Model):
    bs_weights = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True, help_text="Weightage for BS degree")
    bsc_weights = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True, help_text="Weightage for BSc degree")
    inter_weights = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True, help_text="Weightage for Intermediate")
    ma_weights = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True, help_text="Weightage for MA degree")
    matric_weights = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True, help_text="Weightage for Matriculation")
    min_marks = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True, help_text="Minimum marks required")
    mphil_weights = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True, help_text="Weightage for MPhil degree")
    phd_weights = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True, help_text="Weightage for PhD degree")
    quota = models.ForeignKey(Quota, on_delete=models.CASCADE, null=True, blank=True)
    required_program = models.TextField(blank=True, null=True, help_text="Required program")
    required_subjects = models.TextField(blank=True, null=True, help_text="Required subjects")
    seats = models.PositiveIntegerField(blank=True, null=True, help_text="Number of available seats")
    test_name = models.CharField(max_length=255, default="Campus Test", help_text="Name of the test")
    test_required = models.CharField(max_length=255, default="no", help_text="Is test required?")
    test_weights = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True, help_text="Weightage for test")
    program = models.ForeignKey(Program, on_delete=models.SET_NULL, null=True, blank=True)
    campaign = models.ForeignKey(Campaign, on_delete=models.SET_NULL, null=True, blank=True)
    max_age = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    test_datetime = models.CharField(blank=True, null=True)
    test_venue = models.CharField(blank=True, null=True)
    description = models.CharField(max_length=255, blank=True, null=True, help_text="Description")
    enable_course_work_option = models.IntegerField(default=0, help_text="Enable course work option")
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'CampaingProgramCriteria'

class AdmissionFeeStructure(models.Model):
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE)
    program = models.ForeignKey(Program, on_delete=models.CASCADE)
    quota = models.ForeignKey(Quota, on_delete=models.SET_NULL, null=True, blank=True)
    total_fee = models.FloatField(default=0.0)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'AdmissionFeeStructures'

class AdmissionDraftStructure(models.Model):
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE)
    program = models.ForeignKey(Program, on_delete=models.CASCADE)
    total_fee = models.FloatField(default=0.0)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'AdmissionDraftStructures'

class CampaignApplicants(models.Model):
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE)
    user_id  = models.IntegerField(null=True, blank=True)
    is_allowed = models.IntegerField(null=True, blank=True)
    allowed_by = models.IntegerField(null=True, blank=True)
    not_allowed_by = models.IntegerField(null=True, blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'CampaignApplicants'
