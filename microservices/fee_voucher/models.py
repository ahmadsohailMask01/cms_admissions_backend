from django.db import models
from microservices.authentication.models import Organization
from microservices.campus.models import Campus
from microservices.campaign.models import Campaign
from microservices.department.models import Department
from microservices.degree.models import Program
from microservices.application.models import Application_Form,Selected_Applicants
from microservices.quota.models import Quota
from microservices.degree.models import ProgramSession

# Create your models here.
class Currencies(models.Model):
    name = models.CharField(max_length=50,null=True,blank=True)
    code = models.CharField(max_length=50,null=True,blank=True)
    symbol = models.CharField(max_length=50,null=True,blank=True)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE,null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'Currencies'

class Fee_Vouchers(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE)
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE)
    campus = models.ForeignKey(Campus, on_delete=models.CASCADE,null=True,blank=True)
    department = models.ForeignKey(Department, on_delete=models.CASCADE)
    program = models.ForeignKey(Program, on_delete=models.CASCADE)
    currency = models.ForeignKey(Currencies, on_delete=models.CASCADE)
    program_type = models.CharField(max_length=50)
    admission_category = models.CharField(max_length=50)
    admission_sub_category = models.CharField(max_length=50)
    no_of_courses = models.CharField(max_length=50)
    total_credit_hours = models.CharField(max_length=50)
    admission_fee = models.CharField(max_length=50)
    registration_fee = models.CharField(max_length=50)
    tution_fee_per_credit_hour = models.CharField(max_length=50)
    enrollment_fee_per_course = models.CharField(max_length=50)
    university_admin_charges = models.CharField(max_length=50)
    examination_fee_per_course = models.CharField(max_length=50)
    medical_examination_fee = models.CharField(max_length=50)
    societies_clubs_fee = models.CharField(max_length=50)
    medical_diagnosis_charges = models.CharField(max_length=50)
    cocurricular_activities_fee = models.CharField(max_length=50)
    lab_studies_fee = models.CharField(max_length=50,null=True,blank=True)
    self_finance_fee = models.CharField(max_length=50,null=True,blank=True)
    cme_fund = models.CharField(max_length=50,null=True,blank=True)
    overseas_tution_fee = models.CharField(max_length=50,null=True,blank=True)
    fee_discount = models.CharField(max_length=50,null=True,blank=True)
    pbc_registration_fee = models.CharField(max_length=50,null=True,blank=True)
    pmc_registration_fee = models.CharField(max_length=50,null=True,blank=True)
    withholding_tax = models.CharField(max_length=50,null=True,blank=True)
    fee_structure_type = models.CharField(max_length=50,null=True,blank=True)
    withholding_tax_applicable = models.IntegerField(default=0)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'Fee_Vouchers'

class AdmissionFeeVoucher(models.Model):
    voucher_code = models.CharField(max_length=50,unique=True)
    fms_voucher_id = models.IntegerField(null=True,blank=True)
    fms_voucher_code = models.CharField(max_length=50,null=True,blank=True)
    voucher_type = models.CharField(max_length=50,null=True,blank=True)
    url_token = models.CharField(max_length=50,null=True,blank=True)
    application_form = models.ForeignKey(Application_Form, on_delete=models.SET_NULL,null=True,blank=True)
    selected_applicant = models.ForeignKey(Selected_Applicants, on_delete=models.SET_NULL,null=True,blank=True)
    campaign = models.ForeignKey(Campaign, on_delete=models.SET_NULL,null=True,blank=True)
    program = models.ForeignKey(Program, on_delete=models.SET_NULL,null=True,blank=True)
    quota = models.ForeignKey(Quota, on_delete=models.SET_NULL,null=True,blank=True)
    due_date = models.CharField(max_length=50,null=True,blank=True)
    is_paid = models.IntegerField(default=0)
    tution_fee = models.CharField(max_length=50,null=True,blank=True)
    registration_fee = models.CharField(max_length=50,null=True,blank=True)
    medical_fee = models.CharField(max_length=50,null=True,blank=True)
    admin_charges = models.CharField(max_length=50,null=True,blank=True)
    amount = models.CharField(max_length=50,null=True,blank=True)
    payment_mode = models.CharField(max_length=50,null=True,blank=True)
    payment_date = models.CharField(max_length=50,null=True,blank=True)
    student_id = models.IntegerField(null=True,blank=True)
    semester_id = models.IntegerField(null=True,blank=True)
    is_added_to_sap = models.IntegerField(null=True,blank=True)
    is_added_to_sap_create = models.IntegerField(null=True,blank=True)
    transaction_id = models.CharField(max_length=100,null=True,blank=True)
    sap_response = models.TextField(null=True,blank=True)
    sap_response_invoice = models.TextField(null=True,blank=True)
    is_cancel = models.BooleanField(default=False)
    attachment = models.CharField(null=True,blank=True)
    payment_id = models.CharField(null=True,blank=True)
    total_fine = models.BigIntegerField(null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'AMS_Fee_Vouchers'

class FineOnAdmissionVoucher(models.Model):
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE, null=True, blank=True)
    department = models.ForeignKey(Department, on_delete=models.CASCADE, null=True, blank=True)
    fine_per_day = models.BigIntegerField(default=0)
    description = models.CharField(max_length=255,null=True,blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'FineOnAMSVoucher'
        
class HMSVoucher(models.Model):
    requester_id = models.IntegerField(null=True, blank=True)
    amount = models.IntegerField(null=True, blank=True)
    voucher_type = models.CharField(max_length=50, null=True, blank=True)
    voucher_code = models.FloatField(null=True, blank=True)   # Sequelize DOUBLE → Django FloatField
    voucher_status = models.CharField(max_length=50, null=True, blank=True)
    voucher_description = models.CharField(max_length=255, null=True, blank=True)
    payment_mode = models.CharField(max_length=50, null=True, blank=True)
    voucher_date = models.DateTimeField(null=True, blank=True)
    paid_date = models.DateTimeField(null=True, blank=True)
    expiry_date = models.DateTimeField(null=True, blank=True)
    is_active = models.IntegerField(default=1)
    is_deleted = models.IntegerField(default=0)
    deleted_by = models.IntegerField(null=True, blank=True)
    deleted_date = models.DateTimeField(null=True, blank=True)
    request_id = models.IntegerField(null=True, blank=True)
    allocation_id = models.IntegerField(null=True, blank=True)
    bank_account_number = models.CharField(max_length=100, null=True, blank=True)
    bank_name = models.CharField(max_length=100, null=True, blank=True)
    bank_account_type = models.CharField(max_length=50, null=True, blank=True)
    building_id = models.IntegerField(null=True, blank=True)
    cost_center = models.CharField(max_length=100, null=True, blank=True)
    is_paid = models.IntegerField(default=0)
    transaction_id = models.CharField(max_length=100, null=True, blank=True)
    sap_response = models.TextField(null=True, blank=True)
    is_add_to_sap = models.IntegerField(default=0)
    sap_response_invoice = models.TextField(null=True, blank=True)
    is_added_to_sap = models.IntegerField(default=0)

    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'HMSVouchers'
        
class AdmissionFeeVoucherLogs(models.Model):
    ams_fee_voucher_id = models.IntegerField()
    action = models.CharField(max_length=255)
    performed_by = models.IntegerField()
    previous_data = models.JSONField(null=True, blank=True)
    new_data = models.JSONField(null=True, blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'AMS_Fee_Vouchers_Logs'

class Voucher_Template(models.Model):
    name = models.CharField(max_length=50,null=True,blank=True)
    logo = models.CharField(max_length=1500,null=True,blank=True)
    phone = models.CharField(max_length=50,null=True,blank=True)
    email = models.CharField(max_length=50,null=True,blank=True)
    address = models.CharField(max_length=1500,null=True,blank=True)
    description = models.CharField(max_length=2500,null=True,blank=True)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE,null=True,blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

class Student(models.Model):
    user_id = models.IntegerField(null=True, blank=True)
    application_form_id = models.IntegerField(null=True, blank=True)
    department_id = models.IntegerField(null=True, blank=True)
    program_session = models.ForeignKey(ProgramSession, on_delete=models.CASCADE, null=True, blank=True)
    freezed_semester = models.IntegerField(null=True, blank=True)
    roll_no = models.CharField(max_length=100, null=True, blank=True)
    selected_applicant_id = models.IntegerField(null=True, blank=True)
    cgpa = models.FloatField(null=True, blank=True)

    is_id_card_assigned = models.BooleanField(default=False)
    has_semester_freezed = models.BooleanField(default=False)
    has_course_freezed = models.BooleanField(default=False)
    is_detain = models.BooleanField(default=False)
    is_dropped = models.BooleanField(default=False)
    is_semester_freeze = models.BooleanField(default=False)
    is_readmit = models.BooleanField(default=False)
    is_cancel = models.BooleanField(default=False)

    old_session = models.IntegerField(null=True, blank=True)
    original_session = models.IntegerField(null=True, blank=True)
    dropped_semester_session = models.IntegerField(null=True, blank=True)
    detained_semester_session = models.IntegerField(null=True, blank=True)

    created_by = models.IntegerField(null=True, blank=True)
    updated_by = models.IntegerField(null=True, blank=True)
    deleted_by = models.IntegerField(null=True, blank=True)
    restored_by = models.IntegerField(null=True, blank=True)

    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    deletedAt = models.DateTimeField(null=True, blank=True)  # mimic Sequelize paranoid

    class Meta:
        db_table = 'Students'