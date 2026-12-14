from datetime import datetime, timedelta
from django.utils.timezone import localtime,make_aware, get_default_timezone
from django.contrib.auth.models import User
from rest_framework.decorators import api_view,authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.authtoken.models import Token
from django.db.models import F
from django.db.models import Q
from admissionSystem.utils.bp_creation import bp_creation
from admissionSystem.utils.push_to_sap import push_to_sap
from admissionSystem.utils.push_to_sap_manual import push_to_sap_manual
from admissionSystem.utils.push_to_sap_manual_create import push_to_sap_manual_create
from admissionSystem.utils.push_to_sap_manual_invoice import push_to_sap_manual_invoice
from microservices.batch.models import Semester
from microservices.entrytest.models import Entry_Test, EntryTestPrograms
from microservices.fee_voucher.models import Fee_Vouchers,Currencies, HMSVoucher, Student,Voucher_Template,AdmissionFeeVoucher,FineOnAdmissionVoucher,AdmissionFeeVoucherLogs
from microservices.authentication.models import Organization,Additional_User_information
from microservices.campaign.models import Campaign, Campaign_Program
from microservices.campus.models import Campus
from microservices.department.models import Department
from microservices.degree.models import Program, ProgramGroup, ProgramSession

from django.template.loader import render_to_string
from django.http import HttpResponse
from xhtml2pdf import pisa
import base64
from django.conf import settings
import uuid
import os
from admissionSystem.utils.decorators import jwt_authentication_required
from microservices.application.models import Application_Form, ApplicationFormProgram, ApplicationFormTest, ApplicationLogs, Selected_Applicants
from microservices.application.utils import calculate_campus_test_fee
import re
from django.db import transaction
from django.db.models import BigIntegerField
from django.db.models.functions import Cast
from django.db.models import OuterRef, Subquery, CharField
from microservices.authentication.models import AuthUser
from admissionSystem.utils.today_date_util import get_today_utc_datetime
from microservices.quota.models import Quota
import threading
# Create your views here.

def get_program_group(program):
    if not program:
        return "MORNING"
    session = ProgramSession.objects.filter(program_id=program.id).first()
    if session:
        pg = ProgramGroup.objects.filter(id=session.program_group_id).first()
        if pg:
            return pg.group
    return "MORNING"


def save_base64_image(base64_string, folder,domain):
   img_str = base64_string.split(';base64,')[-1]
   ext =''
   if base64_string.startswith('data:image/png'):
       ext = 'png'
   elif base64_string.startswith('data:application/pdf'):
       ext = 'pdf'
   else:
       ext = 'jpg'
   image_name = f"image_{uuid.uuid4().hex}.{ext}"
   # if folder not exist create folder first
   if not os.path.exists(os.path.join(settings.MEDIA_ROOT, folder)):
       os.makedirs(os.path.join(settings.MEDIA_ROOT, folder))
   image_path = os.path.join(settings.MEDIA_ROOT, folder, image_name)
   with open(image_path, "wb") as fh:
         fh.write(base64.b64decode(img_str))
         return f"{domain}/media/{folder}/{image_name}"


def isBase64(s):
    # if len(s) % 4 != 0:
    #     return False
    if s.startswith('data:image'):
        return True
    if s.startswith('data:application'):
        return True
    else:
        return False 
@api_view(['GET'])
def getCurrencies(request):
    if(request.method == 'GET'):
        currencies = Currencies.objects.all()
        context = {
            'currencies': currencies.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['GET'])
@jwt_authentication_required
def getFeeVouchers(request):
    if(request.method == 'GET'):
        user = request.user
        user_id = user[0].get('id')
        user_additional_information = Additional_User_information.objects.filter(user_id=user_id).first()
        organization_id = user_additional_information.organization_id
        
        fee_vouchers = Fee_Vouchers.objects.filter(organization_id=organization_id).annotate(campaign_name=F('campaign__name'),campus_name=F('campaign__campus__name'),department_name=F('department__name'),degree_name=F('degree__name'),currency_name=F('currency__name'),currency_symbol=F('currency__symbol'),currency_code=F('currency__code'))
        context = {
            'fee_vouchers': fee_vouchers.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
        
@api_view(['POST'])
@jwt_authentication_required
def addFeeVoucher(request):
    if(request.method == 'POST'):
        user = request.user
        user_id = user[0].get('id')
        user_additional_information = Additional_User_information.objects.filter(user_id=user_id).first()
        organization_id = user_additional_information.organization_id
        campaign_id = request.data.get('campaign_id')
        campaign = Campaign.objects.filter(id=campaign_id).first()
        campus_id = request.data.get('campus_id')
        campus = Campus.objects.filter(id=campus_id).first()
        department_id = request.data.get('department_id')
        department = Department.objects.filter(id=department_id).first()
        degree_id = request.data.get('degree_id')
        degree = Program.objects.filter(id=degree_id).first()
        currency_id = request.data.get('currency_id')
        currency = Currencies.objects.filter(id=currency_id).first()
        program_type = request.data.get('program_type')
        admission_category = request.data.get('admission_category')
        admission_sub_category = request.data.get('admission_sub_category')
        no_of_courses = request.data.get('no_of_courses')
        total_credit_hours = request.data.get('total_credit_hours')
        admission_fee = request.data.get('admission_fee')
        registration_fee = request.data.get('registration_fee')
        tution_fee_per_credit_hour = request.data.get('tution_fee_per_credit_hour')
        enrollment_fee_per_course = request.data.get('enrollment_fee_per_course')
        university_admin_charges = request.data.get('university_admin_charges')
        examination_fee_per_course = request.data.get('examination_fee_per_course')
        medical_examination_fee = request.data.get('medical_examination_fee')
        societies_clubs_fee = request.data.get('societies_clubs_fee')
        medical_diagnosis_charges = request.data.get('medical_diagnosis_charges')
        cocurricular_activities_fee = request.data.get('cocurricular_activities_fee')
        lab_studies_fee = request.data.get('lab_studies_fee')
        self_finance_fee = request.data.get('self_finance_fee')
        cme_fund = request.data.get('cme_fund')
        overseas_tution_fee = request.data.get('overseas_tution_fee')
        fee_discount = request.data.get('fee_discount')
        pbc_registration_fee = request.data.get('pbc_registration_fee')
        pmc_registration_fee = request.data.get('pmc_registration_fee')
        withholding_tax = request.data.get('withholding_tax')
        withholding_tax_applicable = request.data.get('withholding_tax_applicable')
        fee_structure_type = request.data.get('fee_structure_type')
        fee_voucher = Fee_Vouchers.objects.create(organization_id=organization_id,campaign=campaign,campus=campus,department=department,program=degree,currency=currency,program_type=program_type,admission_category=admission_category,admission_sub_category=admission_sub_category,no_of_courses=no_of_courses,total_credit_hours=total_credit_hours,admission_fee=admission_fee,registration_fee=registration_fee,tution_fee_per_credit_hour=tution_fee_per_credit_hour,enrollment_fee_per_course=enrollment_fee_per_course,university_admin_charges=university_admin_charges,examination_fee_per_course=examination_fee_per_course,medical_examination_fee=medical_examination_fee,societies_clubs_fee=societies_clubs_fee,medical_diagnosis_charges=medical_diagnosis_charges,cocurricular_activities_fee=cocurricular_activities_fee,lab_studies_fee=lab_studies_fee,self_finance_fee=self_finance_fee,cme_fund=cme_fund,overseas_tution_fee=overseas_tution_fee,fee_discount=fee_discount,pbc_registration_fee=pbc_registration_fee,withholding_tax=withholding_tax,withholding_tax_applicable=withholding_tax_applicable,pmc_registration_fee=pmc_registration_fee,fee_structure_type=fee_structure_type)
        fee_voucher.save()
        context = {
            'success': 'Fee Voucher added successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['Get'])
@jwt_authentication_required
def deleteFeeVoucher(request,fee_voucher_id):
    if(request.method == 'GET'):
        fee_voucher = Fee_Vouchers.objects.filter(id=fee_voucher_id).first()
        fee_voucher.delete()
        context = {
            'success': 'Fee Voucher deleted successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@jwt_authentication_required
def updateFeeVoucher(request):
    if(request.method == 'POST'):
        id = request.data.get('id')
        campaign_id = request.data.get('campaign_id')
        campaign = Campaign.objects.filter(id=campaign_id).first()
        department_id = request.data.get('department_id')
        department = Department.objects.filter(id=department_id).first()
        degree_id = request.data.get('degree_id')
        degree = Program.objects.filter(id=degree_id).first()
        currency_id = request.data.get('currency_id')
        currency = Currencies.objects.filter(id=currency_id).first()
        program_type = request.data.get('program_type')
        admission_category = request.data.get('admission_category')
        admission_sub_category = request.data.get('admission_sub_category')
        no_of_courses = request.data.get('no_of_courses')
        total_credit_hours = request.data.get('total_credit_hours')
        admission_fee = request.data.get('admission_fee')
        registration_fee = request.data.get('registration_fee')
        tution_fee_per_credit_hour = request.data.get('tution_fee_per_credit_hour')
        enrollment_fee_per_course = request.data.get('enrollment_fee_per_course')
        university_admin_charges = request.data.get('university_admin_charges')
        examination_fee_per_course = request.data.get('examination_fee_per_course')
        medical_examination_fee = request.data.get('medical_examination_fee')
        societies_clubs_fee = request.data.get('societies_clubs_fee')
        medical_diagnosis_charges = request.data.get('medical_diagnosis_charges')
        cocurriluar_activities_fee = request.data.get('cocurriluar_activities_fee')
        lab_studies_fee = request.data.get('lab_studies_fee')
        self_finance_fee = request.data.get('self_finance_fee')
        cme_fund = request.data.get('cme_fund')
        overseas_tution_fee = request.data.get('overseas_tution_fee')
        fee_discount = request.data.get('fee_discount')
        pbc_registartion_fee = request.data.get('pbc_registartion_fee')
        withholding_tax = request.data.get('withholding_tax')
        withholding_tax_applicable = request.data.get('withholding_tax_applicable')
        fee_voucher = Fee_Vouchers.objects.filter(id=id).first()
        fee_voucher.campaign = campaign
        fee_voucher.department = department
        fee_voucher.program = degree
        fee_voucher.currency = currency
        fee_voucher.program_type = program_type
        fee_voucher.admission_category = admission_category
        fee_voucher.admission_sub_category = admission_sub_category
        fee_voucher.no_of_courses = no_of_courses
        fee_voucher.total_credit_hours = total_credit_hours
        fee_voucher.admission_fee = admission_fee
        fee_voucher.registration_fee = registration_fee
        fee_voucher.tution_fee_per_credit_hour = tution_fee_per_credit_hour
        fee_voucher.enrollment_fee_per_course = enrollment_fee_per_course
        fee_voucher.university_admin_charges = university_admin_charges
        fee_voucher.examination_fee_per_course = examination_fee_per_course
        fee_voucher.medical_examination_fee = medical_examination_fee
        fee_voucher.societies_clubs_fee = societies_clubs_fee
        fee_voucher.medical_diagnosis_charges = medical_diagnosis_charges
        fee_voucher.cocurriluar_activities_fee = cocurriluar_activities_fee
        fee_voucher.lab_studies_fee = lab_studies_fee
        fee_voucher.self_finance_fee = self_finance_fee
        fee_voucher.cme_fund = cme_fund
        fee_voucher.overseas_tution_fee = overseas_tution_fee
        fee_voucher.fee_discount = fee_discount
        fee_voucher.pbc_registartion_fee = pbc_registartion_fee
        fee_voucher.withholding_tax = withholding_tax
        fee_voucher.withholding_tax_applicable = withholding_tax_applicable
        fee_voucher.save()
        context = {
            'success': 'Fee Voucher updated successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['GET'])
@jwt_authentication_required
def getFeeVoucherById(request,fee_voucher_id):
    if(request.method == 'GET'):
        fee_voucher = Fee_Vouchers.objects.filter(id=fee_voucher_id)
        context = {
            'fee_voucher': fee_voucher.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
    
@api_view(['POST'])
@jwt_authentication_required
def filterFeeVouchers(request):
    if(request.method =="POST"):
        campaign_id = request.data.get('campaign_id')
        campaign = Campaign.objects.filter(id=campaign_id).first()
        fee_vouchers = Fee_Vouchers.objects.filter(campaign=campaign).select_related('campaign', 'currency', 'degree').prefetch_related('degree__departments')
        department_ids = request.data.get('department_ids')
        degree_ids = request.data.get('degree_ids')
        if department_ids:
            fee_vouchers = fee_vouchers.filter(degree__departments__id__in=department_ids).distinct()
        if degree_ids:
            fee_vouchers = fee_vouchers.filter(degree__id__in=degree_ids)
        context = {
            'fee_vouchers': fee_vouchers.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
    
def generateVoucherCode():
    with transaction.atomic():
        latest_voucher = AdmissionFeeVoucher.objects.select_for_update().filter(voucher_type="admission-application").order_by('-id').first()
        if latest_voucher:
            return int(latest_voucher.voucher_code) + 1
        else:
            return 8012500000

def number_to_words(n):
    ones = ["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
            "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen",
            "sixteen", "seventeen", "eighteen", "nineteen"]
    tens = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]

    def helper(num):
        if num < 20:
            return ones[num]
        elif num < 100:
            return tens[num // 10] + (" " + ones[num % 10] if num % 10 != 0 else "")
        elif num < 1000:
            return ones[num // 100] + " hundred" + (" " + helper(num % 100) if num % 100 != 0 else "")
        elif num < 1000000:
            return helper(num // 1000) + " thousand" + (" " + helper(num % 1000) if num % 1000 != 0 else "")
    
    return helper(n)

def extract_program_details(program_name,group):
    session_patterns = ["Morning", "Evening", "Weekend", "Afternoon", "Day", "Weekend"]
    session = group
    base_name = program_name

    # Match the last parentheses at the end and check if it contains a known session
    match = re.search(r'\(([^)]+)\)\s*$', program_name)
    if match and match.group(1) in session_patterns:
        session = match.group(1)
        base_name = program_name[:match.start()].strip()

    return {"base_name": base_name, "session": session}
 
@api_view(['GET'])
@jwt_authentication_required
def generateApplicationFormVoucherV2(request, application_id):
    if request.method != 'GET':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    application = Application_Form.objects.filter(id=application_id).first()
    if not application:
        return Response({"error": "Application not found"}, status=status.HTTP_404_NOT_FOUND)

    campaign = Campaign.objects.filter(id=application.campaign_id).first()
    if not campaign:
        return Response({"error": "Campaign not found"}, status=status.HTTP_404_NOT_FOUND)

    voucher_type = "admission-application"

    # Step 1: Get selected programs
    selected_programs = ApplicationFormProgram.objects.filter(application_form=application).distinct('program_id')

    # Step 2: Charge only when the applicant selected Campus Test.
    total_tests, test_fee = calculate_campus_test_fee(application, campaign)

    # Step 3: Preference Fee
    unique_base_names = set()
    for app_prog in selected_programs:
        if app_prog.program and app_prog.program.name:
            program_name = app_prog.program.name
            group = get_program_group(app_prog.program)
            base_name = extract_program_details(program_name, group)["base_name"]
            unique_base_names.add(base_name)

    total_preferences = len(unique_base_names)
    included_preferences = campaign.included_preferences
    online_price = float(campaign.online_price)
    extra_price = float(campaign.extra_price_per_preference)

    extra_preferences = max(0, total_preferences - included_preferences)
    preference_fee = online_price + (extra_preferences * extra_price)

    new_total_amount = preference_fee + test_fee

    # Step 4: Get existing vouchers
    existing_vouchers = AdmissionFeeVoucher.objects.filter(
        application_form=application,
        voucher_type=voucher_type
    ).order_by('-createdAt')

    total_paid_amount = sum([float(v.amount) for v in existing_vouchers if v.is_paid])
    unpaid_voucher = next((v for v in existing_vouchers if not v.is_paid), None)

    due_date = get_today_utc_datetime()

    if new_total_amount > total_paid_amount:
        difference = new_total_amount - total_paid_amount

        if unpaid_voucher:
            unpaid_voucher.amount = difference
            unpaid_voucher.due_date = due_date
            unpaid_voucher.save()
            admission_voucher = unpaid_voucher
        else:
            voucher_code = generateVoucherCode()
            admission_voucher = AdmissionFeeVoucher.objects.create(
                voucher_code=voucher_code,
                amount=difference,
                due_date=due_date,
                voucher_type=voucher_type,
                application_form=application
            )
    else:
        # Total already paid, no new voucher needed, reuse latest voucher (paid or unpaid)
        admission_voucher = existing_vouchers.first()
        if not admission_voucher:
            # Create zero-amount voucher for tracking
            voucher_code = generateVoucherCode()
            admission_voucher = AdmissionFeeVoucher.objects.create(
                voucher_code=voucher_code,
                amount=0,
                due_date=due_date,
                voucher_type=voucher_type,
                application_form=application
            )

    # Final response
    data = {
        "form_no": str(application.id),
        "print_date": admission_voucher.createdAt,
        "challan_no": admission_voucher.voucher_code,
        "name": application.name,
        "cnic": application.applicant_cnic,
        "father_name": application.father_name,
        "contact": application.applicant_phone,
        "total_tests": total_tests,
        "each_test_fee": campaign.price_per_test,
        "test_fee": test_fee,
        "session": campaign.batch.type + " " + campaign.batch.year,
        "processing_fee": preference_fee,
        "amount": admission_voucher.amount,
        "due_date": admission_voucher.due_date,
        "dob": application.dob,
        "amount_in_words": number_to_words(int(float(admission_voucher.amount))),
        "paid_amount": total_paid_amount,
        "label": "Admission Processing Fee",
    }

    return Response({"admission_voucher": data}, status=status.HTTP_200_OK)
@api_view(['GET'])
@jwt_authentication_required
def generateApplicationFormVoucher(request, application_id):
    if request.method != 'GET':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    application = Application_Form.objects.filter(id=application_id).first()
    if not application:
        return Response({"error": "Application not found"}, status=status.HTTP_404_NOT_FOUND)

    campaign = Campaign.objects.filter(id=application.campaign_id).first()
    if not campaign:
        return Response({"error": "Campaign not found"}, status=status.HTTP_404_NOT_FOUND)

    voucher_type = "admission-application"

    # Step 1: Get selected programs
    selected_programs = ApplicationFormProgram.objects.filter(application_form=application).distinct('program_id')

    # Step 2: Charge only when the applicant selected Campus Test.
    total_tests, test_fee = calculate_campus_test_fee(application, campaign)

    # Step 3: Preference Fee
    unique_base_names = set()
    for app_prog in selected_programs:
        if app_prog.program and app_prog.program.name:
            program_name = app_prog.program.name
            group = get_program_group(app_prog.program)
            base_name = extract_program_details(program_name, group)["base_name"]
            unique_base_names.add(base_name)

    total_preferences = len(unique_base_names)
    included_preferences = campaign.included_preferences
    online_price = float(campaign.online_price)
    extra_price = float(campaign.extra_price_per_preference)

    extra_preferences = max(0, total_preferences - included_preferences)
    preference_fee = online_price + (extra_preferences * extra_price)

    new_total_amount = preference_fee + test_fee

    # Step 4: Get existing vouchers
    existing_vouchers = AdmissionFeeVoucher.objects.filter(
        application_form=application,
        voucher_type=voucher_type
    ).order_by('-createdAt')

    total_paid_amount = sum([float(v.amount) for v in existing_vouchers if v.is_paid])
    unpaid_voucher = next((v for v in existing_vouchers if not v.is_paid), None)

    due_date = campaign.end_date  + timedelta(days=1)

    if new_total_amount > total_paid_amount:
        difference = new_total_amount - total_paid_amount

        if unpaid_voucher:
            unpaid_voucher.amount = difference
            unpaid_voucher.due_date = due_date
            unpaid_voucher.save()
            admission_voucher = unpaid_voucher
        else:
            voucher_code = generateVoucherCode()
            admission_voucher = AdmissionFeeVoucher.objects.create(
                voucher_code=voucher_code,
                amount=difference,
                due_date=due_date,
                voucher_type=voucher_type,
                application_form=application
            )
    else:
        # Total already paid, no new voucher needed, reuse latest voucher (paid or unpaid)
        admission_voucher = existing_vouchers.first()
        if not admission_voucher:
            # Create zero-amount voucher for tracking
            voucher_code = generateVoucherCode()
            admission_voucher = AdmissionFeeVoucher.objects.create(
                voucher_code=voucher_code,
                amount=0,
                due_date=due_date,
                voucher_type=voucher_type,
                application_form=application
            )

    # Final response
    data = {
        "form_no": str(application.id),
        "print_date": admission_voucher.createdAt,
        "challan_no": admission_voucher.voucher_code,
        "name": application.name,
        "cnic": application.applicant_cnic,
        "father_name": application.father_name,
        "contact": application.applicant_phone,
        "total_tests": total_tests,
        "each_test_fee": campaign.price_per_test,
        "test_fee": test_fee,
        "session": campaign.batch.type + " " + campaign.batch.year,
        "processing_fee": preference_fee,
        "amount": admission_voucher.amount,
        "due_date": admission_voucher.due_date,
        "dob": application.dob,
        "amount_in_words": number_to_words(int(float(admission_voucher.amount))),
        "paid_amount": total_paid_amount,
        "label": "Admission Processing Fee",
    }

    return Response({"admission_voucher": data}, status=status.HTTP_200_OK)
@api_view(['GET'])
@jwt_authentication_required
def getVoucherByCodeForPrint(request, voucher_code):
    if request.method != 'GET':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    # Fetch voucher by code
    admission_voucher = AdmissionFeeVoucher.objects.filter(voucher_code=voucher_code).first()
    if not admission_voucher:
        return Response({"error": "Voucher not found"}, status=status.HTTP_404_NOT_FOUND)

    application = admission_voucher.application_form
    if not application:
        return Response({"error": "Application not found for this voucher"}, status=status.HTTP_404_NOT_FOUND)

    campaign = Campaign.objects.filter(id=application.campaign_id).first()
    if not campaign:
        return Response({"error": "Campaign not found"}, status=status.HTTP_404_NOT_FOUND)

    # Final response (no calculations, only from voucher)
    data = {
        "form_no": str(application.id),
        "print_date": admission_voucher.createdAt,
        "challan_no": admission_voucher.voucher_code,
        "name": application.name,
        "cnic": application.applicant_cnic,
        "father_name": application.father_name,
        "contact": application.applicant_phone,
        "total_tests": 0,  # Skipped
        "each_test_fee": campaign.price_per_test,
        "test_fee": 0,  # Skipped
        "session": campaign.batch.type + " " + campaign.batch.year,
        "processing_fee": float(admission_voucher.amount),  # No calculation
        "amount": float(admission_voucher.amount),
        "due_date": admission_voucher.due_date,
        "dob": application.dob,
        "amount_in_words": number_to_words(int(float(admission_voucher.amount))),
        "paid_amount": sum([float(v.amount) for v in AdmissionFeeVoucher.objects.filter(
            application_form=application,
            is_paid=True
        )]),
        "label": "Admission Processing Fee",
    }

    return Response({"admission_voucher": data}, status=status.HTTP_200_OK)

@api_view(['GET'])
def getVoucherById(request,url_token):
    if(request.method == 'GET'):
        voucher = AdmissionFeeVoucher.objects.filter(url_token=url_token).first()
        # Use ProgramSession to find the group
        session = ProgramSession.objects.filter(program_id=voucher.selected_applicant.degree.id).first()
        program_group = ProgramGroup.objects.filter(id=session.program_group_id).first().group if session else "MORNING"

        date_now = voucher.createdAt.strftime('%Y-%m-%d') if voucher else datetime.now().strftime('%Y-%m-%d')
        data = {
            "print_date": date_now,
            "challan_no": voucher.voucher_code,
            "name": voucher.application_form.name,
            "campus_name": voucher.application_form.campaign.campus.name,
            "cnic": voucher.application_form.applicant_cnic,
            "father_name": voucher.application_form.father_name,
            "contact": voucher.application_form.applicant_phone,
            "amount": voucher.amount,
            "due_date": voucher.due_date,
            "dob": voucher.application_form.dob,
            "registration_fee": voucher.registration_fee,
            "medical_fee": voucher.medical_fee,
            "tution_fee": voucher.tution_fee,
            "admin_charges": voucher.admin_charges,
            'department_name': (", ".join([d.name for d in voucher.selected_applicant.degree.departments.all()])) if voucher.selected_applicant and voucher.selected_applicant.degree else "",
            "program_name": voucher.selected_applicant.degree.name if voucher.selected_applicant and voucher.selected_applicant.degree else "",
            "program_group": program_group if voucher.selected_applicant and voucher.selected_applicant.degree else "",
            # "program_group":'EVENING',
            "quota_name": voucher.selected_applicant.quota.name if voucher.selected_applicant and voucher.selected_applicant.quota else "",
            "amount_in_words": number_to_words(int(float(voucher.amount))),
        }
        context = {'admission_voucher': data}
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
def fetchVoucherByCode(request):
    VALID_USERNAME = "bzu_fee_admin"
    VALID_PASSWORD = "fee@bzu@2025*"

    username = request.data.get('username')
    password = request.data.get('password')
    voucher_code = request.data.get('voucher_no')

    # Username check
    if username != VALID_USERNAME:
        return Response({"message": "Invalid Username.", "response_code": 400}, status=status.HTTP_200_OK)

    # Password check
    if password != VALID_PASSWORD:
        return Response({"message": "Invalid Password.", "response_code": 401}, status=status.HTTP_200_OK)

    if not username or not password:
        return Response({"message": "Invalid Username and Password.", "response_code": 403}, status=status.HTTP_200_OK)

    if not voucher_code:
        return Response({"message": "Voucher not found.", "response_code": 404}, status=status.HTTP_200_OK)

    voucher_type = str(voucher_code)[:1]  # check first 2 digits
    
    if voucher_type not in ['8', '6', '7']:
        return Response({"message": "Voucher not found.", "response_code": 404}, status=status.HTTP_200_OK)
    voucher_table = str(voucher_code)[:2]  # check first 2 digits
    # ---- HMSVoucher Handling ----
    if voucher_table == "81":
        hms_voucher = HMSVoucher.objects.filter(voucher_code=voucher_code,voucher_type__in=['Common Room','Room Allocation','Room Rent']).first()
        if not hms_voucher:
            return Response({"message": "Voucher not found.", "response_code": 404}, status=status.HTTP_200_OK)

        if hms_voucher.voucher_status == 'paid':
            return Response({"message": "Voucher Already Paid.", "response_code": 402}, status=status.HTTP_200_OK)
        requestor = AuthUser.objects.filter(id=hms_voucher.requester_id).first()
        student = Student.objects.filter(user_id=requestor.id).first()
        if student:
            application_obj = Application_Form.objects.filter(id=student.application_form_id).first()
            student_name = application_obj.name if application_obj else requestor.name
            student_fname = application_obj.father_name if application_obj else requestor.email
            student_cnic = application_obj.applicant_cnic if application_obj else requestor.email
        else:
            student_name = requestor.name 
            student_fname = requestor.email
            student_cnic = requestor.email
        data = {
            "voucher_no": str(int(hms_voucher.voucher_code)),
            "roll_no": str(hms_voucher.requester_id),  # HMS uses requester_id instead of Application
            "student_name": student_name,
            "student_fname": student_fname,
            "total_fees": float(hms_voucher.amount or 0),
            "issue_date": hms_voucher.createdAt.strftime('%Y-%m-%d') if hms_voucher.createdAt else "",
            "due_date": hms_voucher.expiry_date.strftime('%Y-%m-%d') if hms_voucher.expiry_date else "",
            "voucher_type": int(voucher_type),
            "scnic": student_cnic,
        }

        return Response({"voucher": data, "message": "Success", "response_code": 200}, status=status.HTTP_200_OK)

    # ---- AdmissionFeeVoucher Handling ----
    admission_voucher = AdmissionFeeVoucher.objects.filter(voucher_code=voucher_code).first()
    if not admission_voucher:
        return Response({"message": "Voucher not found.", "response_code": 404}, status=status.HTTP_200_OK)

    if admission_voucher.is_paid == 1:
        return Response({"message": "Voucher Already Paid.", "response_code": 402}, status=status.HTTP_200_OK)

    application = admission_voucher.application_form

    issue_date = admission_voucher.createdAt.strftime('%Y-%m-%d')
    try:
        dt_str = admission_voucher.due_date
        if dt_str:
            dt = datetime.fromisoformat(dt_str)
            if dt.tzinfo is None:
                dt = make_aware(dt, get_default_timezone())
            due_date = localtime(dt).strftime('%Y-%m-%d')
        else:
            due_date = ""
    except Exception:
        due_date = ""

    data = {
        "voucher_no": admission_voucher.voucher_code or "",
        "roll_no": str(application.id) if application else "",
        "student_name": application.name if application else "",
        "student_fname": application.father_name if application else "",
        "total_fees": float(admission_voucher.amount) if admission_voucher.amount else 0,
        "issue_date": issue_date,
        "due_date": due_date,
        "voucher_type": int(str(voucher_code)[0]),  # single digit for old vouchers
        "scnic": application.applicant_cnic if application else "",
    }

    return Response({"voucher": data, "message": "Success", "response_code": 200}, status=status.HTTP_200_OK)
    
    
@api_view(['POST'])
def update_payment_status(request):
    VALID_USERNAME = "bzu_fee_admin"
    VALID_PASSWORD = "fee@bzu@2025*"

    data = request.data
    username = data.get('username')
    password = data.get('password')
    voucher_no = data.get('voucher_no')
    transaction_id = data.get('transaction_id')

    # --------- Credential Checks ---------
    if not username or not password:
        return Response({"message": "Invalid Username and Password", "response_code": 403}, status=status.HTTP_200_OK)

    if username != VALID_USERNAME:
        return Response({"message": "Invalid Username", "response_code": 400}, status=status.HTTP_200_OK)

    if password != VALID_PASSWORD:
        return Response({"message": "Invalid Password", "response_code": 401}, status=status.HTTP_200_OK)

    # --------- Required Fields ---------
    if not voucher_no:
        return Response({"message": "Voucher number is required", "response_code": 402}, status=status.HTTP_200_OK)

    if not transaction_id:
        return Response({"message": "Transaction ID is required", "response_code": 404}, status=status.HTTP_200_OK)

    voucher_type = str(voucher_no)[:2]

    # --------- HMSVoucher (81) Handling ---------
    if voucher_type == "81":
        hms_voucher = HMSVoucher.objects.filter(voucher_code=voucher_no,voucher_type__in=['Common Room','Room Allocation','Room Rent']).first()
        if not hms_voucher:
            return Response({"message": "Voucher not found", "response_code": 403}, status=status.HTTP_200_OK)

        if hms_voucher.voucher_status == 'paid':
            return Response({"message": "Voucher Already Paid", "response_code": 405}, status=status.HTTP_200_OK)

        # Update HMS voucher
        hms_voucher.voucher_status = 'paid'
        hms_voucher.payment_mode = "Online Api"
        hms_voucher.paid_date = datetime.now()
        hms_voucher.transaction_id = transaction_id
        hms_voucher.save()

        return Response({"message": "Payment updated successfully", "response_code": 200}, status=status.HTTP_200_OK)

    # --------- AdmissionFeeVoucher Handling ---------
    voucher = AdmissionFeeVoucher.objects.filter(voucher_code=voucher_no).first()
    if not voucher:
        return Response({"message": "Voucher not found", "response_code": 403}, status=status.HTTP_200_OK)

    if voucher.is_paid == 1:
        return Response({"message": "Voucher Already Paid", "response_code": 405}, status=status.HTTP_200_OK)

    application = voucher.application_form

    # Update Admission Voucher
    voucher.is_paid = 1
    voucher.payment_mode = "Online Api"
    voucher.payment_date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    voucher.transaction_id = transaction_id  

    # Bank Code → SAP Type
    bank = transaction_id[:3]
    sap_voucher_type = ""
    if bank == "HBL":
        sap_voucher_type = "HBLP"
    elif bank == "UBL":
        sap_voucher_type = "UBLP"
    elif bank == "NBP":
        sap_voucher_type = "NBPP"
    elif bank == "BAL":
        sap_voucher_type = "BAFP"

    costcenter = "1110401102"
    campaign_name = application.campaign.name if application and application.campaign else ""

    # Push only for admission-application vouchers
    if voucher.voucher_type == "admission-application":
        response = push_to_sap(
            sap_voucher_type,
            voucher.voucher_code,
            application.p_city if application else "",
            voucher.amount,
            application.id if application else "",
            costcenter,
            application.applicant_cnic if application else "",
            application.name if application else "",
            campaign_name
        )
        print("SAP Response:", response)
        voucher.is_added_to_sap = 1 if response.get('success') else 0

    voucher.save()

    return Response({"message": "Payment updated successfully", "response_code": 200}, status=status.HTTP_200_OK)
          
def viewVoucher(request):
    html = render_to_string("voucher_pdf.html", {"data": "sample data"})
    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = "inline; filename=voucher.pdf"
    pisa_status = pisa.CreatePDF(html, dest=response)
    if pisa_status.err:
        return HttpResponse("Error generating PDF", status=500)
    return response

@api_view(['GET'])
@jwt_authentication_required
def getProcessingVoucherByCode(request, code):
    if request.method == 'GET':
        # Subqueries
        user_subquery = AuthUser.objects.filter(
            id=OuterRef('application_form__user_id')
        ).values('name')[:1]

        phone_subquery = Additional_User_information.objects.filter(
            user_id=OuterRef('application_form__user_id')
        ).values('phone')[:1]

        cnic_subquery = Additional_User_information.objects.filter(
            user_id=OuterRef('application_form__user_id')
        ).values('cnic')[:1]

        voucher = AdmissionFeeVoucher.objects.filter(
            voucher_code=code,
            voucher_type='admission-application'
        ).first()
        if voucher:
            vouchers = AdmissionFeeVoucher.objects.filter(
                application_form_id=voucher.application_form_id,
                voucher_type='admission-application',
            ).annotate(
                voucher_code_int=Cast('voucher_code', BigIntegerField()),
                user_name=Subquery(user_subquery, output_field=CharField()),
                phone=Subquery(phone_subquery, output_field=CharField()),
                cnic=Subquery(cnic_subquery, output_field=CharField())
            ).order_by('voucher_code_int')
        else:
            vouchers = AdmissionFeeVoucher.objects.none()
            
        return Response({'vouchers':vouchers.values()})

    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@jwt_authentication_required
def getSemesterVoucherByCode(request, code):
    if request.method == 'GET':
        # Subqueries
        user_subquery = AuthUser.objects.filter(
            id=OuterRef('application_form__user_id')
        ).values('name')[:1]

        phone_subquery = Additional_User_information.objects.filter(
            user_id=OuterRef('application_form__user_id')
        ).values('phone')[:1]

        cnic_subquery = Additional_User_information.objects.filter(
            user_id=OuterRef('application_form__user_id')
        ).values('cnic')[:1]

        vouchers = AdmissionFeeVoucher.objects.filter(
            voucher_code=code,
        ).annotate(
            voucher_code_int=Cast('voucher_code', BigIntegerField()),
            user_name=Subquery(user_subquery, output_field=CharField()),
            phone=Subquery(phone_subquery, output_field=CharField()),
            cnic=Subquery(cnic_subquery, output_field=CharField()),
            bp_no = Subquery(
                Selected_Applicants.objects.filter(
                    id=OuterRef('selected_applicant_id')
                ).values('bp_no')[:1]
            ),
            program_name = Subquery(
                Program.objects.filter(
                    id=OuterRef('program_id')
                ).values('name')[:1]
            ),
            cost_center = Subquery(
                Program.objects.filter(
                    id=OuterRef('program_id')
                ).values('cost_center')[:1]
            )
        ).order_by('-voucher_code_int')
            
        return Response({'vouchers':vouchers.values()})

    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@jwt_authentication_required
def getProcessingVouchersNotPushedToSap(request):
    if request.method == 'GET':
        # Subqueries
        user_name_subquery = AuthUser.objects.filter(
            id=OuterRef('application_form__user_id')
        ).values('name')[:1]

        phone_subquery = Additional_User_information.objects.filter(
            user_id=OuterRef('application_form__user_id')
        ).values('phone')[:1]

        cnic_subquery = Additional_User_information.objects.filter(
            user_id=OuterRef('application_form__user_id')
        ).values('cnic')[:1]

        vouchers = AdmissionFeeVoucher.objects.filter(
            is_added_to_sap=0,
            voucher_type='admission-application',
            is_paid=1
        ).annotate(
            voucher_code_int=Cast('voucher_code', BigIntegerField()),
            user_name=Subquery(user_name_subquery, output_field=CharField()),
            phone=Subquery(phone_subquery, output_field=CharField()),
            cnic=Subquery(cnic_subquery, output_field=CharField())
        ).order_by('voucher_code_int')

        return Response({'vouchers': vouchers.values()})

    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def pushToSapManual(request):
    if request.method != 'POST':
        return Response(status=status.HTTP_400_BAD_REQUEST)
    user = request.user
    
    voucher_code = request.data.get('voucher_code')
    voucher = AdmissionFeeVoucher.objects.filter(voucher_code=voucher_code).first()
    if not voucher:
        return Response({"error": "Voucher not found"}, status=status.HTTP_404_NOT_FOUND)

    application = Application_Form.objects.filter(id=voucher.application_form.id).first()
    if not application:
        return Response({"error": "Application not found"}, status=status.HTTP_404_NOT_FOUND)

    costcenter = "1110401102"
    campaign_name = application.campaign.name
    bank = voucher.transaction_id[:3]
    sap_voucher_type = ""
    if bank == "HBL":
        sap_voucher_type = 'HBLP'
    elif bank == "UBL":
        sap_voucher_type = 'UBLP'
    elif bank == "NBP":
        sap_voucher_type = 'NBPP'
    elif bank == "BAL":
        sap_voucher_type = 'BAFP'

    # Prepare previous data before changes
    previous_data = {
        "is_added_to_sap": voucher.is_added_to_sap,
        "voucher_code": voucher.voucher_code
    }

    # Push to SAP
    response = push_to_sap_manual(
        sap_voucher_type,
        voucher.voucher_code,
        application.p_city,
        voucher.amount,
        application.id,
        costcenter,
        application.applicant_cnic,
        application.name,
        campaign_name,
        voucher.payment_date
    )
    print(response)
    if response['success'] == True:
        # Update voucher
        voucher.is_added_to_sap = 1
        voucher.sap_response = response
        voucher.save()

        # Prepare new data after changes
        new_data = {
            "is_added_to_sap": voucher.is_added_to_sap,
            "voucher_code": voucher.voucher_code
        }

        # Log the action
        AdmissionFeeVoucherLogs.objects.create(
            ams_fee_voucher_id=voucher.id,
            action="PUSH_TO_SAP",
            performed_by=user[0].get('id'),  # Assuming user is available via JWT auth
            previous_data=previous_data,
            new_data=new_data
        )

        return Response({"success": "Voucher pushed to SAP successfully"}, status=status.HTTP_200_OK)
    else:
        # Log the failure
        voucher.is_added_to_sap = 0
        voucher.sap_response = response
        voucher.save()
        return Response({"error": "Failed to push voucher to SAP"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
@jwt_authentication_required
def unpayVoucher(request):
    if request.method != 'POST':
        return Response(status=status.HTTP_400_BAD_REQUEST)
    user = request.user
    voucher_code = request.data.get('voucher_id')
    voucher = AdmissionFeeVoucher.objects.filter(voucher_code=voucher_code).first()
    if not voucher:
        return Response({"error": "Voucher not found"}, status=status.HTTP_404_NOT_FOUND)

    voucher.is_paid = 0
    voucher.save()
    #Maintain Voucher Logs
    AdmissionFeeVoucherLogs.objects.create(
        ams_fee_voucher_id=voucher.id,
        action="UNPAID",
        performed_by=user[0].get('id')        
     )
    return Response({"success": "Voucher Unpaid successfully"}, status=status.HTTP_200_OK)

@api_view(['POST'])
@jwt_authentication_required
def extendVoucherDueDate(request):
    if request.method != 'POST':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    voucher_code = request.data.get('voucher_id')
    voucher = AdmissionFeeVoucher.objects.filter(voucher_code=voucher_code).first()

    if not voucher:
        return Response({"error": "Voucher not found"}, status=status.HTTP_404_NOT_FOUND)

    # Set due_date to current datetime + 2 days
    new_due_date = datetime.now() + timedelta(days=2)
    voucher.due_date = new_due_date
    voucher.save()

    # Log the action
    AdmissionFeeVoucherLogs.objects.create(
        ams_fee_voucher_id=voucher.id,
        action="SET DUE DATE TO TODAY + 2 DAYS",
        performed_by=request.user[0].get('id')
    )

    return Response({
        "success": "Voucher due date updated to current date + 2 days",
        "new_due_date": new_due_date.isoformat()
    }, status=status.HTTP_200_OK)
def save_base64_image(base64_string, folder,domain):
   img_str = base64_string.split(';base64,')[-1]
   ext =''
   if base64_string.startswith('data:image/png'):
       ext = 'png'
   elif base64_string.startswith('data:image/jpeg'):
       ext = 'jpeg'
   elif base64_string.startswith('data:image/jpg'):
       ext = 'jpg'
   elif base64_string.startswith('data:image/gif'):
       ext = 'gif'
   elif base64_string.startswith('data:application/pdf'):
       ext = 'pdf'
   else:
       ext = 'jpg'
   image_name = f"image_{uuid.uuid4().hex}.{ext}"
   # if folder not exist create folder first
   if not os.path.exists(os.path.join(settings.MEDIA_ROOT, folder)):
       os.makedirs(os.path.join(settings.MEDIA_ROOT, folder))
   image_path = os.path.join(settings.MEDIA_ROOT, folder, image_name)
   with open(image_path, "wb") as fh:
         fh.write(base64.b64decode(img_str))
         return f"{domain}media/{folder}/{image_name}"
def isBase64(s):
    # if len(s) % 4 != 0:
    #     return False
    if s.startswith('data:image'):
        return True
    if s.startswith('data:application'):
        return True
    else:
        return False 
@api_view(['POST'])
@jwt_authentication_required
def payVoucher(request):
    if request.method != 'POST':
        return Response(status=status.HTTP_400_BAD_REQUEST)
    user = request.user
    voucher_code = request.data.get('voucher_id')
    bank = request.data.get('bank')
    payment_date = request.data.get('payment_date')
    transaction_id = request.data.get('transaction_id')
    transaction_id = bank + "-" + transaction_id
    dt = datetime.fromisoformat(payment_date)
    output_format = dt.strftime("%Y-%m-%d %H:%M:%S")
    payment_date = output_format
    voucher = AdmissionFeeVoucher.objects.filter(voucher_code=voucher_code).first()
    if not voucher:
        return Response({"error": "Voucher not found"}, status=status.HTTP_404_NOT_FOUND)

    voucher.is_paid = 1
    voucher.payment_date = payment_date
    voucher.transaction_id = transaction_id
    voucher.save()
    #Maintain Voucher Logs
    AdmissionFeeVoucherLogs.objects.create(
        ams_fee_voucher_id=voucher.id,
        action="PAID",
        performed_by=user[0].get('id')        
     )
    return Response({"success": "Voucher Paid successfully"}, status=status.HTTP_200_OK)

@api_view(['POST'])
@jwt_authentication_required
def paySemesterVoucher(request):
    if request.method != 'POST':
        return Response(status=status.HTTP_400_BAD_REQUEST)
    user = request.user
    user_name = user[0].get('name').replace(" ", "_")
    user_id = user[0].get('id')
    domain = request.build_absolute_uri("/")
    container_name = str(user_id) + user_name  
    voucher_code = request.data.get('voucher_id')
    bank = request.data.get('bank')
    payment_date = request.data.get('payment_date')
    transaction_id = request.data.get('transaction_id')
    payment_image = request.data.get('payment_image')
    if isBase64(payment_image):
        payment_image = save_base64_image(payment_image,container_name,domain)
    else :
        payment_image = payment_image
    transaction_id = bank + "-" + transaction_id
    dt = datetime.fromisoformat(payment_date)
    output_format = dt.strftime("%Y-%m-%d %H:%M:%S")
    payment_date = output_format
    voucher = AdmissionFeeVoucher.objects.filter(voucher_code=voucher_code).first()
    if not voucher:
        return Response({"error": "Voucher not found"}, status=status.HTTP_404_NOT_FOUND)
    voucher.is_paid = 1
    voucher.payment_date = payment_date
    voucher.payment_mode = 'Manual'
    voucher.transaction_id = transaction_id
    voucher.attachment = payment_image
    voucher.save()
    #Maintain Voucher Logs
    AdmissionFeeVoucherLogs.objects.create(
        ams_fee_voucher_id=voucher.id,
        action="PAID",
        performed_by=user[0].get('id')        
     )
    return Response({"success": "Voucher Paid successfully"}, status=status.HTTP_200_OK)

@api_view(['POST'])
@jwt_authentication_required
def bulkPayVouchers(request):
    if request.method != 'POST':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    user = request.user
    payments = request.data.get('payments', [])

    if not isinstance(payments, list) or not payments:
        return Response({"error": "Invalid or empty voucher list"}, status=status.HTTP_400_BAD_REQUEST)

    success_ids = []
    errors = []

    with transaction.atomic():
        for payment in payments:
            try:
                voucher_code = payment.get('voucher_id')
                bank = payment.get('bank')
                payment_date = payment.get('payment_date')
                transaction_id = payment.get('transaction_id')
                amount = payment.get('amount')

                if not all([voucher_code, bank, payment_date, transaction_id]):
                    errors.append({"voucher_id": voucher_code, "error": "Missing fields"})
                    continue

                dt = datetime.fromisoformat(payment_date)
                formatted_date = dt.strftime("%Y-%m-%d %H:%M:%S")

                voucher = AdmissionFeeVoucher.objects.filter(voucher_code=voucher_code).first()
                if not voucher:
                    errors.append({"voucher_id": voucher_code, "error": "Voucher not found"})
                    continue

                if voucher.is_paid:
                    errors.append({"voucher_id": voucher_code, "error": "Already paid"})
                    continue
                if float(voucher.amount) != float(amount):
                    errors.append({"voucher_id": voucher_code, "error": "Amount mismatch"})
                    continue
                # Update voucher
                voucher.is_paid = 1
                voucher.payment_date = formatted_date
                voucher.transaction_id = f"{bank}-{transaction_id}"
                voucher.save()
                print('formatted_date', formatted_date)
                #manually   push to SAP
                costcenter = "1110401102"
                campaign_name = voucher.application_form.campaign.name
                sap_voucher_type = ""
                if bank == "HBL":
                    sap_voucher_type = 'HBLP'
                elif bank == "UBL":
                    sap_voucher_type = 'UBLP'
                elif bank == "NBP":
                    sap_voucher_type = 'NBPP'
                elif bank == "BAL":
                    sap_voucher_type = 'BAFP'
                response = push_to_sap_manual(
                    sap_voucher_type,
                    voucher.voucher_code,
                    voucher.application_form.p_city,
                    voucher.amount,
                    voucher.application_form.id,
                    costcenter,
                    voucher.application_form.applicant_cnic,
                    voucher.application_form.name,
                    campaign_name,
                    formatted_date
                )
                print(response)
                if response['success'] == True:
                    voucher.is_added_to_sap = 1
                    voucher.save()
                else:
                    voucher.is_added_to_sap = 0
                voucher.sap_response = response
                voucher.save()
                # Log action
                AdmissionFeeVoucherLogs.objects.create(
                    ams_fee_voucher_id=voucher.id,
                    action="PAID BULK with SAP",
                    performed_by=user[0].get('id')
                )

                success_ids.append(voucher_code)
            except Exception as e:
                errors.append({"voucher_id": payment.get('voucher_id'), "error": str(e)})

    return Response({
        "message": "Bulk payment processed",
        "success": success_ids,
        "errors": errors
    }, status=status.HTTP_200_OK)

@api_view(['POST'])
@jwt_authentication_required
def updateVoucherAmount(request):
    if request.method != 'POST':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    voucher_code = request.data.get('voucher_id')
    amount = request.data.get('amount')
    user = request.user
    if not all([voucher_code, amount]):
        return Response({"error": "Missing fields"}, status=status.HTTP_400_BAD_REQUEST)

    voucher = AdmissionFeeVoucher.objects.filter(voucher_code=voucher_code).first()
    old_amount = voucher.amount
    quota = Quota.objects.filter(id=voucher.quota_id).first()
    if quota.name == 'Open Merit':
        return Response({"error": "Open Merit Voucher cannot be updated"}, status=status.HTTP_400_BAD_REQUEST)
    if not voucher:
        return Response({"error": "Voucher not found"}, status=status.HTTP_404_NOT_FOUND)

    voucher.amount = amount
    voucher.save()
    # Log action
    AdmissionFeeVoucherLogs.objects.create(
        ams_fee_voucher_id=voucher.id,
        action="UPDATE AMOUNT",
        performed_by=user[0].get('id'),
        previous_data=old_amount,
        new_data=amount
    )
    return Response({"success": "Voucher amount updated successfully"}, status=status.HTTP_200_OK)


@api_view(['GET'])
@jwt_authentication_required
def getSemesterPaidVouchers(request):
    if request.method == 'GET':
        # 1. Get Active Campaign
        active_campaign = Campaign.objects.filter(status=1).first()
        if not active_campaign:
            return Response({'error': 'No active campaign found'}, status=404)

        # 2. Define subqueries for user info
        user_name_subquery = AuthUser.objects.filter(
            id=OuterRef('application_form__user_id')
        ).values('name')[:1]

        phone_subquery = Additional_User_information.objects.filter(
            user_id=OuterRef('application_form__user_id')
        ).values('phone')[:1]

        cnic_subquery = Additional_User_information.objects.filter(
            user_id=OuterRef('application_form__user_id')
        ).values('cnic')[:1]

        # 3. Filter and annotate vouchers
        vouchers = AdmissionFeeVoucher.objects.filter(
            voucher_type__in=['semester-fee-morning', 'semester-fee-evening'],
            is_paid=1,
        ).exclude(is_added_to_sap=1).annotate(
            voucher_code_int=Cast('voucher_code', BigIntegerField()),
            user_name=Subquery(user_name_subquery, output_field=CharField()),
            phone=Subquery(phone_subquery, output_field=CharField()),
            cnic=Subquery(cnic_subquery, output_field=CharField()),
            bp_no = Subquery(
                Selected_Applicants.objects.filter(
                    id=OuterRef('selected_applicant_id')
                ).values('bp_no')[:1]
            ),
            program_name = Subquery(
                Program.objects.filter(
                    id=OuterRef('program_id')
                ).values('name')[:1]
            ),
            cost_center = Subquery(
                Program.objects.filter(
                    id=OuterRef('program_id')
                ).values('cost_center')[:1]
            )
        ).order_by('voucher_code_int')

        # 4. Return voucher data
        return Response({'vouchers': list(vouchers.values())})

    return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['GET'])
@jwt_authentication_required
def getSemesterManualPaidVouchers(request):
    if request.method == 'GET':
        # 2. Define subqueries for user info
        user_name_subquery = AuthUser.objects.filter(
            id=OuterRef('application_form__user_id')
        ).values('name')[:1]

        phone_subquery = Additional_User_information.objects.filter(
            user_id=OuterRef('application_form__user_id')
        ).values('phone')[:1]

        cnic_subquery = Additional_User_information.objects.filter(
            user_id=OuterRef('application_form__user_id')
        ).values('cnic')[:1]

        # 3. Filter and annotate vouchers
        vouchers = AdmissionFeeVoucher.objects.filter(
            voucher_type__in=['semester-fee-morning', 'semester-fee-evening'],
            payment_mode = 'Manual',
            is_paid=1,
        ).annotate(
            voucher_code_int=Cast('voucher_code', BigIntegerField()),
            user_name=Subquery(user_name_subquery, output_field=CharField()),
            phone=Subquery(phone_subquery, output_field=CharField()),
            cnic=Subquery(cnic_subquery, output_field=CharField()),
            bp_no = Subquery(
                Selected_Applicants.objects.filter(
                    id=OuterRef('selected_applicant_id')
                ).values('bp_no')[:1]
            ),
            program_name = Subquery(
                Program.objects.filter(
                    id=OuterRef('program_id')
                ).values('name')[:1]
            ),
            cost_center = Subquery(
                Program.objects.filter(
                    id=OuterRef('program_id')
                ).values('cost_center')[:1]
            )
        ).order_by('voucher_code_int')

        # 4. Return voucher data
        return Response({'vouchers': list(vouchers.values())})

    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def bulkPaySemesterVouchers(request):
    if request.method != 'POST':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    user = request.user
    payments = request.data.get('payments', [])

    if not isinstance(payments, list) or not payments:
        return Response({"error": "Invalid or empty voucher list"}, status=status.HTTP_400_BAD_REQUEST)

    success_ids = []
    errors = []

    with transaction.atomic():
        for payment in payments:
            try:
                voucher_code = payment.get('voucher_id')
                bank = payment.get('bank')
                payment_date = payment.get('payment_date')
                transaction_id = payment.get('transaction_id')
                amount = payment.get('amount')

                if not all([voucher_code, bank, payment_date, transaction_id]):
                    errors.append({"voucher_id": voucher_code, "error": "Missing fields"})
                    continue

                dt = datetime.fromisoformat(payment_date)
                formatted_date = dt.strftime("%Y-%m-%d %H:%M:%S")

                voucher = AdmissionFeeVoucher.objects.filter(voucher_code=voucher_code).first()
                if not voucher:
                    errors.append({"voucher_id": voucher_code, "error": "Voucher not found"})
                    continue

                if voucher.is_paid:
                    errors.append({"voucher_id": voucher_code, "error": "Already paid"})
                    continue
                if float(voucher.amount) != float(amount):
                    errors.append({"voucher_id": voucher_code, "error": "Amount mismatch"})
                    continue
                # Update voucher
                voucher.is_paid = 1
                voucher.payment_date = formatted_date
                voucher.transaction_id = f"{bank}-{transaction_id}"
                voucher.save()
                AdmissionFeeVoucherLogs.objects.create(
                    ams_fee_voucher_id=voucher.id,
                    action="PAID BULK with SAP",
                    performed_by=user[0].get('id')
                )

                success_ids.append(voucher_code)
            except Exception as e:
                errors.append({"voucher_id": payment.get('voucher_id'), "error": str(e)})

    return Response({
        "message": "Bulk payment processed",
        "success": success_ids,
        "errors": errors
    }, status=status.HTTP_200_OK)
    
    
@api_view(['POST'])
@jwt_authentication_required
def getFilteredSemesterPaidVouchers(request):
    if request.method == 'POST':
        from_date = request.data.get('from_date')  # Expecting format: '2025-07-17'
        to_date = request.data.get('to_date')      # Expecting format: '2025-07-18'
        bank = request.data.get('bank')
        type = request.data.get('type')
        include_processing = request.data.get('include_processing', False)
        if include_processing:
            type = ['semester-fee-morning', 'admission-application']
        else:
            type = [type]

        # Subqueries
        user_name_subquery = AuthUser.objects.filter(
            id=OuterRef('application_form__user_id')
        ).values('name')[:1]

        phone_subquery = Additional_User_information.objects.filter(
            user_id=OuterRef('application_form__user_id')
        ).values('phone')[:1]

        cnic_subquery = Additional_User_information.objects.filter(
            user_id=OuterRef('application_form__user_id')
        ).values('cnic')[:1]

        # Use .extra() to cast varchar to timestamp and filter
        vouchers = AdmissionFeeVoucher.objects.extra(
            where=["to_timestamp(payment_date, 'YYYY-MM-DD HH24:MI:SS')::date BETWEEN %s AND %s"],
            params=[from_date, to_date]
        ).filter(
            voucher_type__in=type,
            is_paid=1,
            transaction_id__icontains=bank
        ).annotate(
            voucher_code_int=Cast('voucher_code', BigIntegerField()),
            user_name=Subquery(user_name_subquery, output_field=CharField()),
            phone=Subquery(phone_subquery, output_field=CharField()),
            cnic=Subquery(cnic_subquery, output_field=CharField()),
            bp_no = Subquery(
                Selected_Applicants.objects.filter(
                    id=OuterRef('selected_applicant_id')
                ).values('bp_no')[:1]
            ),
            program_name = Subquery(
                Program.objects.filter(
                    id=OuterRef('program_id')
                ).values('name')[:1]
            ),
            cost_center = Subquery(
                Program.objects.filter(
                    id=OuterRef('program_id')
                ).values('cost_center')[:1]
            )
        ).order_by('voucher_code_int')

        return Response({'vouchers': list(vouchers.values())})

    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def getFilteredSemesterPaidVouchersNotPushed(request):
    if request.method == 'POST':
        from_date = request.data.get('from_date')  # Expecting format: '2025-07-17'
        to_date = request.data.get('to_date')      # Expecting format: '2025-07-18'
        bank = request.data.get('bank')
        type = request.data.get('type')

        # Subqueries
        user_name_subquery = AuthUser.objects.filter(
            id=OuterRef('application_form__user_id')
        ).values('name')[:1]

        phone_subquery = Additional_User_information.objects.filter(
            user_id=OuterRef('application_form__user_id')
        ).values('phone')[:1]

        cnic_subquery = Additional_User_information.objects.filter(
            user_id=OuterRef('application_form__user_id')
        ).values('cnic')[:1]

        # Use .extra() to cast varchar to timestamp and filter
        vouchers = AdmissionFeeVoucher.objects.extra(
            where=["to_timestamp(payment_date, 'YYYY-MM-DD HH24:MI:SS')::date BETWEEN %s AND %s"],
            params=[from_date, to_date]
        ).filter(
            voucher_type__in=[type],
            is_paid=1,
            transaction_id__icontains=bank
        ).exclude(is_added_to_sap = 1).annotate(
            voucher_code_int=Cast('voucher_code', BigIntegerField()),
            user_name=Subquery(user_name_subquery, output_field=CharField()),
            phone=Subquery(phone_subquery, output_field=CharField()),
            cnic=Subquery(cnic_subquery, output_field=CharField()),
            bp_no = Subquery(
                Selected_Applicants.objects.filter(
                    id=OuterRef('selected_applicant_id')
                ).values('bp_no')[:1]
            ),
            program_name = Subquery(
                Program.objects.filter(
                    id=OuterRef('program_id')
                ).values('name')[:1]
            ),
            cost_center = Subquery(
                Program.objects.filter(
                    id=OuterRef('program_id')
                ).values('cost_center')[:1]
            )
        ).order_by('voucher_code_int')

        return Response({'vouchers': list(vouchers.values())})

    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def getFilteredProcessingPaidVouchers(request):
    if request.method == 'POST':
        from_date = request.data.get('from_date')  # Expecting format: '2025-07-17'
        to_date = request.data.get('to_date')      # Expecting format: '2025-07-18'
        bank = request.data.get('bank')

        # Subqueries
        user_name_subquery = AuthUser.objects.filter(
            id=OuterRef('application_form__user_id')
        ).values('name')[:1]

        phone_subquery = Additional_User_information.objects.filter(
            user_id=OuterRef('application_form__user_id')
        ).values('phone')[:1]

        cnic_subquery = Additional_User_information.objects.filter(
            user_id=OuterRef('application_form__user_id')
        ).values('cnic')[:1]

        # Use .extra() to cast varchar to timestamp and filter
        vouchers = AdmissionFeeVoucher.objects.extra(
            where=["to_timestamp(payment_date, 'YYYY-MM-DD HH24:MI:SS')::date BETWEEN %s AND %s"],
            params=[from_date, to_date]
        ).filter(
            voucher_type__in=['admission-application'],
            is_paid=1,
            transaction_id__icontains=bank
        ).annotate(
            voucher_code_int=Cast('voucher_code', BigIntegerField()),
            user_name=Subquery(user_name_subquery, output_field=CharField()),
            phone=Subquery(phone_subquery, output_field=CharField()),
            cnic=Subquery(cnic_subquery, output_field=CharField())
        ).order_by('voucher_code_int')

        return Response({'vouchers': list(vouchers.values())})

    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def verifyManuallyPaidVoucher(request):
    if request.method != 'POST':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    voucher_code = request.data.get('voucher_id')
    voucher = AdmissionFeeVoucher.objects.filter(voucher_code=voucher_code, is_paid = 1, payment_mode = 'Manual').first()
    if not voucher:
        return Response({"error": "Voucher not found"}, status=status.HTTP_404_NOT_FOUND)

    voucher.payment_mode = 'Verified Manually'
    voucher.save()
    # Log the action
    AdmissionFeeVoucherLogs.objects.create(
        ams_fee_voucher_id=voucher.id,
        action="VERIFIED MANUALLY",
        performed_by=request.user[0].get('id')
    )

    return Response({"success": "Voucher verified manually successfully"}, status=status.HTTP_200_OK)

from django.db import connection
import json

@api_view(['POST'])
@jwt_authentication_required
def pushToSapSemesterVoucher(request):
    if request.method == 'POST':
        user = request.user
        voucher_no = request.data.get('voucher_code')
        voucher = AdmissionFeeVoucher.objects.filter(voucher_code=voucher_no).first()
        if not voucher:
            return Response({"error": "Voucher not found"}, status=status.HTTP_404_NOT_FOUND)
        if voucher.is_paid == 0:
            return Response({"error": "Voucher not paid"}, status=status.HTTP_400_BAD_REQUEST)
        
        application = Application_Form.objects.filter(id=voucher.application_form_id).first()
        if not application:
            return Response({"error": "Application not found"}, status=status.HTTP_404_NOT_FOUND)
        
        selected_applicant = Selected_Applicants.objects.filter(id=voucher.selected_applicant_id).first()
        if not selected_applicant:
            return Response({"error": "Applicant not found"}, status=status.HTTP_404_NOT_FOUND)
        
        campaign = Campaign.objects.filter(id=application.campaign_id).first()
        if not campaign:
            return Response({"error": "Campaign not found"}, status=status.HTTP_404_NOT_FOUND)
        
        session_name = campaign.batch.name
        program = Program.objects.filter(id=selected_applicant.degree_id).first()
        if not program:
            return Response({"error": "Program not found"}, status=status.HTTP_404_NOT_FOUND)
        
        # Check for voucher and program group mismatch
        program_group = get_program_group(program)
        voucher_prefix = voucher_no[:2] if len(voucher_no) >= 2 else ""
        is_voucher_morning = voucher_prefix == "69"
        is_voucher_evening_weekend = voucher_prefix == "79"
        is_program_morning = program_group == "MORNING"
        is_program_evening_weekend = program_group in ["EVENING", "WEEKEND"]
        
        # Check if there's a mismatch that indicates a transfer/shift
        program_to_use = program
        program_to_use_group = program_group
        if (is_voucher_morning and is_program_evening_weekend) or (is_voucher_evening_weekend and is_program_morning):
            # Use raw SQL to get transfer/shift logs to avoid JSON parsing issues
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT id, previous_data, message, "createdAt"
                    FROM "ApplicationLogs" 
                    WHERE application_form_id = %s 
                    AND message IN ('Application Transferred', 'Application Shifted')
                    ORDER BY "createdAt" DESC
                """, [voucher.application_form_id])
                
                transfer_logs = cursor.fetchall()
            
            for log_row in transfer_logs:
                log_id, previous_data_raw, message, created_at = log_row
                
                if previous_data_raw:
                    try:
                        # Parse the JSON string from database
                        if isinstance(previous_data_raw, str):
                            previous_data = json.loads(previous_data_raw)
                        else:
                            previous_data = previous_data_raw
                        
                        # Get the program from previous_data
                        original_degree_id = previous_data.get('degree')
                        if original_degree_id:
                            original_program = Program.objects.filter(id=original_degree_id).first()
                            if original_program:
                                # Check if this program matches the voucher prefix
                                original_group = get_program_group(original_program)
                                original_is_morning = original_group == "MORNING"
                                original_is_evening_weekend = original_group in ["EVENING", "WEEKEND"]
                                
                                if (is_voucher_morning and original_is_morning) or (is_voucher_evening_weekend and original_is_evening_weekend):
                                    program_to_use = original_program
                                    program_to_use_group = original_group
                                    print(f"Using original program {original_program.id} ({original_group}) for voucher {voucher_no}")
                                    break  # Found the matching transfer, stop looking
                    except Exception as e:
                        print(f"Error parsing transfer log data: {e}")
                        continue  # Try next log if this one has data issues
        
        applicant_email = AuthUser.objects.filter(id=application.user_id).first().email
        
        # Create BP if not exists
        if selected_applicant.bp_no == "" or selected_applicant.bp_no is None:
            data = {
                "Gender":"2" if application.gender == "Female" else "1",
                "StudCnic": application.applicant_cnic,
                "StudName": application.name,
                "FatherName": application.father_name,
                "FatherCnic": application.father_cnic,
                "RegName": application.name,
                "RollNo": str(application.id),
                "Adress": application.permanent_address,
                "StudCont": application.applicant_phone,
                "FathCont": application.father_phone,
                "StudEmail": applicant_email,
                "Session": session_name,
                "Status": "",
                "BpCreated": "",
                "StatusTxt": ""
            }
            bp_response = bp_creation(data)
            if bp_response['success'] == True:
                selected_applicant.bp_no = bp_response['bp_no']
                selected_applicant.bp_response = bp_response
                selected_applicant.save()
            else:
                selected_applicant.bp_response = bp_response
                selected_applicant.save()
                return Response({"error": "Failed to create BP"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        # Determine voucher types based on the program we're using (original or current)
        bank = voucher.transaction_id[:3]
        if program_to_use_group == "MORNING":
            create_voucher_type = 'MRF0'
            invoice_voucher_type ='MRF2'
            if bank == "UBL":
                invoice_voucher_type ='MRF2'
            elif bank == "BAL":
                invoice_voucher_type = 'MRF3'
            elif bank == "NBP":
                invoice_voucher_type = 'MRF4'
            elif bank == "HBL":
                invoice_voucher_type = 'MRF5'
        elif program_to_use_group in ["EVENING", "WEEKEND"]:
            create_voucher_type = 'ERF0'
            invoice_voucher_type = 'ERF2'
            if bank == "UBL":
                invoice_voucher_type = 'ERF2'
            elif bank == "BAL":
                invoice_voucher_type = 'ERF3'
            elif bank == "NBP":
                invoice_voucher_type = 'ERF4'
            elif bank == "HBL":
                invoice_voucher_type = 'ERF5'
        
        # Determine semester name
        semester_name = application.name
        if voucher.semester_id == None or voucher.semester_id == "":
            semester_name = "Semester 1"
        else:
            semester_obj = Semester.objects.filter(id=voucher.semester_id).first()
            if semester_obj:
                semester_name = "Semester " + str(semester_obj.semester_no)
        
        # Push to SAP create if not already done
        if voucher.is_added_to_sap_create != 1:
            create_response = push_to_sap_manual_create(
                create_voucher_type,
                voucher.voucher_code,
                application.p_city,
                voucher.amount,
                application.id,
                program_to_use.cost_center,  # Use the determined program's cost center
                application.applicant_cnic,
                semester_name,
                campaign.name,
                voucher.createdAt,
                selected_applicant.bp_no
            )
            
            if create_response['success'] == True:
                voucher.is_added_to_sap_create = 1
                voucher.sap_response = create_response
                voucher.save()
                
                # Push invoice
                invoice_response = push_to_sap_manual_invoice(
                    invoice_voucher_type,
                    voucher.voucher_code,
                    application.p_city,
                    voucher.amount,
                    application.id,
                    program_to_use.cost_center,  # Use the determined program's cost center
                    application.applicant_cnic,
                    semester_name,
                    campaign.name,
                    voucher.payment_date,
                    selected_applicant.bp_no
                )
                
                if invoice_response['success'] == True:
                    voucher.is_added_to_sap = 1
                    voucher.payment_id = invoice_response['paymentId']
                    voucher.sap_response_invoice = invoice_response 
                    voucher.save() 
                    
                    # Create log entry
                    AdmissionFeeVoucherLogs.objects.create(
                        ams_fee_voucher_id=voucher.id,
                        action="PUSH TO SAP",
                        performed_by=user[0].get('id'),
                        previous_data={
                            "is_added_to_sap": voucher.is_added_to_sap,
                            "voucher_code": voucher.voucher_code
                        },
                        new_data={
                            "is_added_to_sap": 1,
                            "voucher_code": voucher.voucher_code
                        }
                    )
                    return Response({"success": "Voucher pushed to SAP successfully"}, status=status.HTTP_200_OK)
                else:
                    voucher.is_added_to_sap = 0
                    voucher.sap_response_invoice = invoice_response
                    voucher.save()
                    return Response({"error": "Failed to push invoice voucher to SAP"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            else:
                voucher.is_added_to_sap = 0
                voucher.sap_response = create_response
                voucher.save()
                return Response({"error": "Failed to push voucher to SAP"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        else:
            # Only push invoice since create is already done
            invoice_response = push_to_sap_manual_invoice(
                invoice_voucher_type,
                voucher.voucher_code,
                application.p_city,
                voucher.amount,
                application.id,
                program_to_use.cost_center,  # Use the determined program's cost center
                application.applicant_cnic,
                semester_name,
                campaign.name,
                voucher.payment_date,
                selected_applicant.bp_no
            )
            
            if invoice_response['success'] == True:
                voucher.is_added_to_sap = 1
                voucher.sap_response_invoice = invoice_response  
                voucher.payment_id = invoice_response['paymentId']
                
                # Create log entry
                AdmissionFeeVoucherLogs.objects.create(
                    ams_fee_voucher_id=voucher.id,
                    action="PUSH TO SAP",
                    performed_by=user[0].get('id'),
                    previous_data={
                        "is_added_to_sap": voucher.is_added_to_sap,
                        "voucher_code": voucher.voucher_code
                    },
                    new_data={
                        "is_added_to_sap": 1,
                        "voucher_code": voucher.voucher_code
                    }
                )
                voucher.save()
                return Response({"success": "Voucher pushed to SAP successfully"}, status=status.HTTP_200_OK)
            else:
                voucher.is_added_to_sap = 0
                voucher.sap_response_invoice = invoice_response
                voucher.save()
                return Response({"error": "Failed to push invoice voucher to SAP"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
    
def process_processing_vouchers_in_background(voucher_codes, user):
    for voucher_code in voucher_codes:
        voucher = AdmissionFeeVoucher.objects.filter(voucher_code=voucher_code).first()
        if not voucher:
            continue  # Skip if voucher not found
        
        if voucher.is_paid == 0:
            continue
        if voucher.is_added_to_sap == 1:
            continue
        if voucher.voucher_type != 'admission-application':
            continue  # Skip if voucher type is not 'admission-application'
        application = Application_Form.objects.filter(id=voucher.application_form.id).first()
        if not application:
            continue  # Skip if application not found

        costcenter = "1110401102"
        campaign_name = application.campaign.name
        bank = voucher.transaction_id[:3]
        sap_voucher_type = ""
        if bank == "HBL":
            sap_voucher_type = 'HBLP'
        elif bank == "UBL":
            sap_voucher_type = 'UBLP'
        elif bank == "NBP":
            sap_voucher_type = 'NBPP'
        elif bank == "BAL":
            sap_voucher_type = 'BAFP'

        previous_data = {
            "is_added_to_sap": voucher.is_added_to_sap,
            "voucher_code": voucher.voucher_code
        }

        # Push to SAP
        response = push_to_sap_manual(
            sap_voucher_type,
            voucher.voucher_code,
            application.p_city,
            voucher.amount,
            application.id,
            costcenter,
            application.applicant_cnic,
            application.name,
            campaign_name,
            voucher.payment_date
        )

        if response.get('success') is True:
            voucher.is_added_to_sap = 1
            voucher.sap_response = response
            voucher.save()

            new_data = {
                "is_added_to_sap": voucher.is_added_to_sap,
                "voucher_code": voucher.voucher_code
            }

            AdmissionFeeVoucherLogs.objects.create(
                ams_fee_voucher_id=voucher.id,
                action="PUSH_TO_SAP",
                performed_by=user[0].get('id'),
                previous_data=previous_data,
                new_data=new_data
            )
        else:
            voucher.is_added_to_sap = 0
            voucher.sap_response = response
            voucher.save()

@api_view(['POST'])
@jwt_authentication_required
def bulkPushToSapManualProcessing(request):
    voucher_codes = request.data.get('voucher_codes', [])

    if not isinstance(voucher_codes, list) or not voucher_codes:
        return Response({"error": "voucher_codes must be a non-empty list"}, status=status.HTTP_400_BAD_REQUEST)

    # Start background thread
    threading.Thread(
        target=process_processing_vouchers_in_background,
        args=(voucher_codes, request.user)
    ).start()

    return Response({"success": "Voucher push process started in background"}, status=status.HTTP_200_OK)

#######################|Voucher template Crud####################################

# @api_view(['GET'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def getTemplates(request):
#     if(request.method == 'GET'):
#         user = request.user
#         user_additional_information = Additional_User_information.objects.filter(user=user).first()
#         organization_id = user_additional_information.organization_id
#         slip_templates = Voucher_Template.objects.filter(organization_id=organization_id)
#         context = {
#             'templates': slip_templates.values()
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['POST'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def addTemplate(request):
#     if(request.method == 'POST'):
#         user = request.user
#         user_additional_information = Additional_User_information.objects.filter(user=user).first()
#         organization_id = user_additional_information.organization_id
#         name = request.data.get('name')
#         description = request.data.get('description')
#         domain = domain = request.build_absolute_uri("/")
#         logo = save_base64_image(request.data.get('logo'), 'slip_template_logos',domain)
#         phone = request.data.get('phone')
#         email = request.data.get('email')
#         address = request.data.get('address')
#         organization = Organization.objects.filter(id=organization_id).first()
#         template = Voucher_Template.objects.create(name=name,description=description,logo=logo,phone=phone,email=email,address=address,organization=organization)
#         template.save()
#         context = {
#             'success': 'Slip Template added successfully'
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['POST'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def updateTemplate(request,voucher_template_id):
#     if(request.method == 'POST'):
#         id = voucher_template_id
#         name = request.data.get('name')
#         description = request.data.get('description')
#         logo = request.data.get('logo')
#         phone = request.data.get('phone')
#         email = request.data.get('email')
#         address = request.data.get('address')
#         template = Voucher_Template.objects.filter(id=id).first()
#         template.name = name
#         if(isBase64(logo)):
#             domain = request.build_absolute_uri("/")
#             logo = save_base64_image(logo, 'voucher_template_logos',domain)
#             template.logo = logo
#         template.phone = phone
#         template.email = email
#         template.address = address
#         template.description = description
#         template.save()
#         context = {
#             'success': 'Template updated successfully'
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['GET'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def deleteTemplate(request,voucher_template_id):
#     if(request.method == 'GET'):
#         template = Voucher_Template.objects.filter(id=voucher_template_id).first()
#         template.delete()
#         context = {
#             'success': 'Template deleted successfully'
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['GET'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def getTemplateById(request,voucher_template_id):
#     if(request.method == 'GET'):
#         template = Voucher_Template.objects.filter(id=voucher_template_id)
#         context = {
#             'template': template.values()
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
def inquiry(request):
    VALID_USERNAME = "bzu_hbl_connect"
    VALID_PASSWORD = "fee@bzu@con1"

    username = request.data.get('p_UserName')
    password = request.data.get('p_Password')
    consumer_no = request.data.get('p_ConsumerNumber')  # Application/Voucher No

    # --------- Credential Checks ---------
    if username != VALID_USERNAME or password != VALID_PASSWORD:
        return Response({
            "response_code": 2,
            "message": "Invalid username or password."
        }, status=status.HTTP_200_OK)

    # --------- Required Field ---------
    if not consumer_no:
        return Response({
            "response_code": 3,
            "message": "Incorrect consumer number."
        }, status=status.HTTP_200_OK)

    voucher_type = str(consumer_no)[:2]

    # --------- HMSVoucher (81) Handling ---------
    if voucher_type == "81":
        hms_voucher = HMSVoucher.objects.filter(voucher_code=consumer_no,voucher_type__in=['Common Room','Room Allocation','Room Rent']).first()
        if not hms_voucher:
            return Response({
                "response_code": 3,
                "message": "Incorrect consumer number."
            }, status=status.HTTP_200_OK)

        if hms_voucher.voucher_status == 'paid':
            return Response({
                "response_code": 4,
                "message": "Already Paid."
            }, status=status.HTTP_200_OK)

        # Get Student/Requester info
        requestor = AuthUser.objects.filter(id=hms_voucher.requester_id).first()
        student = Student.objects.filter(user_id=requestor.id).first() if requestor else None
        if student:
            application_obj = Application_Form.objects.filter(id=student.application_form_id).first()
            customer_name = application_obj.name if application_obj else requestor.name
        else:
            customer_name = requestor.name if requestor else ""

        response = {
            "p_CustomerName": customer_name,
            "p_AmountBeforeDueDate": float(hms_voucher.amount or 0),
            "p_AmountAfterDueDate": float(hms_voucher.amount or 0),  # can add surcharge logic
            "p_BillingMonth": hms_voucher.createdAt.strftime('%Y-%m-%d') if hms_voucher.createdAt else "",
            "p_DueDate": hms_voucher.expiry_date.strftime('%Y-%m-%d') if hms_voucher.expiry_date else "",
            "response_code": 0,
            "message": "SUCCESS"
        }
        return Response(response, status=status.HTTP_200_OK)

    # --------- AdmissionFeeVoucher Handling ---------
    voucher = AdmissionFeeVoucher.objects.filter(voucher_code=consumer_no).first()
    if not voucher:
        return Response({
            "response_code": 3,
            "message": "Incorrect consumer number."
        }, status=status.HTTP_200_OK)

    if voucher.is_paid == 1:
        return Response({
            "response_code": 4,
            "message": "Already Paid."
        }, status=status.HTTP_200_OK)

    application = voucher.application_form

    response = {
        "p_CustomerName": application.name if application else "",
        "p_AmountBeforeDueDate": float(voucher.amount),
        "p_AmountAfterDueDate": float(voucher.amount),  # add surcharge logic if needed
        "p_BillingMonth": voucher.createdAt.strftime('%Y-%m-%d') if voucher.createdAt else "",
        "p_DueDate": voucher.due_date,
        "response_code": 0,
        "message": "SUCCESS"
    }
    return Response(response, status=status.HTTP_200_OK)

@api_view(['POST'])
def payment(request):
    VALID_USERNAME = "bzu_hbl_connect"
    VALID_PASSWORD = "fee@bzu@con1"

    username = request.data.get('p_UserName')
    password = request.data.get('p_Password')
    transaction_id = request.data.get('p_TransactionId')
    reference_no = request.data.get('p_ReferenceNumber')
    consumer_no = request.data.get('p_ConsumerNumber')
    amount = request.data.get('p_Amount')

    # --------- Credential Checks ---------
    if username != VALID_USERNAME or password != VALID_PASSWORD:
        return Response({
            "response_code": 2,
            "message": "Invalid username or password."
        }, status=status.HTTP_200_OK)

    # --------- Required Fields ---------
    if not consumer_no:
        return Response({"response_code": 3, "message": "Incorrect consumer number."}, status=status.HTTP_200_OK)
    if not transaction_id:
        return Response({"response_code": 1, "message": "Transaction details missing."}, status=status.HTTP_200_OK)

    voucher_type = str(consumer_no)[:2]

    # --------- HMSVoucher (81) Handling ---------
    if voucher_type == "81":
        hms_voucher = HMSVoucher.objects.filter(voucher_code=consumer_no,voucher_type__in=['Common Room','Room Allocation','Room Rent']).first()
        if not hms_voucher:
            return Response({"response_code": 3, "message": "Incorrect consumer number."}, status=status.HTTP_200_OK)

        if hms_voucher.voucher_status == "paid":
            return Response({"response_code": 4, "message": "Already Paid."}, status=status.HTTP_200_OK)

        # Mark Paid
        hms_voucher.voucher_status = "paid"
        hms_voucher.transaction_id = "HBL-" + transaction_id
        hms_voucher.payment_mode = "HBL Connect"
        hms_voucher.paid_date = datetime.now()
        hms_voucher.save()

        return Response({
            "response_code": 0,
            "message": "SUCCESS"
        }, status=status.HTTP_200_OK)

    # --------- AdmissionFeeVoucher Handling ---------
    voucher = AdmissionFeeVoucher.objects.filter(voucher_code=consumer_no).first()
    if not voucher:
        return Response({"response_code": 3, "message": "Incorrect consumer number."}, status=status.HTTP_200_OK)

    if voucher.is_paid == 1:
        return Response({"response_code": 4, "message": "Already Paid."}, status=status.HTTP_200_OK)

    # Mark Paid
    voucher.is_paid = 1
    voucher.transaction_id = "HBL-" + transaction_id
    voucher.payment_mode = "HBL Connect"
    voucher.payment_date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    application = voucher.application_form
    sap_voucher_type = "HBLP"

    # Push to SAP only for admission-application vouchers
    # if voucher.voucher_type == "admission-application":
    #     costcenter = "1110401102"   # fixed cost center
    #     campaign_name = application.campaign.name if application and application.campaign else ""

    #     sap_response = push_to_sap(
    #         sap_voucher_type,
    #         voucher.voucher_code,
    #         application.p_city if application else "",
    #         voucher.amount,
    #         application.id if application else "",
    #         costcenter,
    #         application.applicant_cnic if application else "",
    #         application.name if application else "",
    #         campaign_name
    #     )

    #     # Mark SAP status
    #     voucher.is_added_to_sap = 1 if sap_response.get("success") else 0

    voucher.save()

    return Response({
        "response_code": 0,
        "message": "SUCCESS"
    }, status=status.HTTP_200_OK)

@api_view(['POST'])
def bal_inquiry(request):
    VALID_USERNAME = "bzu_bal_school"
    VALID_PASSWORD = "fee@bzu@school1"

    username = request.data.get('Username')
    password = request.data.get('Password')
    challan_id = request.data.get('ChallanID')

    # --------- Credential Checks ---------
    if username != VALID_USERNAME or password != VALID_PASSWORD:
        return Response({
            "StatusCode": "003",
            "StatusCodeDescription": "Invalid User Name or Password"
        }, status=status.HTTP_200_OK)

    # --------- Challan ID Required ---------
    if not challan_id:
        return Response({
            "StatusCode": "001",
            "StatusCodeDescription": "Invalid Challan ID or Student Id/formno"
        }, status=status.HTTP_200_OK)

    voucher_type = str(challan_id)[:2]

    # --------- HMSVoucher (81) Handling ---------
    if voucher_type == "81":
        hms_voucher = HMSVoucher.objects.filter(voucher_code=challan_id,voucher_type__in=['Common Room','Room Allocation','Room Rent']).first()
        if not hms_voucher:
            return Response({
                "StatusCode": "001",
                "StatusCodeDescription": "Invalid Challan ID or Student Id/formno"
            }, status=status.HTTP_200_OK)

        paid_status = "P" if hms_voucher.voucher_status == "paid" else "U"

        # Dates
        due_date = hms_voucher.expiry_date.strftime('%m/%d/%Y') if hms_voucher.expiry_date else ""
        paid_date = hms_voucher.paid_date.strftime('%m/%d/%Y') if hms_voucher.paid_date else ""
        voucher_month = (
            f"{hms_voucher.createdAt.strftime('%d %b %Y')} - {hms_voucher.expiry_date.strftime('%d %b %Y')}"
            if hms_voucher.createdAt and hms_voucher.expiry_date else ""
        )

        # Requestor / Student Info
        requestor = AuthUser.objects.filter(id=hms_voucher.requester_id).first()
        student = Student.objects.filter(user_id=requestor.id).first() if requestor else None
        application_obj = Application_Form.objects.filter(id=student.application_form_id).first() if student else None

        response = {
            "StatusCode": "000",
            "StatusCodeDescription": "Record Found / Challan ID is valid",
            "ChallanID": challan_id,
            "PaidStatus": paid_status,
            "StudentID": application_obj.id if application_obj else "",
            "StudentName": application_obj.name if application_obj else (requestor.name if requestor else ""),
            "PVCCode": "HMS",
            "VoucherMonth": voucher_month,
            "PayableAmount": str(hms_voucher.amount or 0),
            "DueDate": due_date,
            "PayabaleAmountAfterDueDate": str(hms_voucher.amount or 0),
            "AmountPaid": str(hms_voucher.amount if paid_status == "P" else ""),
            "PaidDate": paid_date if paid_status == "P" else ""
        }
        return Response(response, status=status.HTTP_200_OK)

    # --------- AdmissionFeeVoucher Handling ---------
    voucher = AdmissionFeeVoucher.objects.filter(voucher_code=challan_id).first()
    if not voucher:
        return Response({
            "StatusCode": "001",
            "StatusCodeDescription": "Invalid Challan ID or Student Id/formno"
        }, status=status.HTTP_200_OK)

    application = voucher.application_form
    paid_status = "P" if voucher.is_paid == 1 else "U"

    # Dates
    try:
        due_date = (
            localtime(voucher.due_date).strftime('%m/%d/%Y')
            if voucher.due_date else ""
        )
    except Exception:
        due_date = ""

    try:
        paid_date = (
            localtime(voucher.payment_date).strftime('%m/%d/%Y')
            if voucher.payment_date else ""
        )
    except Exception:
        paid_date = ""

    try:
        start_str = localtime(voucher.createdAt).strftime('%d %b %Y') if voucher.createdAt else ""
        end_str = localtime(voucher.due_date).strftime('%d %b %Y') if voucher.due_date else ""
        voucher_month = f"{start_str} - {end_str}" if start_str and end_str else ""
    except Exception:
        voucher_month = ""

    # Build Response
    response = {
        "StatusCode": "000",
        "StatusCodeDescription": "Record Found / Challan ID is valid",
        "ChallanID": challan_id,
        "PaidStatus": paid_status,
        "StudentID": application.id if application else "",
        "StudentName": application.name if application else "",
        "PVCCode": voucher.voucher_type,
        "VoucherMonth": voucher_month,
        "PayableAmount": str(voucher.amount),
        "DueDate": due_date,
        "PayabaleAmountAfterDueDate": str(voucher.amount),
        "AmountPaid": str(voucher.amount if paid_status == "P" else ""),
        "PaidDate": paid_date if paid_status == "P" else ""
    }
    return Response(response, status=status.HTTP_200_OK)


@api_view(['POST'])
def bal_payment(request):
    VALID_USERNAME = "bzu_bal_school"
    VALID_PASSWORD = "fee@bzu@school1"

    username = request.data.get('Username')
    password = request.data.get('Password')
    challan_id = request.data.get('ChallanID')
    student_id = request.data.get('StudentIDorFormNo')
    paid_date = request.data.get('PaidDate')
    amount_paid = request.data.get('AmountPaid')
    branch_code = request.data.get('BranchNameOrCode')

    # --------- Credential Check ---------
    if username != VALID_USERNAME or password != VALID_PASSWORD:
        return Response({
            "StatusCode": "003",
            "StatusCodeDescription": "Invalid User Name or Password"
        }, status=status.HTTP_200_OK)

    voucher_type = str(challan_id)[:2]

    # --------- HMSVoucher (81) Handling ---------
    if voucher_type == "81":
        hms_voucher = HMSVoucher.objects.filter(voucher_code=challan_id,voucher_type__in=['Common Room','Room Allocation','Room Rent']).first()
        if not hms_voucher:
            return Response({
                "StatusCode": "001",
                "StatusCodeDescription": "Invalid Challan ID or Studentid/formno"
            }, status=status.HTTP_200_OK)

        if hms_voucher.voucher_status == "paid":
            return Response({
                "StatusCode": "010",
                "StatusCodeDescription": "Voucher is already paid"
            }, status=status.HTTP_200_OK)

        # Validate amount
        try:
            amount_paid = float(amount_paid)
        except:
            return Response({
                "StatusCode": "005",
                "StatusCodeDescription": "Invalid Amount Paid"
            }, status=status.HTTP_200_OK)

        if amount_paid < float(hms_voucher.amount or 0):
            return Response({
                "StatusCode": "006",
                "StatusCodeDescription": "Amount Paid is less than Payable Amount"
            }, status=status.HTTP_200_OK)

        # Mark Paid
        hms_voucher.voucher_status = "paid"
        hms_voucher.transaction_id = f"BAL-{challan_id}"
        hms_voucher.payment_mode = f"BAL Branch {branch_code}"
        hms_voucher.paid_date = datetime.now()
        hms_voucher.save()

        return Response({
            "StatusCode": "000",
            "StatusCodeDescription": "Paid marked successfully",
            "ChallanID": challan_id,
            "AmountPaid": str(hms_voucher.amount or 0),
            "PaidDate": hms_voucher.paid_date.strftime('%Y-%m-%d %H:%M:%S')
        }, status=status.HTTP_200_OK)

    # --------- AdmissionFeeVoucher Handling ---------
    voucher = AdmissionFeeVoucher.objects.filter(voucher_code=challan_id).first()
    if not voucher:
        return Response({
            "StatusCode": "001",
            "StatusCodeDescription": "Invalid Challan ID or Studentid/formno"
        }, status=status.HTTP_200_OK)

    if voucher.is_paid == 1:
        return Response({
            "StatusCode": "010",
            "StatusCodeDescription": "Voucher is already paid"
        }, status=status.HTTP_200_OK)

    # Validate amount
    try:
        amount_paid = float(amount_paid)
    except:
        return Response({
            "StatusCode": "005",
            "StatusCodeDescription": "Invalid Amount Paid"
        }, status=status.HTTP_200_OK)

    if amount_paid < float(voucher.amount):
        return Response({
            "StatusCode": "006",
            "StatusCodeDescription": "Amount Paid is less than Payable Amount"
        }, status=status.HTTP_200_OK)

    # Mark Paid
    voucher.is_paid = 1
    voucher.transaction_id = f"BAL-{challan_id}"
    voucher.payment_mode = f"BAL Branch {branch_code}"
    voucher.payment_date = datetime.now()

    # Push to SAP for admission-application vouchers
    application = voucher.application_form
    if voucher.voucher_type == "admission-application":
        sap_voucher_type = "BAFP"
        costcenter = "1110401102"
        campaign_name = application.campaign.name if application and application.campaign else ""
        # sap_response = push_to_sap(
        #     sap_voucher_type,
        #     voucher.voucher_code,
        #     application.p_city if application else "",
        #     voucher.amount,
        #     application.id if application else "",
        #     costcenter,
        #     application.applicant_cnic if application else "",
        #     application.name if application else "",
        #     campaign_name
        # )
        # voucher.is_added_to_sap = 1 if sap_response.get("success") else 0

    voucher.save()

    return Response({
        "StatusCode": "000",
        "StatusCodeDescription": "Paid marked successfully",
        "ChallanID": challan_id,
        "AmountPaid": str(voucher.amount),
        "PaidDate": voucher.payment_date.strftime('%Y-%m-%d %H:%M:%S')
    }, status=status.HTTP_200_OK)


@api_view(['GET'])
@jwt_authentication_required
def cancelVoucher(request,voucher_code):
    voucher = AdmissionFeeVoucher.objects.filter(voucher_code=voucher_code).first()
    if not voucher:
        return Response({"error": "Voucher not found"}, status=status.HTTP_404_NOT_FOUND)

    if voucher.is_paid == 1:
        return Response({"error": "Cannot cancel a paid voucher"}, status=status.HTTP_400_BAD_REQUEST)
    if voucher.voucher_type == "admission-application":
        # Handle specific logic for admission-application vouchers
        return Response({"error": "Cannot cancel an admission-application voucher via this endpoint"}, status=status.HTTP_400_BAD_REQUEST)
    selected_applicant = Selected_Applicants.objects.filter(id=voucher.selected_applicant_id).first()
    print(voucher.selected_applicant)
    if not selected_applicant:
        return Response({"error": "Cannot cancel a voucher without a selected applicant"}, status=status.HTTP_400_BAD_REQUEST)

    increase_amount = float(voucher.amount) * 10
    voucher.amount = increase_amount
    voucher.payment_mode = "CANCELLED"
    voucher.save()
    if selected_applicant:
        selected_applicant.delete()
    #logs
    AdmissionFeeVoucherLogs.objects.create(
        ams_fee_voucher_id=voucher.id,
        action="VOUCHER CANCELLED",
        performed_by=request.user[0].get('id'),
        previous_data={
            "amount": voucher.amount
        },
        new_data={
            "amount": increase_amount
        }
    )

    return Response({"success": "Voucher cancelled successfully"}, status=status.HTTP_200_OK)

from decimal import Decimal

@api_view(['GET'])
# @jwt_authentication_required
def feeCollectionReport(request, campaign_id):
    if request.method == 'GET':
        # Step 1: Get all programs in this campaign
        campaign_programs = Campaign_Program.objects.filter(
            campaign_id=campaign_id
        ).select_related("program").prefetch_related("program__departments__faculty")

        # Prepare base structure for all faculties & departments
        report_data = {}
        for cp in campaign_programs:
            if not cp.program:
                continue
            
            for dept in cp.program.departments.all():
                if not dept.faculty:
                    continue
                faculty = dept.faculty.name
                department = dept.name

            if faculty not in report_data:
                report_data[faculty] = {}

            if department not in report_data[faculty]:
                report_data[faculty][department] = {
                    "morning_paid_amount": Decimal("0.0"),
                    "evening_paid_amount": Decimal("0.0"),
                    "morning_paid_count": 0,
                    "evening_paid_count": 0
                }

        # Step 2: Collect fee vouchers (only paid ones)
        vouchers = AdmissionFeeVoucher.objects.filter(
            campaign_id=campaign_id,
            is_paid=1,
            is_cancel=False,
            program__isnull=False
        ).select_related("program").prefetch_related("program__departments__faculty")

        for v in vouchers:
            first_dept = v.program.departments.first()
            if not v.program or not first_dept or not first_dept.faculty:
                continue

            faculty = first_dept.faculty.name
            department = first_dept.name

            try:
                amount = Decimal(v.amount or "0")
            except:
                amount = Decimal("0")

            v_type = (v.voucher_type or "").strip().lower()

            if faculty in report_data and department in report_data[faculty]:
                if "morning" in v_type:
                    report_data[faculty][department]["morning_paid_amount"] += amount
                    report_data[faculty][department]["morning_paid_count"] += 1
                elif "evening" in v_type:
                    report_data[faculty][department]["evening_paid_amount"] += amount
                    report_data[faculty][department]["evening_paid_count"] += 1

        # Step 3: Convert dict → list response
        response_data = []
        for faculty, departments in report_data.items():
            dept_list = []
            for dept_name, amounts in departments.items():
                dept_list.append({
                    "department": dept_name,
                    "morning_paid_amount": float(amounts["morning_paid_amount"]),
                    "evening_paid_amount": float(amounts["evening_paid_amount"]),
                    "morning_paid_count": amounts["morning_paid_count"],
                    "evening_paid_count": amounts["evening_paid_count"],
                })
            response_data.append({
                "faculty": faculty,
                "departments": dept_list
            })

        return Response(response_data, status=status.HTTP_200_OK)

    return Response(status=status.HTTP_405_METHOD_NOT_ALLOWED)

@api_view(['POST'])
def add_fine_on_ams_voucher(request):
    try:
        campaign_id = request.data.get('campaign_id')
        department_id = request.data.get('department_id')
        fine_per_day = request.data.get('fine_per_day')
        description = request.data.get('description')

        if not campaign_id or not department_id or not fine_per_day or not description:
            return Response({"error": "Necessary fields are required"}, status=status.HTTP_400_BAD_REQUEST)

        fine_on_admission_voucher = FineOnAdmissionVoucher.objects.create(
            campaign_id=campaign_id,
            department_id=department_id,
            fine_per_day=fine_per_day,
            description=description
        )
        fine_on_admission_voucher.save()
        return Response({"success": "Fine saved successfully", "id": fine_on_admission_voucher.id}, status=status.HTTP_201_CREATED)
    except Exception as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
    
# get fines on AMS Vouchers
@api_view(['GET'])
@jwt_authentication_required
def get_fines_on_ams_voucher(request):
    fines = FineOnAdmissionVoucher.objects.all().annotate(campaign_name=F('campaign__name'), department_name=F('department__name')).order_by('-created_at')
    data = list(fines.values())
    return Response({"fines": data}, status=status.HTTP_200_OK)

# Update Fine

@api_view(['PUT'])
@jwt_authentication_required
def update_fine_on_ams_voucher(request, id):
    try:
        fine = FineOnAdmissionVoucher.objects.get(id=id)
        fine.campaign_id = request.data.get('campaign_id', fine.campaign_id)
        fine.department_id = request.data.get('department_id', fine.department_id)
        fine.fine_per_day = request.data.get('fine_per_day', fine.fine_per_day)
        fine.description = request.data.get('description', fine.description)
        fine.save()

        return Response({"success": "Fine updated successfully"}, status=status.HTTP_200_OK)
    except FineOnAdmissionVoucher.DoesNotExist:
        return Response({"error": "Fine not found"}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
    
# Delete Fine

@api_view(['DELETE'])
@jwt_authentication_required
def delete_fine_against_ams_voucher(request, id):
    try:
        fine = FineOnAdmissionVoucher.objects.get(id=id)
        fine.delete()
        return Response({"success": "Fine deleted successfully"}, status=status.HTTP_200_OK)
    except FineOnAdmissionVoucher.DoesNotExist:
        return Response({"error": "Fine not found"}, status=status.HTTP_404_NOT_FOUND)