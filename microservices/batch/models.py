from django.db import models

# Create your models here.
class Batch(models.Model):
    name = models.CharField(max_length=255)
    year = models.CharField(max_length=255)
    type = models.CharField(max_length=255)
    code = models.CharField(max_length=255)
    session_category_id = models.IntegerField(null=True, blank=True)
    campus_id = models.IntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=False)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    ref_id = models.BigIntegerField(null=True, blank=True)

    class Meta:
        db_table = 'Sessions'

class SessionCategories(models.Model):
    name = models.CharField(max_length=255, null=True, blank=True)
    code = models.CharField(max_length=255, null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    ref_id = models.BigIntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=False)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'SessionCategories'

class Semester(models.Model):
    id = models.AutoField(primary_key=True)
    semester_no = models.IntegerField()
    session_id = models.IntegerField()
    program_id = models.IntegerField()
    start_date = models.DateField()
    end_date = models.DateField()
    allowed_credits_hours = models.IntegerField()
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)
    semester_code = models.CharField(max_length=255)

    class Meta:
        db_table = 'Smesters'

class SemesterSession(models.Model):
    SESSION_TYPE_CHOICES = [
        ('SPRING', 'Spring'),
        ('FALL', 'Fall'),
        ('SUMMER', 'Summer'),
    ]

    STATUS_CHOICES = [
        ('ACTIVE', 'Active'),
        ('INACTIVE', 'Inactive'),
    ]

    session_id = models.IntegerField()
    semester_id = models.IntegerField()
    year = models.IntegerField()
    allowed_credit_hours = models.IntegerField()
    total_credit_hours = models.IntegerField()
    program_code = models.CharField(max_length=255)
    type = models.CharField(max_length=10, choices=SESSION_TYPE_CHOICES)
    semester_code = models.CharField(max_length=255)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES)
    enrollment_deadline = models.DateField()

    class Meta:
        db_table = 'SemesterSessions'

class SemesterFeeConfigurations(models.Model):
    TYPE_CHOICES = [
        ('semester_fee', 'Semester Fee'),
        ('credit_hour_fee', 'Credit Hour Fee'),
    ]

    smester_session_id = models.IntegerField()
    fee_per_credit_hour = models.FloatField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    fee_per_credit_hour_after_due_date = models.FloatField(null=True, blank=True)
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)

    semester_fee = models.FloatField(null=True, blank=True)
    semester_fee_after_due_date = models.FloatField(null=True, blank=True)
    tuition_fees = models.FloatField(null=True, blank=True)
    registration_fees = models.FloatField(null=True, blank=True)
    medical_examination = models.FloatField(null=True, blank=True)
    admin_charges = models.FloatField(null=True, blank=True)
    lab_charges = models.FloatField(null=True, blank=True)
    survey_camp = models.FloatField(null=True, blank=True)
    mosque_fee = models.FloatField(null=True, blank=True)
    field_work_fee = models.FloatField(null=True, blank=True)
    magazine_fee = models.FloatField(null=True, blank=True)
    union_fee = models.FloatField(null=True, blank=True)
    convocation_fee = models.FloatField(null=True, blank=True)
    digital_library_charges = models.FloatField(null=True, blank=True)
    degree_issuence = models.FloatField(null=True, blank=True)
    scouting_rovering = models.FloatField(null=True, blank=True)
    online_teaching_support = models.FloatField(null=True, blank=True)
    dep_charges = models.FloatField(null=True, blank=True)
    library_rental_fee = models.FloatField(null=True, blank=True)
    internet_charges = models.FloatField(null=True, blank=True)
    cost_computer = models.FloatField(null=True, blank=True)
    examination_fee = models.FloatField(null=True, blank=True)
    research_fund = models.FloatField(null=True, blank=True)
    medical_certificate = models.FloatField(null=True, blank=True)
    contingent_charges = models.FloatField(null=True, blank=True)
    utility_fee = models.FloatField(null=True, blank=True)
    verification_fee = models.FloatField(null=True, blank=True)
    library_services_fee = models.FloatField(null=True, blank=True)
    bus_charges = models.FloatField(null=True, blank=True)
    breakage_fee = models.FloatField(null=True, blank=True)
    id_card_fee = models.FloatField(null=True, blank=True)
    bzt_stc_fee = models.FloatField(null=True, blank=True)
    special_fee = models.FloatField(null=True, blank=True)
    sports_fee = models.FloatField(null=True, blank=True)
    addmission_fee = models.FloatField(null=True, blank=True)
    total_fee = models.FloatField(null=True, blank=True)

    class Meta:
        db_table = 'SemesterFeeConfigurations'