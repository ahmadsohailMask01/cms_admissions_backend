from collections import defaultdict
import calendar
from datetime import datetime, timedelta
from io import BytesIO
import uuid
import json
import requests
import calendar
from datetime import date
from django.contrib.auth.models import User
from django.forms import model_to_dict
from django.db.models import Max
import pytz
from reportlab.pdfgen import canvas
from microservices.kafka.models import KafkaOutbox
from rest_framework.decorators import api_view,authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.authtoken.models import Token
from django.db.models import F, Subquery, OuterRef,Min,Value, CharField, Exists,Sum
from django.db.models import Q,Case,When,IntegerField,Prefetch
from django.core.mail import send_mail
from admissionSystem.utils import parse_draft_date_to_karachi
from admissionSystem.utils.date_utils import format_date_with_time_utc, convert_model_dict_to_json_serializable
from microservices.application.models import Application_Form,Application_Form_Academics,Application_Form_Work_Experience,Application_Form_References,Application_Form_Extra_Curricular,Application_Form_Payments,Application_Academics_Issues,Application_Normal_Issues,Application_Form_References, ApplicationDrafts, ApplicationFormTest, ApplicationLogs,Selected_Applicants,Admission_Type,Admission_Type_Category,Admission_Category,Admission_SubCategory,Countries,Cities,MeritLists, MeritListApplication,Application_Issue_Fields,ApplicationFormProgram,EntryTestResult,MeritListTemplate,MeritListLogs,MedicalCertificate
from microservices.application.utils import calculate_campus_test_fee

from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from django.core.exceptions import ValidationError
from .models import AdmissionLetterTemplate
from admissionSystem.core.kafka.producer import KafkaProducerService

from microservices.authentication.models import Organization,Additional_User_information
from microservices.campaign.models import AdmissionDraftStructure, Campaign,Campaign_Program, CampaignApplicants, CampaingProgramCriteria,AdmissionFeeStructure, Campaign_Type
from microservices.degree.models import Program, ProgramGroup, Program_Versions, ProgramSession, ProgramDepartments
from microservices.campus.models import Campus
from microservices.department.models import Department
from microservices.entrytest.models import Entry_Test, EntryTestPrograms
from microservices.faculty.models import Faculty
from microservices.form.models import Form,Form_Steps
from microservices.entrytest.models import Entry_Test,Slip_Template
from admissionSystem.utils.decorators import jwt_authentication_required
from django.forms.models import model_to_dict
from microservices.quota.models import Quota
from django.shortcuts import get_object_or_404
from django.template.loader import render_to_string
from django.http import HttpResponse, StreamingHttpResponse
from xhtml2pdf import pisa
from microservices.fee_voucher.models import AdmissionFeeVoucher,Student
from microservices.authentication.models import AuthUser
from admissionSystem import settings
from django.utils.timezone import localtime
import re
from django.db.models.functions import Cast
from django.db.models import FloatField
from django.utils import timezone
from django.db import models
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
def apply_application_restrictions(queryset, request):
    campus_ids = request.GET.get('campus_ids')
    faculty_ids = request.GET.get('faculty_ids')
    department_ids = request.GET.get('department_ids')
    program_ids = request.GET.get('program_ids')

    if campus_ids:
        campus_ids_list = [int(id) for id in campus_ids.split(',') if id.isdigit()]
        queryset = queryset.filter(campaign__campus_id__in=campus_ids_list)

    if faculty_ids or department_ids or program_ids:
        prog_ids = []
        if program_ids:
            prog_ids.extend([int(id) for id in program_ids.split(',') if id.isdigit()])
        elif department_ids:
            dept_ids = [int(id) for id in department_ids.split(',') if id.isdigit()]
            prog_ids.extend(Program.objects.filter(departments__id__in=dept_ids).values_list('id', flat=True))
        elif faculty_ids:
            fac_ids = [int(id) for id in faculty_ids.split(',') if id.isdigit()]
            dept_ids = Department.objects.filter(faculty_id__in=fac_ids).values_list('id', flat=True)
            prog_ids.extend(Program.objects.filter(departments__id__in=dept_ids).values_list('id', flat=True))

        if prog_ids:
            queryset = queryset.filter(
                Q(applicationformprogram__program_id__in=prog_ids) |
                Q(first_preference_id__in=prog_ids) |
                Q(second_preference_id__in=prog_ids) |
                Q(third_preference_id__in=prog_ids)
            )

    return queryset.distinct()

def apply_merit_list_restrictions(queryset, request):
    campus_ids = request.GET.get('campus_ids')
    faculty_ids = request.GET.get('faculty_ids')
    department_ids = request.GET.get('department_ids')
    program_ids = request.GET.get('program_ids')

    if campus_ids:
        campus_ids_list = [int(id) for id in campus_ids.split(',') if id.isdigit()]
        queryset = queryset.filter(application_form__campaign__campus_id__in=campus_ids_list)

    if faculty_ids or department_ids or program_ids:
        prog_ids = []
        if program_ids:
            prog_ids.extend([int(id) for id in program_ids.split(',') if id.isdigit()])
        elif department_ids:
            dept_ids = [int(id) for id in department_ids.split(',') if id.isdigit()]
            prog_ids.extend(Program.objects.filter(departments__id__in=dept_ids).values_list('id', flat=True))
        elif faculty_ids:
            fac_ids = [int(id) for id in faculty_ids.split(',') if id.isdigit()]
            dept_ids = Department.objects.filter(faculty_id__in=fac_ids).values_list('id', flat=True)
            prog_ids.extend(Program.objects.filter(departments__id__in=dept_ids).values_list('id', flat=True))

        if prog_ids:
            queryset = queryset.filter(
                Q(application_form__applicationformprogram__program_id__in=prog_ids) |
                Q(application_form__first_preference_id__in=prog_ids) |
                Q(application_form__second_preference_id__in=prog_ids) |
                Q(application_form__third_preference_id__in=prog_ids)
            )

    return queryset.distinct()

def apply_selected_applicants_restrictions(queryset, request):
    campus_ids = request.GET.get('campus_ids')
    faculty_ids = request.GET.get('faculty_ids')
    department_ids = request.GET.get('department_ids')
    program_ids = request.GET.get('program_ids')

    if campus_ids:
        campus_ids_list = [int(id) for id in campus_ids.split(',') if id.isdigit()]
        queryset = queryset.filter(campus_id__in=campus_ids_list)

    if faculty_ids or department_ids or program_ids:
        prog_ids = []
        if program_ids:
            prog_ids.extend([int(id) for id in program_ids.split(',') if id.isdigit()])
        elif department_ids:
            dept_ids = [int(id) for id in department_ids.split(',') if id.isdigit()]
            prog_ids.extend(Program.objects.filter(departments__id__in=dept_ids).values_list('id', flat=True))
        elif faculty_ids:
            fac_ids = [int(id) for id in faculty_ids.split(',') if id.isdigit()]
            dept_ids = Department.objects.filter(faculty_id__in=fac_ids).values_list('id', flat=True)
            prog_ids.extend(Program.objects.filter(departments__id__in=dept_ids).values_list('id', flat=True))

        if prog_ids:
            queryset = queryset.filter(degree_id__in=prog_ids)

    return queryset.distinct()

from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from microservices.batch.models import Batch,Semester,SemesterSession,SemesterFeeConfigurations
from admissionSystem.utils.push_to_sap import push_to_sap
from admissionSystem.utils.whatsapp import send_whatsapp_message
from admissionSystem.utils.lifetime_sms import send_lifetimesms_message
from django.db import transaction,IntegrityError
from django.core.paginator import Paginator
import os
import ast
import time
import threading
import random
from django.core.cache import cache
from admissionSystem.utils.to_karachi_timezone import to_karachi_timezone
from admissionSystem.utils.assign_user_roles import assign_student_role_to_user

def safe_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default
def send_congratulations_email(email, admission_letter_link, voucher_link):
    """
    Sends a congratulations email with dynamic links for the Admission Letter and Voucher.
    """
    subject = 'Congratulations! You Have Been Selected'
    from_email = 'app.cardify.it@gmail.com'
    recipient_list = [email]

    # Render the HTML template and pass the links dynamically
    html_message = render_to_string('congratulations_email.html', {
        'admission_letter_link': admission_letter_link,
        'voucher_link': voucher_link,
    })
    plain_message = strip_tags(html_message)  # Generate plain text for fallback

    # Use EmailMultiAlternatives to send an email with HTML content
    email_message = EmailMultiAlternatives(subject, plain_message, from_email, recipient_list)
    email_message.attach_alternative(html_message, "text/html")  # Attach HTML version

    # Send the email
    email_message.send(fail_silently=False)
@api_view(['POST'])
@jwt_authentication_required
def createApplication(request):
    if(request.method == 'POST'):
        user = request.user
        user_id = request.user_id
        organization_id = 1
        campaign_id = request.data.get('campaign_id')
        campaign = Campaign.objects.filter(id=campaign_id).first()
        organization = Organization.objects.filter(id=organization_id).first()
        application_form = Application_Form.objects.create(user_id=user_id,campaign=campaign,organization_id=organization_id)
        application_form.save()
        application = Application_Form.objects.filter(id=application_form.id).annotate(campaign_name=F('campaign__name'),campus_name=F('campaign__campus__name'),form_id=F('campaign__form__id')).first()
        context = {
            'success': 'Application Created successfully',
            'application_id': application_form.id,
            'form_id': application.form_id
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def createApplicationV2(request):
    if request.method == 'POST':
        user = request.user
        user_id = request.user_id
        organization_id = 1
        degree_id = request.data.get('degree_id')
        campus_id = request.data.get('campus_id')
        campus = Campus.objects.filter(id=campus_id).first()
        degree = Program.objects.filter(id=degree_id).first()
        organization = Organization.objects.filter(id=organization_id).first()

        # Get active campaign where this degree is assigned to the campus
        active_campaign = (
            Campaign.objects.filter(
                campus=campus,
                campaign_degree__degree=degree,
                status=1
            ).first()
        )

        if not active_campaign:
            return Response({"error": "You cannot Apply this degree in  selected campus"}, status=status.HTTP_404_NOT_FOUND)
        old_application = Application_Form.objects.filter(user_id=user_id,campaign=active_campaign).first()
        if old_application:
            return Response({"error": "You already applied for this session"}, status=status.HTTP_400_BAD_REQUEST)
        applciation_form = Application_Form.objects.create(user_id=user_id,campaign=active_campaign,first_preference=degree,organization_id=organization_id)
        applciation_form.save()
        context = {
            'campaign_id' : active_campaign.id,
            'application_id': applciation_form.id

        }

        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
@transaction.atomic
def createApplicationV3(request):
    if request.method != 'POST':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    user = request.user
    user_id = request.user_id
    organization_id = 1

    user_additional_information = Additional_User_information.objects.filter(
        user=user_id
    ).first()

    if not user_additional_information:
        return Response({"error": "User additional information not found"}, status=status.HTTP_400_BAD_REQUEST)

    cnic = user_additional_information.cnic
    application_type = request.data.get('application_type')
    campaign_id = request.data.get('campaign_id')
    campus_id = request.data.get('campus_id')

    if not application_type:
        return Response({"error": "Application type is required"}, status=status.HTTP_400_BAD_REQUEST)

    campaign = Campaign.objects.filter(id=campaign_id).first()
    if not campaign:
        return Response({"error": "Invalid campaign"}, status=status.HTTP_400_BAD_REQUEST)

    # Determine Program Level
    if application_type in ["Undergraduate"]:
        program_level = "Undergraduate (BS Programs)"
    elif application_type in ["Undergraduate-5"]:
        program_level = "5th Semester"
    elif application_type in ["Postgraduate", "Postgraduate-5"]:
        program_level = "Graduate (MS, M-Phil Programs)"
    elif application_type in ["PH.D", "Phd-5"]:
        program_level = "Doctorate (PhD Programs)"
    else:
        return Response({"error": "Invalid application type"}, status=status.HTTP_400_BAD_REQUEST)

    # ✅ FIXED: Get program_ids from Program_Version
    program_ids = Program_Versions.objects.filter(
        program_level=program_level
    ).values_list('program_id', flat=True)

    campaign_program = Campaign_Program.objects.filter(
        campaign_id=campaign_id,
        program_id__in=program_ids
    ).first()

    if not campaign_program:
        return Response(
            {"error": "Selected Program Level is not available in This Campaign. Try Another Campaign"},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Check if user is specially allowed
    allowed = CampaignApplicants.objects.filter(
        campaign_id=campaign_id,
        user_id=user_id,
        is_allowed=1
    ).first()

    if not allowed:
        campaign = Campaign.objects.filter(
            id=campaign_id,
            status=1,
            is_admission_open=1
        ).first()

        if not campaign:
            return Response(
                {"error": "You cannot apply. Admissions not started yet"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if campaign.end_date and timezone.now().date() > localtime(campaign.end_date).date():
            return Response(
                {"error": "You cannot apply. Admission date has ended"},
                status=status.HTTP_400_BAD_REQUEST
            )

    # Prevent duplicate application
    old_application = Application_Form.objects.filter(
        user=user_id,
        campaign=campaign
    ).first()

    if old_application:
        return Response(
            {"error": "You already applied. Please resume previous application"},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Create Application
    application_form = Application_Form.objects.create(
        user=user_id,
        campaign=campaign,
        organization_id=organization_id,
        application_type=application_type,
        applicant_cnic=cnic
    )

    return Response({
        'success': 'Application Created successfully',
        'application_id': application_form.id
    }, status=status.HTTP_201_CREATED)
@api_view(['POST'])
@jwt_authentication_required
def createApplicationAdmin(request):
    if request.method == 'POST':
        user = request.user
        user_id = request.user_id
        user_additional_information = Additional_User_information.objects.filter(user_id=user_id).first()
        organization_id = 1
        cnic = user_additional_information.cnic
        application_type = request.data.get('application_type')
        campaign_id = request.data.get('campaign_id')
        campaign = Campaign.objects.filter(id=campaign_id).first()
        if(not campaign):
            return Response({"error": "You cannot Apply this selected campus"}, status=status.HTTP_400_BAD_REQUEST)
        application_form = Application_Form.objects.create(user_id=user_id,campaign=campaign,organization_id=organization_id,application_type=application_type)
        application_form.save()
        context = {
            'success': 'Application Created successfully',
            'application_id': application_form.id
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
def extract_program_details(program_name,group):
    session_patterns = ["Morning", "Evening", "Weekend", "Afternoon", "Day","Weekend"]
    session = group
    base_name = program_name

    # Match the last parentheses at the end and check if it contains a known session
    match = re.search(r'\(([^)]+)\)\s*$', program_name)
    if match and match.group(1) in session_patterns:
        session = match.group(1)
        base_name = program_name[:match.start()].strip()

    return {"base_name": base_name, "session": session}
def calculate_voucher_amount(application, campaign):
    # Step 1: Get all program IDs selected in the application
    selected_programs = ApplicationFormProgram.objects.filter(
        application_form=application
    ).select_related('program').distinct('program_id')

    program_ids = list(selected_programs.values_list('program_id', flat=True))

    # Step 2: Calculate any Campus Test fee required by the selected programs.
    _, test_fee = calculate_campus_test_fee(application, campaign)

    # Step 4: Preload program groups (optimization)
    program_sessions = ProgramSession.objects.filter(program_id__in=program_ids)
    groups_map = {pg.id: pg.group for pg in ProgramGroup.objects.filter(id__in=program_sessions.values_list('program_group_id', flat=True))}
    
    program_groups = {
        ps.program_id: groups_map.get(ps.program_group_id)
        for ps in program_sessions
    }


    # Step 5: Count preferences based on unique base program names
    unique_base_names = set()

    for app_prog in selected_programs:
        if app_prog.program and app_prog.program.name:
            group = program_groups.get(app_prog.program_id)  # Safe lookup
            program_name = app_prog.program.name

            base_name = extract_program_details(program_name, group)["base_name"]
            unique_base_names.add(base_name)

    total_preferences = len(unique_base_names)

    # Step 6: Calculate preference fee
    included_preferences = campaign.included_preferences
    online_price = float(campaign.online_price)
    extra_price = float(campaign.extra_price_per_preference)

    extra_preferences = max(0, total_preferences - included_preferences)
    preference_fee = online_price + (extra_preferences * extra_price)

    # Final amount
    amount = preference_fee + test_fee

    return amount
@api_view(['GET'])
@jwt_authentication_required
def getApplicationForms(request):
    if request.method == 'GET':
        user = request.user
        user_id = request.user_id
        user_additional_information = Additional_User_information.objects.filter(user_id=user_id).first()

        # Get the application forms with the necessary fields
        application_form = Application_Form.objects.filter(user_id=user_id).order_by('-id')
        context = {
            'applications': application_form.values()
        }
        return Response(context)

    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@jwt_authentication_required
def getApplicationFormsV2(request):
    if request.method == 'GET':
        user = request.user
        user_id = request.user_id
        user_additional_information = Additional_User_information.objects.filter(user=user_id).first()

        # Get the application forms for the user
        application_forms = Application_Form.objects.filter(user=user_id, campaign__campus_id=user_additional_information.campus_id).order_by('-id').annotate(
            batch_name=F('campaign__batch__name'), campaign_name=F('campaign__name'),
        )

        applications_data = []
        for application_form in application_forms:
            cannot_edit = False
            percentage = round((application_form.step / 5) * 100, 2)


            # Calculate required amount using the custom logic
            campaign = application_form.campaign
            if campaign and campaign.end_date and timezone.now().date() <= localtime(campaign.end_date).date():
                cannot_edit = False
            else:
                cannot_edit = True
            allowed = CampaignApplicants.objects.filter(campaign_id=application_form.campaign_id, user_id=user_id, is_allowed=1).first()
            if allowed:
                cannot_edit = False
                
            amount_required = calculate_voucher_amount(application_form, campaign)

            # Get all paid admission-application vouchers
            paid_vouchers = AdmissionFeeVoucher.objects.filter(
                application_form_id=application_form.id,
                is_paid=1,
                voucher_type="admission-application"
            )

            total_paid = paid_vouchers.annotate(
                        amount_float=Cast('amount', FloatField())
                    ).aggregate(
                        total=Sum('amount_float')
                    )['total'] or 0

            if total_paid >= amount_required:
                payment_status = "Paid"
                remaining_amount = 0
            elif total_paid > 0:
                payment_status = "Partially Paid"
                remaining_amount = round(amount_required - total_paid, 2)
            else:
                payment_status = "Not Paid"
                remaining_amount = round(amount_required, 2)

            # Check if selected (based on voucher_type=admission-voucher)
            voucher = AdmissionFeeVoucher.objects.filter(
                application_form_id=application_form.id,
                voucher_type="admission-voucher"
            ).first()
            admission_status = "Selected" if voucher else "Not Selected"

            application_data = {
                **application_form.__dict__,
                'percentage': percentage,
                'cannot_edit': cannot_edit,
                'payment_status': payment_status,
                'admission_status': admission_status,
                'required_amount': round(amount_required, 2),
                'paid_amount': round(total_paid, 2),
                'remaining_amount': remaining_amount,
            }

            # Remove unwanted Django internals
            application_data.pop('_state', None)

            applications_data.append(application_data)

        context = {
            'applications': applications_data
        }
        return Response(context, status=status.HTTP_200_OK)

    return Response({'error': 'Invalid request method'}, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@jwt_authentication_required
def getApplicationFormById(request, application_id):
    if request.method != 'GET':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    # ----------------- Application Form ----------------- #
    # Use select_related and annotate to fetch related fields
    application_form = Application_Form.objects.filter(id=application_id).annotate(
        campaign_name=F('campaign__name'),
        campaign_type=F('campaign__campaign_type__name'),
        campus_name=F('campaign__campus__name'),
        form_id=F('campaign__form__id'),
        first_preference_name=F('first_preference__program_name'),
        second_preference_name=F('second_preference__program_name'),
        third_preference_name=F('third_preference__program_name'),
        admission_type_name=F('admission_type__name'),
        admission_category_name=F('admission_category__name'),
        admission_sub_category_name=F('admission_subcategory__name')
    ).first()

    if not application_form:
        return Response({"error": "Application not found"}, status=status.HTTP_404_NOT_FOUND)

    # ----------------- Academics ----------------- #
    academics = Application_Form_Academics.objects.filter(application_form=application_id).annotate(
        previous_degree_level_name=F('previous_degree_level__name'),
        degree_certificate_title_name=F('degree_certificate_title__degree_certificate_title'),
        specialization_name=F('specialization__specialization')
    )
    print("Academics: ", academics)

    # ----------------- Work Experience ----------------- #
    work_experience = Application_Form_Work_Experience.objects.filter(application_form=application_id)

    # ----------------- Extra Curricular ----------------- #
    extra_curricular = Application_Form_Extra_Curricular.objects.filter(application_form=application_id)

    # ----------------- References ----------------- #
    references = Application_Form_References.objects.filter(application_form=application_id)

    # ----------------- Payments ----------------- #
    payment = Application_Form_Payments.objects.filter(application_form=application_id)

    # ----------------- Program Levels (via Program_Versions) ----------------- #
    program_levels = []
    selected_programs = ApplicationFormProgram.objects.filter(application_form=application_id).select_related('program')
    program_ids = [p.program_id for p in selected_programs]

    # Fetch Program Versions safely
    program_versions = Program_Versions.objects.filter(program_id__in=program_ids)
    program_version_map = {pv.program_id: pv.program_level for pv in program_versions}

    for prog in selected_programs:
        program_levels.append({
            "program_id": prog.program_id,
            "program_name": prog.program.name if prog.program else None,
            "program_level": program_version_map.get(prog.program_id, None)
        })

    # ----------------- Build Context ----------------- #
    context = {
        'application': application_form.__dict__,  # convert model instance to dict safely
        'academics': list(academics.values()) if academics.exists() else [],
        'work_experience': list(work_experience.values()) if work_experience.exists() else [],
        'extra_curricular': list(extra_curricular.values()) if extra_curricular.exists() else [],
        'references': list(references.values()) if references.exists() else [],
        'payment': list(payment.values()) if payment.exists() else [],
        'program_levels': program_levels
    }

    return Response(context)

@api_view(['GET'])
@jwt_authentication_required
def searchApplicationByFormNo(request):
    form_no = request.GET.get('form_no')
    if not form_no:
        return Response({"message": "Form No is required"}, status=400)

    # Assuming Application_Form has a field `form_no` (or generate it)
    # If form_no is not stored, you can use id or another unique field
    applications = Application_Form.objects.filter(
        id=form_no  # or .filter(form_no=form_no) if you have that field
    )
    list_application = list(applications.values())
    application = list_application[0] if list_application else None
    if not application:
        return Response({"message": "Candidate not found"}, status=404)

    return Response(application, status=200)

# GET ALL
@api_view(["GET"])
@jwt_authentication_required
def get_medical_certificates(request):
    certs = MedicalCertificate.objects.select_related("candidate").all()
    data = [
        {
            "id": c.id,
            "candidate_id": c.candidate.id,
            "candidate_name": c.candidate.name,
            "father_name": c.candidate.father_name,
            "dob": c.candidate.dob,
            "form_no": c.candidate.id,  # change if you have actual form_no field
            "height": c.height,
            "weight": c.weight,
            "chest": c.chest,
            "cns": c.cns,
            "cvs": c.cvs,
            "respiration": c.respiration,
            "git": c.git,
            "gat": c.gat,
            "bp": c.bp,
            "eye_sight": c.eye_sight,
            "color_blind": c.color_blind,
            "satisfactory": c.satisfactory,
            "reason": c.reason,
        }
        for c in certs
    ]
    return Response({"medical_certificates": data}, status=200)


# ADD
@api_view(["POST"])
@jwt_authentication_required
def add_medical_certificate(request):
    data = request.data
    try:
        candidate = Application_Form.objects.get(id=data.get("candidate_id"))
    except Application_Form.DoesNotExist:
        return Response({"message": "Invalid Candidate"}, status=400)

    MedicalCertificate.objects.create(
        candidate=candidate,
        height=data.get("height"),
        weight=data.get("weight"),
        chest=data.get("chest"),
        cns=data.get("cns"),
        cvs=data.get("cvs"),
        respiration=data.get("respiration"),
        git=data.get("git"),
        gat=data.get("gat"),
        bp=data.get("bp"),
        eye_sight=data.get("eye_sight"),
        color_blind=data.get("color_blind"),
        satisfactory=data.get("satisfactory"),
        reason=data.get("reason"),
    )
    return Response({"message": "Medical Certificate Added"}, status=201)


# UPDATE
@api_view(["POST"])
@jwt_authentication_required
def update_medical_certificate(request):
    data = request.data
    try:
        cert = MedicalCertificate.objects.get(id=data.get("id"))
    except MedicalCertificate.DoesNotExist:
        return Response({"message": "Not found"}, status=404)

    for field in [
        "height","weight","chest","cns","cvs","respiration","git","gat",
        "bp","eye_sight","color_blind","satisfactory","reason"
    ]:
        setattr(cert, field, data.get(field))

    cert.save()
    return Response({"message": "Updated"}, status=200)


# DELETE
@api_view(["DELETE"])
@jwt_authentication_required
def delete_medical_certificate(request, id):
    try:
        MedicalCertificate.objects.get(id=id).delete()
        return Response({"message": "Deleted"}, status=200)
    except:
        return Response({"message": "Not Found"}, status=404)

# GENERATE PDF
@api_view(["GET"])
@jwt_authentication_required
def generate_medical_certificate(request, id):
    try:
        cert = MedicalCertificate.objects.select_related("candidate").get(id=id)
    except MedicalCertificate.DoesNotExist:
        return Response({"message": "Not Found"}, status=404)

    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = 'inline; filename="medical_certificate.pdf"'

    p = canvas.Canvas(response)
    p.setFont("Helvetica-Bold", 14)
    p.drawString(200, 800, "MEDICAL CERTIFICATE")

    p.setFont("Helvetica", 12)

    # Start writing details from this Y coordinate:
    y = 770
    line_gap = 20  # space between lines

    # Candidate Info
    p.drawString(100, y, f"Candidate Name: {cert.candidate.name}")
    y -= line_gap
    p.drawString(100, y, f"Father Name: {cert.candidate.father_name}")
    y -= line_gap
    p.drawString(100, y, f"Date of Birth: {cert.candidate.dob}")
    y -= line_gap
    p.drawString(100, y, f"Form No: {cert.candidate.id}")  # change if you have form_no field
    y -= (line_gap + 10)

    # Medical Details
    fields = [
        ("Height", cert.height),
        ("Weight", cert.weight),
        ("Chest", cert.chest),
        ("Central Nervous System (CNS)", cert.cns),
        ("Cardiovascular System (CVS)", cert.cvs),
        ("Respiration", cert.respiration),
        ("Gastrointestinal Tract (GIT)", cert.git),
        ("Genitourinary Tract (GAT)", cert.gat),
        ("Blood Pressure (BP)", cert.bp),
        ("Eye Sight", cert.eye_sight),
        ("Color Blind", cert.color_blind),
        ("Satisfactory", cert.satisfactory),
        ("Reason (if not satisfactory)", cert.reason if cert.reason else "N/A"),
    ]

    for label, value in fields:
        p.drawString(100, y, f"{label}: {value}")
        y -= line_gap

        # Move to new page if text reaches bottom
        if y < 100:
            p.showPage()
            p.setFont("Helvetica", 12)
            y = 800

    # Finalize PDF
    p.showPage()
    p.save()

    return response
    
@api_view(['POST'])
@jwt_authentication_required
def getAllApplicationForms(request):
    if(request.method == 'POST'):
        user = request.user
        user_id = request.user_id
        organization_id = 1
        organization = Organization.objects.filter(id=organization_id).first()
        campaign_id = request.data.get('campaign_id')
        campaign = Campaign.objects.filter(id=campaign_id).first()
        application_form = Application_Form.objects.filter(organization = organization,campaign=campaign).annotate(campaign_name=F('campaign__name'),campus_name=F('campaign__campus__name'),form_id=F('campaign__form__id'))
        
        # Apply hierarchical restrictions from query params
        application_form = apply_application_restrictions(application_form, request)
        
        context = {
            'applications': application_form.values()
        }
        # ,campus_name=F('campaign__campus__name'),campaign_type_name=F('campaign__campaign_type__name')
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
    
@api_view(['POST'])
@jwt_authentication_required
def search_application_forms(request):
    search_term = request.data.get('search', '').strip()

    if not search_term:
        return Response({'error': 'Search term is required.'}, status=status.HTTP_400_BAD_REQUEST)

    matching_user_ids = set()

    additional_matches = Additional_User_information.objects.filter(
        Q(phone__icontains=search_term) |
        Q(cnic__icontains=search_term)
    ).values_list('user', flat=True)

    matching_user_ids.update(additional_matches)

    auth_matches = AuthUser.objects.filter(
        Q(email__icontains=search_term) |
        Q(name__icontains=search_term)
    ).values_list('id', flat=True)

    matching_user_ids.update(auth_matches)

    form_matches = Application_Form.objects.filter(
        Q(id__icontains=search_term) |
        Q(name__icontains=search_term) |
        Q(father_name__icontains=search_term) |
        Q(applicant_cnic__icontains=search_term)
    )

    if matching_user_ids:
        form_matches = form_matches | Application_Form.objects.filter(user__in=matching_user_ids)
    # Filter out forms with null campaign_id
    form_matches = form_matches.filter(campaign_id__isnull=False)
    # Ensure distinct results and order by id
    form_matches = form_matches.distinct().order_by('-id')

    # Prefetch related user data to avoid repeated DB hits
    user_ids = list(form_matches.values_list('user', flat=True))
    user_emails = {user.id: user.email for user in AuthUser.objects.filter(id__in=user_ids)}
    user_phones = {info.user: info.phone for info in Additional_User_information.objects.filter(user__in=user_ids)}

    enriched_results = []
    for form in form_matches:
        item = {
            **form.__dict__,
            'email': user_emails.get(form.user),
            'phone': user_phones.get(form.user)
        }
        item.pop('_state', None)  # Remove Django's internal model state
        enriched_results.append(item)

    return Response({'results': enriched_results}, status=status.HTTP_200_OK)

@api_view(['POST'])
@jwt_authentication_required
def getSelectedApplicationForms(request):
    if(request.method == 'POST'):
        user = request.user
        user_id = request.user_id
        organization_id = 1
        organization = Organization.objects.filter(id=organization_id).first()
        campaign_id = request.data.get('campaign_id')
        print("Campaign ID: ", campaign_id)
        campaign = Campaign.objects.filter(id=campaign_id).first()
        application_form = Application_Form.objects.filter(organization=organization,campaign=campaign,is_selected=1).annotate(campaign_name=F('campaign__name'),campus_name=F('campaign__campus__name'),form_id=F('campaign__form__id'))
        
        # Apply hierarchical restrictions from query params
        application_form = apply_application_restrictions(application_form, request)
        
        application_form_list = []
        for app in application_form:
            app_dict = model_to_dict(app)
            student = None
            if app.is_selected == 1:
                selected_app = Selected_Applicants.objects.filter(application_form_id=app.id).first()
                student = Student.objects.filter(application_form_id=app.id).first()
            application_form_list.append({
                **app_dict,
                'is_student': 1 if student else 0,
                'is_cancel': 0 if selected_app and selected_app.is_cancel == False else 1
            })

        print("Application Forms: ", application_form)
        context = {
            'applications': application_form_list
        }
        # ,campus_name=F('campaign__campus__name'),campaign_type_name=F('campaign__campaign_type__name')
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def getInCompletedApplicationForms(request): 
    if(request.method == 'POST'):
        user = request.user
        user_id = request.user_id
        organization_id = 1
        organization = Organization.objects.filter(id=organization_id).first()
        campaign_id = request.data.get('campaign_id')
        campaign = Campaign.objects.filter(id=campaign_id).first()
        application_form = Application_Form.objects.filter(organization = organization,is_completed=0,campaign=campaign).annotate(campaign_name=F('campaign__name'),campaign_type=F('campaign__campaign_type__name'),campus_name=F('campaign__campus__name'),form_id=F('campaign__form__id'))
        
        # Apply hierarchical restrictions from query params
        application_form = apply_application_restrictions(application_form, request)
        
        context = {
            'applications': application_form.values()
        }
        # ,campus_name=F('campaign__campus__name'),campaign_type_name=F('campaign__campaign_type__name')
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
    
@api_view(['POST'])
@jwt_authentication_required
def verifyApplicationForm(request):
    if(request.method == 'POST'):
        application_id = request.data.get('application_id')
        application_form = Application_Form.objects.filter(id=application_id).first()
        if(application_form):
            application_form.is_verified = 1
            application_form.save()
            context = {
                'success': 'Application verified successfully'
            }
        #     send_mail(
        #     'Admission System',
        #     'Thank you for registering to our system. Your email and password are given  Email: '+ email + ' Password: ' + password,
        #     'app.cardify.it@gmail.com',
        #     [email],
        #     fail_silently=False,
        # )
            # Send email to applicant
            user =User.objects.filter(id=application_form.user_id).first()
            email = user.email
            degree = Program.objects.filter(id=application_form.first_preference_id).first()
            subject = 'Application Verified'
            message = 'Your application for ' + degree.program_name + ' has been verified. There is no issue in Attachments we will move further with your application.'
            send_mail(
                subject,
                message,
                'app.cardify.it@gmail.com',
                [email],
                fail_silently=False,
            )
            return Response(context)
        else:
            return Response(context = {
                'error': 'Application not found'
            },status=status.HTTP_404_NOT_FOUND
            )
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
    
@api_view(['POST'])
@jwt_authentication_required
def rejectApplicationForm(request):
    if(request.method == 'POST'):
            application_id = request.data.get('application_id')
            application_form = Application_Form.objects.filter(id=application_id).first()
            application_form.is_verified = 2
            application_form.save()
            context = {
                'success': 'Application rejected successfully'
            }
            # Send email to applicant
            user =User.objects.filter(id=application_form.user_id).first()
            email = user.email
            degree = Program.objects.filter(id=application_form.first_preference_id).first()
            subject = 'Application Rejected'
            message = 'Your application for ' + degree.program_name + ' has been rejected. Please contact us for more information.'
            send_mail(
                subject,
                message,
               'app.cardify.it@gmail.com',
               [email],
                fail_silently=False,
            )
            return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@jwt_authentication_required
def reSubmitApplicationForm(request):
    if(request.method == 'POST'):
            application_id = request.data.get('application_id')
            application_form = Application_Form.objects.filter(id=application_id).first()
            application_form.is_verified = 2
            application_form.is_completed = 0
            application_form.save()
            context = {
                'success': 'Application re-submitted successfully'
            }
            issue_fields = request.data.get('issue_fields')
            for issue_field in issue_fields:
               application_issue = Application_Issue_Fields.objects.create(
                    application_form = application_form,
                    name = issue_field.get('fieldName'),
                    issue = issue_field.get('issue'),
                    mandatory = True,
               )
               application_issue.save()
                
            # Send email to applicant
            user =User.objects.filter(id=application_form.user_id).first()
            email = user.email
            degree = Program.objects.filter(id=application_form.first_preference_id).first()
            subject = 'Request for Application Re-Submitted'
            message = 'Your application for ' + degree.program_name + ' have some issues please re-submit. Please contact us for more information.'
            send_mail(
                subject,
                message,
               'app.cardify.it@gmail.com',
               [email],
                fail_silently=False,
            )
            return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@jwt_authentication_required
def getApplicationIssueFields(request,application_id):
    if(request.method == 'GET'):
        application_form = Application_Form.objects.filter(id=application_id).first()
        issue_fields = Application_Issue_Fields.objects.filter(application_form=application_form)
        context = {
            'issue_fields': issue_fields.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['GET'])
@jwt_authentication_required
def getIssuesByApplication(request,application_id):
    if(request.method == 'GET'):
        application_form = Application_Form.objects.filter(id=application_id).first()
        normal_issues = Application_Normal_Issues.objects.filter(application_form=application_form)
        academic_issues = Application_Academics_Issues.objects.filter(application_form=application_form)
        context = {
            'normal_issues': normal_issues.values(),
            'academic_issues': academic_issues.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@jwt_authentication_required
def getFilteredApplicationFormsByCampaign(request):
    if(request.method == 'POST'):
        user = request.user
        user_id = request.user_id
        organization_id = 1
        organization = Organization.objects.filter(id=organization_id).first()
        campaign_id = request.data.get('campaign_id')
        campaign = Campaign.objects.filter(id=campaign_id).first()
        filter = request.data.get('filter')
        if(filter == 'completed'):   
            application_form = Application_Form.objects.filter(organization = organization,campaign=campaign,is_completed=1,is_verified= 0).annotate(campaign_name=F('campaign__name'))
        elif(filter == 'incompleted'):
            application_form = Application_Form.objects.filter(organization = organization,campaign=campaign,is_completed=0,is_verified=0).annotate(campaign_name=F('campaign__name'))
        elif(filter == 'accepted'):
            application_form = Application_Form.objects.filter(organization = organization,campaign=campaign,is_verified=1,is_completed=1).annotate(campaign_name=F('campaign__name'))
        elif(filter == 'rejected'):
            application_form = Application_Form.objects.filter(organization = organization,campaign=campaign,is_verified=2,is_completed=0).annotate(campaign_name=F('campaign__name'))
        elif(filter =='resubmitted'):
            application_form = Application_Form.objects.filter(organization = organization,campaign=campaign,is_verified=2,is_completed=1).annotate(campaign_name=F('campaign__name'))      
        
        # Apply hierarchical restrictions from query params
        application_form = apply_application_restrictions(application_form, request)
        
        context = {
            'applications': application_form.values()
        }
        # ,campus_name=F('campaign__campus__name'),campaign_type_name=F('campaign__campaign_type__name')
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@jwt_authentication_required
def ValidateAndGetTest(request):
    if(request.method == 'POST'):
        campaign_id = request.data.get('campaign_id')
        degree_preferences = request.data.get('degree_preferences')
        application_id = request.data.get('application_id')
        
        is_test_required = 0
        for degree_preference in degree_preferences:
            degree_campaign = Campaign_Program.objects.filter(id=degree_preference.get('id')).first()
            if(degree_campaign.test_required == 1):
                is_test_required = 1
                break
        if(is_test_required == 1):
            test = Entry_Test.objects.filter(campaign_id=campaign_id).first()
            application_form = Application_Form.objects.filter(id=application_id).annotate(campaign_name=F('campaign__name'),first_preference_name=F('first_preference__program_name'),second_preference_name=F('second_preference__program_name'),third_preference_name=F('third_preference__program_name'))
            if(test):
                context = {
                    'test': test.values(),
                    'is_test_required': is_test_required,
                    'application': application_form.values()
                }
                return Response(context)
            else:
                context = {
                    'error': 'Test not found'
                }
                return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['GET'])
@jwt_authentication_required
def getTestAndApplicationByApplicationId(request, application_id):
    if request.method == 'GET':
        application_form = Application_Form.objects.filter(id=application_id).first()
        if application_form:
            campaign_id = application_form.campaign_id
            campaign = Campaign.objects.filter(id=campaign_id).first()
            first_preference = application_form.first_preference_id
            second_preference = application_form.second_preference_id
            third_preference = application_form.third_preference_id
            is_test_required = 0

            if first_preference:
                degree = Program.objects.filter(id=first_preference).first()
                first_preference = Campaign_Program.objects.filter(degree=degree, campaign=campaign).first()
                if first_preference and first_preference.test_required == 1:
                    is_test_required = 1
            elif second_preference:
                degree = Program.objects.filter(id=second_preference).first()
                second_preference = Campaign_Program.objects.filter(degree=degree, campaign=campaign).first()
                if second_preference and second_preference.test_required == 1:
                    is_test_required = 1
            elif third_preference:
                degree = Program.objects.filter(id=third_preference).first()
                third_preference = Campaign_Program.objects.filter(degree=degree, campaign=campaign).first()
                if third_preference and third_preference.test_required == 1:
                    is_test_required = 1

            if is_test_required == 1:
                test = Entry_Test.objects.filter(id=campaign.entry_test_id).annotate(campaign_name=F('campaign__name'))
                application_form = Application_Form.objects.filter(id=application_id).annotate(
                    campaign_name=F('campaign__name'), first_preference_name=F('first_preference__program_name'),
                    second_preference_name=F('second_preference__program_name'),
                    third_preference_name=F('third_preference__program_name'),campus_name=F('campaign__campus__name'))
                if test:
                    slip_template = Slip_Template.objects.filter(id=test[0].slip_template_id).first()
                    context = {
                        'test': test.values(),
                        'logo': slip_template.logo,
                        'phone': slip_template.phone,
                        'email': slip_template.email,
                        'website': slip_template.website,
                        'description': slip_template.description,
                        'is_test_required': is_test_required,
                        'application': application_form.values()
                    }
                    return Response(context)
                else:
                    context = {
                        'error': 'Test not found'
                    }
                    return Response(context)
            else:
                context = {
                    'error': 'Test not required'
                }
                return Response(context)
        else:
            context = {
                'error': 'Application form not found'
            }
            return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def getFilteredApplicationForms(request):
    if request.method == 'POST':
        # Extract filter parameters from request
        campaign_ids = request.data.get('campaign_ids', [])
        program_ids = request.data.get('program_ids', [])
        quota_ids = request.data.get('quota_ids', [])
        department_ids = request.data.get('department_ids', [])
        campus_ids = request.data.get('campus_ids', [])
        nationality = request.data.get('nationality')
        disability = request.data.get('disability')
        gender = request.data.get('gender')
        application_type = request.data.get('application_type')
        is_complete = request.data.get('is_complete')
        is_paid = request.data.get('is_paid')  # 1 or 0 (optional)

        # Start with all application forms annotated with campaign name
        application_forms = Application_Form.objects.all().annotate(campaign_name=F('campaign__name'))
        
        # Apply hierarchical restrictions from query params
        application_forms = apply_application_restrictions(application_forms, request)

        # Filter by campaign IDs (required filter)
        if campaign_ids:
            application_forms = application_forms.filter(campaign_id__in=campaign_ids)
        else:
            return Response({"error": "At least one campaign_id must be provided"}, status=status.HTTP_400_BAD_REQUEST)

        # Filter by program IDs and quota IDs using ApplicationFormProgram
        if program_ids or quota_ids:
            program_filter = Q()
            if program_ids:
                program_filter &= Q(program_id__in=program_ids)
            if quota_ids:
                program_filter &= Q(quota_id__in=quota_ids)

            matching_app_form_ids = ApplicationFormProgram.objects.filter(
                program_filter
            ).values_list('application_form_id', flat=True)

            application_forms = application_forms.filter(id__in=matching_app_form_ids)

        # Filter by department IDs
        if department_ids:
            matching_program_ids = Program.objects.filter(
                department_id__in=department_ids
            ).values_list('id', flat=True)

            matching_app_form_ids = ApplicationFormProgram.objects.filter(
                program_id__in=matching_program_ids
            ).values_list('application_form_id', flat=True)

            application_forms = application_forms.filter(id__in=matching_app_form_ids)

        # Filter by campus IDs
        if campus_ids:
            matching_faculty_ids = Faculty.objects.filter(
                campus_id__in=campus_ids
            ).values_list('id', flat=True)

            matching_department_ids = Department.objects.filter(
                faculty_id__in=matching_faculty_ids
            ).values_list('id', flat=True)

            matching_program_ids = Program.objects.filter(
                department_id__in=matching_department_ids
            ).values_list('id', flat=True)

            matching_app_form_ids = ApplicationFormProgram.objects.filter(
                program_id__in=matching_program_ids
            ).values_list('application_form_id', flat=True)

            application_forms = application_forms.filter(id__in=matching_app_form_ids)

        # Filter by nationality
        if nationality:
            application_forms = application_forms.filter(nationality=nationality)

        # Filter by disability
        if disability is not None:
            if disability == "yes":
                application_forms = application_forms.exclude(disability__isnull=True).exclude(disability='')
            elif disability == "no":
                application_forms = application_forms.filter(Q(disability__isnull=True) | Q(disability=''))

        # Filter by gender
        if gender:
            application_forms = application_forms.filter(gender=gender)

        # Filter by application type
        if application_type:
            application_forms = application_forms.filter(application_type=application_type)

        # Filter by is_complete
        if is_complete is not None:
            application_forms = application_forms.filter(is_completed=is_complete)

        # Handle is_paid (filter or annotate)
        paid_voucher_exists = AdmissionFeeVoucher.objects.filter(
            application_form_id=OuterRef('id'),
            is_paid=True
        )

        if is_paid is not None:
            if str(is_paid) == '1':
                application_forms = application_forms.filter(Exists(paid_voucher_exists))
            elif str(is_paid) == '0':
                application_forms = application_forms.exclude(Exists(paid_voucher_exists))
        else:
            application_forms = application_forms.annotate(
                paid_status=Case(
                    When(Exists(paid_voucher_exists), then=Value(1)),
                    default=Value(0),
                    output_field=IntegerField()
                )
            )

        # Return filtered results
        context = {
            'applications': list(application_forms.values()),
            'total_count': application_forms.count()
        }
        return Response(context)

    return Response({"error": "Invalid request method"}, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@jwt_authentication_required
def getFilteredTestCandidates(request):
    if request.method == 'POST':
        # Extract filter parameters from request
        campaign_ids = request.data.get('campaign_ids', [])
        test_ids = request.data.get('test_ids', [])
        paid_status = request.data.get('paid_status')  # "1" or "0" (optional)

        # Validate required filters
        if not campaign_ids:
            return Response({"error": "At least one campaign_id must be provided"}, status=status.HTTP_400_BAD_REQUEST)
        
        if not test_ids:
            return Response({"error": "At least one test_id must be provided"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            # Get Entry Tests and their associated programs
            entry_tests = Entry_Test.objects.filter(
                id__in=test_ids,
                campaign_id__in=campaign_ids
            ).prefetch_related('entrytestprograms_set')

            # Extract all program IDs from the selected entry tests
            program_ids = []
            for entry_test in entry_tests:
                test_program_ids = entry_test.entrytestprograms_set.values_list('program_id', flat=True)
                program_ids.extend(test_program_ids)
            
            # Remove duplicates
            program_ids = list(set(program_ids))
            
            if not program_ids:
                return Response({
                    'candidates': [],
                    'total_count': 0,
                    'message': 'No programs found for selected entry tests'
                })

            # Start with application forms that have:
            # 1. Campus Test in ApplicationFormTest
            # 2. Programs that match Entry Test programs
            # 3. Selected campaigns
            application_forms = Application_Form.objects.filter(
                # Must have Campus Test
                applicationformtest__type='Campus Test',
                # Must have programs that match entry test programs
                applicationformprogram__program_id__in=program_ids,
                # Must be in selected campaigns
                campaign_id__in=campaign_ids
            ).distinct().annotate(
                campaign_name=F('campaign__name')
            )
            
            # Apply hierarchical restrictions from query params
            application_forms = apply_application_restrictions(application_forms, request)

            # Handle paid status filter
            paid_voucher_exists = AdmissionFeeVoucher.objects.filter(
                application_form_id=OuterRef('id'),
                is_paid=True
            )

            if paid_status is not None:
                if str(paid_status) == '1':
                    application_forms = application_forms.filter(Exists(paid_voucher_exists))
                elif str(paid_status) == '0':
                    application_forms = application_forms.exclude(Exists(paid_voucher_exists))

            # Annotate with paid status
            application_forms = application_forms.annotate(
                paid_status=Case(
                    When(Exists(paid_voucher_exists), then=Value(1)),
                    default=Value(0),
                    output_field=IntegerField()
                )
            )

            # Get the application forms with their test data
            test_candidates = []
            for app_form in application_forms:
                # Get Campus Test records for this application form
                tests = ApplicationFormTest.objects.filter(
                    application_form=app_form,
                    type='Campus Test'
                )
                
                # Get application programs that match entry test programs
                app_programs = ApplicationFormProgram.objects.filter(
                    application_form=app_form,
                    program_id__in=program_ids
                ).select_related('program')

                # Create a record for each Campus Test
                for test in tests:
                    # Get the programs for this application
                    program_names = [prog.program.name if prog.program else 'N/A' for prog in app_programs]
                    program_names_str = ', '.join(program_names) if program_names else 'N/A'
                    
                    # Find which entry test this application relates to
                    entry_test_info = None
                    for entry_test in entry_tests:
                        entry_test_programs = entry_test.entrytestprograms_set.values_list('program_id', flat=True)
                        app_program_ids = [prog.program_id for prog in app_programs if prog.program_id]
                        
                        # Check if there's overlap between entry test programs and application programs
                        if set(entry_test_programs).intersection(set(app_program_ids)):
                            entry_test_info = entry_test
                            break
                    
                    test_candidate = {
                        'id': app_form.id,
                        'name': app_form.name,
                        'father_name': app_form.father_name,
                        'gender': app_form.gender,
                        'dob': app_form.dob,
                        'religion': app_form.religion,
                        'p_city': app_form.p_city,
                        'p_province': app_form.p_province,
                        'emergency_contact_name': app_form.emergency_contact_name,
                        'emergency_contact_no': app_form.emergency_contact_no,
                        'applicant_cnic': app_form.applicant_cnic,
                        'father_cnic': app_form.father_cnic,
                        'nationality': app_form.nationality,
                        'disability': app_form.disability,
                        'father_occupation': app_form.father_occupation,
                        'father_income': app_form.father_income,
                        'bzu_registration_no': app_form.bzu_registration_no,
                        'current_address': app_form.current_address,
                        'permanent_address': app_form.permanent_address,
                        'tel_no': app_form.tel_no,
                        'father_phone': app_form.father_phone,
                        'applicant_phone': app_form.applicant_phone,
                        'hafiz_quran': app_form.hafiz_quran,
                        'emergency_contact_address': app_form.emergency_contact_address,
                        'need_transport': app_form.need_transport,
                        'campaign_name': app_form.campaign_name,
                        'is_completed': app_form.is_completed,
                        'paid_status': app_form.paid_status,
                        # Test specific fields
                        'test_name': test.type,  # Will be "Campus Test"
                        'roll_number': test.roll_no,
                        'total_marks': test.total_marks,
                        'obtain_marks': test.obtain_marks,
                        'test_date': test.test_date,
                        'test_id': test.id,
                        # Entry test and program information
                        'entry_test_id': entry_test_info.id if entry_test_info else None,
                        'entry_test_title': entry_test_info.title if entry_test_info else 'N/A',
                        'entry_test_date': entry_test_info.date if entry_test_info else 'N/A',
                        'entry_test_location': entry_test_info.location if entry_test_info else 'N/A',
                        'programs': program_names_str,
                    }
                    test_candidates.append(test_candidate)

            # Sort by application form id and test name for consistency
            test_candidates.sort(key=lambda x: (x['id'], x['test_name']))

            # Return filtered results
            context = {
                'candidates': test_candidates,
                'total_count': len(test_candidates),
                'entry_tests_count': len(entry_tests),
                'programs_count': len(program_ids)
            }
            return Response(context)

        except Exception as e:
            return Response(
                {"error": f"An error occurred while processing the request: {str(e)}"}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    return Response({"error": "Invalid request method"}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

@api_view(['POST'])
# @jwt_authentication_required
def getApplicationsForTestEntry(request):
    if request.method == 'POST':
        campaign_id = request.data.get('campaign_id')
        print('Campaign: ', campaign_id)
        program_id = request.data.get('degree_id')
        print('Program: ',program_id)
        quota_id = request.data.get('quota_id')
        application_forms = Application_Form.objects.all().annotate(campaign_name=F('campaign__name'))

        if campaign_id:
            application_forms = application_forms.filter(campaign_id=campaign_id)

        if program_id:
            criteria_queryset = CampaingProgramCriteria.objects.filter(
                campaign_id=campaign_id,
                program_id=program_id,
            )
            print('Query Set: ', criteria_queryset)

            # ✅ Check if Campus Test is required
            has_university_test = criteria_queryset.filter(test_name__regex=r"'\s*Campus Test\s*'").exists()

            if not has_university_test:
                return Response(
                    {"message": "There is no Campus Test required for this program"},
                    status=status.HTTP_200_OK
                )
            # Subquery to check existence of Campus Test in ApplicationFormTest
            university_test_exists = ApplicationFormTest.objects.filter(
                application_form_id=OuterRef('id'),
                type='Campus Test'
            )
            # Proceed only if Campus Test exists
            application_forms = application_forms.filter(
                id__in=ApplicationFormProgram.objects.filter(
                    program_id=program_id
                ).values_list('application_form_id', flat=True)
            ).annotate(
                test_required=Subquery(
                    criteria_queryset.values('test_required')[:1]
                ),
                test_name=Value('Campus Test', output_field=CharField()),
                test_marks=Subquery(
                    ApplicationFormTest.objects.filter(
                        application_form_id=OuterRef('id'),
                        type='Campus Test'
                    ).values('obtain_marks')[:1]
                ),
                total_marks=Subquery(
                    ApplicationFormTest.objects.filter(
                        application_form_id=OuterRef('id'),
                        type='Campus Test'
                    ).values('total_marks')[:1]
                ),
                entry_test_marks=Subquery(
                    EntryTestResult.objects.filter(
                        application_form_id=OuterRef('id'),
                        campaign_id=campaign_id,
                        program_id=program_id,
                    ).values('obtain_marks')[:1]
                )
            ).filter(Exists(university_test_exists)).order_by('id')

        context = {
            'applications': list(application_forms.values())
        }
        return Response(context)

    return Response(status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@jwt_authentication_required
def getApplicationbyCampainAndDepartment(request):
    if request.method == 'POST':
        campaign_id = request.data.get('campaign_id')
        department_id = request.data.get('department_id')

        # Get the department
        department = Department.objects.filter(id=department_id).first()
        if not department:
            return Response({'error': 'Department not found'}, status=status.HTTP_404_NOT_FOUND)

        # Get all programs under the department
        programs = Program.objects.filter(department=department)

        # Fetch all application form IDs for the specified campaign ID
        application_forms_ids = ApplicationFormProgram.objects.filter(
            program_id__in=programs.values_list('id', flat=True)
        ).values_list('application_form_id', flat=True)

        # Annotate application forms with campaign name and program name
        application_forms = Application_Form.objects.filter(
            campaign_id=campaign_id,
            id__in=application_forms_ids
        ).annotate(
            campaign_name=F('campaign__name'),
            program_name=Subquery(
                Program.objects.filter(
                    id=OuterRef('applicationformprogram__program_id')
                ).values('name')[:1]
            ),
            quota_name=Subquery(
                ApplicationFormProgram.objects.filter(
                    application_form_id=OuterRef('id')
                ).values('quota__name')[:1]
            )
        ).distinct('id')

        # Include all fields dynamically
        context = {
            'applications': application_forms.values()  # Returns all fields including annotations
        }
        return Response(context)

    return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@jwt_authentication_required
def testResultUpload(request):
    if request.method == 'POST':
        results = request.data.get('results')
        campaign_id = request.data.get('campaign_id')
        entry_test_id = request.data.get('entry_test_id')

        # Get all programs associated with the entry test
        entry_test_programs = EntryTestPrograms.objects.filter(entry_test_id=entry_test_id)

        if not entry_test_programs.exists():
            return Response({
                'error': 'No programs found for the selected entry test'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                # Process each result
                for result in results:
                    application_id = result.get('application_id')
                    obtained_marks = result.get('obtained_test_marks')

                    if application_id:
                        application_form = Application_Form.objects.filter(id=application_id).first()
                        if application_form:
                            # Save result for each program associated with the entry test
                            for entry_test_program in entry_test_programs:
                                program_id = entry_test_program.program_id

                                # Check if entry test result already exists
                                entry_test_result = EntryTestResult.objects.filter(
                                    application_form_id=application_id,
                                    program_id=program_id,
                                    campaign_id=campaign_id
                                ).first()

                                if entry_test_result:
                                    # Update existing result
                                    entry_test_result.obtain_marks = obtained_marks
                                    entry_test_result.save()
                                else:
                                    # Create new result
                                    EntryTestResult.objects.create(
                                        campaign_id=campaign_id,
                                        application_form_id=application_id,
                                        program_id=program_id,
                                        obtain_marks=obtained_marks
                                    )

        except Exception as e:
            return Response({
                'error': f'Transaction failed: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        return Response({
            'success': 'Test results uploaded successfully for all associated programs'
        })

    return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@jwt_authentication_required
@transaction.atomic
def editTestResult(request):
    if request.method == 'POST':
        application_id = request.data.get('application_id')
        program_id = request.data.get('program_id')
        new_score = request.data.get('obtained_test_score')

        user = request.user
        user_id = request.user_id
        # email = user[0].get('email')

        application_form = Application_Form.objects.filter(id=application_id).first()
        if not application_form:
            return Response({'error': 'Application not found'}, status=status.HTTP_404_NOT_FOUND)

        campaign_id = application_form.campaign_id

        # Update or create EntryTestResult
        entry_test_result = EntryTestResult.objects.filter(
            application_form_id=application_id,
            program_id=program_id,
            campaign_id=campaign_id
        ).first()

        old_score = None
        if entry_test_result:
            old_score = entry_test_result.obtain_marks
            entry_test_result.obtain_marks = new_score
            entry_test_result.save()
        else:
            EntryTestResult.objects.create(
                campaign_id=campaign_id,
                application_form_id=application_id,
                program_id=program_id,
                obtain_marks=new_score
            )

        # Get all merit lists for this program and campaign
        merit_lists = MeritLists.objects.filter(
            campaign_id=campaign_id,
            program_id=program_id
        )

        deleted_count = 0
        for merit_list in merit_lists:
            deleted, _ = MeritListApplication.objects.filter(
                merit_list=merit_list,
                application_form=application_form
            ).delete()
            deleted_count += deleted

        # Log the change if score was updated
        if old_score is not None and str(old_score) != str(new_score):
            ApplicationLogs.objects.create(
                application_form=application_form,
                user_id=user_id,
                # email=email,
                message="Test Result Correction",
                previous_data={'program_id': program_id, 'obtain_marks': old_score},
                new_data={'program_id': program_id, 'obtain_marks': new_score}
            )

        return Response({
            'success': 'Test results updated successfully',
            'merit_entries_removed': deleted_count
        })

    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def editInterviewResult(request):
    if(request.method == 'POST'):
        application_id = request.data.get('application_id')
        application_form = Application_Form.objects.filter(id=application_id).first()
        if(application_form):
            application_form.obtained_interview_score = request.data.get('obtained_interview_marks')
            application_form.save()
            context = {
                'success': 'Interview results updated successfully'
            }
            return Response(context)
        else:
            return Response(context = {
                'error': 'Application not found'
            },status=status.HTTP_404_NOT_FOUND
            )
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def editTestMarks(request):
    if(request.method == 'POST'):
        application_id = request.data.get('application_id')
        test_marks = request.data.get('test_marks')
        application_form = Application_Form.objects.filter(id=application_id).first()
        if(application_form):
            application_form.obtained_test_score = test_marks
            application_form.save()
            context = {
                'success': 'Test marks updated successfully'
            }
            return Response(context)
        else:
            return Response(context = {
                'error': 'Application not found'
            },status=status.HTTP_404_NOT_FOUND
            )
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
            
@api_view(['POST'])
@jwt_authentication_required
def uploadSelectedApplications(request):
    if(request.method == 'POST'):
        user = request.user
        organization_id = 1
        organization = Organization.objects.filter(id=organization_id).first()
        selection_list = request.data.get('selection_list')
        campaign_id = request.data.get('campaign_id')
        campaign = Campaign.objects.filter(id=campaign_id).first()
        campus_id = request.data.get('campus_id')
        campus = Campus.objects.filter(id=campus_id).first()
        department_id = request.data.get('department_id')
        department = Department.objects.filter(id=department_id).first()
        voucher_due_date = request.data.get('voucher_due_date')
        preffered_class_timing = request.data.get('preffered_class_timing')
        admission_category = request.data.get('admission_category')
        admission_sub_category = request.data.get('admission_sub_category')
        selection_remarks = request.data.get('selection_remarks')
        additional_remarks = request.data.get('additional_remarks')
        degree_id = request.data.get('degree_id')
        degree = Program.objects.filter(id=degree_id).first()
        for selection in selection_list:
            if(selection.get('applicant_id') != ''):
                application_form = Application_Form.objects.filter(id=selection.get('applicant_id')).first()
                if(application_form):
                    application_form.is_selected = 1
                    application_form.save()
                    selected_applicant = Selected_Applicants.objects.filter(application_form=application_form).first()
                    if(selected_applicant):
                        selected_applicant.campaign = campaign
                        selected_applicant.campus = campus
                        selected_applicant.department = department
                        selected_applicant.degree = degree
                        selected_applicant.organization = organization
                        selected_applicant.merit_no = selection.get('merit_no')
                        selected_applicant.voucher_due_date = voucher_due_date
                        selected_applicant.preffered_class_timing = preffered_class_timing
                        selected_applicant.admission_category = admission_category
                        selected_applicant.admission_sub_category = admission_sub_category
                        selected_applicant.selection_remarks = selection_remarks
                        selected_applicant.additional_remarks = additional_remarks
                        selected_applicant.save()
                    else:
                        selected_applicants= Selected_Applicants.objects.create(application_form=application_form,campaign=campaign,campus=campus,department=department,degree=degree,organization=organization,merit_no=selection.get('merit_no'),voucher_due_date=voucher_due_date,preffered_class_timing=preffered_class_timing,admission_category=admission_category,admission_sub_category=admission_sub_category,selection_remarks=selection_remarks,additional_remarks=additional_remarks)
                        KafkaOutbox.objects.create(topic="admission.selected_applicant.created",key=str(selected_applicant.id),payload=convert_model_dict_to_json_serializable({"selected_applicant": model_to_dict(selected_applicant)}))
                        selected_applicants.save()
                    
        context = {
            'success': 'Applicants selected successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def getAdmissionTypes(request):
    if(request.method == 'GET'):
        admission_types = Admission_Type.objects.all()
        context = {
            'admission_types': admission_types.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def getCategoriesbyType(request,admission_type_id):
    if(request.method == 'GET'):
        admission_type = Admission_Type.objects.filter(id=admission_type_id).first()
        categories = Admission_Type_Category.objects.filter(admission_type=admission_type).annotate(admission_type_name=F('admission_type__name'),admission_category_name=F('admission_category__name'))
        context = {
            'categories': categories.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def getSubCategoriesbyCategory(request,admission_category_id):
    if(request.method == 'GET'):
        admission_category = Admission_Category.objects.filter(id=admission_category_id).first()
        sub_categories = Admission_SubCategory.objects.filter(admission_category=admission_category).annotate(category_name=F('admission_category__name'))
        context = {
            'sub_categories': sub_categories.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def generate_merit_list(request):

    print("[generate_merit_list] START")
    print(f"[generate_merit_list] method={request.method}, data={request.data}")

    if request.method != 'POST':
        print("[generate_merit_list] STOP: request method is not POST")
        return Response(status=status.HTTP_400_BAD_REQUEST)

    campaign_id = request.data.get('campaign_id')
    program_ids = request.data.get('program_ids')
    program_criteria_id = request.data.get('program_criteria_id')
    quota_id = request.data.get('quota_id')
    template_id = request.data.get('template_id')
    multiplier = int(request.data.get('multiplier'))
    want_to_include = request.data.get('want_to_include','both')

    print(
        "[generate_merit_list] inputs: "
        f"campaign_id={campaign_id}, program_ids={program_ids}, "
        f"program_criteria_id={program_criteria_id}, quota_id={quota_id}, "
        f"template_id={template_id}, multiplier={multiplier}, "
        f"want_to_include={want_to_include}"
    )

    OPEN_MERIT_NAME = "Open Merit"

    merit_list_template = MeritListTemplate.objects.filter(id=template_id).first()

    criteria = CampaingProgramCriteria.objects.filter(
        campaign_id=campaign_id,
        program_id=program_criteria_id,
        quota_id=quota_id
    ).first()

    quota = Quota.objects.filter(id=quota_id).first()
    campaign = Campaign.objects.filter(id=campaign_id).first()

    print(f"[generate_merit_list] criteria={criteria}")
    print(f"[generate_merit_list] quota={quota} name={getattr(quota, 'name', None)!r}")
    print(f"[generate_merit_list] campaign={campaign}")

    if not criteria or not quota or not campaign:
        print("[generate_merit_list] STOP: criteria, quota, or campaign was not found")
        return Response({"error": "Required data not found"})

    # ---------------- SELF FINANCE ----------------

    is_self_finance = quota.name in [
        "Self Finance",
        "Nominee from Pharmaceutical Industry / Live stock, Poultry and Vety Pharmaceutical"
    ]

    campaign_end = to_karachi_timezone(campaign.end_date)

    print(f"[generate_merit_list] is_self_finance={is_self_finance}")
    print(f"[generate_merit_list] campaign_end={campaign_end}")

    # ---------------- APPLICATION FILTER ----------------

    if want_to_include == 'both':
        applications = Application_Form.objects.filter(
            campaign_id=campaign_id,
            applicationformprogram__program_id__in=program_ids,
            applicationformprogram__quota_id=quota_id
        ).exclude(
            id__in=[
                merit.application_form_id
                for merit in MeritListApplication.objects.filter(
                    program_id__in=program_ids,
                    quota_id=quota_id
                )
            ]
        ).distinct()
    else:
        applications = Application_Form.objects.filter(
            campaign_id=campaign_id,
            applicationformprogram__program_id=program_criteria_id,
            applicationformprogram__quota_id=quota_id
        ).exclude(
            id__in=[
                merit.application_form_id
                for merit in MeritListApplication.objects.filter(
                    program_id=program_criteria_id,
                    quota_id=quota_id
                )
            ]
        ).distinct()

    print(f"[generate_merit_list] applications found={applications.count()}")

    if not applications:
        print("[generate_merit_list] STOP: no applications found")
        return Response({"error": "No applications found for the given criteria"})

    # ---------------- DRAFT DATE PARSER ----------------

    def parse_draft_date_to_karachi(date_input):
        karachi_tz = pytz.timezone('Asia/Karachi')

        if isinstance(date_input, datetime):
            return karachi_tz.localize(date_input) if date_input.tzinfo is None else date_input.astimezone(karachi_tz)

        if not isinstance(date_input, str):
            raise ValueError(f"Unsupported draft date type: {type(date_input).__name__}")

        date_input = date_input.strip()
        if not date_input:
            raise ValueError("Draft date is empty")

        try:
            parsed_date = datetime.fromisoformat(date_input.replace('Z', '+00:00'))
        except ValueError:
            parsed_date = None
            for date_format in (
                '%Y-%m-%d %H:%M:%S',
                '%Y-%m-%d %H:%M:%S.%f',
                '%Y-%m-%d',
                '%d/%m/%Y %H:%M:%S',
                '%d/%m/%Y',
                '%m/%d/%Y %H:%M:%S',
                '%m/%d/%Y',
            ):
                try:
                    parsed_date = datetime.strptime(date_input, date_format)
                    break
                except ValueError:
                    continue

            if parsed_date is None:
                raise ValueError(f"Unable to parse draft date: {date_input!r}")

        return karachi_tz.localize(parsed_date) if parsed_date.tzinfo is None else parsed_date.astimezone(karachi_tz)

    # ---------------- SELF FINANCE FILTER ----------------

    merit_list = []
    on_time_apps = []
    late_apps = []

    for app in applications:

        print(f"[generate_merit_list] app={app.id} name={app.name!r}: evaluating")

        if is_self_finance:

            draft = ApplicationDrafts.objects.filter(
                application_form_id=app.id,
                is_cancel=False
            ).first()

            draft_structure = AdmissionDraftStructure.objects.filter(
                campaign_id=campaign_id,
                program_id=program_criteria_id
            ).first()

            print(
                f"[generate_merit_list] app={app.id}: "
                f"draft={draft}, draft_date={getattr(draft, 'draft_date', None)!r}, "
                f"draft_amount={getattr(draft, 'amount', None)!r}, "
                f"draft_structure={draft_structure}, "
                f"required_fee={getattr(draft_structure, 'total_fee', None)!r}"
            )

            if not draft:
                print(f"[generate_merit_list] app={app.id}: SKIP, no active draft")
                continue
            if not draft_structure:
                print(f"[generate_merit_list] app={app.id}: SKIP, no draft structure")
                continue
            if draft.amount < draft_structure.total_fee:
                print(
                    f"[generate_merit_list] app={app.id}: SKIP, "
                    f"amount {draft.amount} < required fee {draft_structure.total_fee}"
                )
                continue

            try:
                draft_dt = parse_draft_date_to_karachi(draft.draft_date)
                print(f"[generate_merit_list] app={app.id}: parsed draft_dt={draft_dt}")
                if draft_dt <= campaign_end:
                    on_time_apps.append(app)
                    print(f"[generate_merit_list] app={app.id}: INCLUDED in on-time apps")
                else:
                    late_apps.append(app)
                    print(f"[generate_merit_list] app={app.id}: INCLUDED in late apps")
            except Exception as error:
                print(
                    f"[generate_merit_list] app={app.id}: SKIP, "
                    f"draft date parsing failed: {error}"
                )
                continue

        else:
            on_time_apps.append(app)
            print(f"[generate_merit_list] app={app.id}: INCLUDED, non-self-finance quota")

    selected_apps = on_time_apps if on_time_apps else late_apps

    print(
        f"[generate_merit_list] app filtering complete: "
        f"on_time={len(on_time_apps)}, late={len(late_apps)}, "
        f"selected={len(selected_apps)}"
    )

    # ---------------- SCORE CALCULATION ----------------

    for app in selected_apps:

        academics = Application_Form_Academics.objects.filter(application_form=app)

        matric_score = inter_score = bsc_score = bs_score = ma_score = mphil_score = phd_score = 0.0

        for academic in academics:
            try:
                obtain_marks = float(academic.obtain_marks)
                total_marks = float(academic.total_marks)

                if app.hafiz_quran == 'True':
                    hafiz_apply_on = merit_list_template.hafiz_apply_on
                    hafiz_marks = float(merit_list_template.hafiz_marks or 0)
                    if academic.type == hafiz_apply_on:
                        obtain_marks += hafiz_marks

                percentage = obtain_marks / total_marks if total_marks else 0
            except:
                percentage = 0

            if academic.type == "matric":
                matric_score = percentage * float(criteria.matric_weights or 0)
            elif academic.type == "inter":
                inter_score = percentage * float(criteria.inter_weights or 0)
            elif academic.type == "bsc":
                bsc_score = percentage * float(criteria.bsc_weights or 0)
            elif academic.type == "bs":
                bs_score = percentage * float(criteria.bs_weights or 0)
            elif academic.type == "ma":
                ma_score = percentage * float(criteria.ma_weights or 0)
            elif academic.type == "mphil":
                mphil_score = percentage * float(criteria.mphil_weights or 0)
            elif academic.type == "phd":
                phd_score = percentage * float(criteria.phd_weights or 0)

        academic_score = sum([
            matric_score, inter_score, bsc_score,
            bs_score, ma_score, mphil_score, phd_score
        ])

        test_score = 0
        selected_test_name = None
        selected_test_total_marks = 0
        selected_test_obtain_marks = 0

        # -------- test logic unchanged --------
        if criteria.test_required == "yes":
            test_names = criteria.test_name
            if isinstance(test_names, str):
                try:
                    test_names = ast.literal_eval(test_names)
                except:
                    test_names = [test_names]

            best_score = 0

            for test_type in test_names:

                if test_type == "Campus Test":
                    entry = EntryTestResult.objects.filter(
                        campaign_id=campaign_id,
                        application_form_id=app.id,
                        program_id=program_criteria_id
                    ).first()

                    if entry:
                        score = (float(entry.obtain_marks)/100) * float(criteria.test_weights)
                        if score > best_score:
                            best_score = score
                            selected_test_name = test_type
                            selected_test_total_marks = 100
                            selected_test_obtain_marks = entry.obtain_marks

            test_score = best_score

        total_score = academic_score + test_score

        print(
            f"[generate_merit_list] app={app.id}: "
            f"academic_score={academic_score}, test_score={test_score}, "
            f"total_score={total_score}"
        )

        merit_list.append({
            "application_form_id": app.id,
            "name": app.name,
            "father_name": app.father_name,
            "cnic": app.applicant_cnic,
            "aggregate": total_score,
        })

    merit_list = sorted(merit_list, key=lambda x: x["aggregate"], reverse=True)

    # ---------------- SEAT CALC ----------------

    paid_count = AdmissionFeeVoucher.objects.filter(
        campaign_id=campaign_id,
        program_id=program_criteria_id,
        quota_id=quota_id,
        is_paid=1,
        is_cancel=False
    ).distinct('selected_applicant_id').count()

    reserved_seats = paid_count
    available_seats = max(0, criteria.seats - reserved_seats)
    available_seats = int(available_seats * multiplier)

    print(
        f"[generate_merit_list] seats: criteria_seats={criteria.seats}, "
        f"reserved={reserved_seats}, multiplier={multiplier}, "
        f"available={available_seats}, merit_candidates={len(merit_list)}"
    )

    selected_merit = merit_list[:available_seats]
    filled_now = len(selected_merit)
    vacant_seats = max(0, available_seats - filled_now)

    # ---------------- 🔥 AUTO SHIFT TO OPEN MERIT ----------------

    shifted_from_other = 0

    if quota.name == OPEN_MERIT_NAME:

        others = CampaingProgramCriteria.objects.filter(
            campaign_id=campaign_id,
            program_id=program_criteria_id
        ).exclude(quota__name=OPEN_MERIT_NAME)

        for oc in others:
            paid = AdmissionFeeVoucher.objects.filter(
                campaign_id=campaign_id,
                program_id=program_criteria_id,
                quota_id=oc.quota_id,
                is_paid=1,
                is_cancel=False
            ).count()

            shifted_from_other += max(0, oc.seats - paid)

        if shifted_from_other > 0:
            extra = merit_list[available_seats: available_seats + shifted_from_other]
            selected_merit.extend(extra)

    print(
        f"[generate_merit_list] RESULT: selected={len(selected_merit)}, "
        f"filled_now={filled_now}, vacant_seats={vacant_seats}, "
        f"shifted_from_other={shifted_from_other}"
    )
    print("[generate_merit_list] END")

    # ---------------- RESPONSE ----------------

    return Response({
        "merit_list": selected_merit,
        "quota": quota.name,
        "quota_seats": criteria.seats,
        "reserved_seats": reserved_seats,
        "available_seats": available_seats,
        "filled_now": filled_now,
        "vacant_seats": vacant_seats,
        "shifted_to_open_merit": shifted_from_other
    })

@api_view(['POST'])
@jwt_authentication_required
def generate_waiting_list(request):
    if request.method != 'POST':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    campaign_id = request.data.get('campaign_id')
    program_ids = request.data.get('program_ids')
    merit_list_type = request.data.get('merit_list_type')  # Optional
    program_criteria_id = request.data.get('program_criteria_id')
    quota_id = request.data.get('quota_id')
    template_id = request.data.get('template_id')

    merit_list_template = MeritListTemplate.objects.filter(id=template_id).first()
    criteria = CampaingProgramCriteria.objects.filter(
        campaign_id=campaign_id,
        program_id=program_criteria_id,
        quota_id=quota_id
    ).first()
    quota = Quota.objects.filter(id=quota_id).first()
    campaign = Campaign.objects.filter(id=campaign_id).first()

    if not criteria or not quota or not campaign:
        return Response({"error": "Required data not found"})

    
    is_self_finance = quota.name in ["Self Finance", "Nominee from Pharmaceutical Industry / Live stock, Poultry and Vety Pharmaceutical"]
    campaign_end = to_karachi_timezone(campaign.end_date)

    applications = Application_Form.objects.filter(
        campaign_id=campaign_id,
        applicationformprogram__program_id__in=program_ids,
        applicationformprogram__quota_id=quota_id
    ).exclude(
        id__in=[
            merit.application_form_id
            for merit in MeritListApplication.objects.filter(
                application_form_id__in=Application_Form.objects.values_list('id', flat=True),
                program_id__in=program_ids,
                quota_id=quota_id
            )
        ]
    ).distinct()

    if not applications:
        return Response({"error": "No applications found for the given criteria"})

    def parse_draft_date_to_karachi(date_input):
        """
        Parse draft date and convert to Karachi timezone
        """
        karachi_tz = pytz.timezone('Asia/Karachi')
        
        try:
            # If date_input is already a datetime object
            if isinstance(date_input, datetime):
                if date_input.tzinfo is None:
                    # Naive datetime - localize to Karachi timezone
                    return karachi_tz.localize(date_input)
                else:
                    # Already timezone-aware - convert to Karachi timezone
                    return date_input.astimezone(karachi_tz)
            
            # If date_input is a string, try common formats
            elif isinstance(date_input, str):
                # Common datetime formats - adjust these based on your actual format
                formats = [
                    '%Y-%m-%d %H:%M:%S',
                    '%Y-%m-%d %H:%M:%S.%f',
                    '%Y-%m-%d',
                    '%d/%m/%Y %H:%M:%S',
                    '%d/%m/%Y',
                    '%m/%d/%Y %H:%M:%S',
                    '%m/%d/%Y'
                ]
                
                for fmt in formats:
                    try:
                        naive_dt = datetime.strptime(date_input, fmt)
                        return karachi_tz.localize(naive_dt)
                    except ValueError:
                        continue
                
                # If no format matches, raise an error
                raise ValueError(f"Unable to parse date string: {date_input}")
            
            else:
                raise ValueError(f"Unsupported date type: {type(date_input)}")
                
        except Exception as e:
            raise ValueError(f"Error parsing date {date_input}: {str(e)}")

    merit_list = []
    on_time_apps = []
    late_apps = []

    for app in applications:
        if is_self_finance:
            draft = ApplicationDrafts.objects.filter(application_form_id=app.id,is_cancel=False).first()
            draft_structure = AdmissionDraftStructure.objects.filter(
                campaign_id=campaign_id,
                program_id=program_criteria_id
            ).first()

            if not draft or not draft_structure or draft.amount < draft_structure.total_fee:
                continue

            try:
                draft_dt = parse_draft_date_to_karachi(draft.draft_date)
                # Now draft_dt is a timezone-aware datetime in Asia/Karachi tz
                if draft_dt <= campaign_end:
                    on_time_apps.append(app)
                else:
                    late_apps.append(app)
            except Exception as e:
                print(f"Error parsing draft date for application {app.id}: {e}")
                continue

        else:
            on_time_apps.append(app)

    selected_apps = on_time_apps if on_time_apps else late_apps

    for app in selected_apps:
        academics = Application_Form_Academics.objects.filter(application_form=app)
        matric_score = inter_score = bsc_score = bs_score = ma_score = mphil_score = phd_score = 0.0

        for academic in academics:
            try:
                obtain_marks = float(academic.obtain_marks)
                total_marks = float(academic.total_marks)

                if app.hafiz_quran == 'True':
                    hafiz_apply_on = merit_list_template.hafiz_apply_on
                    hafiz_marks = float(merit_list_template.hafiz_marks or 0)

                    if academic.type == hafiz_apply_on:
                        obtain_marks += hafiz_marks
                    elif hafiz_apply_on == "bs" and academic.type in ["bsc", "bs"]:
                        obtain_marks += hafiz_marks
                    elif hafiz_apply_on == "mphil" and academic.type in ["ma", "mphil"]:
                        obtain_marks += hafiz_marks

                percentage = obtain_marks / total_marks if total_marks > 0 else 0.0

            except (ZeroDivisionError, ValueError):
                percentage = 0.0

            if academic.type == "matric" and criteria.matric_weights:
                matric_score = percentage * float(criteria.matric_weights)
            elif academic.type == "inter" and criteria.inter_weights:
                inter_score = percentage * float(criteria.inter_weights)
            elif academic.type == "bsc" and criteria.bsc_weights:
                bsc_score = percentage * float(criteria.bsc_weights)
            elif academic.type == "bs" and criteria.bs_weights:
                bs_score = percentage * float(criteria.bs_weights)
            elif academic.type == "ma" and criteria.ma_weights:
                ma_score = percentage * float(criteria.ma_weights)
            elif academic.type == "mphil" and criteria.mphil_weights:
                mphil_score = percentage * float(criteria.mphil_weights)
            elif academic.type == "phd" and criteria.phd_weights:
                phd_score = percentage * float(criteria.phd_weights)

        academic_score = sum([
            matric_score, inter_score, bsc_score, bs_score,
            ma_score, mphil_score, phd_score
        ])

        test_score = 0.0
        selected_test_name = None
        selected_test_total_marks = 0.0
        selected_test_obtain_marks = 0.0

        if criteria.test_required == "yes":
            test_scores = []
            test_info_list = []

            test_names = criteria.test_name
            if isinstance(test_names, str):
                try:
                    test_names = ast.literal_eval(test_names)
                except:
                    test_names = [test_names]

            for test_type in test_names:
                current_score = 0.0
                current_total_marks = 0.0
                current_obtain_marks = 0.0

                if test_type == "Campus Test":
                    entry_test_result = EntryTestResult.objects.filter(
                        campaign_id=campaign_id,
                        application_form_id=app.id,
                        program_id=program_criteria_id
                    ).first()

                    if entry_test_result:
                        current_score = (
                            float(entry_test_result.obtain_marks) / 100.0
                        ) * float(criteria.test_weights)
                        current_total_marks = 100.0
                        current_obtain_marks = float(entry_test_result.obtain_marks)

                else:
                    test = ApplicationFormTest.objects.filter(
                        application_form=app,
                        type=test_type
                    ).first()

                    if test and safe_float(test.total_marks) > 0:
                        current_score = (
                            safe_float(test.obtain_marks) / safe_float(test.total_marks)
                        ) * float(criteria.test_weights)
                        current_total_marks = safe_float(test.total_marks)
                        current_obtain_marks = safe_float(test.obtain_marks)

                test_scores.append(current_score)
                test_info_list.append((test_type, current_total_marks, current_obtain_marks))

            if test_scores:
                max_index = test_scores.index(max(test_scores))
                test_score = test_scores[max_index]
                selected_test_name, selected_test_total_marks, selected_test_obtain_marks = test_info_list[max_index]

        total_score = academic_score + test_score

        # General Test Check
        program_entry_tests = EntryTestPrograms.objects.filter(program_id=program_criteria_id)
        is_general_test_required = False
        passed_general_test = True

        for pet in program_entry_tests:
            entry_test = pet.entry_test
            if entry_test and entry_test.type == "General":
                is_general_test_required = True

                general_test_result = EntryTestResult.objects.filter(
                    campaign_id=campaign_id,
                    application_form_id=app.id,
                    program_id=program_criteria_id,
                ).first()

                if general_test_result:
                    try:
                        if float(general_test_result.obtain_marks) < 10:
                            passed_general_test = False
                            break
                    except:
                        passed_general_test = False
                        break
                else:
                    passed_general_test = False
                    break

        if is_general_test_required and not passed_general_test:
            continue

        merit_list.append({
            "application_form_id": app.id,
            "name": app.name,
            "father_name": app.father_name,
            "cnic": app.applicant_cnic,
            "phone": app.applicant_phone,
            "aggregate": total_score,
            "test_score": test_score,
            "matric_score": matric_score,
            "inter_score": inter_score,
            "bsc_score": bsc_score,
            "bs_score": bs_score,
            "ma_score": ma_score,
            "mphil_score": mphil_score,
            "phd_score": phd_score,
            "selected_test_name": selected_test_name,
            "selected_test_total_marks": selected_test_total_marks,
            "selected_test_obtain_marks": selected_test_obtain_marks,
        })

    merit_list = sorted(merit_list, key=lambda x: x["aggregate"], reverse=True)

    return Response({"merit_list": merit_list})
@api_view(['POST'])
@jwt_authentication_required
@transaction.atomic
def addMeritList(request):
    if request.method == 'POST':
        user = request.user
        user_id = request.user_id
        # user_name = user[0].get('name')

        program_ids = request.data.get('program_ids')
        program_criteria_id = request.data.get('program_criteria_id')
        merit_list_type = request.data.get('merit_list_type')
        quota_id = request.data.get('quota_id')
        campaign_id = request.data.get('campaign_id')
        department_id = request.data.get('department_id')
        template_id = request.data.get('template_id')
        name = request.data.get('name')
        last_date = request.data.get('last_date')
        multiplier = request.data.get('multiplier')
        want_to_include = request.data.get('want_to_include', 'both')
        merit_template = MeritListTemplate.objects.filter(id=template_id).first()
        is_approve = 0 if merit_template and merit_template.is_approval_needed else 1

        merit_list_applications = request.data.get('merit_list_applications')
        old_merit_count = MeritLists.objects.filter(
            program_id=program_criteria_id,
            program_ids=str(program_ids),
            quota_id=quota_id,
            campaign_id=campaign_id
        ).count()

        list_number = old_merit_count + 1

        merit_list = MeritLists.objects.create(
            program_id=program_criteria_id,
            program_ids=str(program_ids),
            type=merit_list_type,
            quota_id=quota_id,
            campaign_id=campaign_id,
            department_id=department_id,
            name=name,
            last_date=last_date,
            generated_by=user_id,
            merit_list_template_id=template_id,
            is_approve=is_approve,
            list_number=list_number,
            url_token=uuid.uuid4().hex,
            multiplier=multiplier,
            want_to_include=want_to_include
        )
        KafkaOutbox.objects.create(topic="admission.merit_list.created",key=str(merit_list.id),payload=convert_model_dict_to_json_serializable({"merit_list":model_to_dict(merit_list)}))

        merit_no = 1  # start from 1

        for application in merit_list_applications:
            application_id = application.get('application_form_id')

            # --- Check voucher status ---
            vouchers = AdmissionFeeVoucher.objects.filter(
                application_form_id=application_id,
                voucher_type='admission-application'
            )

            unpaid_vouchers = vouchers.filter(is_paid=0)
            if unpaid_vouchers.exists():
                is_paid = 0
                remaining_amount = unpaid_vouchers.annotate(
                    float_amount=Cast('amount', FloatField())
                ).aggregate(
                    total=Sum('float_amount')
                )['total'] or 0
            else:
                is_paid = 1
                remaining_amount = 0

            merit_list_application = MeritListApplication.objects.create(
                application_form_id=application_id,
                merit_list_id=merit_list.id,
                program_id=program_criteria_id,
                program_ids=str(program_ids),
                quota_id=quota_id,
                merit_no=merit_no,
                first_name=application.get('name'),
                father_name=application.get('father_name'),
                cnic=application.get('cnic'),
                aggregrate=application.get('aggregate'),
                matric_score=application.get('matric_score'),
                inter_score=application.get('inter_score'),
                bsc_score=application.get('bsc_score'),
                bs_score=application.get('bs_score'),
                ma_score=application.get('ma_score'),
                mphil_score=application.get('mphil_score'),
                phd_score=application.get('phd_score'),
                test_score=application.get('test_score'),
                test_name=application.get('selected_test_name'),
                test_total_marks=application.get('selected_test_total_marks'),
                test_obtain_marks=application.get('selected_test_obtain_marks'),
                is_paid=is_paid,
                remaining_amount=str(remaining_amount)
            )
            KafkaOutbox.objects.create(topic="admission.merit_list_application.created",key=str(merit_list_application.id),payload=convert_model_dict_to_json_serializable({"merit_list":model_to_dict(merit_list_application)}))
            merit_no += 1

        return Response({"success": "Merit list added successfully"})
    return Response(status=status.HTTP_400_BAD_REQUEST)
def generate_merit_list_for_program(
    campaign_id,
    program_ids,
    program_criteria_id,
    quota_id,
    template_id,
    multiplier,
    want_to_include
):
    merit_list_template = MeritListTemplate.objects.filter(id=template_id).first()
    criteria = CampaingProgramCriteria.objects.filter(
        campaign_id=campaign_id,
        program_id=program_criteria_id,
        quota_id=quota_id
    ).first()
    quota = Quota.objects.filter(id=quota_id).first()
    campaign = Campaign.objects.filter(id=campaign_id).first()

    if not criteria or not quota or not campaign:
        return {"merit_list": []}

    is_self_finance = quota.name in [
        "Self Finance",
        "Nominee from Pharmaceutical Industry / Live stock, Poultry and Vety Pharmaceutical"
    ]
    campaign_end = to_karachi_timezone(campaign.end_date)

    # --- Applications filter ---
    if want_to_include == 'both':
        applications = Application_Form.objects.filter(
            campaign_id=campaign_id,
            applicationformprogram__program_id__in=program_ids,
            applicationformprogram__quota_id=quota_id
        ).exclude(
            id__in=[
                merit.application_form_id
                for merit in MeritListApplication.objects.filter(
                    program_id__in=program_ids,
                    quota_id=quota_id
                )
            ]
        ).distinct()
    else:
        applications = Application_Form.objects.filter(
            campaign_id=campaign_id,
            applicationformprogram__program_id=program_criteria_id,
            applicationformprogram__quota_id=quota_id
        ).exclude(
            id__in=[
                merit.application_form_id
                for merit in MeritListApplication.objects.filter(
                    program_id=program_criteria_id,
                    quota_id=quota_id
                )
            ]
        ).distinct()

    if not applications:
        return {"merit_list": []}

    # --- Date parser for drafts ---
    def parse_draft_date_to_karachi(date_input):
        karachi_tz = pytz.timezone('Asia/Karachi')
        if isinstance(date_input, datetime):
            return karachi_tz.localize(date_input) if date_input.tzinfo is None else date_input.astimezone(karachi_tz)
        elif isinstance(date_input, str):
            formats = [
                '%Y-%m-%d %H:%M:%S',
                '%Y-%m-%d %H:%M:%S.%f',
                '%Y-%m-%d',
                '%d/%m/%Y %H:%M:%S',
                '%d/%m/%Y',
                '%m/%d/%Y %H:%M:%S',
                '%m/%d/%Y'
            ]
            for fmt in formats:
                try:
                    return karachi_tz.localize(datetime.strptime(date_input, fmt))
                except ValueError:
                    continue
            raise ValueError(f"Unable to parse date string: {date_input}")
        else:
            raise ValueError(f"Unsupported date type: {type(date_input)}")

    merit_list = []
    on_time_apps, late_apps = [], []

    # --- Filter apps for self-finance ---
    for app in applications:
        if is_self_finance:
            draft = ApplicationDrafts.objects.filter(application_form_id=app.id, is_cancel=False).first()
            draft_structure = AdmissionDraftStructure.objects.filter(
                campaign_id=campaign_id,
                program_id=program_criteria_id
            ).first()

            if not draft or not draft_structure or draft.amount < draft_structure.total_fee:
                continue

            try:
                draft_dt = parse_draft_date_to_karachi(draft.draft_date)
                if draft_dt <= campaign_end:
                    on_time_apps.append(app)
                else:
                    late_apps.append(app)
            except Exception:
                continue
        else:
            on_time_apps.append(app)

    selected_apps = on_time_apps if on_time_apps else late_apps

    # --- Score calculation ---
    for app in selected_apps:
        academics = Application_Form_Academics.objects.filter(application_form=app)
        matric_score = inter_score = bsc_score = bs_score = ma_score = mphil_score = phd_score = 0.0

        for academic in academics:
            try:
                obtain_marks = float(academic.obtain_marks)
                total_marks = float(academic.total_marks)

                if app.hafiz_quran == 'True':
                    hafiz_apply_on = merit_list_template.hafiz_apply_on
                    hafiz_marks = float(merit_list_template.hafiz_marks or 0)
                    if academic.type == hafiz_apply_on:
                        obtain_marks += hafiz_marks
                    elif hafiz_apply_on == "bs" and academic.type in ["bsc", "bs"]:
                        obtain_marks += hafiz_marks
                    elif hafiz_apply_on == "mphil" and academic.type in ["ma", "mphil"]:
                        obtain_marks += hafiz_marks

                percentage = obtain_marks / total_marks if total_marks > 0 else 0.0
            except (ZeroDivisionError, ValueError):
                percentage = 0.0

            if academic.type == "matric" and criteria.matric_weights:
                matric_score = percentage * float(criteria.matric_weights)
            elif academic.type == "inter" and criteria.inter_weights:
                inter_score = percentage * float(criteria.inter_weights)
            elif academic.type == "bsc" and criteria.bsc_weights:
                bsc_score = percentage * float(criteria.bsc_weights)
            elif academic.type == "bs" and criteria.bs_weights:
                bs_score = percentage * float(criteria.bs_weights)
            elif academic.type == "ma" and criteria.ma_weights:
                ma_score = percentage * float(criteria.ma_weights)
            elif academic.type == "mphil" and criteria.mphil_weights:
                mphil_score = percentage * float(criteria.mphil_weights)
            elif academic.type == "phd" and criteria.phd_weights:
                phd_score = percentage * float(criteria.phd_weights)

        academic_score = sum([
            matric_score, inter_score, bsc_score, bs_score,
            ma_score, mphil_score, phd_score
        ])

        test_score = 0.0
        selected_test_name = None
        selected_test_total_marks = 0.0
        selected_test_obtain_marks = 0.0

        if criteria.test_required == "yes":
            test_scores, test_info_list = [], []
            test_names = criteria.test_name
            if isinstance(test_names, str):
                try:
                    test_names = ast.literal_eval(test_names)
                except:
                    test_names = [test_names]

            for test_type in test_names:
                current_score = current_total_marks = current_obtain_marks = 0.0

                if test_type == "Campus Test":
                    entry_test_result = EntryTestResult.objects.filter(
                        campaign_id=campaign_id,
                        application_form_id=app.id,
                        program_id=program_criteria_id
                    ).first()
                    if entry_test_result:
                        current_score = (
                            float(entry_test_result.obtain_marks) / 100.0
                        ) * float(criteria.test_weights)
                        current_total_marks = 100.0
                        current_obtain_marks = float(entry_test_result.obtain_marks)
                else:
                    test = ApplicationFormTest.objects.filter(application_form=app, type=test_type).first()
                    if test and safe_float(test.total_marks) > 0:
                        current_score = (
                            safe_float(test.obtain_marks) / safe_float(test.total_marks)
                        ) * float(criteria.test_weights)
                        current_total_marks = safe_float(test.total_marks)
                        current_obtain_marks = safe_float(test.obtain_marks)

                test_scores.append(current_score)
                test_info_list.append((test_type, current_total_marks, current_obtain_marks))

            if test_scores:
                max_index = test_scores.index(max(test_scores))
                test_score = test_scores[max_index]
                selected_test_name, selected_test_total_marks, selected_test_obtain_marks = test_info_list[max_index]

        total_score = academic_score + test_score

        # --- General Test check ---
        program_entry_tests = EntryTestPrograms.objects.filter(program_id=program_criteria_id)
        is_general_test_required, passed_general_test = False, True

        for pet in program_entry_tests:
            entry_test = pet.entry_test
            if entry_test and entry_test.type == "General":
                is_general_test_required = True
                general_test_result = EntryTestResult.objects.filter(
                    campaign_id=campaign_id,
                    application_form_id=app.id,
                    program_id=program_criteria_id,
                ).first()
                if not general_test_result or float(general_test_result.obtain_marks or 0) < 10:
                    passed_general_test = False
                    break

        if is_general_test_required and not passed_general_test:
            continue

        merit_list.append({
            "application_form_id": app.id,
            "name": app.name,
            "father_name": app.father_name,
            "cnic": app.applicant_cnic,
            "aggregate": total_score,
            "test_score": test_score,
            "matric_score": matric_score,
            "inter_score": inter_score,
            "bsc_score": bsc_score,
            "bs_score": bs_score,
            "ma_score": ma_score,
            "mphil_score": mphil_score,
            "phd_score": phd_score,
            "selected_test_name": selected_test_name,
            "selected_test_total_marks": selected_test_total_marks,
            "selected_test_obtain_marks": selected_test_obtain_marks,
        })

    merit_list = sorted(merit_list, key=lambda x: x["aggregate"], reverse=True)

    # --- Seat adjustment ---
    fee_paid_application = AdmissionFeeVoucher.objects.filter(
        campaign_id=campaign_id,
        program_id=program_criteria_id,
        quota_id=quota_id,
        is_paid=1,
        is_cancel=False,
    ).distinct('selected_applicant_id').count()

    reserved_seats = fee_paid_application
    available_seats = criteria.seats - reserved_seats
    available_seats = int(available_seats * multiplier)

    merit_list = merit_list[:available_seats]
    return {"merit_list": merit_list}

@api_view(['POST'])
@jwt_authentication_required
@transaction.atomic
def generateAndSaveMeritLists(request):
    if request.method != 'POST':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    user = request.user
    # user_id = request.user_id
    user_id = request.user_id

    merit_list_requests = request.data.get('merit_list_requests', [])
    if not merit_list_requests:
        return Response({"error": "No merit list requests provided"}, status=400)

    all_merit_lists = []

    for req in merit_list_requests:
        campaign_id = req.get('campaign_id')
        program_ids = req.get('program_ids', [])
        program_name = req.get('program_name', '')
        program_criteria_id = req.get('program_criteria_id')
        quota_id = req.get('quota_id')
        template_id = req.get('template_id')
        multiplier = int(req.get('multiplier', 1))
        want_to_include = req.get('want_to_include', 'both')
        merit_list_type = req.get('merit_list_type', 'normal')
        department_id = req.get('department_id')
        last_date = req.get('last_date')

        merit_template = MeritListTemplate.objects.filter(id=template_id).first()
        is_approve = 0 if merit_template and merit_template.is_approval_needed else 1

        campaign = Campaign.objects.filter(id=campaign_id).first()
        criteria = CampaingProgramCriteria.objects.filter(
            campaign_id=campaign_id,
            program_id=program_criteria_id,
            quota_id=quota_id
        ).first()
        program = Program.objects.filter(id=program_criteria_id).first()
        quota = Quota.objects.filter(id=quota_id).first()
        if not (campaign and criteria and program):
            continue

        # --- Generate merit list for this program ---
        generated_merit = generate_merit_list_for_program(
            campaign_id=campaign_id,
            program_ids=program_ids,
            program_criteria_id=program_criteria_id,
            quota_id=quota_id,
            template_id=template_id,
            multiplier=multiplier,
            want_to_include=want_to_include
        )
        merit_applications = generated_merit.get("merit_list", [])
        if not merit_applications:
            continue

        # --- Find previous merit list count for auto-name ---
        old_merit_count = MeritLists.objects.filter(
            program_id=program_criteria_id,
            quota_id=quota_id,
            campaign_id=campaign_id
        ).count()
        list_number = old_merit_count + 1
        auto_name = f"{program_name} – {quota.name} - Merit List {list_number}"

        # --- Save Merit List ---
        merit_list = MeritLists.objects.create(
            program_id=program_criteria_id,
            program_ids=str(program_ids),
            type=merit_list_type,
            quota_id=quota_id,
            campaign_id=campaign_id,
            department_id=department_id,
            name=auto_name,
            last_date=last_date,
            generated_by=user_id,
            merit_list_template_id=template_id,
            is_approve=is_approve,
            list_number=list_number,
            url_token=uuid.uuid4().hex,
            multiplier=multiplier,
            want_to_include=want_to_include
        )
        KafkaOutbox.objects.create(topic="admission.merit_list.created",key=str(merit_list.id),payload=convert_model_dict_to_json_serializable({"merit_list":model_to_dict(merit_list)}))
        # --- Save applications ---
        merit_no = 1
        for application in merit_applications:
            application_id = application.get('application_form_id')

            vouchers = AdmissionFeeVoucher.objects.filter(
                application_form_id=application_id,
                voucher_type='admission-application'
            )

            unpaid_vouchers = vouchers.filter(is_paid=0)
            if unpaid_vouchers.exists():
                is_paid = 0
                remaining_amount = unpaid_vouchers.annotate(
                    float_amount=Cast('amount', FloatField())
                ).aggregate(total=Sum('float_amount'))['total'] or 0
            else:
                is_paid = 1
                remaining_amount = 0

            merit_list_application = MeritListApplication.objects.create(
                application_form_id=application_id,
                merit_list_id=merit_list.id,
                program_id=program_criteria_id,
                program_ids=str(program_ids),
                quota_id=quota_id,
                merit_no=merit_no,
                first_name=application.get('name'),
                father_name=application.get('father_name'),
                cnic=application.get('cnic'),
                aggregrate=application.get('aggregate'),
                matric_score=application.get('matric_score'),
                inter_score=application.get('inter_score'),
                bsc_score=application.get('bsc_score'),
                bs_score=application.get('bs_score'),
                ma_score=application.get('ma_score'),
                mphil_score=application.get('mphil_score'),
                phd_score=application.get('phd_score'),
                test_score=application.get('test_score'),
                test_name=application.get('selected_test_name'),
                test_total_marks=application.get('selected_test_total_marks'),
                test_obtain_marks=application.get('selected_test_obtain_marks'),
                is_paid=is_paid,
                remaining_amount=str(remaining_amount)
            )
            KafkaOutbox.objects.create(topic="admission.merit_list_application.created",key=str(merit_list_application.id),payload=convert_model_dict_to_json_serializable({"merit_list":model_to_dict(merit_list_application)}))
            merit_no += 1

        all_merit_lists.append({
            "program": program.name,
            "list_number": list_number,
            "count": len(merit_applications),
            "name": auto_name
        })

    return Response({"success": True, "merit_lists": all_merit_lists})

@api_view(['GET'])
@jwt_authentication_required
def getMeritListApplications(request, merit_list_id):
    page_number = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 50))

    merit_list_applications = MeritListApplication.objects.filter(merit_list_id=merit_list_id)
    
    # Apply hierarchical restrictions from query params
    merit_list_applications = apply_merit_list_restrictions(merit_list_applications, request)
    
    merit_list = MeritLists.objects.filter(id=merit_list_id).first()
    campaign = Campaign.objects.filter(id=merit_list.campaign_id).first()

    merit_list_data = []
    for application in merit_list_applications:
        application_data = model_to_dict(application)
        is_verified = Selected_Applicants.objects.filter(
            merit_list_application_id=application.id,
            degree_id__in=ast.literal_eval(merit_list.program_ids),
            quota_id=merit_list.quota_id,
            campaign_id=merit_list.campaign_id
        ).exists()
        application_form = Application_Form.objects.filter(id=application.application_form_id).first()
        required_amount = calculate_voucher_amount(application_form, campaign)
        paid_amount = AdmissionFeeVoucher.objects.filter(
            application_form_id=application.application_form_id,
            is_paid=True,
            voucher_type='admission-application',
        ).annotate(float_amount=Cast('amount', FloatField())
        ).aggregate(total=Sum('float_amount'))['total'] or 0

        is_paid = 0 if required_amount > paid_amount else 1
        application_data['is_verified'] = 1 if is_verified else 0
        application_data['is_paid'] = is_paid
        application_data['applicant_phone'] = application_form.applicant_phone
        merit_list_data.append(application_data)
    
    merit_list_data = sorted(merit_list_data, key=lambda x: x['aggregrate'], reverse=True)

    paginator = Paginator(merit_list_data, page_size)
    page_obj = paginator.get_page(page_number)

    return Response({
        "merit_list_applications": list(page_obj),
        "pagination": {
            "current_page": page_obj.number,
            "total_pages": paginator.num_pages,
            "total_items": paginator.count,
            "has_next": page_obj.has_next(),
            "has_previous": page_obj.has_previous(),
        }
    }, status=status.HTTP_200_OK)


@api_view(['GET'])
@jwt_authentication_required
def deleteMeritList(request, merit_list_id):
    if request.method == 'GET':
        merit_list = MeritLists.objects.filter(id=merit_list_id).first()

        if not merit_list:
            return Response({"error": "Merit list not found"}, status=status.HTTP_404_NOT_FOUND)

        # Check if the merit list is used in SelectedApplicants
        selected_exists = Selected_Applicants.objects.filter(merit_list_id=merit_list_id).exists()

        if selected_exists:
            return Response({"error": "Cannot delete. Merit list is referenced in selected applicants."}, status=status.HTTP_400_BAD_REQUEST)

        # Log the deletion
        MeritListLogs.objects.create(
            action_by=request.user_id,
            action='Delete',
            merit_list_id=merit_list_id,
            program_id=merit_list.program_id,
        )

        # Perform delete
        merit_list.delete()

        return Response({"success": "Merit list deleted successfully"})
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@jwt_authentication_required
def updateMeritList(request, merit_list_id):
    if request.method == 'POST':
        merit_list = MeritLists.objects.filter(id=merit_list_id).first()

        if not merit_list:
            return Response({"error": "Merit list not found"}, status=status.HTTP_404_NOT_FOUND)

        name = request.data.get('name')
        last_date = request.data.get('last_date')

        merit_list.name = name
        merit_list.last_date = last_date

        merit_list.save()

        return Response({"success": "Merit list updated successfully"})
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@jwt_authentication_required
def getFilteredMeritList(request):
    if request.method == 'POST':
        campaign_id = request.data.get('campaign_id')

        if not campaign_id:
            return Response({"error": "campaign_id is required."}, status=status.HTTP_400_BAD_REQUEST)

        program_id = request.data.get('program_id')
        quota_id = request.data.get('quota_id')
        department_id = request.data.get('department_id')

        filters = Q(campaign_id=campaign_id)

        # Apply hierarchical restrictions from query params
        campus_ids = request.GET.get('campus_ids')
        faculty_ids = request.GET.get('faculty_ids')
        department_ids_param = request.GET.get('department_ids')
        program_ids_param = request.GET.get('program_ids')

        if campus_ids:
            campus_ids_list = [int(id) for id in campus_ids.split(',') if id.isdigit()]
            filters &= Q(campaign__campus_id__in=campus_ids_list)

        if faculty_ids or department_ids_param or program_ids_param:
            prog_ids = []
            if program_ids_param:
                prog_ids.extend([int(id) for id in program_ids_param.split(',') if id.isdigit()])
            elif department_ids_param:
                dept_ids = [int(id) for id in department_ids_param.split(',') if id.isdigit()]
                prog_ids.extend(Program.objects.filter(departments__id__in=dept_ids).values_list('id', flat=True))
            elif faculty_ids:
                fac_ids = [int(id) for id in faculty_ids.split(',') if id.isdigit()]
                dept_ids = Department.objects.filter(faculty_id__in=fac_ids).values_list('id', flat=True)
                prog_ids.extend(Program.objects.filter(departments__id__in=dept_ids).values_list('id', flat=True))

            if prog_ids:
                filters &= Q(program_id__in=prog_ids)

        if program_id:
            filters &= Q(program_id__in=program_id)
            filters &= Q(quota_id=quota_id)
        if department_id:
            filters &= Q(department_id=department_id)

        merit_lists = (
            MeritLists.objects
            .filter(filters)
            .annotate(
                program_name=F('program__name'),
                quota_name=F('quota__name')
            )
        )

        context = {
            "merit_lists": list(merit_lists.values())
        }

        return Response(context)

    return Response(status=status.HTTP_400_BAD_REQUEST)
def calculate_age_in_ymd(dob):
    if not dob:
        return '-'
    today = date.today()
    if dob > today:
        return '-'
    years = today.year - dob.year
    months = today.month - dob.month
    days = today.day - dob.day

    if days < 0:
        months -= 1
        prev_year = today.year if today.month > 1 else today.year - 1
        prev_month = today.month - 1 if today.month > 1 else 12
        days += calendar.monthrange(prev_year, prev_month)[1]
    if months < 0:
        years -= 1
        months += 12

    return f"{years}Y {months}M {days}D"
def format_local_date(date_obj):
    if not date_obj:
        return "N/A"
    # Ensure it's localized
    timezone = pytz.timezone("Asia/Karachi")
    if hasattr(date_obj, 'tzinfo') and date_obj.tzinfo:
        local_date = localtime(date_obj, timezone).date()
    else:
        local_date = date_obj  # already a date, no need to convert
    return local_date.strftime("%d-%m-%Y")
def parse_dob(dob_raw):
    if isinstance(dob_raw, str):
        try:
            return datetime.strptime(dob_raw, '%Y-%m-%d').date()
        except ValueError:
            return None
    return dob_raw if isinstance(dob_raw, date) else None

from django.http import HttpResponse
from django.template.loader import render_to_string
from xhtml2pdf import pisa
from collections import defaultdict
from django.db.models import FloatField
from django.db.models.functions import Cast
from django.shortcuts import get_object_or_404
# Helper function to stream PDF
def generate_pdf_streamed(html_content):
    buffer = BytesIO()
    pisa_status = pisa.CreatePDF(html_content, dest=buffer)
    if pisa_status.err:
        return None
    buffer.seek(0)
    return buffer

def viewMeritListApplicants(request, url_token):
    # ✅ Step 1: Check for cached PDF
    cache_key = f"meritlist_pdf_{url_token}"
    cached_pdf = cache.get(cache_key)
    if cached_pdf:
        response = StreamingHttpResponse(BytesIO(cached_pdf), content_type='application/pdf')
        response["Content-Disposition"] = f"inline; filename=MeritList_{url_token}.pdf"
        return response

    # ✅ Step 2: Load Merit List and related data
    merit_list = get_object_or_404(MeritLists, url_token=url_token)
    merit_list_applications = MeritListApplication.objects.select_related(
        'application_form', 'application_form__campaign'
    ).filter(merit_list_id=merit_list.id)

    template = get_object_or_404(MeritListTemplate, id=merit_list.merit_list_template_id)

    campaign_criteria = CampaingProgramCriteria.objects.filter(
        campaign_id=merit_list.campaign_id,
        program_id=merit_list.program_id,
        quota_id=merit_list.quota_id
    ).first()

    header = {
        "department_name": merit_list.department.name,
        "program_name": merit_list.program.name,
        "campus_name": merit_list.campaign.campus.name,
        "quota_name": merit_list.quota.name,
        "campaign_name": merit_list.campaign.name if merit_list.campaign else "N/A",
        "last_date": merit_list.last_date,
        "merit_list_name": merit_list.name,
        "list_number": merit_list.list_number,
        "campaign_last_date": format_local_date(merit_list.campaign.end_date) if merit_list.campaign else "N/A",
    }

    # ✅ Step 3: Bulk-fetch academics and vouchers
    form_ids = list(merit_list_applications.values_list('application_form_id', flat=True))

    all_academic_types = Application_Form_Academics.objects.filter(
        application_form_id__in=form_ids
    ).values_list('type', flat=True).distinct()

    academic_order = ['matric', 'inter', 'bsc', 'bs', 'ma', 'mphil', 'phd']
    all_academic_types = sorted(
        set(filter(None, all_academic_types)),
        key=lambda x: academic_order.index(x.lower()) if x.lower() in academic_order else 999
    )

    weight_field_map = {
        'matric': 'matric_weights',
        'inter': 'inter_weights',
        'bsc': 'bsc_weights',
        'bs': 'bs_weights',
        'ma': 'ma_weights',
        'mphil': 'mphil_weights',
        'phd': 'phd_weights'
    }

    academics_qs = Application_Form_Academics.objects.filter(application_form_id__in=form_ids)
    academics_map = defaultdict(dict)
    for acad in academics_qs:
        if acad.type:
            academics_map[acad.application_form_id][acad.type.lower()] = acad

    paid_vouchers_qs = AdmissionFeeVoucher.objects.filter(
        application_form_id__in=form_ids,
        voucher_type='admission-application',
        is_paid=1
    ).annotate(amount_float=Cast('amount', FloatField()))

    voucher_paid_map = defaultdict(float)
    for v in paid_vouchers_qs:
        voucher_paid_map[v.application_form_id] += v.amount_float

    voucher_amount_cache = {}
    applicants_data = []

    # ✅ Step 4: Process each applicant
    for idx, applicant in enumerate(merit_list_applications, 1):
        form = applicant.application_form
        academic_map = academics_map.get(form.id, {})

        campaign_id = form.campaign_id
        if campaign_id not in voucher_amount_cache:
            voucher_amount_cache[campaign_id] = calculate_voucher_amount(form, form.campaign)
        amount_required = voucher_amount_cache[campaign_id]

        dob = parse_dob(getattr(form, 'dob', None))
        paid_amount = voucher_paid_map.get(form.id, 0)
        is_paid = 0 if amount_required > paid_amount else 1
        print('Merit List Application: ', applicant)

        applicant_data = {
            'serial_no': idx,
            'form_no': form.id,
            'student_name': f"{applicant.first_name or ''} {applicant.last_name or ''}".strip(),
            'father_name': applicant.father_name or '-',
            'dob': dob.strftime("%d-%m-%Y") if dob else '-',
            'age_on': calculate_age_in_ymd(dob),
            'hafiz': template.hafiz_marks if getattr(form, 'hafiz_quran', 'False') == 'True' else '-',
            'aggregate': min(float(applicant.aggregrate), 100) if applicant.aggregrate not in [None, '', '-'] else '-',
            'merit': applicant.merit_no or '-',
            'test_name': applicant.test_name or '-',
            'test_total_marks': applicant.test_total_marks or '-',
            'test_obtain_marks': applicant.test_obtain_marks or '-',
            'test_score': applicant.test_score or '-',
            'is_paid': '-' if is_paid else 'Processing Fee Required',
            'remaining_amount': applicant.remaining_amount or '-',
        }

        for acad_type in all_academic_types:
            prefix = acad_type.lower()
            acad = academic_map.get(prefix)
            obtain_marks = getattr(acad, 'obtain_marks', None) if acad else None
            total_marks = getattr(acad, 'total_marks', None) if acad else None
            weight = getattr(campaign_criteria, weight_field_map.get(prefix), 0) if campaign_criteria else 0

            try:
                obtain_marks = int(obtain_marks)
                total_marks = int(total_marks)
                weight = float(weight)
                weighted_score = round((obtain_marks / total_marks) * weight, 2) if total_marks > 0 else '-'
            except (TypeError, ValueError, ZeroDivisionError):
                weighted_score = '-'

            applicant_data[f"{prefix}_obtain_marks"] = obtain_marks if obtain_marks is not None else '-'
            applicant_data[f"{prefix}_total_marks"] = total_marks if total_marks is not None else '-'
            applicant_data[f"{prefix}_percentage"] = weighted_score

        applicants_data.append(applicant_data)

    # ✅ Step 5: Sort and handle no records
    def safe_aggregate(app):
        try:
            return float(app.get('aggregate', 0))
        except (ValueError, TypeError):
            return 0

    applicants_data.sort(key=safe_aggregate, reverse=True)

    if not applicants_data:
        html = "<h3>No applicants found for this merit list.</h3>"
        response = HttpResponse(content_type="application/pdf")
        response["Content-Disposition"] = f"inline; filename={merit_list.name}_empty_list.pdf"
        pisa.CreatePDF(html, dest=response)
        return response

    # ✅ Step 6: Render template & cache PDF
    context = {
        "header": header,
        "academic_types": all_academic_types,
        "applicants_data": applicants_data,
        "campaign_criteria": campaign_criteria,
        "merit_template": template,
        "description": template.description if template else "No description available",
    }

    html = render_to_string("merit_list_applicants_pdf.html", context)
    buffer = generate_pdf_streamed(html)

    if not buffer:
        return HttpResponse("Error generating PDF", status=500)

    # 🔥 Cache the generated PDF bytes for 10 minutes
    cache.set(cache_key, buffer.getvalue(), timeout=1800)

    response = StreamingHttpResponse(BytesIO(buffer.getvalue()), content_type='application/pdf')
    response["Content-Disposition"] = f"inline; filename={merit_list.name}_merit_list_applicants.pdf"
    return response
def create_voucher_safely(application_form_id, selected_applicants, campaign_id, program_id, quota_id, due_date, voucher_type, amount):
    starting_codes = {
        "semester-fee-morning": 6900000000,
        "semester-fee-evening": 7900000000,
    }

    for _ in range(20):  # Retry up to 5 times
        try:
            with transaction.atomic():
                # Lock existing rows with this type to avoid race condition
                locked_rows = (
                    AdmissionFeeVoucher.objects
                    .select_for_update().filter(voucher_type=voucher_type)
                )

                max_code_entry = (
                    locked_rows
                    .annotate(code_int=Cast('voucher_code', output_field=models.BigIntegerField()))
                    .order_by('-code_int')
                    .first()
                )

                if max_code_entry and str(max_code_entry.voucher_code).isdigit():
                    new_code = int(max_code_entry.voucher_code) + 1
                else:
                    new_code = starting_codes.get(voucher_type, 6900000000)

                # Attempt to create voucher
                voucher = AdmissionFeeVoucher.objects.create(
                    application_form_id=application_form_id,
                    selected_applicant=selected_applicants,
                    campaign_id=campaign_id,
                    program_id=program_id,
                    quota_id=quota_id,
                    voucher_code=str(new_code),
                    amount=amount,
                    due_date=due_date,
                    voucher_type=voucher_type,
                    url_token=uuid.uuid4().hex,
                    is_paid=1
                )
                return voucher

        except IntegrityError:
            time.sleep(0.5)  # Retry on collision

    raise Exception("Failed to generate unique voucher code after multiple attempts.")


def resolve_unit_id(voucher=None, application_form=None, request=None):
    # 1. From settings.FMS_UNIT_ID if configured as positive integer
    configured_unit_id = getattr(settings, "FMS_UNIT_ID", None)
    if configured_unit_id and str(configured_unit_id).strip().isdigit() and int(configured_unit_id) > 0:
        return int(configured_unit_id)

    # 2. From request (body, query params, or JWT user claims)
    if request:
        user_claims = getattr(request, "user", {}) if isinstance(getattr(request, "user", None), dict) else {}
        req_unit = (
            request.data.get("unit_id")
            or request.data.get("unitId")
            or request.GET.get("unit_id")
            or user_claims.get("unitId")
            or user_claims.get("unit_id")
        )
        if req_unit and str(req_unit).strip().isdigit() and int(req_unit) > 0:
            return int(req_unit)

    # 3. From voucher / selected_applicant / campaign campus
    if voucher:
        selected_app = getattr(voucher, "selected_applicant", None)
        if selected_app and getattr(selected_app, "campus_id", None):
            return int(selected_app.campus_id)
        campaign = getattr(voucher, "campaign", None)
        if campaign and getattr(campaign, "campus_id", None):
            return int(campaign.campus_id)

    # 4. From application_form
    if application_form:
        if getattr(application_form, "campus_id", None):
            return int(application_form.campus_id)
        campaign = getattr(application_form, "campaign", None)
        if campaign and getattr(campaign, "campus_id", None):
            return int(campaign.campus_id)

    # 5. Default fallback to 1
    return 1


def build_voucher_event_payload(voucher, application_form, request=None):
    unit_id = resolve_unit_id(voucher, application_form, request)

    due_date_str = str(voucher.due_date).split('T')[0] if voucher.due_date else ""
    expiry_date = f"{due_date_str}T23:59:59.000Z" if due_date_str else None

    user_id = (
        getattr(application_form, "user", None)
        or getattr(application_form, "user_id", None)
        if application_form else None
    )

    return {
        "module_name": "Admission",
        "amount": float(voucher.amount),
        "voucher_type": "admission_voucher",
        "expiry_date": expiry_date,
        "voucher_code": voucher.voucher_code,
        "voucher_description": f"Admission voucher {voucher.voucher_code}",
        "user_id": user_id,
        "unit_id": unit_id,
    }


def create_fms_voucher(voucher, application_form, request):
    if voucher.fms_voucher_id:
        return voucher

    authorization = request.headers.get("Authorization") if request else None
    if not authorization:
        raise ValueError("Authorization header is required for FMS voucher creation")

    payload = build_voucher_event_payload(voucher, application_form, request)
    response = requests.post(
        settings.FMS_VOUCHER_URL,
        params={"unit_id": payload.pop("unit_id")},
        json=payload,
        headers={
            "Authorization": authorization,
            "Content-Type": "application/json",
        },
        timeout=settings.FMS_REQUEST_TIMEOUT,
    )

    if response.status_code != 201:
        raise RuntimeError(
            f"FMS voucher creation failed ({response.status_code}): {response.text[:500]}"
        )

    try:
        data = response.json().get("data") or {}
    except ValueError as error:
        raise RuntimeError("FMS voucher creation returned invalid JSON") from error

    if not data.get("id"):
        raise RuntimeError("FMS voucher creation response did not include data.id")

    voucher.fms_voucher_id = data["id"]
    voucher.fms_voucher_code = data.get("voucher_code")
    voucher.save(update_fields=["fms_voucher_id", "fms_voucher_code"])
    return voucher

def _resolve_admission_fee_structure(campaign_id, program_id, quota_id=None):
    """Resolve quota-specific fee structure first, falling back to generic (quota=None)."""
    if quota_id is not None:
        quota_specific = AdmissionFeeStructure.objects.filter(
            campaign_id=campaign_id,
            program_id=program_id,
            quota_id=quota_id,
        ).first()
        if quota_specific:
            return quota_specific

    return AdmissionFeeStructure.objects.filter(
        campaign_id=campaign_id,
        program_id=program_id,
        quota__isnull=True,
    ).first()


@api_view(['POST'])
@jwt_authentication_required
@transaction.atomic
def verifyDocuments(request):
    if request.method != 'POST':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    merit_list_application_id = request.data.get('merit_list_application_id')
    application = MeritListApplication.objects.filter(id=merit_list_application_id).first()
    if not application:
        return Response({"error": "Merit list application not found"}, status=status.HTTP_400_BAD_REQUEST)

    application_form_id = request.data.get('application_form_id')
    application_form = Application_Form.objects.filter(id=application_form_id).first()
    merit_list_id = application.merit_list_id
    merit_list = MeritLists.objects.filter(id=merit_list_id).first()
    now = timezone.localtime()
    formatted_date = (now + timedelta(days=2) if timezone.make_aware(datetime.strptime(merit_list.last_date, '%Y-%m-%d')) < now else datetime.strptime(merit_list.last_date, '%Y-%m-%d')).strftime('%Y-%m-%d')
    program_id = application.program_id
    quota_id = application.quota_id
    campaign_id = merit_list.campaign_id
    campaign = Campaign.objects.filter(id=campaign_id).first()
    batch = Batch.objects.filter(id=campaign.batch_id).first()
    department_id = merit_list.department_id
    department = Department.objects.filter(id=department_id).first()
    campus_id = department.faculty.campus_id
    current_date_and_time = datetime.now()
    program = Program.objects.filter(id=program_id).first()
    # Use ProgramSession to find the group
    session = ProgramSession.objects.filter(program_id=program.id).first()
    program_group_instance = ProgramGroup.objects.filter(id=session.program_group_id).first()
    program_group = program_group_instance.group if session else "MORNING"


    voucher_type = "semester-fee-morning"
    if program_group == "EVENING":
        voucher_type = "semester-fee-evening"
    if program_group == "WEEKEND":
        voucher_type = "semester-fee-evening"

    due_date = current_date_and_time + timedelta(days=15)

    required_amount = calculate_voucher_amount(application_form, campaign)
    paid_amount = AdmissionFeeVoucher.objects.filter(
        application_form_id=application_form_id,
        voucher_type="admission-application",
        is_paid=1
    ).annotate(
        float_amount=Cast('amount', FloatField())
    ).aggregate(
        total=Sum('float_amount')
    )['total'] or 0

    if required_amount > paid_amount:
        return Response({"error": "Processing fee not paid"}, status=status.HTTP_400_BAD_REQUEST)

    fee_structure = _resolve_admission_fee_structure(campaign_id, program_id, quota_id)
    if not fee_structure:
        return Response({"error": "Fee Structure not found for this program and quota category"}, status=status.HTTP_400_BAD_REQUEST)
    criteria = CampaingProgramCriteria.objects.filter(
        campaign_id=campaign_id,
        program_id=program_id,
        quota_id=quota_id
    ).first()
    seats = criteria.seats if criteria else 0
    paid_vouchers = AdmissionFeeVoucher.objects.filter(
        campaign_id=campaign_id,
        program_id=program_id,
        quota_id=quota_id,
        is_paid=1,
        is_cancel=False
    ).distinct('selected_applicant_id').count()
    if paid_vouchers >= seats:
        return Response({"error": "All seats are filled"}, status=status.HTTP_400_BAD_REQUEST)
    amount = fee_structure.total_fee
    old_selected_applicant = Selected_Applicants.objects.filter(
        application_form_id=application_form_id,
        merit_list_id=merit_list_id,
        quota_id=quota_id,
        degree_id=program_id,
        campaign_id=campaign_id,
    ).first()

    if old_selected_applicant:
        return Response({"error": "Applicant already selected"}, status=status.HTTP_400_BAD_REQUEST)
    selected_applicants = Selected_Applicants.objects.create(
        merit_list_application_id=merit_list_application_id,
        merit_list_id=merit_list_id,
        application_form_id=application_form_id,
        degree_id=program_id,
        quota_id=quota_id,
        campaign_id=campaign_id,
        department_id=department_id,
        session_id=session.session_id,
        program_group_id=program_group_instance.id,
        campus_id=campus_id,
        voucher_due_date=due_date,
        url_token=uuid.uuid4().hex
    )
    KafkaOutbox.objects.create(topic="admission.selected_applicant.created",key=str(selected_applicants.id),payload=convert_model_dict_to_json_serializable({"selected_applicant": model_to_dict(selected_applicants)}))
    selected_applicants.save()

    # ✅ Use safe voucher creator
    voucher = create_voucher_safely(
        application_form_id=application_form_id,
        selected_applicants=selected_applicants,
        campaign_id=campaign_id,
        program_id=program_id,
        quota_id=quota_id,
        due_date=formatted_date,
        voucher_type=voucher_type,
        amount=amount
    )
    
    create_fms_voucher(voucher, application_form, request)


    application_form = Application_Form.objects.filter(id=application_form_id).first()
    # user = AuthUser.objects.filter(id=application_form.user_id).first()
    # email = user.email

    sap_voucher_type = "MRF0" if voucher_type == "semester-fee-morning" else "ERF0"

    admission_letter_link = settings.React_App_URL + "/admission-letter/" + selected_applicants.url_token
    voucher_link = settings.React_App_URL + "/fee-voucher/" + voucher.url_token

    application.voucher_url_token = voucher.url_token
    application.admission_letter_url_token = selected_applicants.url_token
    application.save()
    application_form.is_selected = 1
    application_form.save()

    # send_congratulations_email(email=email, admission_letter_link=admission_letter_link, voucher_link=voucher_link)

    return Response({"success": "Documents verified successfully"})

@api_view(['POST'])
@jwt_authentication_required
@transaction.atomic
def verifyDocumentsWithAdjustment(request):
    if request.method != 'POST':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    merit_list_application_id = request.data.get('merit_application_id')
    program_id = request.data.get('program_id')
    application = MeritListApplication.objects.filter(id=merit_list_application_id).first()
    if not application:
        return Response({"error": "Merit list application not found"}, status=status.HTTP_400_BAD_REQUEST)

    application_form_id = application.application_form_id
    application_form = Application_Form.objects.filter(id=application_form_id).first()
    merit_list_id = application.merit_list_id
    merit_list = MeritLists.objects.filter(id=merit_list_id).first()
    now = timezone.localtime()
    formatted_date = (now + timedelta(days=2) if timezone.make_aware(datetime.strptime(merit_list.last_date, '%Y-%m-%d')) < now else datetime.strptime(merit_list.last_date, '%Y-%m-%d')).strftime('%Y-%m-%d')
    program_id = program_id
    quota_id = application.quota_id
    campaign_id = merit_list.campaign_id
    campaign = Campaign.objects.filter(id=campaign_id).first()
    batch = Batch.objects.filter(id=campaign.batch_id).first()
    department_id = merit_list.department_id
    department = Department.objects.filter(id=department_id).first()
    campus_id = department.faculty.campus_id
    current_date_and_time = datetime.now()
    program = Program.objects.filter(id=program_id).first()

    program_group = get_program_group(program)
    voucher_type = "semester-fee-morning"
    if program_group == "EVENING":
        voucher_type = "semester-fee-evening"
    if program_group == "WEEKEND":
        voucher_type = "semester-fee-evening"

    due_date = current_date_and_time + timedelta(days=15)

    required_amount = calculate_voucher_amount(application_form, campaign)
    paid_amount = AdmissionFeeVoucher.objects.filter(
        application_form_id=application_form_id,
        voucher_type="admission-application",
        is_paid=1
    ).annotate(
        float_amount=Cast('amount', FloatField())
    ).aggregate(
        total=Sum('float_amount')
    )['total'] or 0

    if required_amount > paid_amount:
        return Response({"error": "Processing fee not paid"}, status=status.HTTP_400_BAD_REQUEST)

    fee_structure = _resolve_admission_fee_structure(campaign_id, program_id, quota_id)
    if not fee_structure:
        return Response({"error": "Fee Structure not found for this program and quota category"}, status=status.HTTP_400_BAD_REQUEST)
    criteria = CampaingProgramCriteria.objects.filter(
        campaign_id=campaign_id,
        program_id=program_id,
        quota_id=quota_id
    ).first()
    if not criteria:
        return Response({"error": "Quota criteria not found"}, status=status.HTTP_400_BAD_REQUEST)
    seats = criteria.seats if criteria else 0
    paid_vouchers = AdmissionFeeVoucher.objects.filter(
        campaign_id=campaign_id,
        program_id=program_id,
        quota_id=quota_id,
        is_paid=1,
        is_cancel=False
    ).distinct('selected_applicant_id').count()
    if paid_vouchers >= seats:
        return Response({"error": "All seats are filled"}, status=status.HTTP_400_BAD_REQUEST)
    amount = fee_structure.total_fee
    old_selected_applicant = Selected_Applicants.objects.filter(
        application_form_id=application_form_id,
        merit_list_id=merit_list_id,
        quota_id=quota_id,
        degree_id=program_id,
        campaign_id=campaign_id,
    ).first()

    if old_selected_applicant:
        return Response({"error": "Applicant already selected"}, status=status.HTTP_400_BAD_REQUEST)
    selected_applicants = Selected_Applicants.objects.create(
        merit_list_application_id=merit_list_application_id,
        merit_list_id=merit_list_id,
        application_form_id=application_form_id,
        degree_id=program_id,
        quota_id=quota_id,
        campaign_id=campaign_id,
        department_id=department_id,
        campus_id=campus_id,
        voucher_due_date=due_date,
        url_token=uuid.uuid4().hex
    )
    KafkaOutbox.objects.create(topic="admission.selected_applicant.created",key=str(selected_applicants.id),payload=convert_model_dict_to_json_serializable({"selected_applicant": model_to_dict(selected_applicants)}))
    selected_applicants.save()



    # ✅ Use safe voucher creator
    voucher = create_voucher_safely(
        application_form_id=application_form_id,
        selected_applicants=selected_applicants,
        campaign_id=campaign_id,
        program_id=program_id,
        quota_id=quota_id,
        due_date=formatted_date,
        voucher_type=voucher_type,
        amount=amount
    )
    
    create_fms_voucher(voucher, application_form, request)




    application_form = Application_Form.objects.filter(id=application_form_id).first()
    user = AuthUser.objects.filter(id=application_form.user_id).first()
    email = user.email

    sap_voucher_type = "MRF0" if voucher_type == "semester-fee-morning" else "ERF0"

    admission_letter_link = settings.React_App_URL + "/admission-letter/" + selected_applicants.url_token
    voucher_link = settings.React_App_URL + "/fee-voucher/" + voucher.url_token

    application.voucher_url_token = voucher.url_token
    application.admission_letter_url_token = selected_applicants.url_token
    application.save()

    # send_congratulations_email(email=email, admission_letter_link=admission_letter_link, voucher_link=voucher_link)

    return Response({"success": "Documents verified successfully"})

@api_view(['GET'])
def getAdmissionLetterDetails(request,url_token):
    if(request.method == 'GET'):
        selected_applicant = Selected_Applicants.objects.filter(url_token=url_token).first()
        if not selected_applicant:
            return Response(status=status.HTTP_400_BAD_REQUEST)
        application_form = Application_Form.objects.filter(id=selected_applicant.application_form_id).first()
        if not application_form:
            return Response(status=status.HTTP_400_BAD_REQUEST)
        voucher = AdmissionFeeVoucher.objects.filter(
            selected_applicant_id=selected_applicant.id,
            voucher_type__in=["semester-fee-morning", "semester-fee-morning"]
        ).first()
        if not voucher:
            return Response(status=status.HTTP_400_BAD_REQUEST)
        program = Program.objects.filter(id=selected_applicant.degree_id).first()
        if not program:
            return Response(status=status.HTTP_400_BAD_REQUEST)
        data ={
            "application_id" : application_form.id,
            "name" : application_form.name,
            "mobile_number" : application_form.applicant_phone,
            "guardian_name": application_form.father_name,
            "postal_address": application_form.current_address,
            "print_date": datetime.now(),
            "program_name": program.name+" ("+selected_applicant.quota.name+")",
            "department_name": selected_applicant.department.name,
            "due_date": voucher.due_date
        }
        context = {
            "admission_letter": data
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@jwt_authentication_required
def getMeritlistsbyProgram(request,program_id):
    if(request.method == 'GET'):
        meritlists = MeritLists.objects.filter(program_id=program_id)
        context = {
            "meritlists": meritlists.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def getFilteredSelectedApplicants(request):
    if request.method == 'POST':
        # Get filter parameters from request
        campaign_ids = request.data.get('campaign_ids', [])
        campus_ids = request.data.get('campus_ids', [])
        department_ids = request.data.get('department_ids', [])
        program_ids = request.data.get('program_ids', [])
        quota_ids = request.data.get('quota_ids', [])
        is_paid = request.data.get('is_paid')  # Expecting True, False, or None
        is_added = request.data.get('is_added')
        is_cancel = request.data.get('is_cancel')

        # Start with all selected applicants
        query = Selected_Applicants.objects.all()

        # Apply filters
        if campaign_ids:
            query = query.filter(campaign_id__in=campaign_ids)
        if campus_ids:
            query = query.filter(campus_id__in=campus_ids)
        if department_ids:
            query = query.filter(department_id__in=department_ids)
        if program_ids:
            query = query.filter(degree_id__in=program_ids)
        if quota_ids:
            query = query.filter(quota_id__in=quota_ids)
        if is_added is not None:
            query = query.filter(is_added=is_added)
        if is_cancel is not None:
            query = query.filter(is_cancel=is_cancel)
        # Apply hierarchical restrictions from query params
        query = apply_selected_applicants_restrictions(query, request)

        selected_applicants = query.all()

        data_list = []
        for selected_applicant in selected_applicants:
            application_form = Application_Form.objects.filter(id=selected_applicant.application_form_id).first()
            if not application_form:
                continue

            # Ensure all relevant vouchers are paid
            relevant_voucher_types = ["semester-fee-morning", "semester-fee-evening"]
            vouchers = AdmissionFeeVoucher.objects.filter(
                selected_applicant_id=selected_applicant.id,
                voucher_type__in=relevant_voucher_types
            )

            voucher_status = False
            if vouchers.exists():
                voucher_status = not vouchers.filter(is_paid=False).exists()

            # Apply filter only if needed
            if is_paid is not None and bool(voucher_status) != bool(is_paid):
                continue

            aggregate_score = None

            # --- If merit_list_application_id exists, use stored aggregate ---
           
                # Otherwise calculate dynamically
            criteria = CampaingProgramCriteria.objects.filter(
                campaign_id=selected_applicant.campaign_id,
                program_id=selected_applicant.degree_id,
                quota_id=selected_applicant.quota_id
            ).first()
            aggregate = calculate_aggregate(application_form, criteria)
            aggregate_score = aggregate

            # Convert safely to float rounded to 2 decimals
            aggregate_value = aggregate_score

            data = {
                "selected_applicant_id": selected_applicant.id,
                "id": application_form.id,
                "name": application_form.name,
                "gender": application_form.gender,
                "father_name": application_form.father_name,
                "dob": application_form.dob,
                "province": application_form.p_province,
                "phone": application_form.applicant_phone,
                "current_address": application_form.current_address,
                "voucher_status": voucher_status,
                "merit_list_id": selected_applicant.merit_list_id,
                "campaign_id": selected_applicant.campaign_id,
                "department_id": selected_applicant.department_id,
                "department_name": selected_applicant.department.name if selected_applicant.department else None,
                "program_id": selected_applicant.degree_id,
                "program_name": selected_applicant.degree.name if selected_applicant.degree else None,
                "campus_id": selected_applicant.campus_id,
                "quota_id": selected_applicant.quota_id,
                "quota_name": selected_applicant.quota.name if selected_applicant.quota else None,
                "is_added": selected_applicant.is_added,
                "is_cancel": selected_applicant.is_cancel,
                "aggregate": aggregate_value,  # NEW FIELD
            }

            data_list.append(data)

        context = {
            # Sort by aggregate (None goes last)
            "selected_applicants": sorted(data_list, key=lambda x: (x['aggregate'] is None, x['aggregate']), reverse=True),
            "total_count": len(data_list)
        }
        return Response(context, status=status.HTTP_200_OK)

    return Response({"error": "Invalid request method"}, status=status.HTTP_400_BAD_REQUEST)
def calculate_aggregate(application_form, criteria):
    academics = list(Application_Form_Academics.objects.filter(application_form=application_form))

    # --- Find latest academic record by passing_year (string -> int safe cast) ---
    latest_academic = None
    if academics:
        for acad in academics:
            try:
                acad._year_int = int(acad.year) if acad.year else 0
            except ValueError:
                acad._year_int = 0
        latest_academic = max(academics, key=lambda x: x._year_int)

    matric_score = inter_score = bsc_score = bs_score = ma_score = mphil_score = phd_score = 0.0

    # ----- Academic part -----
    for academic in academics:
        try:
            obtain_marks = float(academic.obtain_marks)
            total_marks = float(academic.total_marks)

            # ✅ Add Hafiz-e-Quran 20 marks bonus to latest record only
            if latest_academic and academic.id == latest_academic.id:
                if str(application_form.hafiz_quran).lower() in ["true", "1", "yes"]:
                    obtain_marks += 20

            percentage = obtain_marks / total_marks if total_marks > 0 else 0.0
        except (ZeroDivisionError, ValueError):
            percentage = 0.0

        if academic.type == "matric" and criteria.matric_weights:
            matric_score = percentage * float(criteria.matric_weights)
        elif academic.type == "inter" and criteria.inter_weights:
            inter_score = percentage * float(criteria.inter_weights)
        elif academic.type == "bsc" and criteria.bsc_weights:
            bsc_score = percentage * float(criteria.bsc_weights)
        elif academic.type == "bs" and criteria.bs_weights:
            bs_score = percentage * float(criteria.bs_weights)
        elif academic.type == "ma" and criteria.ma_weights:
            ma_score = percentage * float(criteria.ma_weights)
        elif academic.type == "mphil" and criteria.mphil_weights:
            mphil_score = percentage * float(criteria.mphil_weights)
        elif academic.type == "phd" and criteria.phd_weights:
            phd_score = percentage * float(criteria.phd_weights)

    academic_score = sum([
        matric_score, inter_score, bsc_score, bs_score,
        ma_score, mphil_score, phd_score
    ])

    # ----- Test part -----
    test_score = 0.0
    selected_test_name = None
    selected_test_total_marks = 0.0
    selected_test_obtain_marks = 0.0

    if criteria.test_required == "yes":
        test_scores = []
        test_info_list = []

        test_names = criteria.test_name
        if isinstance(test_names, str):
            try:
                test_names = ast.literal_eval(test_names)  # stored as stringified list
            except:
                test_names = [test_names]

        for test_type in test_names:
            current_score = 0.0
            current_total_marks = 0.0
            current_obtain_marks = 0.0

            if test_type == "Campus Test":
                entry_test_result = EntryTestResult.objects.filter(
                    campaign_id=criteria.campaign_id,
                    application_form_id=application_form.id,
                    program_id=criteria.program_id
                ).first()

                if entry_test_result:
                    current_score = (
                        float(entry_test_result.obtain_marks) / 100.0
                    ) * float(criteria.test_weights)
                    current_total_marks = 100.0
                    current_obtain_marks = float(entry_test_result.obtain_marks)

            else:  # other test types (like NTS, GAT, etc.)
                test = ApplicationFormTest.objects.filter(
                    application_form=application_form,
                    type=test_type
                ).first()

                if test and safe_float(test.total_marks) > 0:
                    current_score = (
                        safe_float(test.obtain_marks) / safe_float(test.total_marks)
                    ) * float(criteria.test_weights)
                    current_total_marks = safe_float(test.total_marks)
                    current_obtain_marks = safe_float(test.obtain_marks)

            test_scores.append(current_score)
            test_info_list.append((test_type, current_total_marks, current_obtain_marks))

        if test_scores:
            max_index = test_scores.index(max(test_scores))
            test_score = test_scores[max_index]
            selected_test_name, selected_test_total_marks, selected_test_obtain_marks = test_info_list[max_index]

    # ----- Final aggregate -----
    aggregate = academic_score + test_score
    return round(aggregate, 2)


@api_view(['POST'])
@jwt_authentication_required
def sendWhatsappToFilteredSelectedApplicants(request):
    if request.method != 'POST':
        return Response({"error": "Invalid request method"}, status=status.HTTP_400_BAD_REQUEST)

    campaign_ids = request.data.get('campaign_ids', [])
    campus_ids = request.data.get('campus_ids', [])
    department_ids = request.data.get('department_ids', [])
    program_ids = request.data.get('program_ids', [])
    quota_ids = request.data.get('quota_ids', [])
    is_paid = request.data.get('is_paid')
    is_added = request.data.get('is_added')
    is_cancel = request.data.get('is_cancel')
    messages = request.data.get('messages', [])

    if not messages:
        return Response({"error": "No messages provided"}, status=status.HTTP_400_BAD_REQUEST)

    query = Selected_Applicants.objects.all()

    if campaign_ids:
        query = query.filter(campaign_id__in=campaign_ids)
    if campus_ids:
        query = query.filter(campus_id__in=campus_ids)
    if department_ids:
        query = query.filter(department_id__in=department_ids)
    if program_ids:
        query = query.filter(degree_id__in=program_ids)
    if quota_ids:
        query = query.filter(quota_id__in=quota_ids)
    if is_added is not None:
        query = query.filter(is_added=is_added)
    if is_cancel is not None:
        query = query.filter(is_cancel=is_cancel)

    selected_applicants = query.all()
    data_list = []

    for selected_applicant in selected_applicants:
        application_form = Application_Form.objects.filter(id=selected_applicant.application_form_id).first()
        if not application_form:
            continue

        relevant_voucher_types = ["semester-fee-morning", "semester-fee-evening"]
        vouchers = AdmissionFeeVoucher.objects.filter(
            selected_applicant_id=selected_applicant.id,
            voucher_type__in=relevant_voucher_types
        )

        voucher_status = False
        if vouchers.exists():
            voucher_status = not vouchers.filter(is_paid=False).exists()

        if is_paid is not None and bool(voucher_status) != bool(is_paid):
            continue

        data = {
            "name": application_form.name,
            "phone": application_form.applicant_phone,
            "message": random.choice(messages)
        }
        data_list.append(data)

    # Background thread to send messages
    def send_whatsapp_messages(applicants):
        for applicant in applicants:
            phone = normalize_phone(applicant['phone'])
            message = applicant['message']
            send_whatsapp_message(phone, message)
            time.sleep(60)  # Wait for 1 minute

    threading.Thread(target=send_whatsapp_messages, args=(data_list,), daemon=True).start()

    return Response({"success": "Whatsapp messages sending started in background"}, status=status.HTTP_200_OK)

@api_view(['POST'])
@jwt_authentication_required
def getFilteredSelectedApplicantsTransferred(request):
    if request.method == 'POST':
        # Get filter parameters from request
        campaign_ids = request.data.get('campaign_ids', [])
        campus_ids = request.data.get('campus_ids', [])
        department_ids = request.data.get('department_ids', [])
        program_ids = request.data.get('program_ids', [])
        quota_ids = request.data.get('quota_ids', [])
        is_paid = request.data.get('is_paid')  # Expecting True, False, or None
        is_added = request.data.get('is_added')

        # Start with all selected applicants
        query = Selected_Applicants.objects.filter(selection_remarks = 'Transferred',is_cancel=False)

        # Apply filters
        if campaign_ids:
            query = query.filter(campaign_id__in=campaign_ids)

        if campus_ids:
            query = query.filter(campus_id__in=campus_ids)

        if department_ids:
            query = query.filter(department_id__in=department_ids)

        if program_ids:
            query = query.filter(degree_id__in=program_ids)

        if quota_ids:
            query = query.filter(quota_id__in=quota_ids)

        if is_added is not None:
            query = query.filter(is_added=is_added)

        # Apply hierarchical restrictions from query params
        query = apply_selected_applicants_restrictions(query, request)

        selected_applicants = query.all()

        data_list = []
        for selected_applicant in selected_applicants:
            application_form = Application_Form.objects.filter(id=selected_applicant.application_form_id).first()
            if not application_form:
                continue

            # Ensure all relevant vouchers are paid
            relevant_voucher_types = ["semester-fee-morning", "semester-fee-evening"]
            vouchers = AdmissionFeeVoucher.objects.filter(
                selected_applicant_id=selected_applicant.id,
                voucher_type__in=relevant_voucher_types
            )

            voucher_status = False
            if vouchers.exists():
                voucher_status = not vouchers.filter(is_paid=False).exists()

            # Apply filter only if needed
            if is_paid is not None and bool(voucher_status) != bool(is_paid):
                continue

            data = {
                "selected_applicant_id": selected_applicant.id,
                "id": application_form.id,
                "name": application_form.name,
                "gender": application_form.gender,
                "father_name": application_form.father_name,
                "dob": application_form.dob,
                "province": application_form.p_province,
                "phone":application_form.applicant_phone,
                "current_address": application_form.current_address,
                "voucher_status": voucher_status,
                "merit_list_id": selected_applicant.merit_list_id,
                "campaign_id": selected_applicant.campaign_id,
                "department_id": selected_applicant.department_id,
                "department_name": selected_applicant.department.name if selected_applicant.department else None,
                "program_id": selected_applicant.degree_id,
                "program_name": selected_applicant.degree.name if selected_applicant.degree else None,
                "campus_id": selected_applicant.campus_id,
                "quota_id": selected_applicant.quota_id,
                "quota_name": selected_applicant.quota.name if selected_applicant.quota else None,
                "is_added": selected_applicant.is_added,
            }

            data_list.append(data)

        context = {
            "selected_applicants": data_list,
            "total_count": len(data_list)
        }

        return Response(context, status=status.HTTP_200_OK)

    return Response({"error": "Invalid request method"}, status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def changeSelection(request):
    if(request.method == 'POST'):
        selected_applicant_id = request.data.get('selected_applicant_id')
        program_id = request.data.get('program_id')
        department_id = request.data.get('department_id')
        quota_id = request.data.get('quota_id')
        selected_applicant = Selected_Applicants.objects.filter(id=selected_applicant_id).first()
        selected_applicant.degree_id = program_id
        selected_applicant.department_id = department_id
        selected_applicant.quota_id = quota_id
        selected_applicant.save()
        context = {
            "success": "Selection changed successfully"
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['GET'])
@jwt_authentication_required
def getDashboardData(request, campaign_id):
    if request.method == 'GET':
        campaign = Campaign.objects.filter(id=campaign_id).first()
        if not campaign:
            return Response({"error": "Invalid campaign ID"}, status=status.HTTP_404_NOT_FOUND)

        # Query params
        department_id = request.GET.get("department_id", "").strip()
        program_id = request.GET.get("program_id", "").strip()
        province = request.GET.get("province", "").strip()
        gender = request.GET.get("gender", "").strip()
        religion = request.GET.get("religion", "").strip()
        nationality = request.GET.get("nationality", "").strip()

        # Base applications
        applications = Application_Form.objects.filter(campaign=campaign)
        
        # Apply hierarchical restrictions from query params
        applications = apply_application_restrictions(applications, request)

        if department_id:
            applications = applications.filter(applicationformprogram__program__departments__id=department_id)
        if program_id:
            applications = applications.filter(applicationformprogram__program_id=program_id)
        if province:
            applications = applications.filter(p_province__iexact=province)
        if gender:
            applications = applications.filter(gender__iexact=gender)
        if religion:
            applications = applications.filter(religion__iexact=religion)
        if nationality:
            applications = applications.filter(nationality__iexact=nationality)

        applications = applications.distinct('id')

        # Base stats
        total_applications = applications.count()
        completed_applications = applications.filter(is_completed=1).count()

        # Vouchers (only filtered by campaign/program/department)
        voucher_filters = {
            "campaign": campaign,
            "voucher_type__in": ["semester-fee-morning", "semester-fee-evening"],
        }
        if department_id:
            voucher_filters["program__departments__id"] = department_id
        if program_id:
            voucher_filters["program_id"] = program_id

        total_paid_students = AdmissionFeeVoucher.objects.filter(**voucher_filters, is_paid=1).distinct('selected_applicant_id').count()
        total_unpaid_students = AdmissionFeeVoucher.objects.filter(**voucher_filters, is_paid=0).distinct('selected_applicant_id').count()

        # Admission-application vouchers (filtering on application_form)
        total_processing_paid_vouchers = AdmissionFeeVoucher.objects.filter(
            voucher_type="admission-application",
            is_paid=1,
            application_form__in=applications
        ).count()

        # Merit list: get MeritList -> MeritListApplication
        merit_list_queryset = MeritLists.objects.filter(campaign=campaign)
        if department_id:
            merit_list_queryset = merit_list_queryset.filter(department_id=department_id)
        if program_id:
            merit_list_queryset = merit_list_queryset.filter(program_id=program_id)

        merit_list_applications = MeritListApplication.objects.filter(merit_list__in=merit_list_queryset)
        total_merit_list_applications = merit_list_applications.distinct('application_form_id').count()

        # Selected applicants (filtered by campaign/program/department)
        selected_filters = {
            "campaign": campaign,
        }
        if department_id:
            selected_filters["department_id"] = department_id
        if program_id:
            selected_filters["degree_id"] = program_id

        successfull_admission_granted = Selected_Applicants.objects.filter(**selected_filters).count()
        successfull_admission_granted2 = Selected_Applicants.objects.filter(**selected_filters, is_added=True).count()

        total_verified_students = successfull_admission_granted
        total_unverified_applications = total_merit_list_applications - total_verified_students
        if total_unverified_applications < 0:
            total_unverified_applications = 0

        # First preference logic
        if program_id:
            earliest_program = ApplicationFormProgram.objects.filter(
                application_form=OuterRef('application_form')
            ).order_by('createdAt').values('id')[:1]

            first_preference_programs = ApplicationFormProgram.objects.filter(
                program_id=program_id,
                application_form__campaign=campaign_id,
                id=Subquery(earliest_program)
            )
            total_applications_as_first_preference = first_preference_programs.distinct('application_form_id').count()
        else:
            total_applications_as_first_preference = 0

        # Final response
        context = {
            "total_applications": total_applications,
            "completed_applications": completed_applications,
            "successfull_admission_granted": successfull_admission_granted2,
            "total_paid_students": total_paid_students,
            "total_unpaid_students": total_unpaid_students,
            "total_verified_students": total_verified_students,
            "total_unverified_applications": total_unverified_applications,
            "total_applications_as_first_preference": total_applications_as_first_preference,
            "total_processing_paid_vouchers": total_processing_paid_vouchers
        }

        return Response(context)

    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
def campaign_department_report(request, campaign_id):
    try:
        # Step 1: Validate the campaign_id
        campaign = Campaign.objects.filter(id=campaign_id).first()
        if not campaign:
            return Response({"error": "Campaign not found."}, status=status.HTTP_404_NOT_FOUND)

        # Step 2: Get all programs associated with the campaign
        campaign_programs = Campaign_Program.objects.filter(campaign_id=campaign_id).select_related('program')
        program_ids = campaign_programs.values_list('program_id', flat=True)

        # Step 3: Get departments involved in the campaign through these programs
        programs = Program.objects.filter(id__in=program_ids).prefetch_related('departments')
        
        # Apply hierarchical restrictions to programs (injected by interceptor)
        get_program_ids = request.GET.get('program_ids')
        if get_program_ids:
            allowed_prog_ids = [int(id) for id in get_program_ids.split(',') if id.isdigit()]
            programs = programs.filter(id__in=allowed_prog_ids)
            
        get_department_ids = request.GET.get('department_ids')
        if get_department_ids:
            allowed_dept_ids = [int(id) for id in get_department_ids.split(',') if id.isdigit()]
            programs = programs.filter(departments__id__in=allowed_dept_ids)
            
        get_faculty_ids = request.GET.get('faculty_ids')
        if get_faculty_ids:
            allowed_fac_ids = [int(id) for id in get_faculty_ids.split(',') if id.isdigit()]
            programs = programs.filter(departments__faculty_id__in=allowed_fac_ids)
            
        get_campus_ids = request.GET.get('campus_ids')
        if get_campus_ids:
            allowed_camp_ids = [int(id) for id in get_campus_ids.split(',') if id.isdigit()]
            programs = programs.filter(departments__faculty__campus_id__in=allowed_camp_ids)
            
        programs = programs.distinct()
        
        departments = Department.objects.filter(id__in=programs.values_list('departments__id', flat=True).distinct())

        report = []

        for department in departments:
            # Get all programs under this department and in this campaign
            department_program_ids = programs.filter(departments=department).values_list('id', flat=True)

            # Total applications
            total_applications = ApplicationFormProgram.objects.filter(
                application_form__campaign_id=campaign_id,
                program_id__in=department_program_ids
            ).distinct('application_form_id').count()

            # Completed applications
            completed_applications = ApplicationFormProgram.objects.filter(
                application_form__campaign_id=campaign_id,
                program_id__in=department_program_ids,
                application_form__is_completed=1
            ).distinct('application_form_id').count()

            # Incomplete applications
            incomplete_applications = total_applications - completed_applications

            # Percentages
            completed_percentage = (completed_applications / total_applications * 100) if total_applications > 0 else 0
            incomplete_percentage = (incomplete_applications / total_applications * 100) if total_applications > 0 else 0

            # Append to report
            report.append({
                "department_name": department.name,
                "total_applications": total_applications,
                "completed_applications": completed_applications,
                "incomplete_applications": incomplete_applications,
                "completed_percentage": round(completed_percentage, 2),
                "incomplete_percentage": round(incomplete_percentage, 2),
            })

        # Return the report
        return Response({
            "campaign_name": campaign.name,
            "campaign_id": campaign.id,
            "report": report,
        }, status=status.HTTP_200_OK)

    except Exception as e:
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
def getMeritListsPublic(request):
    if(request.method == 'POST'):
        batch_id = request.data.get('batch_id')
        campus_id = request.data.get('campus_id')
        program_ids = request.data.get('program_ids')
        campaign = Campaign.objects.filter(batch_id=batch_id,campus_id=campus_id).first()
        merit_lists = MeritLists.objects.filter(campaign=campaign,program_id__in=program_ids,is_approve=1).annotate(program_name=F('program__name'),quota_name=F('quota__name'))
        context = {
            'merit_lists': merit_lists.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['GET'])
@jwt_authentication_required
def approveMeritList(request,merit_list_id):
    if(request.method == 'GET'):
        merit_list = MeritLists.objects.filter(id=merit_list_id).first()
        if not merit_list:
            return Response({"error": "Merit list not found"}, status=status.HTTP_404_NOT_FOUND)
        merit_list.is_approve = 1
        merit_list.save()
        context = {
            "success": "Merit list approved successfully"
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['GET'])
def getCountries(request):
    if (request.method == 'GET'):
        countries = Countries.objects.all()
        context = {
            'countries': countries.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST) 
    
@api_view(['GET'])
def getCities(request,country_id):
    if(request.method == 'GET'):
        cities = Cities.objects.filter(country_id=country_id)
        context = {
            'cities': cities.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def dashboard(request):
    if(request.method == 'GET'):
        user = request.user
        organization_id = 1
        organization = Organization.objects.filter(id=organization_id).first()
        #lastest campaign 
        campaign = Campaign.objects.filter(organization=organization).order_by('-id').first()
        #total applications in latest campaign
        total_applications = Application_Form.objects.filter(campaign=campaign).count()
        #total selected applications in latest campaign
        selected_applications = Application_Form.objects.filter(campaign=campaign,is_selected=1).count()
        #total completed applications in latest campaign
        completed_applications = Application_Form.objects.filter(campaign=campaign,is_completed=1).count()

        context = {
            'total_applications': total_applications,
            'selected_applications': selected_applications,
            'completed_applications': completed_applications
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

# admission letter template

@api_view(['GET'])
@jwt_authentication_required
def getAdmissionLetterTemplates(request):
    qs = AdmissionLetterTemplate.objects.all().order_by('-createdAt')
    data = list(qs.values('id', 'name', 'message', 'status', 'createdAt', 'updatedAt'))
    return Response(data, status=status.HTTP_200_OK)


@api_view(['POST'])
@jwt_authentication_required
def createAdmissionLetterTemplate(request):
    data = request.data
    requested_status = data.get("status", "active")

    # ✅ If trying to add "active" but one already exists → save as inactive instead
    if requested_status == "active" and AdmissionLetterTemplate.objects.filter(status="active").exists():
        requested_status = "inactive"

    template = AdmissionLetterTemplate.objects.create(
        name=data.get("name"),
        message=data.get("message"),
        status=requested_status,
    )
    return Response(
        {
            "success": "Template created successfully",
            "id": template.id,
            "status": template.status
        },
        status=status.HTTP_201_CREATED
    )


@api_view(['PUT'])
@jwt_authentication_required
def updateAdmissionLetterTemplate(request, template_id):
    template = get_object_or_404(AdmissionLetterTemplate, id=template_id)
    data = request.data

    new_status = data.get("status", template.status)

    # ✅ If updating to "active", but another one is already active → error
    if new_status == "active":
        qs = AdmissionLetterTemplate.objects.filter(status="active").exclude(id=template_id)
        if qs.exists():
            return Response(
                {"error": "Only one Admission Letter Template can be active at a time."},
                status=status.HTTP_400_BAD_REQUEST
            )

    template.name = data.get("name", template.name)
    template.message = data.get("message", template.message)
    template.status = new_status
    template.save()

    return Response({"success": "Template updated successfully"}, status=status.HTTP_200_OK)


@api_view(['DELETE'])
@jwt_authentication_required
def deleteAdmissionLetterTemplate(request, template_id):
    template = get_object_or_404(AdmissionLetterTemplate, id=template_id)
    template.delete()
    return Response({"success": "Template deleted successfully"}, status=status.HTTP_200_OK)


@api_view(['GET'])
@jwt_authentication_required
def getAdmissionLetterTemplateById(request, template_id):
    template = get_object_or_404(AdmissionLetterTemplate, id=template_id)
    return Response({
        "id": template.id,
        "name": template.name,
        "message": template.message,
        "status": template.status,
        "createdAt": template.createdAt,
        "updatedAt": template.updatedAt,
    }, status=status.HTTP_200_OK)  

#merit list template
@api_view(['GET'])
@jwt_authentication_required
def getMeritListTemplates(request):
    templates = MeritListTemplate.objects.all()
    context = {
        'templates': list(templates.values())
    }
    return Response(context, status=status.HTTP_200_OK)

@api_view(['POST'])
@jwt_authentication_required
def createMeritListTemplate(request):
    data = request.data

    template = MeritListTemplate.objects.create(
        name=data.get('name'),
        is_form_no_show=data.get('is_form_no_show', False),
        is_student_name_show=data.get('is_student_name_show', False),
        is_father_name_show=data.get('is_father_name_show', False),
        is_DOB_show=data.get('is_DOB_show', False),
        is_age_show=data.get('is_age_show', False),
        matric_marks_show=data.get('matric_marks_show', False),
        matric_score_show=data.get('matric_score_show', False),
        inter_marks_show=data.get('inter_marks_show', False),
        inter_score_show=data.get('inter_score_show', False),
        bsc_marks_show=data.get('bsc_marks_show', False),
        bsc_score_show=data.get('bsc_score_show', False),
        bs_marks_show=data.get('bs_marks_show', False),
        bs_scores_show=data.get('bs_scores_show', False),
        ma_marks_show=data.get('ma_marks_show', False),
        ma_score_show=data.get('ma_scores_show', False),
        mphil_marks_show=data.get('mphil_marks_show', False),
        mphil_score_show=data.get('mphil_scores_show', False),
        description=data.get('description'),
        hafiz_show=data.get('hafiz_show', False),
        merit_show=data.get('merit_show', False),
        test_marks_show=data.get('test_marks_show', False),
        test_score_show=data.get('test_score_show', False),
        remarks_show=data.get('remarks_show', False),
        last_date_show=data.get('last_date_show', False),
        is_approval_needed=data.get('is_approval_needed', False),
        hafiz_marks=data.get('hafiz_marks'),
        hafiz_apply_on=data.get('hafiz_apply_on'),  # Default to 'admission' if not provided
    )

    return Response({'success': 'Template created successfully', 'id': template.id}, status=status.HTTP_201_CREATED)

@api_view(['PUT'])
@jwt_authentication_required
def updateMeritListTemplate(request):
    data = request.data
    template_id = data.get('id')

    template = MeritListTemplate.objects.filter(id=template_id).first()
    if not template:
        return Response({'error': 'Template not found'}, status=status.HTTP_404_NOT_FOUND)

    # Update fields
    template.name = data.get('name')
    template.is_form_no_show = data.get('is_form_no_show', False)
    template.is_student_name_show = data.get('is_student_name_show', False)
    template.is_father_name_show = data.get('is_father_name_show', False)
    template.is_DOB_show = data.get('is_DOB_show', False)
    template.is_age_show = data.get('is_age_show', False)
    template.matric_marks_show = data.get('matric_marks_show', False)
    template.matric_score_show = data.get('matric_score_show', False)
    template.inter_marks_show = data.get('inter_marks_show', False)
    template.inter_score_show = data.get('inter_score_show', False)
    template.bsc_marks_show = data.get('bsc_marks_show', False)
    template.bsc_score_show = data.get('bsc_score_show', False)
    template.bs_marks_show = data.get('bs_marks_show', False)
    template.bs_scores_show = data.get('bs_scores_show', False)
    template.ma_marks_show = data.get('ma_marks_show', False)
    template.ma_score_show = data.get('ma_scores_show', False)
    template.mphil_marks_show = data.get('mphil_marks_show', False)
    template.mphil_score_show = data.get('mphil_scores_show', False)
    template.description = data.get('description')
    template.hafiz_show = data.get('hafiz_show', False)
    template.merit_show = data.get('merit_show', False)
    template.test_marks_show = data.get('test_marks_show', False)
    template.test_score_show = data.get('test_score_show', False)
    template.remarks_show = data.get('remarks_show', False)
    template.last_date_show = data.get('last_date_show', False)
    template.is_approval_needed = data.get('is_approval_needed', False)
    template.hafiz_marks = data.get('hafiz_marks')
    template.hafiz_apply_on = data.get('hafiz_apply_on')
    template.save()
    return Response({'success': 'Template updated successfully'}, status=status.HTTP_200_OK)

@api_view(['DELETE'])
@jwt_authentication_required
def deleteMeritListTemplate(request, template_id):
    template = MeritListTemplate.objects.filter(id=template_id).first()
    if not template:
        return Response({'error': 'Template not found'}, status=status.HTTP_404_NOT_FOUND)

    template.delete()
    return Response({'success': 'Template deleted successfully'}, status=status.HTTP_200_OK)

@api_view(['POST'])
@jwt_authentication_required
def getSelectedApplicantsByFormOrCnic(request):
    if request.method == 'POST':
        campaign_id = request.data.get('campaign_id')
        form_no = request.data.get('application_id')
        cnic = request.data.get('applicant_cnic')

        # Subquery: unpaid vouchers for the selected applicant
        unpaid_voucher_exists = AdmissionFeeVoucher.objects.filter(
            selected_applicant_id=OuterRef('pk'),
            is_paid=0
        )

        base_query = Selected_Applicants.objects.filter(
            campaign_id=campaign_id
        ).exclude(
            Exists(unpaid_voucher_exists)  # Exclude if ANY unpaid voucher exists
        )

        if form_no:
            selected_applicants = base_query.filter(
                application_form_id=form_no
            ).annotate(
                name=F('application_form__name'),
                image=F('application_form__applicant_image'),
                cnic=F('application_form__applicant_cnic'),
                phone=F('application_form__applicant_phone'),
                father_name=F('application_form__father_name'),
                program_name=F('degree__name'),
                quota_name=F('quota__name'),
                department_name=Subquery(Department.objects.filter(programs__id=OuterRef('degree__id')).values('name')[:1])
            )
        else:
            selected_applicants = base_query.filter(
                application_form__applicant_cnic=cnic
            ).annotate(
                name=F('application_form__name'),
                cnic=F('application_form__applicant_cnic'),
                phone=F('application_form__applicant_phone'),
                father_name=F('application_form__father_name'),
                program_name=F('degree__name'),
                quota_name=F('quota__name'),
                department_name=Subquery(Department.objects.filter(programs__id=OuterRef('degree__id')).values('name')[:1])
            )

        return Response({
            'selected_applicants': selected_applicants.values()
        })

    return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['GET'])
@jwt_authentication_required
def getMeritListProgramsByApplicationId(request, application_id):
    if request.method == 'GET':
        merit_applications = MeritListApplication.objects.filter(application_form_id=application_id)

        if not merit_applications.exists():
            return Response({'programs': []})

        all_program_ids = []
        for ma in merit_applications:
            try:
                ids = ast.literal_eval(ma.program_ids)
                all_program_ids.extend(ids)
            except (ValueError, SyntaxError):
                continue

        # Remove duplicates while preserving order
        seen = set()
        program_ids = [x for x in all_program_ids if not (x in seen or seen.add(x))]

        if not program_ids:
            return Response({'programs': []})

        programs = list(
            Program.objects.filter(id__in=program_ids)
            .prefetch_related('departments')
            .annotate(
                degree_id=F('id'),
                program_name=F('name'),
                department_name=Subquery(Department.objects.filter(programs__id=OuterRef('id')).values('name')[:1]),
                program_type=F('type'),
                program_group=F('group'),
            )
            .values(
                'degree_id',
                'program_name',
                'department_name',
                'program_level',
                'program_type',
                'program_group',
                'degree_abbreviation'
            )
        )

        # Sort according to program_ids order
        programs.sort(key=lambda x: program_ids.index(x['degree_id']))

        return Response({'programs': programs})

    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@jwt_authentication_required
def getMeritListQuotasByApplicationId(request, application_id):
    if request.method == 'GET':

        if not application_id:
            return Response({'error': 'Application ID required'}, status=status.HTTP_400_BAD_REQUEST)

        merit_applications = MeritListApplication.objects.filter(application_form_id=application_id)

        if not merit_applications.exists():
            return Response({'quotas': []})
        all_quota_ids = []
        for ma in merit_applications:
            try:
                id = ma.quota_id
                all_quota_ids.append(id)
            except (ValueError, SyntaxError):
                continue
        # Remove duplicates while preserving order
        seen = set()
        quota_ids = [x for x in all_quota_ids if not (x in seen or seen.add(x))]
        if not quota_ids:
            return Response({'quotas': []})
        quotas = list(
            Quota.objects.filter(id__in=quota_ids)
            .annotate(
                quota_id=F('id'),
                quota_name=F('name')
            )
            .values(
                'quota_id',
                'quota_name',
            )
        )
        # Sort according to quota_ids order
        quotas.sort(key=lambda x: quota_ids.index(x['quota_id']))
        return Response({'quotas': quotas})
    return Response(status=status.HTTP_400_BAD_REQUEST)
      
@api_view(['POST'])
@jwt_authentication_required
@transaction.atomic
def transfer_fee(request):
    if request.method != 'POST':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    user = request.user
    selected_id = request.data.get('application_id')
    new_program_id = int(request.data.get('program_id'))
    new_quota_id = int(request.data.get('quota_id'))
    selected_applicant = Selected_Applicants.objects.filter(id=selected_id).first()
    if not selected_applicant:
        return Response({'error': 'Selected applicant not found'}, status=status.HTTP_404_NOT_FOUND)

    old_program_id = selected_applicant.degree_id
    if old_program_id == new_program_id and selected_applicant.quota_id == new_quota_id:
        return Response({'error': 'Cannot transfer to the same program and quota'}, status=status.HTTP_400_BAD_REQUEST)
    criteria = CampaingProgramCriteria.objects.filter(
        campaign_id=selected_applicant.campaign_id,
        program_id=new_program_id,
        quota_id=new_quota_id,
    ).first()
    seats = criteria.seats if criteria else 0
    paid_vouchers = AdmissionFeeVoucher.objects.filter(
        campaign_id=selected_applicant.campaign_id,
        program_id=new_program_id,
        quota_id= new_quota_id,
        is_paid=1,
        is_cancel=False
    ).distinct('selected_applicant_id').count()
    if paid_vouchers >= seats:
        return Response({"error": "All seats are filled"}, status=status.HTTP_400_BAD_REQUEST)
    # Sum all paid voucher amounts for old program
    paid_vouchers = AdmissionFeeVoucher.objects.filter(
        selected_applicant_id=selected_id,
        program_id=old_program_id,
        quota_id=selected_applicant.quota_id,
        is_paid=1
    ).annotate(
        float_amount=Cast('amount', FloatField())
    )

    total_paid_amount = sum(v.float_amount or 0 for v in paid_vouchers)

    if total_paid_amount == 0:
        return Response({'error': 'No paid vouchers found for old program'}, status=status.HTTP_400_BAD_REQUEST)

    # Get new program fee structure (quota-aware)
    fee_structure = _resolve_admission_fee_structure(
        selected_applicant.campaign_id,
        new_program_id,
        new_quota_id,
    )

    if not fee_structure:
        return Response({'error': 'Fee structure not found for new program and quota category'}, status=status.HTTP_400_BAD_REQUEST)

    new_total_fee = fee_structure.total_fee or 0.0

    # Save old state for logging
    old_selected_applicant = Selected_Applicants.objects.get(id=selected_id)

    # Update applicant details
    new_program = Program.objects.filter(id=new_program_id).first()
    if not new_program:
        return Response({'error': 'New program not found'}, status=status.HTTP_400_BAD_REQUEST)

    first_dept = new_program.departments.first()
    selected_applicant.degree_id = new_program_id
    selected_applicant.department = first_dept
    selected_applicant.campus_id = first_dept.faculty.campus_id if first_dept and first_dept.faculty else None
    selected_applicant.quota_id = new_quota_id
    selected_applicant.selection_remarks = "Transferred"
    selected_applicant.save()

    # Update all vouchers to new program_id
    AdmissionFeeVoucher.objects.filter(selected_applicant_id=selected_id).update(program_id=new_program_id, quota_id=new_quota_id)

    # Log the change
    ApplicationLogs.objects.create(
        application_form_id=selected_applicant.application_form_id,
        message="Application Transferred",
        user_id=request.user_id,
        previous_data=model_to_dict(old_selected_applicant),
        new_data=model_to_dict(selected_applicant)
    )

    # Calculate total to charge
    transfer_fee = 500.0
    difference_amount = max(new_total_fee - total_paid_amount, 0.0)
    total_amount_to_pay = transfer_fee + difference_amount

    # Determine voucher type
    program_group = get_program_group(new_program)
    voucher_type = "semester-fee-morning"
    if program_group == "EVENING":
        voucher_type = "semester-fee-evening"
    if program_group == "WEEKEND":
        voucher_type = "semester-fee-evening"

    # Create a new voucher for transfer fee + difference
    new_voucher = create_voucher_safely(
        application_form_id=selected_applicant.application_form_id,
        selected_applicants=selected_applicant,
        campaign_id=selected_applicant.campaign_id,
        program_id=new_program_id,
        quota_id= new_quota_id,
        due_date=datetime.now() + timedelta(days=2),
        voucher_type=voucher_type,
        amount=total_amount_to_pay
    )

    return Response({
        'success': 'Application transferred. New voucher generated.',
        'voucher_token': new_voucher.url_token,
        'transfer_fee': transfer_fee,
        'paid_amount': total_paid_amount,
        'new_program_fee': new_total_fee,
        'difference_amount': difference_amount,
        'total_to_pay': total_amount_to_pay
    }, status=status.HTTP_200_OK)

@api_view(['POST'])
@jwt_authentication_required
@transaction.atomic
def shift_program(request):
    if request.method != 'POST':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    user = request.user
    selected_id = request.data.get('application_id')
    new_program_id = int(request.data.get('program_id'))
    new_quota_id = int(request.data.get('quota_id'))

    selected_applicant = Selected_Applicants.objects.filter(id=selected_id).first()
    if not selected_applicant:
        return Response({'error': 'Selected applicant not found'}, status=status.HTTP_404_NOT_FOUND)

    old_program_id = selected_applicant.degree_id
    if old_program_id == new_program_id and selected_applicant.quota_id == new_quota_id:
        return Response({'error': 'Cannot shift to the same program and quota'}, status=status.HTTP_400_BAD_REQUEST)

    criteria = CampaingProgramCriteria.objects.filter(
        campaign_id=selected_applicant.campaign_id,
        program_id=new_program_id,
        quota_id=new_quota_id,
    ).first()
    seats = criteria.seats if criteria else 0

    paid_vouchers_count = AdmissionFeeVoucher.objects.filter(
        campaign_id=selected_applicant.campaign_id,
        program_id=new_program_id,
        quota_id=new_quota_id,
        is_paid=1,
        is_cancel=False
    ).distinct('selected_applicant_id').count()

    if paid_vouchers_count >= seats:
        return Response({"error": "All seats are filled"}, status=status.HTTP_400_BAD_REQUEST)

    # Sum all paid voucher amounts for old program
    paid_vouchers = AdmissionFeeVoucher.objects.filter(
        selected_applicant_id=selected_id,
        program_id=old_program_id,
        quota_id=selected_applicant.quota_id,
        is_paid=1
    ).annotate(float_amount=Cast('amount', FloatField()))

    total_paid_amount = sum(v.float_amount or 0 for v in paid_vouchers)

    if total_paid_amount == 0:
        return Response({'error': 'No paid vouchers found for old program'}, status=status.HTTP_400_BAD_REQUEST)

    # Get new program fee structure (quota-aware)
    fee_structure = _resolve_admission_fee_structure(
        selected_applicant.campaign_id,
        new_program_id,
        new_quota_id,
    )

    if not fee_structure:
        return Response({'error': 'Fee structure not found for new program and quota category'}, status=status.HTTP_400_BAD_REQUEST)

    new_total_fee = fee_structure.total_fee or 0.0

    # Save old state for logging
    old_selected_applicant = Selected_Applicants.objects.get(id=selected_id)

    # Update applicant details
    new_program = Program.objects.filter(id=new_program_id).first()
    if not new_program:
        return Response({'error': 'New program not found'}, status=status.HTTP_400_BAD_REQUEST)

    first_dept = new_program.departments.first()
    selected_applicant.degree_id = new_program_id
    selected_applicant.department = first_dept
    selected_applicant.campus_id = first_dept.faculty.campus_id if first_dept and first_dept.faculty else None
    selected_applicant.quota_id = new_quota_id
    selected_applicant.selection_remarks = "Shifted"
    selected_applicant.save()

    # Update all vouchers to new program_id
    AdmissionFeeVoucher.objects.filter(selected_applicant_id=selected_id).update(
        program_id=new_program_id,
        quota_id=new_quota_id
    )

    # Log the change
    ApplicationLogs.objects.create(
        application_form_id=selected_applicant.application_form_id,
        message="Application Shifted",
        user_id=request.user_id,
        previous_data=model_to_dict(old_selected_applicant),
        new_data=model_to_dict(selected_applicant)
    )

    # Calculate if a new voucher is needed
    difference_amount = max(new_total_fee - total_paid_amount, 0.0)
    new_voucher_token = None

    if difference_amount > 0:
        program_group = get_program_group(new_program)
        voucher_type = "semester-fee-morning"
        if program_group == "EVENING":
            voucher_type = "semester-fee-evening"
        if program_group == "WEEKEND":
            voucher_type = "semester-fee-evening"

        new_voucher = create_voucher_safely(
            application_form_id=selected_applicant.application_form_id,
            selected_applicants=selected_applicant,
            campaign_id=selected_applicant.campaign_id,
            program_id=new_program_id,
            quota_id=new_quota_id,
            due_date=datetime.now() + timedelta(days=2),
            voucher_type=voucher_type,
            amount=difference_amount
        )
        new_voucher_token = new_voucher.url_token if new_voucher else None

    return Response({
        'success': 'Application shifted successfully.',
        'voucher_token': new_voucher_token,
        'paid_amount': total_paid_amount,
        'new_program_fee': new_total_fee,
        'difference_amount': difference_amount
    }, status=status.HTTP_200_OK)
    
      
def normalize_phone(phone):
    phone = phone.replace("-", "").replace(" ", "")
    if phone.startswith("0"):
        return "92" + phone[1:]
    elif phone.startswith("92"):
        return phone
    return phone


def generate_human_message(name, merit_list_name):
    portal_link = "https://portal.bzu.edu.pk/admissions/bzu_public_merit_lists"
    templates = [
        f"Hi {name}, congratulations! You’ve been selected in the merit list *{merit_list_name}*. Check details here: {portal_link}",
        f"Dear {name}, you’ve made it to the merit list *{merit_list_name}*! 🎉 Visit: {portal_link} to see your name.",
        f"Great news {name}! You’ve been shortlisted in the merit list *{merit_list_name}*. View the list here: {portal_link}",
        f"{name}, your hard work paid off! You are selected in *{merit_list_name}*. Check now: {portal_link}"
    ]
    return random.choice(templates)


def send_messages_thread(applications, merit_list_name):
    for mla in applications:
        app_form = getattr(mla, "application_form", None)
        if not app_form:
            continue

        try:
            phone = normalize_phone(app_form.applicant_phone)
            name = app_form.name or "Applicant"  # use full_name if you renamed from 'name'
            msg = generate_human_message(name, merit_list_name)

            # Send the message
            send_whatsapp_message(phone, msg)

            # Update the send_msg flag
            mla.msg_send = 1
            mla.save(update_fields=["msg_send"])

        except Exception as e:
            print(f"Error sending message to {phone}: {e}")

        time.sleep(30)  # Delay between messages
        
def send_sms_thread(applications, merit_list_name):
    for mla in applications:
        app_form = getattr(mla, "application_form", None)
        if not app_form:
            continue

        try:
            phone = normalize_phone(app_form.applicant_phone)
            name = app_form.name or "Applicant"  # use full_name if you renamed from 'name'
            msg = generate_human_message(name, merit_list_name)

            # Send the message
            send_lifetimesms_message(phone, msg)

            # Update the send_msg flag
            mla.msg_send = 1
            mla.save(update_fields=["msg_send"])

        except Exception as e:
            print(f"Error sending message to {phone}: {e}")


@api_view(['POST'])
@jwt_authentication_required
def sendWhatsApptoMeritLisApplications(request):
    if request.method != 'POST':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    merit_list_id = request.data.get('merit_list_id')
    if not merit_list_id:
        return Response({'error': 'Merit list ID is required'}, status=status.HTTP_400_BAD_REQUEST)

    # Fetch merit list and applications
    try:
        merit_list = MeritLists.objects.get(id=merit_list_id)
    except MeritLists.DoesNotExist:
        return Response({'error': 'Merit list not found'}, status=status.HTTP_404_NOT_FOUND)

    merit_list_applications = MeritListApplication.objects.select_related('application_form').filter(
        merit_list_id=merit_list_id,msg_send = 0
    )

    if not merit_list_applications.exists():
        return Response({'error': 'No applications found for the given merit list'}, status=status.HTTP_404_NOT_FOUND)

    # Start background thread to send messages
    thread = threading.Thread(target=send_messages_thread, args=(merit_list_applications, merit_list.name))
    thread.start()

    return Response({'status': f'Message sending started for merit list: {merit_list.name}'}, status=status.HTTP_200_OK)

@api_view(['POST'])
@jwt_authentication_required
def sendSmsToMeritLisApplications(request):
    if request.method != 'POST':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    merit_list_id = request.data.get('merit_list_id')
    if not merit_list_id:
        return Response({'error': 'Merit list ID is required'}, status=status.HTTP_400_BAD_REQUEST)

    # Fetch merit list and applications
    try:
        merit_list = MeritLists.objects.get(id=merit_list_id)
    except MeritLists.DoesNotExist:
        return Response({'error': 'Merit list not found'}, status=status.HTTP_404_NOT_FOUND)

    merit_list_applications = MeritListApplication.objects.select_related('application_form').filter(
        merit_list_id=merit_list_id,msg_send = 0
    )

    if not merit_list_applications.exists():
        return Response({'error': 'No applications found for the given merit list'}, status=status.HTTP_404_NOT_FOUND)

    # Start background thread to send messages
    thread = threading.Thread(target=send_messages_thread, args=(merit_list_applications, merit_list.name))
    thread.start()

    return Response({'status': f'Message sending started for merit list: {merit_list.name}'}, status=status.HTTP_200_OK)
  
@api_view(['POST'])
@jwt_authentication_required
@transaction.atomic
def cancelAdmission(request):
    if request.method != 'POST':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    user = request.user
    application_id = request.data.get('application_id')

    if not application_id:
        return Response({'error': 'Application ID is required'}, status=status.HTTP_400_BAD_REQUEST)

    selected_applicant = Selected_Applicants.objects.filter(id=application_id).first()
    if not selected_applicant:
        return Response({'error': 'Selected applicant not found'}, status=status.HTTP_404_NOT_FOUND)

    # Fetch all related vouchers
    vouchers = AdmissionFeeVoucher.objects.filter(selected_applicant_id=application_id)

    if not vouchers.exists():
        return Response({'error': 'No vouchers found for this applicant'}, status=status.HTTP_404_NOT_FOUND)

    # Check if all vouchers are paid
    if not all(v.is_paid == 1 for v in vouchers):
        return Response({'error': 'All vouchers must be paid to cancel admission'}, status=status.HTTP_400_BAD_REQUEST)

    # Store old state for logging
    old_data = model_to_dict(selected_applicant)

    student = Student.objects.filter(selected_applicant_id=selected_applicant.id).first()
    student_id = student.id
    student.is_cancel = True
    student.save()
    # Update selected applicant
    selected_applicant.is_cancel = True
    selected_applicant.selection_remarks = "Cancelled"
    selected_applicant.save()

    # Update all related vouchers
    vouchers.update(is_cancel=True)

    # Log the cancellation
    ApplicationLogs.objects.create(
        application_form_id=selected_applicant.application_form_id,
        message="Admission Cancelled",
        user_id=request.user_id,
        previous_data=old_data,
        new_data=model_to_dict(selected_applicant)
    )

    KafkaOutbox.objects.create(
        topic="admission.student.cancelled",
        key=str(student_id),
        payload={'student_id': student_id},
    )

    return Response({'success': 'Admission cancelled successfully'}, status=status.HTTP_200_OK)

@api_view(['GET'])
@jwt_authentication_required
def getProgramsByMeritList(request, merit_list_id):
    # 1️⃣ Fetch the merit list
    merit_list = MeritLists.objects.filter(id=merit_list_id).first()
    if not merit_list:
        return Response({"error": "Merit list not found"}, status=status.HTTP_404_NOT_FOUND)

    # 2️⃣ Extract program IDs
    program_ids = ast.literal_eval(merit_list.program_ids) if merit_list.program_ids else []

    # 3️⃣ Fetch only 'Evening' programs via ProgramSession
    evening_group = ProgramGroup.objects.filter(group='Evening').first()
    if not evening_group:
        return Response({'programs': []}, status=status.HTTP_200_OK)

    evening_program_ids = ProgramSession.objects.filter(
        program_id__in=program_ids,
        program_group_id=evening_group.id
    ).values_list('program_id', flat=True)

    programs = Program.objects.filter(id__in=evening_program_ids).prefetch_related('departments')

    # Build response
    programs_list = []
    for p in programs:
        first_dept = p.departments.first()
        prog_dict = model_to_dict(p)
        prog_dict["department_name"] = first_dept.name if first_dept else None
        prog_dict["program_group"] = model_to_dict(evening_group)

        programs_list.append(prog_dict)

    return Response({"programs": programs_list}, status=200)


@api_view(['GET'])
@jwt_authentication_required
def getAllApplicationDrafts(request):
    if request.method == 'GET':
        drafts = ApplicationDrafts.objects.all()
        return Response({'drafts': list(drafts.values())}, status=status.HTTP_200_OK)
    return Response(status=status.HTTP_400_BAD_REQUEST)



@api_view(['POST'])
@jwt_authentication_required
def createApplicationDraft(request):
    if request.method == 'POST':
        application_form_id = request.data.get('application_form_id')
        draft_no = request.data.get('draft_no')
        draft_date = request.data.get('draft_date')
        amount = request.data.get('amount')

        if not (application_form_id and draft_no and draft_date and amount is not None):
            return Response({'error': 'Missing required fields'}, status=status.HTTP_400_BAD_REQUEST)

        draft = ApplicationDrafts(
            application_form_id=application_form_id,
            draft_no=draft_no,
            draft_date=draft_date,
            amount=amount
        )
        draft.save()

        return Response({
            'success': 'Draft created successfully',
            'id': draft.id
        }, status=status.HTTP_201_CREATED)
    return Response(status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@jwt_authentication_required
def updateApplicationDraft(request):
    if request.method == 'POST':
        draft_id = request.data.get('id')
        draft = ApplicationDrafts.objects.filter(id=draft_id).first()

        if not draft:
            return Response({'error': 'Draft not found'}, status=status.HTTP_404_NOT_FOUND)

        draft.application_form_id = request.data.get('application_form_id', draft.application_form_id)
        draft.draft_no = request.data.get('draft_no', draft.draft_no)
        draft.draft_date = request.data.get('draft_date', draft.draft_date)
        draft.amount = request.data.get('amount', draft.amount)
        draft.save()

        return Response({'success': 'Draft updated successfully'}, status=status.HTTP_200_OK)
    return Response(status=status.HTTP_400_BAD_REQUEST)


@api_view(['DELETE'])
@jwt_authentication_required
def deleteApplicationDraft(request, draft_id):
    if request.method == 'DELETE':
        draft = ApplicationDrafts.objects.filter(id=draft_id).first()
        if not draft:
            return Response({'error': 'Draft not found'}, status=status.HTTP_404_NOT_FOUND)

        draft.delete()
        return Response({'success': 'Draft deleted successfully'}, status=status.HTTP_200_OK)
    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['PUT'])
@jwt_authentication_required
def updateApplicationDraftStatus(request, draft_id):
    if request.method == 'PUT':
        draft = ApplicationDrafts.objects.filter(id=draft_id).first()
        if not draft:
            return Response({'error': 'Draft not found'}, status=status.HTTP_404_NOT_FOUND)
        if draft.is_cancel == 'True':
            return Response({'error': 'It is already cancel'}, status=status.HTTP_400_BAD_REQUEST)

        draft.is_cancel = True
        draft.save()

        return Response({'success': 'Draft status updated successfully'}, status=status.HTTP_200_OK)
    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
def get_merit_lists_by_form_or_cnic(request):
    try:
        if request.method == 'POST':
            search_query = request.data.get('search_query', '').strip()

            if not search_query:
                return Response({
                    'success': False,
                    'message': 'Search query is required',
                    'meritlists': []
                }, status=status.HTTP_400_BAD_REQUEST)

            # Build filters conditionally
            filters = Q(application_form__applicant_cnic=search_query)

            if search_query.isdigit():
                filters |= Q(application_form__id=int(search_query))

            merit_list_applications = MeritListApplication.objects.filter(
                filters
            ).select_related('merit_list').distinct()

            if not merit_list_applications.exists():
                return Response({
                    'success': True,
                    'message': 'No merit lists found for the provided CNIC or Form Number',
                    'meritlists': []
                }, status=status.HTTP_200_OK)

            merit_lists = []
            seen_merit_list_ids = set()

            for app in merit_list_applications:
                merit_list = app.merit_list
                if merit_list.id not in seen_merit_list_ids:
                    seen_merit_list_ids.add(merit_list.id)
                    merit_lists.append({
                        'id': merit_list.id,
                        'name': merit_list.name,
                        'url_token': merit_list.url_token,
                        'type': merit_list.type,
                        'list_number': merit_list.list_number,
                        'last_date': merit_list.last_date,
                        'is_approve': bool(merit_list.is_approve),
                        'campaign_name': merit_list.campaign.name if merit_list.campaign else None,
                        'program_name': merit_list.program.name if merit_list.program else None,
                        'department_name': merit_list.department.name if merit_list.department else None,
                        'faculty_name': merit_list.department.faculty.name if merit_list.department and hasattr(merit_list.department, 'faculty') and merit_list.department.faculty else None,
                        'quota_name': merit_list.quota.name if merit_list.quota else None,
                    })

            return Response({
                'success': True,
                'message': f'Found {len(merit_lists)} merit list(s)',
                'meritlists': merit_lists
            }, status=status.HTTP_200_OK)

    except Exception as e:
        return Response({
            'success': False,
            'message': f'An error occurred: {str(e)}',
            'meritlists': []
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
@api_view(['DELETE'])
@jwt_authentication_required
def deleteMeritListApplication(request, application_id):
    if request.method == 'DELETE':
        application = MeritListApplication.objects.filter(id=application_id).first()
        if not application:
            return Response({"error": "Merit list application not found"}, status=status.HTTP_404_NOT_FOUND)
        # Delete the application
        application.delete()

        return Response({"success": "Merit list application deleted successfully"}, status=status.HTTP_200_OK)
    
    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
def getEnv(request):
    return Response({
        'NAME': os.getenv('DATABASE_NAME'),  # No fallback; raises an error if not set
        'USER': os.getenv('DATABASE_USER'),
        'HOST': os.getenv('DATABASE_HOST'),
        'PORT': os.getenv('DATABASE_PORT'),
        'SECRET': os.getenv('AUTH_SECRET_KEY')
    })

# myapp/views.py
# import jwt
# from jwt.exceptions import ExpiredSignatureError, InvalidSignatureError, DecodeError, InvalidTokenError
# from django.http import JsonResponse
# from django.conf import settings
# from django.views.decorators.csrf import csrf_exempt
# import json

# SECRET_KEY = settings.AUTH_SECRET_KEY

# @csrf_exempt
# def test_jwt_api(request):
#     """
#     API endpoint to test a JWT token.
#     Accepts POST with JSON: {"token": "<your-jwt-token>"}
#     """
#     if request.method != "POST":
#         return JsonResponse({"error": "Method not allowed. Use POST."}, status=405)

#     try:
#         body = json.loads(request.body)
#         token = body.get("token", "").strip()
#     except Exception:
#         return JsonResponse({"error": "Invalid JSON body."}, status=400)

#     if not token:
#         return JsonResponse({"error": "Token is required in request body."}, status=400)

#     # Decode the token
#     try:
#         decoded = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
#         return JsonResponse({
#             "status": "success",
#             "message": "Token decoded successfully.",
#             "decoded_claims": decoded
#         })

#     except ExpiredSignatureError:
#         return JsonResponse({"status": "error", "message": "Token has expired."}, status=401)

#     except InvalidSignatureError:
#         return JsonResponse({"status": "error", "message": "Invalid token signature."}, status=401)

#     except DecodeError:
#         return JsonResponse({"status": "error", "message": "Token could not be decoded."}, status=401)

#     except InvalidTokenError as e:
#         return JsonResponse({"status": "error", "message": f"Invalid token: {str(e)}"}, status=401)

import re

def generate_code_from_name(name, default="NA"):
    if not name or not isinstance(name, str):
        return default
    cleaned = re.sub(r'[^a-zA-Z0-9\s]', '', str(name)).strip()
    if not cleaned:
        return default
    words = cleaned.split()
    if len(words) == 1:
        w = words[0].upper()
        return w if len(w) <= 4 else w[:3]
    else:
        code = "".join([w[0].upper() for w in words if w])
        return code if code else default

def generate_roll_no(selected_app):
    # 1. Campus Code (generate from campus)
    campus_code = None
    campus = getattr(selected_app, 'campus', None)
    if not campus and getattr(selected_app, 'department', None) and getattr(selected_app.department, 'faculty', None):
        campus = getattr(selected_app.department.faculty, 'campus', None)
    if not campus and getattr(selected_app, 'campaign', None):
        campus = getattr(selected_app.campaign, 'campus', None)
    
    if campus:
        if hasattr(campus, 'code') and getattr(campus, 'code', None):
            campus_code = str(campus.code).strip().upper()
        elif hasattr(campus, 'name') and getattr(campus, 'name', None):
            campus_code = generate_code_from_name(campus.name, default="CMP")
    if not campus_code:
        campus_code = "CMP"

    # 2. Department Code (generate from department name)
    dept_code = None
    department = getattr(selected_app, 'department', None)
    if not department and getattr(selected_app, 'degree', None):
        department = selected_app.degree.departments.first()
    
    if department:
        if hasattr(department, 'name') and getattr(department, 'name', None):
            dept_code = generate_code_from_name(department.name, default="DEPT")
        elif hasattr(department, 'code') and getattr(department, 'code', None):
            dept_code = str(department.code).strip().upper()
    if not dept_code:
        dept_code = "DEPT"

    # 3. Degree Code (program_short_code / program version code / program name)
    degree_code = None
    degree = getattr(selected_app, 'degree', None)
    if degree:
        program_version = Program_Versions.objects.filter(program=degree).first()
        if program_version and getattr(program_version, 'code', None):
            degree_code = str(program_version.code).strip().upper()
        elif program_version and getattr(program_version, 'degree_abbreviation', None):
            degree_code = str(program_version.degree_abbreviation).strip().upper()
        elif hasattr(degree, 'program_short_code') and getattr(degree, 'program_short_code', None):
            degree_code = str(degree.program_short_code).strip().upper()
        elif hasattr(degree, 'code') and getattr(degree, 'code', None):
            degree_code = str(degree.code).strip().upper()
        elif hasattr(degree, 'name') and getattr(degree, 'name', None):
            degree_code = generate_code_from_name(degree.name, default="DEG")
    if not degree_code:
        degree_code = "DEG"

    # Prefix format: CAMPUS-DEPT-DEGREE
    prefix = f"{campus_code}-{dept_code}-{degree_code}"

    with transaction.atomic():
        existing_rolls = Student.objects.filter(
            roll_no__startswith=f"{prefix}-"
        ).values_list('roll_no', flat=True)

        max_num = 0
        for roll in existing_rolls:
            if not roll:
                continue
            try:
                num = int(roll.split('-')[-1])
                if num > max_num:
                    max_num = num
            except (ValueError, IndexError):
                pass

        next_number = max_num + 1
        return f"{prefix}-{next_number:03d}"


def build_student_kafka_payload(student):
    from django.core import serializers
    import json

    def model_to_json_dict(instance):
        if not instance:
            return None
        # Using Django's built-in serializer which is more robust for JSON
        serialized = json.loads(serializers.serialize('json', [instance]))[0]
        fields = serialized['fields']
        fields['id'] = serialized['pk']
        return fields

    application_form = Application_Form.objects.filter(id=student.application_form_id).first()
    selected_applicant = Selected_Applicants.objects.filter(id=student.selected_applicant_id).first()
    
    # Get program session based on program, session and group from selected applicant
    # This ensures we get the correct record even if the direct FK is missing
    department = Department.objects.filter(id=student.department_id).first()
    program = Program.objects.filter(id=selected_applicant.degree_id).first()
    session = Batch.objects.filter(id=selected_applicant.session_id).first()
    group = ProgramGroup.objects.filter(id=selected_applicant.program_group_id).first()
    program_session = student.program_session
    if not program_session and selected_applicant:
        program_session = ProgramSession.objects.filter(
            program_id=selected_applicant.degree_id,
            session_id=selected_applicant.session_id,
            program_group_id=selected_applicant.program_group_id
        ).first()
    
    program_sessions_data = []
    if program_session:
        # Include the assigned program session with group details
        ps_dict = model_to_json_dict(program_session)
        if group:
            ps_dict['group_name'] = group.group
            ps_dict['group_ref_id'] = group.ref_id
        else:
            ps_dict['group_name'] = None
            ps_dict['group_ref_id'] = None
        program_sessions_data.append(ps_dict)

    faculty = Faculty.objects.filter(id=department.faculty_id).first() if department else None
    campus = Campus.objects.filter(id=faculty.campus_id).first() if faculty else None
    
    payload = {
        "event": "admission.student.created",
        "student": model_to_json_dict(student),
        "application": model_to_json_dict(application_form),
        "campus": model_to_json_dict(campus),
        "faculty": model_to_json_dict(faculty),
        "program": model_to_json_dict(program),
        "session": model_to_json_dict(session),
        "program_group": model_to_json_dict(group),
        "department": model_to_json_dict(department),
        "program_sessions": program_sessions_data,
        "selected_applicant": model_to_json_dict(selected_applicant),
        "student_id": student.id,
        "roll_no": student.roll_no,
        "user_id": student.user_id,
        "department_id": student.department_id,
        "application_form_id": student.application_form_id,
        "selected_applicant_id": student.selected_applicant_id,
        "created_at": student.createdAt.isoformat() if student.createdAt else None,
    }
    
    return payload

@api_view(['POST'])
@jwt_authentication_required
@transaction.atomic
def make_student(request):
    application_form_id = request.data.get("app_form_id")

    # 1️⃣ Validate application form
    app_form = Application_Form.objects.filter(id=application_form_id).first()
    if not app_form:
        return Response(
            {"success": False, "message": "Application Form not found"},
            status=status.HTTP_400_BAD_REQUEST
        )

    # 2️⃣ Validate selected applicant
    selected_app = Selected_Applicants.objects.filter(
        application_form_id=app_form.id,
        is_cancel=False
    ).first()

    if not selected_app:
        return Response(
            {"success": False, "message": "Selected Applicant not found"},
            status=status.HTTP_400_BAD_REQUEST
        )

    # 3️⃣ Prevent duplicates
    if Student.objects.filter(application_form_id=app_form.id).exists():
        return Response(
            {"success": False, "message": "Student already exists"},
            status=status.HTTP_409_CONFLICT
        )

    # 4️⃣ Create student
    # Find the corresponding ProgramSession record based on program, session and group
    program_session = ProgramSession.objects.filter(
        program_id=selected_app.degree_id,
        session_id=selected_app.session_id,
        program_group_id=selected_app.program_group_id
    ).first()

    student = Student.objects.create(
        user_id=app_form.user,
        application_form_id=app_form.id,
        selected_applicant_id=selected_app.id,
        department_id=selected_app.department_id if selected_app.department_id else None,
        program_session=program_session,
        roll_no=generate_roll_no(selected_app),
        created_by=request.user_id,
    )

    selected_app.is_added = True
    selected_app.save(update_fields=["is_added"])

    # 5️⃣ Assign Student role in auth service before publishing the student event
    if student.user_id:
        auth_header = request.headers.get("Authorization")
        try:
            assign_student_role_to_user(student.user_id, auth_header=auth_header)
        except Exception as exc:
            raise RuntimeError(f"Failed to assign Student role to user {student.user_id}: {str(exc)}") from exc

    # 6️⃣ Write outbox event (same transaction)
    # Refresh student from DB to ensure fields are correctly typed (e.g. IntegerField is int, not object)
    student.refresh_from_db()
    
    KafkaOutbox.objects.create(
        topic="admission.student.created",
        key=str(student.id),
        payload=build_student_kafka_payload(student),
    )

    # 7️⃣ Return immediately
    return Response(
        {
            "success": True,
            "message": "Student created successfully",
            "student_id": student.id,
            "roll_no": student.roll_no,
        },
        status=status.HTTP_201_CREATED
    )