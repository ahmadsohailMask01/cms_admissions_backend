from django.db import models
from django.contrib.auth.models import User
from microservices.authentication.models import Organization
from microservices.degree.models import Program,Previous_Degree_Level,Degree_Certificate_Title,Specialization, ProgramGroup
from microservices.campaign.models import Campaign
from microservices.campus.models import Campus
from microservices.department.models import Department
from microservices.quota.models import Quota


# Create your models here.
class Admission_Type(models.Model):
    name = models.CharField(max_length=50,null=True,blank=True)
    description = models.CharField(max_length=150,null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'AdmissionTypes'
class Admission_Category(models.Model):
    name = models.CharField(max_length=50,null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'AdmissionCategories'
    
class Admission_SubCategory(models.Model):
    admission_category = models.ForeignKey(Admission_Category, on_delete=models.CASCADE,null=True,blank=True)
    name = models.CharField(max_length=50)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'AdmissionSubCategories'

class Admission_Type_Category(models.Model):
    admission_type = models.ForeignKey(Admission_Type, on_delete=models.CASCADE,null=True,blank=True)
    admission_category = models.ForeignKey(Admission_Category, on_delete=models.CASCADE,null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'AdmissionTypeCategories'

class Countries(models.Model):
    name = models.CharField(max_length=50, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    iso3 = models.CharField(max_length=3, null=True, blank=True)
    iso2 = models.CharField(max_length=2, null=True, blank=True)
    phonecode = models.CharField(max_length=255, null=True, blank=True)
    capital = models.CharField(max_length=255, null=True, blank=True)
    currency = models.CharField(max_length=255, null=True, blank=True)
    currency_symbol = models.CharField(max_length=255, null=True, blank=True)
    tld = models.CharField(max_length=255, null=True, blank=True)
    native = models.CharField(max_length=255, null=True, blank=True)
    region = models.CharField(max_length=255, null=True, blank=True)
    subregion = models.CharField(max_length=255, null=True, blank=True)
    timezones = models.TextField(null=True, blank=True)
    translations = models.TextField(null=True, blank=True)
    latitude = models.DecimalField(max_digits=10, decimal_places=8, null=True, blank=True)
    longitude = models.DecimalField(max_digits=11, decimal_places=8, null=True, blank=True)
    emoji = models.CharField(max_length=191, null=True, blank=True)
    emojiU = models.CharField(max_length=191, null=True, blank=True)
    flag = models.BooleanField(null=True, blank=True)
    wikiDataId = models.CharField(max_length=255, null=True, blank=True)


class Cities(models.Model):
    name = models.CharField(max_length=255, null=True, blank=True)
    region = models.CharField(max_length=11, null=True, blank=True)
    state_id = models.PositiveIntegerField( null=True, blank=True)
    state_code = models.CharField(max_length=255, null=True, blank=True)
    country_id = models.PositiveIntegerField( null=True, blank=True)
    country_code = models.CharField(max_length=255, null=True, blank=True)
    latitude = models.DecimalField(max_digits=10, decimal_places=8, null=True, blank=True)
    longitude = models.DecimalField(max_digits=11, decimal_places=8, null=True, blank=True)
    flag = models.SmallIntegerField( null=True, blank=True)
    wikiDataId = models.CharField(max_length=255, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

class Instructor(models.Model):
    user_id = models.IntegerField(null=True, blank=True)
    department_id = models.IntegerField(null=True, blank=True)
    rank = models.CharField(max_length=255, null=True, blank=True)
    grade = models.CharField(max_length=255, null=True, blank=True)
    hire_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=255, null=True, blank=True)
    additional_remarks = models.TextField(null=True, blank=True)
    max_teaching_credit_hours = models.IntegerField(null=True, blank=True)
    image = models.CharField(max_length=255, null=True, blank=True)  # Or use ImageField if storing actual images

    class Meta:
        db_table = 'Instructors'

class Application_Form(models.Model):
    user = models.BigIntegerField(null=True,blank=True)
    campaign = models.ForeignKey(Campaign, on_delete=models.SET_NULL, null=True, blank=True)
    step = models.IntegerField(default=0)
    application_type = models.CharField(max_length=50,null=True,blank=True)
    first_preference = models.ForeignKey(Program, on_delete=models.CASCADE,related_name='first_preference',null=True,blank=True)
    second_preference = models.ForeignKey(Program, on_delete=models.CASCADE,related_name='second_preference',null=True,blank=True)
    third_preference = models.ForeignKey(Program, on_delete=models.CASCADE,related_name='third_preference',null=True,blank=True)
    admission_type = models.ForeignKey(Admission_Type, on_delete=models.CASCADE,null=True,blank=True)
    admission_category = models.ForeignKey(Admission_Category, on_delete=models.CASCADE,null=True,blank=True)
    admission_subcategory = models.ForeignKey(Admission_SubCategory, on_delete=models.CASCADE,null=True,blank=True)
    title = models.CharField(max_length=50,null=True,blank=True)
    first_name = models.CharField(max_length=50,null=True,blank=True)
    last_name = models.CharField(max_length=50,null=True,blank=True)
    applicant_image = models.CharField(max_length=1000,null=True,blank=True)
    father_name = models.CharField(max_length=50,null=True,blank=True)
    gender = models.CharField(max_length=50,null=True,blank=True)
    dob = models.CharField(max_length=50,null=True,blank=True)
    marital_status = models.CharField(max_length=50,null=True,blank=True)
    blood_group = models.CharField(max_length=50,null=True,blank=True)
    religion = models.CharField(max_length=50,null=True,blank=True)
    p_house_no = models.CharField(max_length=50,null=True,blank=True)
    p_street_no = models.CharField(max_length=50,null=True,blank=True)
    p_city = models.CharField(max_length=50,null=True,blank=True)
    p_country = models.CharField(max_length=50,null=True,blank=True)
    p_postal_code = models.CharField(max_length=50,null=True,blank=True)
    p_province = models.CharField(max_length=50,null=True,blank=True)
    c_house_no = models.CharField(max_length=50,null=True,blank=True)
    c_street_no = models.CharField(max_length=50,null=True,blank=True)
    c_city = models.CharField(max_length=50,null=True,blank=True)
    c_country = models.CharField(max_length=50,null=True,blank=True)
    c_postal_code = models.CharField(max_length=50,null=True,blank=True)
    c_province = models.CharField(max_length=50,null=True,blank=True)
    emergency_contact_name = models.CharField(max_length=50,null=True,blank=True)
    emergency_contact_no = models.CharField(max_length=50,null=True,blank=True)
    applicant_cnic = models.CharField(max_length=50,null=True,blank=True)
    applicant_cnic_image = models.CharField(max_length=1000,null=True,blank=True)
    father_cnic = models.CharField(max_length=50,null=True,blank=True)
    father_cnic_image = models.CharField(max_length=1000,null=True,blank=True)
    city_of_birth = models.CharField(max_length=50,null=True,blank=True)
    country_of_permanent_residence= models.CharField(max_length=50,null=True,blank=True)
    nationality = models.CharField(max_length=50,null=True,blank=True)
    other_nationality = models.CharField(max_length=50,null=True,blank=True)
    research_area = models.CharField(max_length=50,null=True,blank=True)
    research_year = models.CharField(max_length=50,null=True,blank=True)
    disability = models.CharField(max_length=50,null=True,blank=True)
    organization = models.ForeignKey(Organization, on_delete=models.SET_NULL,null=True,blank=True)
    is_agreed = models.IntegerField(default=0)
    is_completed = models.IntegerField(default=0)
    is_verified = models.IntegerField(default=0) 
    is_selected = models.IntegerField(default=0)
    obtained_test_score = models.CharField(max_length=50,null=True,blank=True)
    obtained_interview_score = models.CharField(max_length=50,null=True,blank=True)
    name = models.CharField(max_length=500,null=True,blank=True)
    father_occupation = models.CharField(max_length=500,null=True,blank=True)
    father_income = models.CharField(max_length=50,null=True,blank=True)
    bzu_registration_no = models.CharField(max_length=50,null=True,blank=True)
    current_address = models.CharField(max_length=50,null=True,blank=True)
    permanent_address = models.CharField(max_length=50,null=True,blank=True)
    tel_no = models.CharField(max_length=50,null=True,blank=True)
    father_phone = models.CharField(max_length=50,null=True,blank=True)
    applicant_phone = models.CharField(max_length=50,null=True,blank=True)
    place_of_stay = models.CharField(max_length=50,null=True,blank=True)
    hafiz_quran = models.CharField(max_length=50,null=True,blank=True)
    emergency_contact_address = models.CharField(max_length=100,null=True,blank=True)
    applicant_cnic_front = models.CharField(max_length=1000,null=True,blank=True)
    applicant_cnic_back = models.CharField(max_length=1000,null=True,blank=True)
    father_cnic_front = models.CharField(max_length=1000,null=True,blank=True)
    father_cnic_back = models.CharField(max_length=1000,null=True,blank=True)
    need_transport = models.CharField(max_length=50,null=True,blank=True)
    need_mess = models.CharField(max_length=50,null=True,blank=True)
    instructor = models.ForeignKey(Instructor, on_delete=models.SET_NULL,null=True,blank=True)
    supervisor = models.CharField(max_length=500,null=True,blank=True) 
    proposal_topic = models.CharField(max_length=500,null=True,blank=True)
    proposal_attachment = models.CharField(max_length=500,null=True,blank=True)
    is_pakistani_national = models.IntegerField(default=0)
    is_appeared_hsc = models.IntegerField(default=0)
    is_passed_hsc = models.IntegerField(default=0)
    is_passed_admission_test = models.IntegerField(default=0)
    all_pakistan_merit = models.IntegerField(default=0)
    pcsir_employee_quota = models.IntegerField(default=0)
    self_finance_scheme = models.IntegerField(default=0)
    sindh_urban = models.IntegerField(default=0)
    sindh_rural = models.IntegerField(default=0)
    punjab = models.IntegerField(default=0)
    kpk = models.IntegerField(default=0)
    balochistan = models.IntegerField(default=0)
    ajk = models.IntegerField(default=0)
    gilgit_baltistan = models.IntegerField(default=0)
    mother_name = models.CharField(max_length=100, null=True, blank=True)
    mark_of_identification = models.CharField(max_length=100, null=True, blank=True)
    age = models.CharField(max_length=100, null=True, blank=True)
    postal_address = models.CharField(max_length=255, null=True, blank=True)
    subjects = models.TextField(null=True, blank=True)
    signature = models.CharField(max_length=100, null=True, blank=True)
    domicile_district = models.CharField(max_length=100, null=True, blank=True)
    district_province = models.CharField(max_length=100, null=True, blank=True)
    district_city = models.CharField(max_length=100, null=True, blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'ApplicationForms'

class MedicalCertificate(models.Model):
    candidate = models.ForeignKey("application.Application_Form", on_delete=models.CASCADE, related_name="medical_certificates")
    
    height = models.CharField(max_length=50, null=True, blank=True)
    weight = models.CharField(max_length=50, null=True, blank=True)
    chest = models.CharField(max_length=50, null=True, blank=True)
    cns = models.CharField(max_length=50, null=True, blank=True)
    cvs = models.CharField(max_length=50, null=True, blank=True)
    respiration = models.CharField(max_length=50, null=True, blank=True)
    git = models.CharField(max_length=50, null=True, blank=True)
    gat = models.CharField(max_length=50, null=True, blank=True)
    bp = models.CharField(max_length=50, null=True, blank=True)
    eye_sight = models.CharField(max_length=100, null=True, blank=True)
    color_blind = models.CharField(max_length=10, default="No")
    satisfactory = models.CharField(max_length=10, default="Yes")
    reason = models.TextField(null=True, blank=True)

    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "MedicalCertificates"
    
class Application_Form_Academics(models.Model):
    application_form = models.ForeignKey(Application_Form, on_delete=models.SET_NULL,null=True,blank=True)
    type = models.CharField(max_length=500,null=True,blank=True)
    degree = models.CharField(max_length=500,null=True,blank=True)
    university = models.CharField(max_length=500,null=True,blank=True)
    year = models.CharField(max_length=500,null=True,blank=True)
    roll_no = models.CharField(max_length=500,null=True,blank=True)
    total_marks = models.CharField(max_length=500,null=True,blank=True)
    obtain_marks = models.CharField(max_length=500,null=True,blank=True)
    division = models.CharField(max_length=500,null=True,blank=True)
    exam_pass_in = models.CharField(max_length=500,null=True,blank=True)
    grade = models.CharField(max_length=500,null=True,blank=True)
    percentage = models.CharField(max_length=500,null=True,blank=True)
    major_subject = models.CharField(max_length=500,null=True,blank=True)
    position = models.CharField(max_length=500,null=True,blank=True)
    elective_subject_one = models.CharField(max_length=500,null=True,blank=True)
    one_total_marks = models.CharField(max_length=500,null=True,blank=True)
    one_obtain_marks = models.CharField(max_length=500,null=True,blank=True)
    elective_subject_two = models.CharField(max_length=500,null=True,blank=True)
    two_total_marks = models.CharField(max_length=500,null=True,blank=True)
    two_obtain_marks = models.CharField(max_length=500,null=True,blank=True)
    elective_subject_three = models.CharField(max_length=500,null=True,blank=True)
    three_total_marks = models.CharField(max_length=500,null=True,blank=True)
    three_obtain_marks = models.CharField(max_length=500,null=True,blank=True)
    result = models.CharField(max_length=500,null=True,blank=True)
    is_result_awaitng = models.IntegerField(default=0)
    subjects = models.TextField(null=True, blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'ApplicationFormAcademics'

class ApplicationFormProgram(models.Model):
    application_form = models.ForeignKey(Application_Form, on_delete=models.SET_NULL,null=True,blank=True)
    program = models.ForeignKey(Program, on_delete=models.SET_NULL,null=True,blank=True)
    quota = models.ForeignKey(Quota, on_delete=models.SET_NULL,null=True,blank=True)
    test_required = models.CharField(max_length=50,null=True,blank=True)
    test_name = models.TextField(null=True,blank=True)
    study_option = models.CharField(max_length=50,null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'ApplicationPrograms'

class ApplicationFormTest(models.Model):
    application_form = models.ForeignKey(Application_Form, on_delete=models.SET_NULL,null=True,blank=True)
    type = models.CharField(max_length=50,null=True,blank=True)
    roll_no = models.CharField(max_length=50,null=True,blank=True)
    total_marks = models.CharField(max_length=50,null=True,blank=True)
    obtain_marks = models.CharField(max_length=50,null=True,blank=True)
    test_date = models.CharField(max_length=50,null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    class Meta:
        db_table = 'ApplicationFormTests'
class EntryTestResult(models.Model):
    application_form = models.ForeignKey(Application_Form, on_delete=models.SET_NULL,null=True,blank=True)
    campaign = models.ForeignKey(Campaign, on_delete=models.SET_NULL, null=True, blank=True)
    program = models.ForeignKey(Program, on_delete=models.SET_NULL,null=True,blank=True)
    obtain_marks = models.CharField(max_length=50,null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'EntryTestResults'

class ApplicationPublication(models.Model):
    application_form = models.ForeignKey(
        "Application_Form", on_delete=models.SET_NULL, null=True, blank=True
    )
    title = models.CharField(max_length=255, null=True, blank=True)
    name_of_journal = models.CharField(max_length=255, null=True, blank=True)
    year = models.IntegerField(null=True, blank=True)
    volume = models.CharField(max_length=50, null=True, blank=True)
    page_nos = models.CharField(max_length=50, null=True, blank=True)
    issue = models.CharField(max_length=50, null=True, blank=True)
    hec_recognized = models.BooleanField(default=False)

    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "ApplicationPublications"
         
class Application_Form_Work_Experience(models.Model):
    application_form = models.ForeignKey(Application_Form, on_delete=models.CASCADE,null=True,blank=True)
    city = models.CharField(max_length=50,null=True,blank=True)
    employer = models.CharField(max_length=50,null=True,blank=True)
    end_date = models.CharField(max_length=50,null=True,blank=True)
    job_category = models.CharField(max_length=50,null=True,blank=True)
    position = models.CharField(max_length=50,null=True,blank=True)
    start_date = models.CharField(max_length=50,null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'ApplicationFormWorkExperiences'

class Application_Form_Extra_Curricular(models.Model):
    application_form = models.ForeignKey(Application_Form, on_delete=models.CASCADE,null=True,blank=True)
    activity = models.CharField(max_length=50,null=True,blank=True)
    duration = models.CharField(max_length=50,null=True,blank=True)
    level = models.CharField(max_length=50,null=True,blank=True)
    position = models.CharField(max_length=50,null=True,blank=True)
    type = models.CharField(max_length=50,null=True,blank=True)
    year = models.CharField(max_length=50,null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'ApplicationFormExtraCurriculars'

class Application_Form_References(models.Model):
    application_form = models.ForeignKey(Application_Form, on_delete=models.CASCADE,null=True,blank=True)
    address = models.CharField(max_length=50,null=True,blank=True)
    comments = models.CharField(max_length=50,null=True,blank=True)
    contact_no = models.CharField(max_length=50,null=True,blank=True)
    email = models.CharField(max_length=50,null=True,blank=True)
    first_name = models.CharField(max_length=50,null=True,blank=True)
    last_name = models.CharField(max_length=50,null=True,blank=True)
    domicile_documents = models.JSONField(default=list, blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'ApplicationFormReferences'

class Application_Form_Payments(models.Model):
    application_form = models.ForeignKey(Application_Form, on_delete=models.CASCADE,null=True,blank=True)
    voucher_no = models.CharField(max_length=50,null=True,blank=True)
    form_no = models.CharField(max_length=50,null=True,blank=True)
    card_number = models.CharField(max_length=50,null=True,blank=True)
    payment_method = models.CharField(max_length=50,null=True,blank=True)
    ccv_no = models.CharField(max_length=50,null=True,blank=True)
    expiry_date = models.CharField(max_length=50,null=True,blank=True)
    is_paid = models.IntegerField(default=0)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'ApplicationFormPayments'

class Application_Normal_Issues(models.Model):
    application_form = models.ForeignKey(Application_Form, on_delete=models.CASCADE,null=True,blank=True)
    applicant_image_issue = models.CharField(max_length=50,null=True,blank=True)
    applicant_cnic_issue = models.CharField(max_length=50,null=True,blank=True)
    father_cnic_issue = models.CharField(max_length=50,null=True,blank=True)
    other_issue = models.CharField(max_length=50,null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'ApplicationNormalIssues'

class Application_Academics_Issues(models.Model):
    application_form = models.ForeignKey(Application_Form, on_delete=models.CASCADE,null=True,blank=True)
    degree_level = models.CharField(max_length=50,null=True,blank=True)
    issue = models.CharField(max_length=50,null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'ApplicationAcademicsIssues'
from django.db import models

class MeritListTemplate(models.Model):
    name = models.CharField(max_length=200, null=True, blank=True)
    is_form_no_show = models.BooleanField(default=False)
    is_student_name_show = models.BooleanField(default=False)
    is_father_name_show = models.BooleanField(default=False)
    is_DOB_show = models.BooleanField(default=False)
    is_age_show = models.BooleanField(default=False)
    matric_marks_show = models.BooleanField(default=False)
    matric_score_show = models.BooleanField(default=False)
    inter_marks_show = models.BooleanField(default=False)
    inter_score_show = models.BooleanField(default=False)
    bsc_marks_show = models.BooleanField(default=False)
    bsc_score_show = models.BooleanField(default=False)
    bs_marks_show = models.BooleanField(default=False)
    bs_scores_show = models.BooleanField(default=False)
    ma_marks_show = models.BooleanField(default=False)
    ma_score_show = models.BooleanField(default=False)
    mphil_marks_show = models.BooleanField(default=False)
    mphil_score_show = models.BooleanField(default=False)
    description = models.TextField(null=True, blank=True)
    hafiz_show = models.BooleanField(default=False)
    merit_show = models.BooleanField(default=False)
    test_marks_show = models.BooleanField(default=False)
    test_score_show = models.BooleanField(default=False)
    remarks_show = models.BooleanField(default=False)
    last_date_show = models.BooleanField(default=False)
    is_approval_needed = models.BooleanField(default=False)
    hafiz_marks = models.IntegerField(null=True, blank=True)
    hafiz_apply_on = models.CharField(max_length=50, null=True, blank=True)  # e.g., 'matric', 'inter', etc.
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'MeritListTemplates'

class MeritLists(models.Model):
    campaign = models.ForeignKey(Campaign, on_delete=models.SET_NULL,null=True,blank=True)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL,null=True,blank=True)
    program = models.ForeignKey(Program, on_delete=models.SET_NULL,null=True,blank=True)
    quota = models.ForeignKey(Quota, on_delete=models.SET_NULL,null=True,blank=True)
    generated_by = models.BigIntegerField(null=True,blank=True)
    name = models.CharField(max_length=200,null=True,blank=True)
    last_date = models.CharField(max_length=200,null=True,blank=True)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE,null=True,blank=True)
    url_token = models.CharField(max_length=200,null=True,blank=True)
    is_approve = models.IntegerField(default=0)
    program_ids = models.CharField(max_length=255, null=True, blank=True)  # <-- fixed
    type = models.CharField(max_length=100, null=True, blank=True)  
    merit_list_template = models.ForeignKey(MeritListTemplate, on_delete=models.SET_NULL, null=True, blank=True)
    list_number = models.IntegerField(null=True, blank=True)
    multiplier = models.IntegerField(default=1)
    want_to_include = models.CharField(max_length=20, null=True, blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'MeritLists'

class MeritListApplication(models.Model):
    merit_list = models.ForeignKey(MeritLists, on_delete=models.CASCADE)
    application_form = models.ForeignKey(Application_Form, on_delete=models.CASCADE)
    program = models.ForeignKey(Program, on_delete=models.CASCADE)
    quota = models.ForeignKey(Quota, on_delete=models.CASCADE)
    merit_no = models.CharField(max_length=50,null=True,blank=True)
    first_name = models.CharField(max_length=50,null=True,blank=True)
    last_name = models.CharField(max_length=50,null=True,blank=True)
    father_name = models.CharField(max_length=50,null=True,blank=True)
    cnic = models.CharField(max_length=50,null=True,blank=True)
    aggregrate = models.CharField(max_length=50,null=True,blank=True)
    program_ids = models.CharField(max_length=500,null=True,blank=True)
    matric_score = models.CharField(max_length=50, null=True, blank=True)
    inter_score = models.CharField(max_length=50, null=True, blank=True)
    bsc_score = models.CharField(max_length=50, null=True, blank=True)
    bs_score = models.CharField(max_length=50, null=True, blank=True)
    ma_score = models.CharField(max_length=50, null=True, blank=True)
    mphil_score = models.CharField(max_length=50, null=True, blank=True)
    phd_score = models.CharField(max_length=50, null=True, blank=True)
    test_score = models.CharField(max_length=50,null=True,blank=True)
    test_name = models.TextField(null=True,blank=True)
    test_total_marks = models.CharField(max_length=50,null=True,blank=True)
    test_obtain_marks = models.CharField(max_length=50,null=True,blank=True)
    voucher_url_token =models.CharField(max_length=200, null=True, blank=True)
    admission_letter_url_token = models.CharField(max_length=200, null=True, blank=True)
    is_paid = models.IntegerField(default=0)
    remaining_amount = models.CharField(max_length=50, null=True, blank=True)
    msg_send = models.IntegerField(default=0)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'MeritListApplications'
class MeritListLogs(models.Model):
    merit_list = models.ForeignKey(MeritLists, on_delete=models.SET_NULL, null=True,blank=True,related_name='logs')
    action_by = models.BigIntegerField(null=False, blank=False)
    action = models.CharField(max_length=255, null=False, blank=False)
    program = models.ForeignKey(Program, on_delete=models.SET_NULL, null=True, blank=True)

    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'MeritListLogs'
class Selected_Applicants(models.Model):
    campaign = models.ForeignKey(Campaign, on_delete=models.SET_NULL,null=True,blank=True)
    campus = models.ForeignKey(Campus, on_delete=models.SET_NULL,null=True,blank=True)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL,null=True,blank=True)
    merit_list = models.ForeignKey(MeritLists, on_delete=models.SET_NULL,null=True,blank=True)
    merit_list_application = models.ForeignKey(MeritListApplication, on_delete=models.SET_NULL,null=True,blank=True)
    voucher_due_date = models.CharField(max_length=50,null=True,blank=True)
    preffered_class_timing = models.CharField(max_length=50,null=True,blank=True)
    admission_category = models.CharField(max_length=50)
    admission_sub_category = models.CharField(max_length=50,null=True,blank=True)
    selection_remarks = models.CharField(max_length=200,null=True,blank=True)
    additional_remarks = models.CharField(max_length=200,null=True,blank=True)
    application_form = models.ForeignKey(Application_Form, on_delete=models.SET_NULL,null=True,blank=True)
    merit_no = models.CharField(max_length=50,null=True,blank=True)
    degree = models.ForeignKey(Program, on_delete=models.SET_NULL,null=True,blank=True)
    quota = models.ForeignKey(Quota, on_delete=models.SET_NULL,null=True,blank=True)
    organization = models.ForeignKey(Organization, on_delete=models.SET_NULL,null=True,blank=True)
    session_id = models.IntegerField(null=True,blank=True)
    program_group = models.ForeignKey(ProgramGroup, on_delete=models.SET_NULL, null=True, blank=True)
    is_added = models.BooleanField(default=False)
    is_blocked= models.BooleanField(default=False)
    is_paid = models.BooleanField(default=False)
    url_token = models.CharField(max_length=50,null=True,blank=True)
    bp_no = models.CharField(max_length=50,null=True,blank=True)
    bp_response = models.TextField(null=True,blank=True)
    is_cancel = models.BooleanField(default=False)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'SelectedApplicants'

class Application_Issue_Fields(models.Model):
    application_form = models.ForeignKey(Application_Form, on_delete=models.CASCADE)
    name = models.CharField(max_length=50)
    issue = models.CharField(max_length=500)
    mandatory = models.BooleanField(default=False)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'ApplicationIssueFields'
    
class ApplicationLogs(models.Model):
    application_form = models.ForeignKey(Application_Form, on_delete=models.CASCADE)
    user_id = models.IntegerField(null=True, blank=True)
    email = models.CharField(max_length=255, null=True, blank=True)
    message = models.TextField(null=True, blank=True)
    previous_data = models.JSONField(null=True, blank=True)
    new_data = models.JSONField(null=True, blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'ApplicationLogs'

class ApplicationDrafts(models.Model):
    application_form = models.ForeignKey(Application_Form, on_delete=models.CASCADE)
    draft_no = models.CharField(max_length=100)
    draft_date = models.CharField(max_length=100)  # stored as string
    amount = models.FloatField()
    is_cancel= models.BooleanField(default=False)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'ApplicationDrafts'



class AdmissionLetterTemplate(models.Model):
    name = models.CharField(max_length=200, null=True, blank=True)   # Template name
    message = models.TextField(null=True, blank=True)                # Letter body (HTML / Rich text)
    status = models.CharField(                                       # Active/Inactive
        max_length=20,
        choices=(("active", "Active"), ("inactive", "Inactive")),
        default="active"
    )

    createdAt = models.DateTimeField(auto_now_add=True)              # Auto set on create
    updatedAt = models.DateTimeField(auto_now=True)                  # Auto update on save

    class Meta:
        db_table = "AdmissionLetterTemplates"

    def __str__(self):
        return self.name if self.name else "Unnamed Admission Letter Template"