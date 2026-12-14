import json
from numbers import Number
import re
from django.contrib.auth.models import User
from django.forms import model_to_dict
from rest_framework.decorators import api_view,authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.authtoken.models import Token
from django.db.models import F,Subquery,OuterRef,Max
from django.db.models import Q
from django.utils.text import slugify
from django.core.mail import send_mail
import base64
from microservices.application.models import Application_Form,Application_Form_Academics,Application_Form_Work_Experience,Application_Form_References,Application_Form_Extra_Curricular,Application_Form_Payments,Application_Academics_Issues,Application_Normal_Issues,Application_Form_References, ApplicationPublication,Selected_Applicants,Admission_Type,Admission_Type_Category,Admission_Category,Admission_SubCategory,Countries,ApplicationFormProgram,ApplicationFormTest,MeritListApplication,MeritLists,Instructor,ApplicationLogs
from microservices.application.utils import calculate_campus_test_fee
from microservices.authentication.models import Organization,Additional_User_information,AuthUser
from microservices.campaign.models import Campaign,Campaign_Program,CampaingProgramCriteria
from microservices.degree.models import Program,Degree_Level,Previous_Degree_Level,Degree_Certificate_Title,Specialization,Program_Versions,ProgramGroup, ProgramSession

from microservices.campus.models import Campus
from microservices.department.models import Department
from microservices.entrytest.models import Entry_Test, EntryTestPrograms
from microservices.fee_voucher.models import AdmissionFeeVoucher
from microservices.form.models import Form,Form_Steps,Form_Field,Field,Form_Step_Field
from django.conf import settings
import uuid
import os
from azure.storage.blob import BlobServiceClient, BlobClient, ContainerClient
from azure.core.exceptions import ResourceExistsError
from admissionSystem.utils.decorators import jwt_authentication_required
from .models import Previous_Program_Levels,Previous_Programs,Subject,University
from microservices.quota.models import Quota
from microservices.authentication.models import AuthUser
from microservices.submit_application.models import States, Cities
import calendar
from datetime import datetime, date
from django.utils import timezone
from django.utils.timezone import localtime
from django.db import IntegrityError, transaction
from django.db import connection
from django.core.management.color import no_style
from microservices.kafka.models import KafkaOutbox
from admissionSystem.utils.date_utils import convert_model_dict_to_json_serializable
import ast
# Create your views here.

def _parse_dob_date(dob_value):
    if not dob_value:
        return None
    if isinstance(dob_value, datetime):
        return dob_value.date()
    if isinstance(dob_value, date):
        return dob_value
    raw_dob = str(dob_value).strip().split('T')[0].split(' ')[0]
    for fmt in ('%Y-%m-%d', '%d-%m-%Y', '%m/%d/%Y', '%d/%m/%Y', '%Y/%m/%d', '%d.%m.%Y'):
        try:
            return datetime.strptime(raw_dob, fmt).date()
        except Exception:
            continue
    return None


def _calculate_exact_age_parts(dob_value, reference_date=None):
    dob = _parse_dob_date(dob_value)
    if not dob:
        return None
    today = reference_date or timezone.localdate()
    if dob > today:
        return None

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

    return {'years': years, 'months': months, 'days': days}


def _format_exact_age(parts):
    if not parts:
        return ''

    def _unit(val, singular):
        return f"{val} {singular if val == 1 else singular + 's'}"

    return f"{_unit(parts['years'], 'Year')}, {_unit(parts['months'], 'Month')}, {_unit(parts['days'], 'Day')}"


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
         return f"{domain}media/{folder}/{image_name}"



def upload_to_azure(base64_data, container_name):
    blob_service_client = BlobServiceClient.from_connection_string(f"DefaultEndpointsProtocol=https;AccountName={settings.AZURE_ACCOUNT_NAME};AccountKey={settings.AZURE_ACCOUNT_KEY};")
    
    # Create a container client with the specified container name
    container_client = blob_service_client.get_container_client(container_name)
    
    # If the container doesn't exist, create it
    try:
        container_client.create_container(public_access='container')
    except ResourceExistsError:  # Handle ContainerAlreadyExistsError
        pass
    
    img_str = base64_data.split(';base64,')[-1]
    file_data = base64.b64decode(img_str)
    ext =''
    if base64_data.startswith('data:image/png'):
        ext = 'png'
    elif base64_data.startswith('data:application/pdf'):
        ext = 'pdf'
    else:
        ext = 'jpg'
    # Generate a random filename or use a specific name
    filename = f"image_{uuid.uuid4().hex}.{ext}"
    
    # Upload the file to the container
    blob_client = container_client.get_blob_client(filename)
    blob_client.upload_blob(file_data)
    download_link = f"https://{settings.AZURE_ACCOUNT_NAME}.blob.core.windows.net/{container_name}/{filename}"
    return download_link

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
def testIsBase64(request):
    if(request.method == 'POST'):
        base64_string = request.data.get('base64_string')
        if(isBase64(base64_string)):
            return Response(status=status.HTTP_200_OK)
        else:
            return Response(status=status.HTTP_400_BAD_REQUEST)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
     
# @api_view(['POST'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def submitApplicationForm(request):
#     if(request.method == 'POST'):
#         domain = request.build_absolute_uri("/")
#         application_id = request.data.get('application_id')
#         application_form = Application_Form.objects.filter(id=application_id).first()
#         step_id = request.data.get('step_id')
#         application_step = Application_Step.objects.filter(application=application_form,step=step_id).first()
#         if not application_step: 
#             #create application step
#             Application_Step.objects.create(application=application_form,step=step_id)
#         countApplicationSteps = Application_Step.objects.filter(application=application_form).count()
#         form = Form.objects.filter(id=application_form.campaign.form_id).first()
#         countFormSteps = Form_Steps.objects.filter(form=form).count()
#         if(countApplicationSteps == countFormSteps):
#             is_completed = 1
#         else:
#             is_completed = 0
#         applicant_image =''
#         applicant_cnic_image = ''
#         father_cnic_image = ''
#         user = request.user
#         container_name = str(user.id)+user.first_name+user.last_name
#         container_name =  container_name.lower()
#         # degree_preferences = request.data.get('degree_preferences')
#         first_preference = request.data.get('first_preference')
#         second_preference = request.data.get('second_preference')
#         third_preference = request.data.get('third_preference')
#         admission_type = request.data.get('admission_type')
#         admission_category = request.data.get('admission_category')
#         admission_sub_category = request.data.get('admission_sub_category')
#         title = request.data.get('title')
#         first_name = request.data.get('first_name')
#         last_name = request.data.get('last_name')
#         #if applicant_image not equal to null
#         if (isBase64(request.data.get('applicant_image'))):
#             applicant_image = save_base64_image(request.data.get('applicant_image'),container_name,domain)
#         else:
#             applicant_image = request.data.get('applicant_image')
#         father_name = request.data.get('father_name')
#         gender = request.data.get('gender')
#         dob = request.data.get('dob')
#         marital_status = request.data.get('marital_status')
#         blood_group = request.data.get('blood_group')
#         religion = request.data.get('religion')
#         p_house_no = request.data.get('p_house_no')
#         p_street_no = request.data.get('p_street_no')
#         p_city = request.data.get('p_city')
#         p_country = request.data.get('p_country')
#         p_province = request.data.get('p_province')
#         p_postal_code = request.data.get('p_postal_code')
#         c_house_no = request.data.get('c_house_no')
#         c_street_no = request.data.get('c_street_no')
#         c_city = request.data.get('c_city')
#         c_country = request.data.get('c_country')
#         c_province = request.data.get('c_province')
#         c_postal_code = request.data.get('c_postal_code')
#         emergency_contact_name = request.data.get('emergency_contact_name')
#         emergency_contact_no = request.data.get('emergency_contact_no')
#         applicant_cnic = request.data.get('applicant_cnic')
#         father_cnic = request.data.get('father_cnic')
#         if(isBase64(request.data.get('applicant_cnic_image'))):
#             applicant_cnic_image = save_base64_image(request.data.get('applicant_cnic_image'), container_name,domain)
#         else:
#             applicant_cnic_image = request.data.get('applicant_cnic_image')
#         if (isBase64(request.data.get('father_cnic_image'))):
#             father_cnic_image = save_base64_image(request.data.get('father_cnic_image'), container_name,domain)
#         else:
#             father_cnic_image = request.data.get('father_cnic_image')
#         country_of_permanent_residence = request.data.get('country_of_permanent_residence')
#         nationality = request.data.get('nationality')
#         other_nationality = request.data.get('other_nationality')
#         city_of_birth = request.data.get('city_of_birth')
#         research_area = request.data.get('research_area')
#         research_year = request.data.get('research_year')
#         academics = request.data.get('academics',[])
#         work_experiences = request.data.get('work_experience')
#         extra_curricular = request.data.get('extracurricular_activities')
#         disability = request.data.get('disability')
#         references = request.data.get('references')
#         payment_method = request.data.get('payment_method')
#         voucher_no = request.data.get('voucher_no')
#         form_no = request.data.get('form_no')
#         card_number = request.data.get('card_number')
#         ccv_no = request.data.get('ccv_no')
#         expiry_date = request.data.get('expiry_date')
#         agree = request.data.get('agree')
#         is_paid = request.data.get('is_paid')
#         application_form = Application_Form.objects.filter(id=application_id).first()
#         if(application_form):
#            if(first_preference):
#                 first_preference = Program.objects.filter(id=first_preference.get('degree_id')).first()
#                 application_form.first_preference = first_preference
#            if(second_preference): 
#                second_preference = Program.objects.filter(id=second_preference.get('degree_id')).first()
#                application_form.second_preference = second_preference
#            if(third_preference):
#                third_preference = Program.objects.filter(id=third_preference.get('degree_id')).first()
#                application_form.third_preference = third_preference   
#            if(admission_type):
#                admission_type = Admission_Type.objects.filter(id=admission_type).first()
#                application_form.admission_type = admission_type
#            if(admission_category):
#                admission_category = Admission_Category.objects.filter(id=admission_category).first()
#                application_form.admission_category = admission_category
#            if(admission_sub_category):
#                admission_sub_category = Admission_SubCategory.objects.filter(id=admission_sub_category).first()
#                application_form.admission_sub_category = admission_sub_category
#            if(title != ''):
#                 application_form.title = title
#            if(first_name != ''):     
#                 application_form.first_name = first_name
#            application_form.last_name = last_name
#            application_form.applicant_image = applicant_image
#            application_form.father_name = father_name
#            application_form.gender = gender
#            application_form.dob = dob
#            application_form.marital_status = marital_status
#            application_form.blood_group = blood_group
#            application_form.religion = religion
#            application_form.p_house_no = p_house_no
#            application_form.p_street_no = p_street_no
#            application_form.p_city = p_city
#            application_form.p_country = p_country
#            application_form.p_province = p_province
#            application_form.p_postal_code = p_postal_code
#            application_form.c_house_no = c_house_no
#            application_form.c_street_no = c_street_no
#            application_form.c_city = c_city
#            application_form.c_country = c_country
#            application_form.c_province = c_province
#            application_form.c_postal_code = c_postal_code
#            application_form.emergency_contact_name = emergency_contact_name
#            application_form.emergency_contact_no = emergency_contact_no
#            application_form.applicant_cnic = applicant_cnic
#            application_form.father_cnic = father_cnic
#            application_form.applicant_cnic_image = applicant_cnic_image
#            application_form.father_cnic_image = father_cnic_image
#            application_form.country_of_permanent_residence = country_of_permanent_residence
#            application_form.nationality = nationality
#            application_form.other_nationality = other_nationality
#            application_form.city_of_birth = city_of_birth
#            application_form.research_area = research_area
#            application_form.research_year = research_year
#            application_form.disability = disability
#            application_form.is_completed = is_completed
#            application_form.is_agreed = agree
#            application_form.save()
#            old_academics = Application_Form_Academics.objects.filter(application_form=application_form)
#            old_work_experience = Application_Form_Work_Experience.objects.filter(application_form=application_form)
#            old_extra_curricular = Application_Form_Extra_Curricular.objects.filter(application_form=application_form)
#            old_references = Application_Form_References.objects.filter(application_form=application_form)
#            old_payment = Application_Form_Payments.objects.filter(application_form=application_form)
#            if(old_academics):
#                old_academics.delete()
#            if(old_work_experience):
#                old_work_experience.delete()
#            if(old_extra_curricular):
#                old_extra_curricular.delete()
#            if(old_references):
#                old_references.delete() 
#            if(academics):
#                for academic in academics:
#                      previous_degree_level = Previous_Degree_Level.objects.filter(id=academic.get('previous_degree_level')).first()
#                      degree_certificate_title = Degree_Certificate_Title.objects.filter(id=academic.get('previous_degree_title')).first()
#                      specialization = Specialization.objects.filter(id=academic.get('degree_specialization')).first()
#                      degree_specializations = academic.get('degree_specializations')
#                      previous_degree_titles = academic.get('previous_degree_titles')
#                      result_attactment = academic.get('result_attactments')
#                      if(isBase64(academic.get('result_attactments'))):
#                          result_attactment = save_base64_image(academic.get('result_attactments'), container_name,domain)
#                      else:
#                          result_attactment = academic.get('result_attactments')
                    
#                      academic = Application_Form_Academics.objects.create(
#                          application_form=application_form,
#                          previous_degree_level=previous_degree_level,
#                          degree_certificate_title=degree_certificate_title,
#                          specialization=specialization,
#                          degree_specializations = degree_specializations,
#                          previous_degree_titles = previous_degree_titles,
#                          institute_name = academic.get('institute_name'),
#                          obtained_marks = academic.get('obtained_marks'),
#                          total_marks = academic.get('total_marks'),
#                          year = academic.get('year'),
#                          result_attactments = result_attactment,
#                          awaiting_result = academic.get('awaiting_result'),
#                          roll_no = academic.get('roll_no'),
#                          subjects = academic.get('subjects'),
#                          board_university = academic.get('board_university'),
#                             )
#                      academic.save()
#            if(work_experiences):
#                for work in work_experiences:
#                    work_experience = Application_Form_Work_Experience.objects.create(
#                           application_form=application_form,
#                           city = work.get('city'),
#                           employer = work.get('employer'),
#                           job_category = work.get('job_category'),
#                           position = work.get('position'),
#                           start_date = work.get('start_date'),
#                           end_date = work.get('end_date'),
#                    )
#                    work_experience.save()
#            if(extra_curricular):
#                for extra in extra_curricular:
#                    extra_curricular = Application_Form_Extra_Curricular.objects.create(
#                           application_form=application_form,
#                           activity = extra.get('activity'),
#                           duration = extra.get('duration'),
#                           level = extra.get('level'),
#                           position = extra.get('position'),
#                           type = extra.get('type'),
#                           year = extra.get('year'),
#                    )
#                    extra_curricular.save()
#            if(references):
#                for reference in references:
#                    reference = Application_Form_References.objects.create(
#                           application_form=application_form,
#                           address = reference.get('address'),
#                           comments = reference.get('comments'),
#                           contact_no = reference.get('contact_no'),
#                           email = reference.get('email'),
#                           first_name = reference.get('first_name'),
#                           last_name = reference.get('last_name'),
#                    )
#                    reference.save()
#            if(payment_method == 'card'):
#                if(old_payment):
#                    payment = Application_Form_Payments.objects.filter(application_form=application_form).first()
#                    payment.payment_method = payment_method
#                    payment.card_number = card_number
#                    payment.ccv_no = ccv_no
#                    payment.is_paid = is_paid
#                    payment.save()
#                else:       
#                    payment = Application_Form_Payments.objects.create(
#                                     application_form=application_form,
#                                     payment_method = payment_method,
#                                     card_number = card_number,
#                                     ccv_no = ccv_no,
#                                     expiry_date = expiry_date,
#                                     is_paid = is_paid,
#                             )
#                    payment.save()
#            elif(payment_method == 'voucher'):  
#                if(old_payment):
#                    payment = Application_Form_Payments.objects.filter(application_form=application_form).first()
#                    payment.payment_method = payment_method
#                    payment.voucher_no = voucher_no
#                    payment.form_no = form_no
#                    payment.is_paid = is_paid
#                    payment.save()
#                else:
#                    payment = Application_Form_Payments.objects.create(
#                             application_form=application_form,
#                             payment_method = payment_method,
#                             voucher_no = voucher_no,
#                             form_no = form_no,
#                             is_paid = is_paid,
#                      ) 
#                    payment.save()     
#            context = {
#                 'success': 'Application submitted successfully',
#                 'is_completed': is_completed
#                 }
#            return Response(context)
#         else:
#             return Response(context = {
#                 'error': 'Application not found'
#             },status=status.HTTP_404_NOT_FOUND
#             )
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['POST'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def reSubmitApplicationForm(request):
#     if(request.method == 'POST'):
#         domain = request.build_absolute_uri("/")
#         application_id = request.data.get('application_id')
#         application_form = Application_Form.objects.filter(id=application_id).first()
#             #create application step
#         is_completed = 1
#         applicant_image =''
#         applicant_cnic_image = ''
#         father_cnic_image = ''
#         user = request.user
#         container_name = str(user.id)+user.first_name+user.last_name
#         container_name =  container_name.lower()
#         # degree_preferences = request.data.get('degree_preferences')
#         first_preference = request.data.get('first_preference')
#         second_preference = request.data.get('second_preference')
#         third_preference = request.data.get('third_preference')
#         admission_type = request.data.get('admission_type')
#         admission_category = request.data.get('admission_category')
#         admission_sub_category = request.data.get('admission_sub_category')
#         title = request.data.get('title')
#         first_name = request.data.get('first_name')
#         last_name = request.data.get('last_name')
#         #if applicant_image not equal to null
#         if (isBase64(request.data.get('applicant_image'))):
#             applicant_image = save_base64_image(request.data.get('applicant_image'),container_name,domain)
#         else:
#             applicant_image = request.data.get('applicant_image')
#         father_name = request.data.get('father_name')
#         gender = request.data.get('gender')
#         dob = request.data.get('dob')
#         marital_status = request.data.get('marital_status')
#         blood_group = request.data.get('blood_group')
#         religion = request.data.get('religion')
#         p_house_no = request.data.get('p_house_no')
#         p_street_no = request.data.get('p_street_no')
#         p_city = request.data.get('p_city')
#         p_country = request.data.get('p_country')
#         p_province = request.data.get('p_province')
#         p_postal_code = request.data.get('p_postal_code')
#         c_house_no = request.data.get('c_house_no')
#         c_street_no = request.data.get('c_street_no')
#         c_city = request.data.get('c_city')
#         c_country = request.data.get('c_country')
#         c_province = request.data.get('c_province')
#         c_postal_code = request.data.get('c_postal_code')
#         emergency_contact_name = request.data.get('emergency_contact_name')
#         emergency_contact_no = request.data.get('emergency_contact_no')
#         applicant_cnic = request.data.get('applicant_cnic')
#         father_cnic = request.data.get('father_cnic')
#         if(isBase64(request.data.get('applicant_cnic_image'))):
#             applicant_cnic_image = save_base64_image(request.data.get('applicant_cnic_image'), container_name,domain)
#         else:
#             applicant_cnic_image = request.data.get('applicant_cnic_image')
#         if (isBase64(request.data.get('father_cnic_image'))):
#             father_cnic_image = save_base64_image(request.data.get('father_cnic_image'), container_name,domain)
#         else:
#             father_cnic_image = request.data.get('father_cnic_image')
#         country_of_permanent_residence = request.data.get('country_of_permanent_residence')
#         nationality = request.data.get('nationality')
#         other_nationality = request.data.get('other_nationality')
#         city_of_birth = request.data.get('city_of_birth')
#         research_area = request.data.get('research_area')
#         research_year = request.data.get('research_year')
#         academics = request.data.get('academics',[])
#         work_experiences = request.data.get('work_experience')
#         extra_curricular = request.data.get('extracurricular_activities')
#         disability = request.data.get('disability')
#         references = request.data.get('references')
#         payment_method = request.data.get('payment_method')
#         voucher_no = request.data.get('voucher_no')
#         form_no = request.data.get('form_no')
#         card_number = request.data.get('card_number')
#         ccv_no = request.data.get('ccv_no')
#         expiry_date = request.data.get('expiry_date')
#         agree = request.data.get('agree')
#         is_paid = request.data.get('is_paid')
#         application_form = Application_Form.objects.filter(id=application_id).first()
#         if(application_form):
#            if(first_preference):
#                 first_preference = Program.objects.filter(id=first_preference.get('degree_id')).first()
#                 application_form.first_preference = first_preference
#            if(second_preference): 
#                second_preference = Program.objects.filter(id=second_preference.get('degree_id')).first()
#                application_form.second_preference = second_preference
#            if(third_preference):
#                third_preference = Program.objects.filter(id=third_preference.get('degree_id')).first()
#                application_form.third_preference = third_preference   
#            if(admission_type):
#                admission_type = Admission_Type.objects.filter(id=admission_type).first()
#                application_form.admission_type = admission_type
#            if(admission_category):
#                admission_category = Admission_Category.objects.filter(id=admission_category).first()
#                application_form.admission_category = admission_category
#            if(admission_sub_category):
#                admission_sub_category = Admission_SubCategory.objects.filter(id=admission_sub_category).first()
#                application_form.admission_sub_category = admission_sub_category
#            if(title != ''):
#                 application_form.title = title
#            if(first_name != ''):     
#                 application_form.first_name = first_name
#            application_form.last_name = last_name
#            application_form.applicant_image = applicant_image
#            application_form.father_name = father_name
#            application_form.gender = gender
#            application_form.dob = dob
#            application_form.marital_status = marital_status
#            application_form.blood_group = blood_group
#            application_form.religion = religion
#            application_form.p_house_no = p_house_no
#            application_form.p_street_no = p_street_no
#            application_form.p_city = p_city
#            application_form.p_country = p_country
#            application_form.p_province = p_province
#            application_form.p_postal_code = p_postal_code
#            application_form.c_house_no = c_house_no
#            application_form.c_street_no = c_street_no
#            application_form.c_city = c_city
#            application_form.c_country = c_country
#            application_form.c_province = c_province
#            application_form.c_postal_code = c_postal_code
#            application_form.emergency_contact_name = emergency_contact_name
#            application_form.emergency_contact_no = emergency_contact_no
#            application_form.applicant_cnic = applicant_cnic
#            application_form.father_cnic = father_cnic
#            application_form.applicant_cnic_image = applicant_cnic_image
#            application_form.father_cnic_image = father_cnic_image
#            application_form.country_of_permanent_residence = country_of_permanent_residence
#            application_form.nationality = nationality
#            application_form.other_nationality = other_nationality
#            application_form.city_of_birth = city_of_birth
#            application_form.research_area = research_area
#            application_form.research_year = research_year
#            application_form.disability = disability
#            application_form.is_completed = is_completed
#            application_form.is_agreed = agree
#            application_form.save()
#            old_academics = Application_Form_Academics.objects.filter(application_form=application_form)
#            old_work_experience = Application_Form_Work_Experience.objects.filter(application_form=application_form)
#            old_extra_curricular = Application_Form_Extra_Curricular.objects.filter(application_form=application_form)
#            old_references = Application_Form_References.objects.filter(application_form=application_form)
#            old_payment = Application_Form_Payments.objects.filter(application_form=application_form)
#            if(old_academics):
#                old_academics.delete()
#            if(old_work_experience):
#                old_work_experience.delete()
#            if(old_extra_curricular):
#                old_extra_curricular.delete()
#            if(old_references):
#                old_references.delete() 
#            if(academics):
#                for academic in academics:
#                      previous_degree_level = Previous_Degree_Level.objects.filter(id=academic.get('previous_degree_level')).first()
#                      degree_certificate_title = Degree_Certificate_Title.objects.filter(id=academic.get('previous_degree_title')).first()
#                      specialization = Specialization.objects.filter(id=academic.get('degree_specialization')).first()
#                      degree_specializations = academic.get('degree_specializations')
#                      previous_degree_titles = academic.get('previous_degree_titles')
#                      result_attactment = academic.get('result_attactments')
#                      if(isBase64(academic.get('result_attactments'))):
#                          result_attactment = save_base64_image(academic.get('result_attactments'), container_name,domain)
#                      else:
#                          result_attactment = academic.get('result_attactments')
                    
#                      academic = Application_Form_Academics.objects.create(
#                          application_form=application_form,
#                          previous_degree_level=previous_degree_level,
#                          degree_certificate_title=degree_certificate_title,
#                          specialization=specialization,
#                          degree_specializations = degree_specializations,
#                          previous_degree_titles = previous_degree_titles,
#                          institute_name = academic.get('institute_name'),
#                          obtained_marks = academic.get('obtained_marks'),
#                          total_marks = academic.get('total_marks'),
#                          year = academic.get('year'),
#                          result_attactments = result_attactment,
#                          awaiting_result = academic.get('awaiting_result'),
#                          roll_no = academic.get('roll_no'),
#                          subjects = academic.get('subjects'),
#                          board_university = academic.get('board_university'),
#                             )
#                      academic.save()
#            if(work_experiences):
#                for work in work_experiences:
#                    work_experience = Application_Form_Work_Experience.objects.create(
#                           application_form=application_form,
#                           city = work.get('city'),
#                           employer = work.get('employer'),
#                           job_category = work.get('job_category'),
#                           position = work.get('position'),
#                           start_date = work.get('start_date'),
#                           end_date = work.get('end_date'),
#                    )
#                    work_experience.save()
#            if(extra_curricular):
#                for extra in extra_curricular:
#                    extra_curricular = Application_Form_Extra_Curricular.objects.create(
#                           application_form=application_form,
#                           activity = extra.get('activity'),
#                           duration = extra.get('duration'),
#                           level = extra.get('level'),
#                           position = extra.get('position'),
#                           type = extra.get('type'),
#                           year = extra.get('year'),
#                    )
#                    extra_curricular.save()
#            if(references):
#                for reference in references:
#                    reference = Application_Form_References.objects.create(
#                           application_form=application_form,
#                           address = reference.get('address'),
#                           comments = reference.get('comments'),
#                           contact_no = reference.get('contact_no'),
#                           email = reference.get('email'),
#                           first_name = reference.get('first_name'),
#                           last_name = reference.get('last_name'),
#                    )
#                    reference.save()
#            if(payment_method == 'card'):
#                if(old_payment):
#                    payment = Application_Form_Payments.objects.filter(application_form=application_form).first()
#                    payment.payment_method = payment_method
#                    payment.card_number = card_number
#                    payment.ccv_no = ccv_no
#                    payment.is_paid = is_paid
#                    payment.save()
#                else:       
#                    payment = Application_Form_Payments.objects.create(
#                                     application_form=application_form,
#                                     payment_method = payment_method,
#                                     card_number = card_number,
#                                     ccv_no = ccv_no,
#                                     expiry_date = expiry_date,
#                                     is_paid = is_paid,
#                             )
#                    payment.save()
#            elif(payment_method == 'voucher'):  
#                if(old_payment):
#                    payment = Application_Form_Payments.objects.filter(application_form=application_form).first()
#                    payment.payment_method = payment_method
#                    payment.voucher_no = voucher_no
#                    payment.form_no = form_no
#                    payment.is_paid = is_paid
#                    payment.save()
#                else:
#                    payment = Application_Form_Payments.objects.create(
#                             application_form=application_form,
#                             payment_method = payment_method,
#                             voucher_no = voucher_no,
#                             form_no = form_no,
#                             is_paid = is_paid,
#                      ) 
#                    payment.save()     
#            context = {
#                 'success': 'Application submitted successfully',
#                 'is_completed': is_completed
#                 }
#            return Response(context)
#         else:
#             return Response(context = {
#                 'error': 'Application not found'
#             },status=status.HTTP_404_NOT_FOUND
#             )
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
    

@api_view(['POST'])
@jwt_authentication_required
@transaction.atomic
def submitApplicationFormV2(request):
    if(request.method == 'POST'):
        user = request.user
        # user_name = user[0].get('name').replace(" ","_")
        user_id = request.user_id
        domain = request.build_absolute_uri("/")
        container_name = str(user_id)
        # +user_name
        application_id = request.data.get('application_id')
        application = Application_Form.objects.filter(id=application_id).first()
        print('Application User ID: ', application.user)
        print('Accessor User ID: ', user_id)
        if(application == None):
            return Response(context = {
                'error': 'Application not found'
            },status=status.HTTP_404_NOT_FOUND
            )
        if(int(user_id) != int(application.user)):
            return Response({
                'error': 'You are not authorized to access this application'
            },status=status.HTTP_403_FORBIDDEN
            )
        step = request.data.get('step')
        cnic = request.data.get('cnic')
        date_of_birth = request.data.get('date_of_birth')
        document_type = request.data.get('document_type')
        name = request.data.get('name')
        applicant_signature = request.data.get("signature")
        father_name = request.data.get('father_name')
        father_occupation = request.data.get('father_occupation')
        father_cnic = request.data.get('father_cnic')
        # bzu_registration = request.data.get('bzu_registration')
        gender = request.data.get('gender')
        mark_of_identification = request.data.get('mark_of_identification')
        marital_status = request.data.get('marital_status')
        age = request.data.get('age')
        father_income = request.data.get('father_income')
        blood_group = request.data.get('blood_group')
        postal_address = request.data.get('postal_address')
        nationality = request.data.get('nationality')
        province = request.data.get('province')
        domicile = request.data.get('domicile')
        domicile_district = request.data.get('domicile_district')
        district_province = request.data.get('district_province')
        district_city = request.data.get('district_city')
        city_of_birth = request.data.get('city_of_birth') or request.data.get('place_of_birth')
        religion = request.data.get('religion')
        current_address = request.data.get('current_address')
        permanent_address = request.data.get('permanent_address')
        domicile_documents = request.data.get('domicile_documents', [])
        tel_no = request.data.get('tel_no')
        father_cell_no = request.data.get('father_cell_no')
        mother_name = request.data.get('mother_name')
        applicant_cell_no = request.data.get('applicant_cell_no')
        place_of_stay = request.data.get('place_of_stay')
        hafiz_quran = request.data.get('hafiz_quran')
        applicant_image = request.data.get('applicant_image')
        applicant_cnic_front = request.data.get('applicant_cnic_front')
        applicant_cnic_back = request.data.get('applicant_cnic_back')
        father_cnic_front = request.data.get('father_cnic_front')
        father_cnic_back = request.data.get('father_cnic_back')
        proposal_title = request.data.get('proposal_title')
        instructor_id = request.data.get('supervisor')
        proposal_attachment = request.data.get('proposal_attachment')
        emergency_contact_name = request.data.get('emergency_contact_name')
        emergency_contact_cell_no = request.data.get('emergency_contact_cell_no')
        emergency_contact_address = request.data.get('emergency_contact_address')
        
        if(step == 1):
            if(isBase64(applicant_image)):
                applicant_image = save_base64_image(applicant_image,container_name,domain)
            else:
                applicant_image = applicant_image
            if(isBase64(applicant_cnic_front)):
                applicant_cnic_front = save_base64_image(applicant_cnic_front,container_name,domain)
            else:
                applicant_cnic_front = applicant_cnic_front
            if(document_type == 'cnic'):
                if(isBase64(applicant_cnic_back)):
                    applicant_cnic_back = save_base64_image(applicant_cnic_back,container_name,domain)
                else:
                    applicant_cnic_back = applicant_cnic_back
            if(isBase64(father_cnic_front)):
                father_cnic_front = save_base64_image(father_cnic_front,container_name,domain)
            if(isBase64(father_cnic_back)):
                father_cnic_back = save_base64_image(father_cnic_back,container_name,domain)
            application.step = step
            application.applicant_cnic = cnic
            application.dob = date_of_birth
            application.name = name
            application.signature = applicant_signature
            application.father_name = father_name
            application.father_occupation = father_occupation
            application.father_cnic = father_cnic
            # application.bzu_registration_no = bzu_registration
            application.blood_group = blood_group
            application.mark_of_identification = mark_of_identification
            exact_parts = _calculate_exact_age_parts(date_of_birth)
            application.age = str(exact_parts['years']) if exact_parts is not None else age
            application.postal_address = postal_address
            application.mother_name = mother_name
            application.marital_status = marital_status
            application.father_income = father_income
            application.gender = gender
            application.nationality = nationality
            application.p_province = province or district_province
            application.p_city = domicile or domicile_district
            application.domicile_district = domicile_district
            application.district_province = district_province
            application.district_city = district_city
            if city_of_birth:
                application.city_of_birth = city_of_birth
            application.religion = religion
            application.current_address = current_address
            application.permanent_address = permanent_address
            application.tel_no = tel_no
            application.father_phone = father_cell_no
            application.applicant_phone = applicant_cell_no
            application.place_of_stay = place_of_stay
            application.hafiz_quran = hafiz_quran
            application.need_transport = request.data.get('need_transport')
            application.disability = request.data.get('disability')
            application.applicant_image = applicant_image
            application.applicant_cnic_front = applicant_cnic_front
            application.applicant_cnic_back = applicant_cnic_back
            application.father_cnic_front = father_cnic_front
            application.father_cnic_back = father_cnic_back
            application.emergency_contact_name = emergency_contact_name
            application.emergency_contact_no = emergency_contact_cell_no
            application.emergency_contact_address = emergency_contact_address
            application.save()
            saved_docs = []

            for doc in domicile_documents:
                doc_name = doc.get('name')
                doc_base64 = doc.get('base64')

                if isBase64(doc_base64):
                    doc_base64 = save_base64_image(doc_base64, container_name, domain)

                saved_docs.append({
                    "name": doc_name,
                    "file": doc_base64
                })

            try:
                extras = Application_Form_References.objects.get(application_form=application)
                # Record exists → update
                extras.domicile_documents = saved_docs
                extras.save()

            except Application_Form_References.DoesNotExist:
                # Record does not exist → create
                extras = Application_Form_References.objects.create(
                    application_form=application,
                    domicile_documents=saved_docs
                )
        if step == 2:
            if application.application_type in ['PH.D', 'Phd-5']:
                if isBase64(proposal_attachment):
                    proposal_attachment = save_base64_image(proposal_attachment, container_name, domain)

            application.step = step
            application.is_completed = 0
            application.supervisor = instructor_id
            application.proposal_topic = proposal_title
            application.proposal_attachment = proposal_attachment

            academics = request.data.get('academics')
            publications = request.data.get('publications')

            # remove previous data
            Application_Form_Academics.objects.filter(application_form=application).delete()
            ApplicationPublication.objects.filter(application_form=application).delete()

            for academic in academics:
                type = academic.get('type')
                degree = academic.get('degree')
                university = academic.get('board') if academic.get('board') != "Other" else academic.get('other_board')
                year = academic.get('year')
                roll_no = academic.get('roll_no')
                total_marks = academic.get('total_marks')
                obtain_marks = academic.get('obtain_marks')
                division = academic.get('division')
                exam_pass_in = academic.get('exam_pass_in')
                grade = academic.get('grade')
                percentage = academic.get('percentage')
                major_subject = academic.get('major_subject')
                position = academic.get('position')
                is_result_awaitng = academic.get('is_result_awaitng', False)
                result = academic.get('result')
                subjects = academic.get('subjects', [])  # ✅ whole array

                if isBase64(result):
                    result = save_base64_image(result, container_name, domain)

                Application_Form_Academics.objects.create(
                    application_form=application,
                    type=type,
                    degree=degree,
                    university=university,
                    year=year,
                    roll_no=roll_no,
                    total_marks=total_marks,
                    obtain_marks=obtain_marks,
                    division=division,
                    exam_pass_in=exam_pass_in,
                    grade=grade,
                    percentage=percentage,
                    major_subject=major_subject,
                    position=position,
                    is_result_awaitng=is_result_awaitng,
                    result=result,
                    subjects=subjects,  # ✅ save full array here
                )

            # Publications
            for publication in publications:
                ApplicationPublication.objects.create(
                    application_form=application,
                    title=publication.get('title'),
                    name_of_journal=publication.get('name_of_journal'),
                    year=publication.get('year'),
                    volume=publication.get('volume'),
                    page_nos=publication.get('page_nos'),
                    issue=publication.get('issue'),
                    hec_recognized=publication.get('hec_recognized')
                )

            application.save()


        if(step == 3):
            old_program = ApplicationFormProgram.objects.filter(application_form=application)
            if(old_program):
                old_program.delete()
                
            application.step = step
            
            programs = request.data.get('programs')
            for program in programs:
                program_id = program.get('program_id')
                obj_program = Program.objects.filter(id=program_id).first()
                quota_id = program.get('quota_id')
                test_required = program.get('test_required')
                test_name = program.get('test_name')
                program_type = program.get('program_type')
                quota = Quota.objects.filter(id=quota_id).first()
                application_program = ApplicationFormProgram.objects.create(application_form=application,program=obj_program,quota=quota,test_required=test_required,test_name=test_name,study_option=program_type)
                application_program.save()
            application.save()
        if(step == 4):
            application.step = step
            application.is_completed = 0
            old_tests = ApplicationFormTest.objects.filter(application_form=application)
            if(old_tests):
                old_tests.delete()
            tests = request.data.get('tests')
            for test in tests:
                test_type = test.get('type')
                roll_no = test.get('roll_no')
                total_marks = test.get('total_marks')
                obtain_marks = test.get('obtain_marks')
                test_date = test.get('test_date')
                application_test = ApplicationFormTest.objects.create(application_form=application,type=test_type,roll_no=roll_no,total_marks=total_marks,obtain_marks=obtain_marks,test_date=test_date)
                application_test.save()
            application.save()
        if(step == 5):
            old_payment = Application_Form_Payments.objects.filter(application_form=application)
            if(old_payment):
                old_payment.delete()
            application.step = step
            application.is_completed = 1
            form_no = request.data.get('form_no')
            voucher_no = request.data.get('voucher_no')
            payment_method = request.data.get('payment_method')
            is_agreed = request.data.get('is_agreed')
            is_paid = request.data.get('is_paid')
            application.is_agreed = is_agreed
            application_payment = Application_Form_Payments.objects.create(application_form=application,form_no=form_no,voucher_no=voucher_no,payment_method=payment_method,is_paid=is_paid)
            application_payment.save()
            KafkaOutbox.objects.create(topic="admission.application_form.created",key=str(application.id),payload=convert_model_dict_to_json_serializable({"application_form": model_to_dict(application)}))
            application.save()
        context = {
            'success': 'Application submitted successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@jwt_authentication_required
def getDegreesinCampaign(request, application_id):
    if request.method != 'GET':
        return Response({'error': 'Invalid request method'}, status=status.HTTP_400_BAD_REQUEST)

    application = Application_Form.objects.filter(id=application_id).first()
    if not application:
        return Response({'error': 'Application not found'}, status=status.HTTP_404_NOT_FOUND)

    # Determine program_level
    program_level_map = {
        "Undergraduate": "Undergraduate (BS Programs)",
        "Undergraduate-5": "5th Semester",
        "Postgraduate": "Graduate (MS, M-Phil Programs)",
        "Postgraduate-5": "Graduate (MS, M-Phil Programs)",
        "PH.D": "Doctorate (PhD Programs)",
        "Phd-5": "Doctorate (PhD Programs)"
    }
    program_level = program_level_map.get(application.application_type, "Undergraduate (BS Programs)")

    campaign_id = application.campaign_id

    # Step 1: Get valid program versions
    program_versions = Program_Versions.objects.filter(program_level=program_level, program__campaign_program__campaign_id=campaign_id)
    valid_program_ids = [pv.program_id for pv in program_versions]

    # Step 2: Filter campaign programs based on valid program_ids
    campaign_programs = Campaign_Program.objects.filter(
        campaign_id=campaign_id,
        program_id__in=valid_program_ids
    ).select_related('program').prefetch_related('program__departments__faculty')

    data = []

    for campaign_program in campaign_programs:
        program = campaign_program.program
        first_dept = program.departments.first()
        
        program_name = program.name
        department_id = first_dept.id if first_dept else None
        faculty_id = first_dept.faculty_id if first_dept and first_dept.faculty else None
        campus_id = first_dept.faculty.campus_id if first_dept and first_dept.faculty and first_dept.faculty.campus_id else None
        department_name = ", ".join([d.name for d in program.departments.all()])
        faculty_name = first_dept.faculty.name if first_dept and first_dept.faculty else None
        criterias = CampaingProgramCriteria.objects.filter(
            campaign_id=campaign_id,
            program_id=campaign_program.program_id
        ).annotate(quota_name=F('quota__name'))

        # Find program max_age across criteria
        program_max_age = None
        for c in criterias:
            if getattr(c, 'max_age', None) is not None and float(c.max_age or 0) > 0:
                m_age = float(c.max_age)
                if program_max_age is None or m_age < program_max_age:
                    program_max_age = m_age

        application_academics = Application_Form_Academics.objects.filter(application_form_id=application_id)
        criterias_data = []

        for criteria in criterias:
            eligible = True
            reason = None
            required_programs = []
            required_subjects = []

            # Age check (prefer exact calendar age calculated from DOB)
            exact_age_parts = _calculate_exact_age_parts(application.dob)
            calc_age = exact_age_parts['years'] if exact_age_parts is not None else None
            if calc_age is None and application.age:
                try:
                    calc_age = int(float(str(application.age).strip()))
                except Exception:
                    pass

            crit_max_age = float(criteria.max_age) if getattr(criteria, 'max_age', None) is not None and float(criteria.max_age or 0) > 0 else program_max_age

            if crit_max_age is not None and calc_age is not None:
                if calc_age > crit_max_age:
                    quota_name_lower = (criteria.quota_name or '').strip().lower()
                    is_self_finance = "self finance" in quota_name_lower or "self-finance" in quota_name_lower
                    if not is_self_finance:
                        eligible = False
                        age_display = _format_exact_age(exact_age_parts) or str(calc_age)
                        reason = f"Applicant age ({age_display}) exceeds maximum allowed age ({int(crit_max_age)}). Only Self Finance quota is available."

            # Required programs
            try:
                if criteria.required_program:
                    sanitized_programs = criteria.required_program.replace("'", '"')
                    required_programs = json.loads(sanitized_programs)
                    required_programs = [prog for prog in required_programs if prog.strip()]
                    if "Equivalent / Others" in required_programs:
                        required_programs = []
            except json.JSONDecodeError:
                required_programs = []

            # Required subjects
            try:
                if criteria.required_subjects:
                    sanitized_subjects = criteria.required_subjects.replace("'", '"')
                    required_subjects = json.loads(sanitized_subjects)
            except json.JSONDecodeError:
                required_subjects = []

            # Program eligibility (only check if still eligible)
            if eligible:
                best_academic = None
                max_achieved_val = 0
                min_marks_val = float(criteria.min_marks or 0)

                if required_programs:
                    for program_id_req in required_programs:
                        academic = application_academics.filter(degree=program_id_req).first()
                        if academic:
                            ob_marks = float(academic.obtain_marks or 0)
                            tot_marks = float(academic.total_marks or 1)
                            perc = (ob_marks / tot_marks) * 100 if tot_marks > 0 else 0

                            if min_marks_val > 100:
                                if ob_marks > max_achieved_val:
                                    max_achieved_val = ob_marks
                                    best_academic = academic
                            else:
                                if perc > max_achieved_val:
                                    max_achieved_val = perc
                                    best_academic = academic

                    matched_program_academic = best_academic
                    if min_marks_val > 0:
                        if min_marks_val > 100:
                            if max_achieved_val < min_marks_val:
                                eligible = False
                                reason = f"Required program marks below {int(min_marks_val)}. Achieved: {int(max_achieved_val)}."
                        else:
                            if max_achieved_val < min_marks_val:
                                eligible = False
                                reason = f"Required program marks below {min_marks_val}%. Achieved: {max_achieved_val:.2f}%."
                    if max_achieved_val == 0:
                        eligible = False
                        reason = f"No matching degree found for required programs: {', '.join(required_programs)}."
                else:
                    type_map = {
                        "Undergraduate": "inter",
                        "Undergraduate-5": "bsc",
                        "Postgraduate": "bs",
                        "Postgraduate-5": "ma",
                        "PH.D": "mphil",
                        "Phd-5": "mphil"
                    }
                    academic_type = type_map.get(application.application_type)
                    if academic_type:
                        academic = application_academics.filter(type=academic_type).first()
                        if academic:
                            ob_marks = float(academic.obtain_marks or 0)
                            tot_marks = float(academic.total_marks or 1)
                            perc = (ob_marks / tot_marks) * 100 if tot_marks > 0 else 0
                            min_marks_val = float(criteria.min_marks or 0)
                            if min_marks_val > 0:
                                if min_marks_val > 100:
                                    if ob_marks < min_marks_val:
                                        eligible = False
                                        reason = f"Required program marks below {int(min_marks_val)}. Achieved: {int(ob_marks)}."
                                else:
                                    if perc < min_marks_val:
                                        eligible = False
                                        reason = f"Required program marks below {min_marks_val}%. Achieved: {perc:.2f}%."

            # Subject eligibility
            if eligible and required_subjects and matched_program_academic:
                for subject in required_subjects:
                    subject_name = subject.get('subject')
                    min_marks = float(subject.get('marks', 0))
                    obtained_marks = None
                    total_marks = None

                    # Check matched academic subjects
                    if matched_program_academic.elective_subject_one == subject_name:
                        obtained_marks = float(matched_program_academic.one_obtain_marks)
                        total_marks = float(matched_program_academic.one_total_marks)
                    elif matched_program_academic.elective_subject_two == subject_name:
                        obtained_marks = float(matched_program_academic.two_obtain_marks)
                        total_marks = float(matched_program_academic.two_total_marks)
                    elif matched_program_academic.elective_subject_three == subject_name:
                        obtained_marks = float(matched_program_academic.three_obtain_marks)
                        total_marks = float(matched_program_academic.three_total_marks)

                    if obtained_marks is not None and total_marks is not None:
                        percentage = (obtained_marks / total_marks) * 100
                        if percentage < min_marks:
                            eligible = False
                            reason = f"Subject {subject_name} requires at least {min_marks}%. Achieved: {percentage:.2f}%."
                            break
                    else:
                        eligible = False
                        reason = f"Subject {subject_name} missing in academic records."
                        break

            criterias_data.append({
                'quota_id': criteria.quota_id,
                'quota_name': criteria.quota_name,
                'test_required': criteria.test_required,
                'test_datetime': criteria.test_datetime,
                'test_name': criteria.test_name,
                'eligible': eligible,
                'reason': reason if not eligible else None,
            })

        # Program description
        criteria_obj = CampaingProgramCriteria.objects.filter(
            program_id=campaign_program.program_id,
            campaign_id=campaign_id
        ).first()
        description = criteria_obj.description if criteria_obj else ""
        enable_course_work_option = criteria_obj.enable_course_work_option if criteria_obj else 0

        data.append({
            'program_name': program_name,
            'faculty_name': faculty_name,
            'department_name': department_name,
            'description': description,
            "program_level": program_level,
            "department_id": department_id,
            "faculty_id": faculty_id,
            "campus_id": campus_id,
            'program_id': campaign_program.program_id,
            'criterias': criterias_data,
            'enable_course_work_option': enable_course_work_option,
        })

    return Response({'degrees': data}, status=status.HTTP_200_OK)

@api_view(['GET'])
@jwt_authentication_required
def getDegreesinCampaignV2(request, application_id):
    if request.method == 'GET':
        application = Application_Form.objects.filter(id=application_id).first()
        if application:
            campaign_id = application.campaign_id
            campaign_programs = Campaign_Program.objects.filter(campaign_id=campaign_id).select_related('program').prefetch_related('program__departments')

            departments = {}

            # Iterate over the campaign programs to structure the response
            for campaign_program in campaign_programs:
                program = campaign_program.program
                # A program can belong to multiple departments, group it under each
                program_departments = program.departments.all()
                if not program_departments:
                    # Handle programs with no departments if necessary
                    continue
                
                for department in program_departments:
                    department_id = department.id
                    if department_id not in departments:
                        departments[department_id] = {
                            "id": department_id,
                            "name": department.name,
                            "programs": []
                        }
                    departments[department_id]["programs"].append({
                    "id": program.id,
                    "code": program.code,
                    "name": program.name,
                    "duration": program.duration,
                    "description": program.description,
                    "department_id": department_id,
                    "degree_abbreviation": program.degree_abbreviation,
                    "credit_hours": program.credit_hours,
                    "status": program.status,
                    "program_level": program.program_level,
                    "type": program.type,
                    "group": get_program_group(program),
                    "createdAt": program.created_at,
                    "updatedAt": program.updated_at
                })

            # Convert dictionary to list of departments
            context = list(departments.values())
            return Response(context)
        else:
            return Response(status=status.HTTP_400_BAD_REQUEST)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
    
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

def calculate_voucher_amount(application, campaign):
    # Step 1: Get all program IDs selected in the application
    selected_programs = ApplicationFormProgram.objects.filter(application_form=application)
    program_ids = selected_programs.values_list('program_id', flat=True).distinct()

    # Step 2: Calculate any Campus Test fee required by the selected programs.
    _, test_fee = calculate_campus_test_fee(application, campaign)

    # Step 4: Count preferences based on unique base program names
    unique_base_names = set()

    # Use ProgramSession to find the group
    program_sessions = ProgramSession.objects.filter(program_id__in=program_ids)
    groups_map = {pg.id: pg.group for pg in ProgramGroup.objects.filter(id__in=program_sessions.values_list('program_group_id', flat=True))}
    
    program_groups = {
        ps.program_id: groups_map.get(ps.program_group_id)
        for ps in program_sessions
    }


    for app_prog in selected_programs:
        if app_prog.program and app_prog.program.name:
            program_name = app_prog.program.name
            group = program_groups.get(app_prog.program_id, None)  # Safe fetch
            base_name = extract_program_details(program_name, group)["base_name"]
            unique_base_names.add(base_name)

    total_preferences = len(unique_base_names)

    included_preferences = campaign.included_preferences
    online_price = float(campaign.online_price)
    extra_price = float(campaign.extra_price_per_preference)

    extra_preferences = max(0, total_preferences - included_preferences)
    preference_fee = online_price + (extra_preferences * extra_price)

    # Final amount = preference fee + test fee
    amount = preference_fee + test_fee

    return amount

@api_view(['GET'])
@jwt_authentication_required
def getApplicationByID(request, application_id):
    user = request.user
    user_id = request.user_id

    # Auth user info
    auth_user = AuthUser.objects.filter(id=user_id).first()
    email = auth_user.email if auth_user else ""

    # Application
    application = Application_Form.objects.filter(id=application_id).first()
    if not application:
        return Response({"error": "Application not found"}, status=status.HTTP_404_NOT_FOUND)

    # Authorization check
    if str(user_id) != str(application.user):
        return Response({"error": "You are not authorized to access this application"})

    # Campaign & Instructor
    campaign = Campaign.objects.filter(id=application.campaign_id).first()
    instructor = Instructor.objects.filter(id=application.instructor_id).first()
    instructor_name = AuthUser.objects.filter(id=instructor.user_id).first().name if instructor else None

    # Paid vouchers
    paid_vouchers = AdmissionFeeVoucher.objects.filter(application_form=application, is_paid=True)
    total_paid_amount = sum(float(v.amount) for v in paid_vouchers)
    is_paid = 1 if paid_vouchers.exists() else 0

    # Expected amount
    calculated_amount = calculate_voucher_amount(application, campaign)
    is_amount_greater_or_less = 1 if float(total_paid_amount) < float(calculated_amount) else 0

    # -------------------- Application Basic Info -------------------- #
    data = {
        'id': application.id,
        'batch_name': application.campaign.batch.name,
        'application_type': application.application_type,
        'step': application.step,
        'applicant_cnic': application.applicant_cnic,
        'dob': application.dob,
        'age': application.age,
        'exact_age_parts': _calculate_exact_age_parts(application.dob),
        'exact_age': _format_exact_age(_calculate_exact_age_parts(application.dob)),
        'name': application.name,
        'email': email,
        'father_name': application.father_name,
        'father_occupation': application.father_occupation,
        'father_income': application.father_income,
        'father_cnic': application.father_cnic,
        'signature': application.signature,
        'bzu_registration': application.bzu_registration_no,
        'gender': application.gender,
        'nationality': application.nationality,
        'province': application.p_province,
        'domicile': application.p_city,
        'domicile_district': application.domicile_district,
        'district_province': application.district_province,
        'district_city': application.district_city,
        'city_of_birth': application.city_of_birth,
        'religion': application.religion,
        'current_address': application.current_address,
        'permanent_address': application.permanent_address,
        'tel_no': application.tel_no,
        'father_phone': application.father_phone,
        'applicant_phone': application.applicant_phone,
        'place_of_stay': application.place_of_stay,
        'hafiz_quran': application.hafiz_quran,
        'applicant_image': application.applicant_image,
        'marital_status': application.marital_status,
        'blood_group': application.blood_group,
        'postal_address': application.postal_address,
        'mother_name': application.mother_name,
        'mark_of_identification': application.mark_of_identification,
        'applicant_cnic_front': application.applicant_cnic_front,
        'applicant_cnic_back': application.applicant_cnic_back,
        'father_cnic_front': application.father_cnic_front,
        'father_cnic_back': application.father_cnic_back,
        'domicile_district': application.domicile_district,
        'district_province': application.district_province,
        'district_city': application.district_city,
        'city_of_birth': application.city_of_birth,
        'emergency_contact_name': application.emergency_contact_name,
        'emergency_contact_no': application.emergency_contact_no,
        'emergency_contact_address': application.emergency_contact_address,
        'need_transport': application.need_transport,
        'disability': application.disability,
        'is_completed': application.is_completed,
        'max_preferences': application.campaign.max_preferences,
        'included_preferences': application.campaign.included_preferences,
        'extra_price_per_preference': application.campaign.extra_price_per_preference,
        'online_price': application.campaign.online_price,
        'is_agreed': application.is_agreed,
        'instructor_id': application.instructor_id,
        'instructor_name': application.supervisor,
        'proposal_title': application.proposal_topic,
        'proposal_attachment': application.proposal_attachment,
        'is_paid': is_paid,
        'campus_id': {'value': application.campaign.campus_id, 'label': application.campaign.campus.name},
        'is_amount_greater_or_less': is_amount_greater_or_less,
    }

    # -------------------- Academics -------------------- #
    academics = Application_Form_Academics.objects.filter(application_form=application).order_by('id')
    academics_data = []
    for academic in academics:
        try:
            # Attempt normal JSON load first
            subjects = json.loads(academic.subjects) if academic.subjects else []
        except Exception:
            try:
                # Fallback for single-quoted Python-like string
                subjects = ast.literal_eval(academic.subjects) if academic.subjects else []
            except Exception:
                subjects = []
        academics_data.append({
            "type": academic.type,
            "degree": academic.degree,
            "board": academic.university,
            "year": academic.year,
            "roll_no": academic.roll_no,
            "total_marks": academic.total_marks,
            "obtain_marks": academic.obtain_marks,
            "division": academic.division,
            "exam_pass_in": academic.exam_pass_in,
            "grade": academic.grade,
            "percentage": academic.percentage,
            "major_subject": academic.major_subject,
            "position": academic.position,
            "elective_subject_one": academic.elective_subject_one,
            "elective_subject_one_total_marks": academic.one_total_marks,
            "elective_subject_one_obtain_marks": academic.one_obtain_marks,
            "elective_subject_two": academic.elective_subject_two,
            "elective_subject_two_total_marks": academic.two_total_marks,
            "elective_subject_two_obtain_marks": academic.two_obtain_marks,
            "elective_subject_three": academic.elective_subject_three,
            "elective_subject_three_total_marks": academic.three_total_marks,
            "elective_subject_three_obtain_marks": academic.three_obtain_marks,
            "result": academic.result,
            "is_result_awaitng": academic.is_result_awaitng,
            "subjects": subjects,
        })

    # -------------------- Publications -------------------- #
    publications = ApplicationPublication.objects.filter(application_form=application).order_by('id')
    publications_data = [{
        "title": pub.title,
        "name_of_journal": pub.name_of_journal,
        "year": pub.year,
        "volume": pub.volume,
        "page_nos": pub.page_nos,
        "issue": pub.issue,
        "hec_recognized": pub.hec_recognized
    } for pub in publications]

    # -------------------- Programs -------------------- #
    programs_qs = ApplicationFormProgram.objects.filter(application_form=application).select_related('program', 'quota').prefetch_related('program__departments')
    program_ids = [p.program_id for p in programs_qs]

    # Map program_id → program_level (Program_Versions) and group (ProgramGroup)
    program_versions = Program_Versions.objects.filter(program_id__in=program_ids)
    program_version_map = {pv.program_id: pv.program_level for pv in program_versions}

    # Use ProgramSession to find the group
    program_sessions = ProgramSession.objects.filter(program_id__in=program_ids)
    groups_map = {pg.id: pg.group for pg in ProgramGroup.objects.filter(id__in=program_sessions.values_list('program_group_id', flat=True))}
    
    program_group_map = {
        ps.program_id: groups_map.get(ps.program_group_id)
        for ps in program_sessions
    }


    program_ids_list = []
    program_data_list = []

    for prog in programs_qs:
        program_level = program_version_map.get(prog.program_id, None)
        group = program_group_map.get(prog.program_id, None)
        enable_course_work_option = 0
        criteria = CampaingProgramCriteria.objects.filter(campaign_id=application.campaign_id, program_id=prog.program_id).first()
        if criteria:
            enable_course_work_option = criteria.enable_course_work_option

        program_quota = {
            "quota_id": prog.quota_id,
            "program_id": prog.program_id,
            "test_required": prog.test_required,
            "test_name": prog.test_name,
            "program_name": prog.program.name if prog.program else None,
            "quota_name": prog.quota.name if prog.quota else None,
            "program_group": group,
            "department_name": ", ".join([dept.name for dept in prog.program.departments.all()]) if prog.program else None,
            "program_type": prog.study_option,
            "enable_course_work_option": enable_course_work_option,
            "program_level": program_level
        }
        program_ids_list.append(program_quota)

        program_data_list.append({
            "program_id": prog.program_id,
            "quota_id": prog.quota_id,
            "quota_name": prog.quota.name if prog.quota else None,
            "program_name": prog.program.name if prog.program else None,
            "program_group": group,
            "program_type": prog.study_option,
            "program_level": program_level
        })

    # -------------------- Tests -------------------- #
    tests = ApplicationFormTest.objects.filter(application_form=application).order_by('id')
    test_data = [{
        "type": test.type,
        "roll_no": test.roll_no,
        "total_marks": test.total_marks,
        "obtain_marks": test.obtain_marks,
        "test_date": test.test_date
    } for test in tests]

    # -------------------- Payment -------------------- #
    payment_obj = Application_Form_Payments.objects.filter(application_form=application).first()
    payment_data = {
        "form_no": payment_obj.form_no if payment_obj else None,
        "voucher_no": payment_obj.voucher_no if payment_obj else None,
        "payment_method": payment_obj.payment_method if payment_obj else None,
        "is_paid": is_paid
    }

    # -------------------- Entry Test -------------------- #
    entry_test_id = campaign.entry_test_id
    entry_test = Entry_Test.objects.filter(id=entry_test_id).first()
    entry_test_data = {
        "entry_test_type": entry_test.type if entry_test else None,
        "entry_test_date": entry_test.date if entry_test else None,
        "entry_test_location": entry_test.location if entry_test else None
    }

    # ------------------- Application Form References ------------------- #
    application_reference = Application_Form_References.objects.filter(application_form_id=application_id).first()
    reference_data = []
    if application_reference:
        reference_data = model_to_dict(application_reference)
    context = {
        'application': data,
        'academics': academics_data,
        'publications': publications_data,
        'programs': program_ids_list,
        'program_data': program_data_list,
        'tests': test_data,
        'payment': payment_data,
        'entry_test': entry_test_data,
        'paid_vouchers': paid_vouchers.values(),
        'application_references': reference_data
    }

    return Response(context)

@api_view(['GET'])
@jwt_authentication_required
def getApplicationByIDAdmin(request, application_id):
    user = request.user
    user_id = request.user_id

    # Fetch Application
    application = Application_Form.objects.filter(id=application_id).first()
    if not application:
        return Response({"error": "Application not found"}, status=status.HTTP_400_BAD_REQUEST)

    # User Additional Info
    additional_info = Additional_User_information.objects.filter(user=application.user).first()
    campus_info = Campus.objects.filter(id=additional_info.campus_id).first() if additional_info else None

    # Auth User Email
    auth_user = AuthUser.objects.filter(id=application.user).first()
    email = auth_user.email if auth_user else ""

    # Campaign Info
    campaign = Campaign.objects.filter(id=application.campaign_id).first()

    # Instructor
    instructor_name = None
    if application.instructor_id:
        instructor = Instructor.objects.filter(id=application.instructor_id).first()
        if instructor:
            instructor_user = AuthUser.objects.filter(id=instructor.user_id).first()
            instructor_name = instructor_user.name if instructor_user else None

    # ---------------- Payment Section ---------------- #
    paid_vouchers = AdmissionFeeVoucher.objects.filter(application_form=application, is_paid=True)
    vouchers = AdmissionFeeVoucher.objects.filter(application_form=application)
    total_paid_amount = sum(float(v.amount) for v in paid_vouchers)
    is_paid = 1 if paid_vouchers.exists() else 0

    calculated_amount = calculate_voucher_amount(application, campaign)
    is_amount_greater_or_less = 1 if float(total_paid_amount) < float(calculated_amount) else 0

    # ---------------- Application Data ---------------- #
    data = {
        'id': application.id,
        'batch_name': application.campaign.batch.name if application.campaign and application.campaign.batch else None,
        'application_type': application.application_type,
        'step': application.step,
        'applicant_cnic': application.applicant_cnic,
        'dob': application.dob,
        'name': application.name,
        'age': application.age,
        'exact_age_parts': _calculate_exact_age_parts(application.dob),
        'exact_age': _format_exact_age(_calculate_exact_age_parts(application.dob)),
        'email': email,
        'father_name': application.father_name,
        'father_occupation': application.father_occupation,
        'father_income': application.father_income,
        'father_cnic': application.father_cnic,
        'bzu_registration': application.bzu_registration_no,
        'gender': application.gender,
        'province': application.p_province,
        'blood_group': application.blood_group,
        'nationality': application.nationality,
        'domicile': application.p_city,
        'domicile_district': application.domicile_district,
        'district_province': application.district_province,
        'district_city': application.district_city,
        'city_of_birth': application.city_of_birth,
        'religion': application.religion,
        'campus_name': campus_info.name if campus_info else None,
        'current_address': application.current_address,
        'permanent_address': application.permanent_address,
        'tel_no': application.tel_no,
        'father_phone': application.father_phone,
        'applicant_phone': application.applicant_phone,
        'place_of_stay': application.place_of_stay,
        'hafiz_quran': application.hafiz_quran,
        'applicant_image': application.applicant_image,
        'applicant_cnic_front': application.applicant_cnic_front,
        'applicant_cnic_back': application.applicant_cnic_back,
        'father_cnic_front': application.father_cnic_front,
        'father_cnic_back': application.father_cnic_back,
        'domicile_district': application.domicile_district,
        'district_province': application.district_province,
        'district_city': application.district_city,
        'city_of_birth': application.city_of_birth,
        'emergency_contact_name': application.emergency_contact_name,
        'emergency_contact_no': application.emergency_contact_no,
        'emergency_contact_address': application.emergency_contact_address,
        'need_transport': application.need_transport,
        'disability': application.disability,
        'is_completed': application.is_completed,
        'max_preferences': application.campaign.max_preferences if application.campaign else None,
        'is_agreed': application.is_agreed,
        'instructor_id': application.instructor_id,
        'instructor_name': instructor_name,
        'proposal_title': application.proposal_topic,
        'proposal_attachment': application.proposal_attachment,
        'is_paid': is_paid,
        'is_amount_greater_or_less': is_amount_greater_or_less,
    }

    # ---------------- Academics Section ---------------- #
    academics = Application_Form_Academics.objects.filter(application_form=application).order_by('id')
    academics_data = []
    for academic in academics:
        academics_data.append({
            "type": academic.type,
            "degree": academic.degree,
            "board": academic.university,
            "year": academic.year,
            "roll_no": academic.roll_no,
            "total_marks": academic.total_marks,
            "obtain_marks": academic.obtain_marks,
            "division": academic.division,
            "exam_pass_in": academic.exam_pass_in,
            "grade": academic.grade,
            "percentage": academic.percentage,
            "major_subject": academic.major_subject,
            "position": academic.position,
            "elective_subject_one": academic.elective_subject_one,
            "elective_subject_one_total_marks": academic.one_total_marks,
            "elective_subject_one_obtain_marks": academic.one_obtain_marks,
            "elective_subject_two": academic.elective_subject_two,
            "elective_subject_two_total_marks": academic.two_total_marks,
            "elective_subject_two_obtain_marks": academic.two_obtain_marks,
            "elective_subject_three": academic.elective_subject_three,
            "elective_subject_three_total_marks": academic.three_total_marks,
            "elective_subject_three_obtain_marks": academic.three_obtain_marks,
            "result": academic.result,
            "is_result_awaitng": academic.is_result_awaitng,
        })

    # ---------------- Publications Section ---------------- #
    publications = ApplicationPublication.objects.filter(application_form=application).order_by('id')
    publications_data = []
    for publication in publications:
        publications_data.append({
            "title": publication.title,
            "name_of_journal": publication.name_of_journal,
            "year": publication.year,
            "volume": publication.volume,
            "page_nos": publication.page_nos,
            "issue": publication.issue,
            "hec_recognized": publication.hec_recognized
        })

    # ---------------- Programs Section ---------------- #
    programs = ApplicationFormProgram.objects.filter(
        application_form=application
    ).select_related(
        'program', 'quota'
    ).prefetch_related('program__departments').order_by('id')

    # Extract program IDs from the programs queryset
    program_ids_list = programs.values_list('program_id', flat=True)
    
    # Pre-fetch all program groups via ProgramSession
    program_sessions = ProgramSession.objects.filter(program_id__in=program_ids_list)
    groups_map = {pg.id: pg.group for pg in ProgramGroup.objects.filter(id__in=program_sessions.values_list('program_group_id', flat=True))}
    
    program_groups = {
        ps.program_id: groups_map.get(ps.program_group_id)
        for ps in program_sessions
    }


    program_ids = []
    program_data = []

    for app_prog in programs:
        group = program_groups.get(app_prog.program_id, None)

        program_quota = {
            "quota_id": app_prog.quota_id,
            "program_id": app_prog.program_id,
            "test_required": app_prog.test_required,
            "test_name": app_prog.test_name,
            "program_name": app_prog.program.name if app_prog.program else None,
            "quota_name": app_prog.quota.name if app_prog.quota else None,
            "program_group": group,
            "department_name": ", ".join([dept.name for dept in app_prog.program.departments.all()]) if app_prog.program else None,
        }

        program_ids.append(program_quota)

        program_dict = {
            "program_id": app_prog.program_id,
            "quota_id": app_prog.quota_id,
            "quota_name": app_prog.quota.name if app_prog.quota else None,
            "program_name": app_prog.program.name if app_prog.program else None,
            "program_group": group,
        }

        program_data.append(program_dict)

    # ---------------- Vouchers Section ---------------- #
    vouchers_data = vouchers.values()

    # ---------------- Application Logs ---------------- #
    ApplicationLogs.objects.create(
        application_form_id=application.id,
        user_id=user_id,
        email=email,
        message=f"Application viewed by {email} at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )

    # ------------------- Application Form References ------------------- #
    application_reference = Application_Form_References.objects.filter(application_form_id=application_id).first()
    reference_data = []
    if application_reference:
        reference_data = model_to_dict(application_reference)

    # ---------------- Response ---------------- #
    context = {
        'application': data,
        'academics': academics_data,
        'publications': publications_data,
        'programs': program_ids,
        'program_data': program_data,
        'vouchers': vouchers_data,
        'application_references': reference_data
    }

    return Response(context)
    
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


def build_entry_test_details(application):
    if not application:
        return False, [], []

    # =============================
    # 1. Get Selected Programs
    # =============================
    app_programs_qs = ApplicationFormProgram.objects.filter(
        application_form=application
    ).select_related('program').prefetch_related('program__departments')

    app_programs = []
    for app_prog in app_programs_qs:
        program = app_prog.program
        if not program:
            continue

        session = ProgramSession.objects.filter(program_id=program.id).first()
        program_group = ProgramGroup.objects.filter(id=session.program_group_id).first().group if session else None

        details = extract_program_details(program.name, program_group)

        app_programs.append({
            'program_id': program.id,
            'program_name': program.name,
            'department_name': ", ".join([dept.name for dept in program.departments.all()]) if program else None,
            'base_name': details.get('base_name'),
            'session': details.get('session'),
            'app_prog': app_prog
        })

    program_ids = [p['program_id'] for p in app_programs]

    # =============================
    # 2. Check If Campus Test Selected
    # =============================
    has_campus_test = ApplicationFormTest.objects.filter(
        application_form=application
    ).filter(
        Q(type__icontains='campus') | Q(type__icontains='university') | Q(type__iexact='entry test')
    ).exists()

    if not has_campus_test:
        for p in app_programs:
            ap = p.get('app_prog')
            if ap:
                req = str(ap.test_required or '').strip().lower() in ['yes', '1', 'true']
                t_name = str(ap.test_name or '').lower()
                if req and ('campus' in t_name or 'university' in t_name or not t_name or t_name == '[]'):
                    has_campus_test = True
                    break

    if not has_campus_test and application.campaign_id:
        crit_qs = CampaingProgramCriteria.objects.filter(
            campaign_id=application.campaign_id,
            program_id__in=program_ids
        )
        for crit in crit_qs:
            req = str(crit.test_required or '').strip().lower() in ['yes', '1', 'true']
            t_name = str(crit.test_name or '').lower()
            if req and ('campus' in t_name or 'university' in t_name or not t_name or t_name == '[]'):
                has_campus_test = True
                break

    if not has_campus_test:
        return False, [], app_programs

    # =============================
    # 3. Get Tests from Entry_Test
    # =============================
    entry_tests_qs = Entry_Test.objects.filter(
        entrytestprograms__program_id__in=program_ids
    )
    if application.campaign_id:
        entry_tests_qs = entry_tests_qs.filter(
            Q(campaign_id=application.campaign_id) | Q(campaign_id__isnull=True)
        )
    entry_tests = entry_tests_qs.distinct()

    test_data = []
    covered_program_ids = set()

    for entry_test in entry_tests:
        test_prog_ids = set(EntryTestPrograms.objects.filter(
            entry_test=entry_test,
            program_id__in=program_ids
        ).values_list('program_id', flat=True))

        test_programs = [p for p in app_programs if p['program_id'] in test_prog_ids]
        if not test_programs:
            continue

        for p in test_programs:
            covered_program_ids.add(p['program_id'])

        grouped_programs = {}
        for prog in test_programs:
            key = (prog['base_name'], prog['department_name'])
            if key not in grouped_programs:
                grouped_programs[key] = {
                    'base_name': prog['base_name'],
                    'department_name': prog['department_name'],
                    'sessions': set(),
                    'programs': []
                }
            grouped_programs[key]['sessions'].add(prog['session'])
            grouped_programs[key]['programs'].append({
                'program_id': prog['program_id'],
                'program_name': prog['program_name']
            })

        final_grouped_programs = []
        for group in grouped_programs.values():
            group['sessions'] = list(group['sessions'])
            final_grouped_programs.append(group)

        test_dict = {
            'test_id': entry_test.id,
            'type': entry_test.type or 'Campus Test',
            'title': entry_test.title or 'Campus Entry Test',
            'description': entry_test.description or '',
            'test_datetime': entry_test.date or '',
            'total_score': entry_test.total_score or '100',
            'location_type': entry_test.location_type or 'On-Campus',
            'test_location': entry_test.location or 'Campus Examination Center',
            'grouped_programs': final_grouped_programs
        }
        test_data.append(test_dict)

    # =============================
    # 4. Get Tests from CampaingProgramCriteria
    # =============================
    uncovered_programs = [p for p in app_programs if p['program_id'] not in covered_program_ids]
    if uncovered_programs:
        criteria_qs = CampaingProgramCriteria.objects.filter(
            program_id__in=[p['program_id'] for p in uncovered_programs]
        )
        if application.campaign_id:
            criteria_qs = criteria_qs.filter(
                Q(campaign_id=application.campaign_id) | Q(campaign_id__isnull=True)
            )

        prog_criteria_map = {}
        for crit in criteria_qs:
            req = str(crit.test_required or '').strip().lower() in ['yes', '1', 'true']
            t_name = str(crit.test_name or '').lower()
            is_campus = 'campus' in t_name or 'university' in t_name or not t_name or t_name == '[]'
            if req and is_campus:
                prog_criteria_map[crit.program_id] = crit
            elif crit.test_datetime or crit.test_venue:
                prog_criteria_map[crit.program_id] = crit
            elif crit.program_id not in prog_criteria_map:
                prog_criteria_map[crit.program_id] = crit

        valid_uncovered_programs = []
        for prog in uncovered_programs:
            crit = prog_criteria_map.get(prog['program_id'])
            ap = prog.get('app_prog')
            ap_req = str(ap.test_required or '').strip().lower() in ['yes', '1', 'true'] if ap else False
            crit_req = str(crit.test_required or '').strip().lower() in ['yes', '1', 'true'] if crit else False
            has_test_info = bool(crit and (crit.test_datetime or crit.test_venue))
            if ap_req or crit_req or has_test_info:
                valid_uncovered_programs.append(prog)

        schedule_groups = {}
        for prog in valid_uncovered_programs:
            crit = prog_criteria_map.get(prog['program_id'])
            test_dt = crit.test_datetime if crit else ''
            venue = crit.test_venue if crit else ''
            desc = crit.description if crit else ''
            score = str(crit.test_weights or '100') if crit else '100'

            schedule_key = (test_dt, venue, desc)
            if schedule_key not in schedule_groups:
                schedule_groups[schedule_key] = {
                    'crit': crit,
                    'test_datetime': test_dt,
                    'test_venue': venue,
                    'description': desc,
                    'total_score': score,
                    'programs': []
                }
            schedule_groups[schedule_key]['programs'].append(prog)

        for sched in schedule_groups.values():
            test_progs = sched['programs']
            if not test_progs:
                continue

            grouped_programs = {}
            for prog in test_progs:
                key = (prog['base_name'], prog['department_name'])
                if key not in grouped_programs:
                    grouped_programs[key] = {
                        'base_name': prog['base_name'],
                        'department_name': prog['department_name'],
                        'sessions': set(),
                        'programs': []
                    }
                grouped_programs[key]['sessions'].add(prog['session'])
                grouped_programs[key]['programs'].append({
                    'program_id': prog['program_id'],
                    'program_name': prog['program_name']
                })

            final_grouped_programs = []
            for group in grouped_programs.values():
                group['sessions'] = list(group['sessions'])
                final_grouped_programs.append(group)

            crit_id = sched['crit'].id if sched['crit'] else f"crit_{application.id}"
            test_dict = {
                'test_id': crit_id,
                'type': 'Campus Test',
                'title': 'Campus Entry Test',
                'description': sched['description'] or '',
                'test_datetime': sched['test_datetime'] or '',
                'total_score': sched['total_score'] or '100',
                'location_type': 'On-Campus',
                'test_location': sched['test_venue'] or 'Campus Examination Center',
                'grouped_programs': final_grouped_programs
            }
            test_data.append(test_dict)

    return True, test_data, app_programs


@api_view(['GET'])
def entryTestSlipDetails(request, application_id):
    if request.method != 'GET':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    application = Application_Form.objects.filter(id=application_id).first()
    if not application:
        return Response({'error': 'Application not found'}, status=status.HTTP_404_NOT_FOUND)

    # =============================
    # Basic Application Info
    # =============================
    data = {
        'id': application.id,
        'batch_name': application.campaign.batch.name if application.campaign and application.campaign.batch else None,
        'application_type': application.application_type,
        'step': application.step,
        'applicant_cnic': application.applicant_cnic,
        'dob': application.dob,
        'age': application.age,
        'exact_age_parts': _calculate_exact_age_parts(application.dob),
        'exact_age': _format_exact_age(_calculate_exact_age_parts(application.dob)),
        'name': application.name,
        'father_name': application.father_name,
        'father_occupation': application.father_occupation,
        'father_income': application.father_income,
        'father_cnic': application.father_cnic,
        'bzu_registration': application.bzu_registration_no,
        'gender': application.gender,
        'nationality': application.nationality,
        'province': application.p_province,
        'domicile': application.p_city,
        'domicile_district': application.domicile_district,
        'district_province': application.district_province,
        'district_city': application.district_city,
        'city_of_birth': application.city_of_birth,
        'religion': application.religion,
        'current_address': application.current_address,
        'permanent_address': application.permanent_address,
        'tel_no': application.tel_no,
        'father_phone': application.father_phone,
        'applicant_phone': application.applicant_phone,
        'place_of_stay': application.place_of_stay,
        'hafiz_quran': application.hafiz_quran,
        'applicant_image': application.applicant_image,
        'applicant_cnic_front': application.applicant_cnic_front,
        'applicant_cnic_back': application.applicant_cnic_back,
        'father_cnic_front': application.father_cnic_front,
        'father_cnic_back': application.father_cnic_back,
        'domicile_district': application.domicile_district,
        'district_province': application.district_province,
        'district_city': application.district_city,
        'city_of_birth': application.city_of_birth,
        'emergency_contact_name': application.emergency_contact_name,
        'emergency_contact_no': application.emergency_contact_no,
        'emergency_contact_address': application.emergency_contact_address,
        'need_transport': application.need_transport,
        'disability': application.disability,
        'is_completed': application.is_completed,
        'max_preferences': application.campaign.max_preferences if application.campaign else None,
        'is_agreed': application.is_agreed,
    }

    has_campus_test, test_data, _ = build_entry_test_details(application)

    context = {
        'application': data,
        'test_data': test_data if has_campus_test else []
    }

    return Response(context, status=status.HTTP_200_OK)

@api_view(['GET'])
def getPreviousSubjects(request):
    if(request.method == 'GET'):
        previous_subjects = Subject.objects.all()
        context = {
            'previous_subjects': previous_subjects.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
def getPreviousUniversities(request):
    if(request.method == 'GET'):
        previous_universities = University.objects.all()
        context = {
            'previous_universities': previous_universities.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

def _create_with_sequence_sync(model, **kwargs):
    try:
        with transaction.atomic():
            return model.objects.create(**kwargs)
    except IntegrityError as exc:
        if connection.vendor == 'postgresql' and '_pkey' in str(exc).lower():
            sql_list = connection.ops.sequence_reset_sql(no_style(), [model])
            if sql_list:
                with connection.cursor() as cursor:
                    for sql in sql_list:
                        cursor.execute(sql)
            with transaction.atomic():
                return model.objects.create(**kwargs)
        raise


def _generate_unique_level_code(raw_value, exclude_id=None):
    base_code = slugify(raw_value or "").replace("-", "_")[:90] or "level"
    candidate = base_code
    counter = 2
    qs = Previous_Program_Levels.objects.all()
    if exclude_id is not None:
        qs = qs.exclude(id=exclude_id)
    while qs.filter(code__iexact=candidate).exists():
        suffix = f"_{counter}"
        candidate = f"{base_code[:100 - len(suffix)]}{suffix}"
        counter += 1
    return candidate


@api_view(['GET'])
def getPreviousPrograms(request):
    if request.method == 'GET':
        levels = list(Previous_Program_Levels.objects.all().order_by('sort_order', 'id'))
        level_name_by_code = {lvl.code: lvl.name for lvl in levels}
        level_id_by_code = {lvl.code: lvl.id for lvl in levels}

        programs_qs = Previous_Programs.objects.all().order_by('type', 'name')
        programs_data = [
            {
                'id': p.id,
                'name': p.name,
                'type': p.type,
                'program_level_id': p.program_level_id or level_id_by_code.get(p.type),
                'program_level_name': level_name_by_code.get(p.type, p.type),
            }
            for p in programs_qs
        ]
        levels_data = [
            {
                'id': lvl.id,
                'code': lvl.code,
                'name': lvl.name,
                'heading': lvl.heading or lvl.name,
                'sort_order': lvl.sort_order,
            }
            for lvl in levels
        ]
        return Response({
            'previous_programs': programs_data,
            'previous_program_levels': levels_data,
        })
    return Response(status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
def getPreviousProgramLevels(request):
    levels = list(Previous_Program_Levels.objects.all().order_by('sort_order', 'id'))
    programs = list(Previous_Programs.objects.values('id', 'type', 'program_level_id'))
    counts_by_level_id = {}
    counts_by_code = {}
    for prog in programs:
        if prog['program_level_id']:
            counts_by_level_id[prog['program_level_id']] = counts_by_level_id.get(prog['program_level_id'], 0) + 1
        elif prog['type']:
            counts_by_code[prog['type']] = counts_by_code.get(prog['type'], 0) + 1

    levels_data = [
        {
            'id': lvl.id,
            'code': lvl.code,
            'name': lvl.name,
            'heading': lvl.heading or lvl.name,
            'sort_order': lvl.sort_order,
            'program_count': counts_by_level_id.get(lvl.id, 0) + counts_by_code.get(lvl.code, 0),
        }
        for lvl in levels
    ]
    return Response({'previous_program_levels': levels_data})


@api_view(['POST'])
@jwt_authentication_required
def addPreviousProgramLevel(request):
    name = (request.data.get('name') or '').strip()
    raw_code = (request.data.get('code') or '').strip()
    heading = (request.data.get('heading') or '').strip()
    sort_order_raw = request.data.get('sort_order')

    if not name:
        return Response({'error': 'Program level name is required.'}, status=status.HTTP_400_BAD_REQUEST)

    if Previous_Program_Levels.objects.filter(name__iexact=name).exists():
        return Response({'error': f'Program level "{name}" already exists.'}, status=status.HTTP_400_BAD_REQUEST)

    if raw_code:
        code = slugify(raw_code).replace("-", "_")[:100]
        if not code:
            return Response({'error': 'Program level code is invalid.'}, status=status.HTTP_400_BAD_REQUEST)
        if Previous_Program_Levels.objects.filter(code__iexact=code).exists():
            return Response({'error': f'Program level code "{code}" already exists.'}, status=status.HTTP_400_BAD_REQUEST)
    else:
        code = _generate_unique_level_code(name)

    if sort_order_raw is not None and str(sort_order_raw).strip() != '':
        try:
            sort_order = int(sort_order_raw)
        except (TypeError, ValueError):
            return Response({'error': 'Sort order must be a valid integer.'}, status=status.HTTP_400_BAD_REQUEST)
    else:
        max_order = Previous_Program_Levels.objects.aggregate(max_order=Max('sort_order')).get('max_order') or 0
        sort_order = max_order + 1

    level = _create_with_sequence_sync(
        Previous_Program_Levels,
        code=code,
        name=name,
        heading=heading or name,
        sort_order=sort_order,
    )
    return Response(
        {
            'success': 'Program level added successfully.',
            'level': {
                'id': level.id,
                'code': level.code,
                'name': level.name,
                'heading': level.heading or level.name,
                'sort_order': level.sort_order,
                'program_count': 0,
            },
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(['PUT', 'POST'])
@jwt_authentication_required
@transaction.atomic
def updatePreviousProgramLevel(request):
    level_id = request.data.get('id')
    name = (request.data.get('name') or '').strip()
    raw_code = (request.data.get('code') or '').strip()
    heading = (request.data.get('heading') or '').strip()
    sort_order_raw = request.data.get('sort_order')

    level = Previous_Program_Levels.objects.filter(id=level_id).first()
    if not level:
        return Response({'error': 'Program level not found.'}, status=status.HTTP_404_NOT_FOUND)

    if not name:
        return Response({'error': 'Program level name is required.'}, status=status.HTTP_400_BAD_REQUEST)

    if Previous_Program_Levels.objects.filter(name__iexact=name).exclude(id=level.id).exists():
        return Response({'error': f'Program level "{name}" already exists.'}, status=status.HTTP_400_BAD_REQUEST)

    old_code = level.code
    new_code = old_code
    if raw_code:
        normalized = slugify(raw_code).replace("-", "_")[:100]
        if not normalized:
            return Response({'error': 'Program level code is invalid.'}, status=status.HTTP_400_BAD_REQUEST)
        if Previous_Program_Levels.objects.filter(code__iexact=normalized).exclude(id=level.id).exists():
            return Response({'error': f'Program level code "{normalized}" already exists.'}, status=status.HTTP_400_BAD_REQUEST)
        new_code = normalized

    if sort_order_raw is not None and str(sort_order_raw).strip() != '':
        try:
            level.sort_order = int(sort_order_raw)
        except (TypeError, ValueError):
            return Response({'error': 'Sort order must be a valid integer.'}, status=status.HTTP_400_BAD_REQUEST)

    level.name = name
    level.code = new_code
    level.heading = heading or name
    level.save()

    if new_code != old_code:
        Previous_Programs.objects.filter(
            Q(program_level=level) | Q(type=old_code)
        ).update(type=new_code, program_level=level)

    return Response({
        'success': 'Program level updated successfully.',
        'level': {
            'id': level.id,
            'code': level.code,
            'name': level.name,
            'heading': level.heading or level.name,
            'sort_order': level.sort_order,
        },
    })


@api_view(['DELETE'])
@jwt_authentication_required
@transaction.atomic
def deletePreviousProgramLevel(request, level_id):
    level = Previous_Program_Levels.objects.filter(id=level_id).first()
    if not level:
        return Response({'error': 'Program level not found.'}, status=status.HTTP_404_NOT_FOUND)

    Previous_Programs.objects.filter(Q(program_level=level) | Q(type=level.code)).delete()
    level.delete()
    return Response({'success': 'Program level deleted successfully.'})


@api_view(['POST'])
@jwt_authentication_required
def addPreviousProgram(request):
    name = (request.data.get('name') or '').strip()
    level_id = request.data.get('program_level_id')
    level_type = (request.data.get('type') or '').strip()

    if not name:
        return Response({'error': 'Program / discipline name is required.'}, status=status.HTTP_400_BAD_REQUEST)

    level = None
    if level_id:
        level = Previous_Program_Levels.objects.filter(id=level_id).first()
    elif level_type:
        level = Previous_Program_Levels.objects.filter(code__iexact=level_type).first()

    if not level:
        return Response({'error': 'Valid program level is required.'}, status=status.HTTP_400_BAD_REQUEST)

    if Previous_Programs.objects.filter(name__iexact=name, type=level.code).exists():
        return Response(
            {'error': f'Program "{name}" already exists under "{level.name}".'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    program = _create_with_sequence_sync(
        Previous_Programs,
        name=name,
        type=level.code,
        program_level=level,
    )
    return Response(
        {
            'success': 'Previous program added successfully.',
            'previous_program': {
                'id': program.id,
                'name': program.name,
                'type': program.type,
                'program_level_id': level.id,
                'program_level_name': level.name,
            },
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(['PUT', 'POST'])
@jwt_authentication_required
def updatePreviousProgram(request):
    program_id = request.data.get('id')
    name = (request.data.get('name') or '').strip()
    level_id = request.data.get('program_level_id')
    level_type = (request.data.get('type') or '').strip()

    program = Previous_Programs.objects.filter(id=program_id).first()
    if not program:
        return Response({'error': 'Previous program not found.'}, status=status.HTTP_404_NOT_FOUND)

    if not name:
        return Response({'error': 'Program / discipline name is required.'}, status=status.HTTP_400_BAD_REQUEST)

    level = None
    if level_id:
        level = Previous_Program_Levels.objects.filter(id=level_id).first()
    elif level_type:
        level = Previous_Program_Levels.objects.filter(code__iexact=level_type).first()

    if not level:
        return Response({'error': 'Valid program level is required.'}, status=status.HTTP_400_BAD_REQUEST)

    if Previous_Programs.objects.filter(name__iexact=name, type=level.code).exclude(id=program.id).exists():
        return Response(
            {'error': f'Program "{name}" already exists under "{level.name}".'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    program.name = name
    program.type = level.code
    program.program_level = level
    program.save()

    return Response({
        'success': 'Previous program updated successfully.',
        'previous_program': {
            'id': program.id,
            'name': program.name,
            'type': program.type,
            'program_level_id': level.id,
            'program_level_name': level.name,
        },
    })


@api_view(['DELETE'])
@jwt_authentication_required
def deletePreviousProgram(request, program_id):
    program = Previous_Programs.objects.filter(id=program_id).first()
    if not program:
        return Response({'error': 'Previous program not found.'}, status=status.HTTP_404_NOT_FOUND)

    program.delete()
    return Response({'success': 'Previous program deleted successfully.'})

@api_view(['GET'])
def getInstructors(request):
    if(request.method == 'GET'):
        user_name_subquery = AuthUser.objects.filter(id=OuterRef('user_id')).values('name')[:1]
        department_name_subquery = Department.objects.filter(id=OuterRef('department_id')).values('name')[:1]
        instructors = Instructor.objects.all().annotate(instructor_name=Subquery(user_name_subquery), department_name=Subquery(department_name_subquery))
        context = {
            'instructors': instructors.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
    
@api_view(['GET'])
@jwt_authentication_required
def checkIsTest(request, application_id):
    if request.method != 'GET':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    application = Application_Form.objects.filter(id=application_id).first()
    if not application:
        return Response({'error': 'Application not found'}, status=status.HTTP_404_NOT_FOUND)

    has_campus_test, test_data, _ = build_entry_test_details(application)

    if has_campus_test and len(test_data) > 0:
        return Response({
            'is_required': True,
            'test_data': test_data
        }, status=status.HTTP_200_OK)

    return Response({
        'is_required': False,
        'test_data': []
    }, status=status.HTTP_200_OK)

@api_view(['POST'])
@jwt_authentication_required
def editAcademicsAdmin(request):
    if request.method == 'POST':
        application_id = request.data.get('application_id')
        merit_list_application_id = request.data.get('merit_list_application_id')
        application = Application_Form.objects.filter(id=application_id).first()
        domain = request.build_absolute_uri("/")
        user_id = application.user_id
        user = AuthUser.objects.filter(id=user_id).first()
        container_name = str(user_id)+user.name
        container_name =  container_name.lower()
        if application:
            academics = request.data.get('academics')
            old_application_academics = Application_Form_Academics.objects.filter(application_form=application)
            if(old_application_academics):
                old_application_academics.delete()
            for academic in academics:
                type = academic.get('type')
                degree = academic.get('degree')
                degree = academic.get('degree')
                university = academic.get('board')
                year = academic.get('year')
                roll_no = academic.get('roll_no')
                total_marks = academic.get('total_marks')
                obtain_marks = academic.get('obtain_marks')
                division = academic.get('division')
                exam_pass_in = academic.get('exam_pass_in')
                grade = academic.get('grade')
                percentage = academic.get('percentage')
                if(percentage == ""):
                    percentage = int(obtain_marks)/int(total_marks) * 100
                major_subject = academic.get('major_subject')
                position = academic.get('position')
                elective_subject_one = academic.get('elective_subject_one')
                one_total_marks = academic.get('elective_subject_one_total_marks')
                one_obtain_marks = academic.get('elective_subject_one_obtain_marks')
                elective_subject_two = academic.get('elective_subject_two')
                two_total_marks = academic.get('elective_subject_two_total_marks')
                two_obtain_marks = academic.get('elective_subject_two_obtain_marks')
                elective_subject_three = academic.get('elective_subject_three')
                three_total_marks = academic.get('elective_subject_three_total_marks')
                three_obtain_marks = academic.get('elective_subject_three_obtain_marks')
                result = academic.get('result')
                if(isBase64(result)):
                    result = save_base64_image(result,container_name,domain)
                else:
                    result = result
                application_academic = Application_Form_Academics.objects.create(
                    application_form = application,
                    type = type,
                    degree = degree,
                    university = university,
                    year = year,
                    roll_no = roll_no,
                    total_marks = total_marks,
                    obtain_marks = obtain_marks,
                    division = division,
                    exam_pass_in = exam_pass_in,
                    grade = grade,
                    percentage = percentage,
                    major_subject = major_subject,
                    position = position,
                    elective_subject_one = elective_subject_one,
                    one_total_marks = one_total_marks,
                    one_obtain_marks = one_obtain_marks,
                    elective_subject_two = elective_subject_two,
                    two_total_marks = two_total_marks,
                    two_obtain_marks = two_obtain_marks,
                    elective_subject_three = elective_subject_three,
                    three_total_marks = three_total_marks,
                    three_obtain_marks = three_obtain_marks,
                    result = result
                )
                application_academic.save()
            
            merit_list_application = MeritListApplication.objects.filter(id=merit_list_application_id).first()
            if(merit_list_application):
                merit_list_application.delete()
            context = {
                'success': 'Academics updated successfully'
            }
            return Response(context)
        else:
            return Response({'error': 'Application not found'}, status=status.HTTP_404_NOT_FOUND)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
# @jwt_authentication_required
def getStates(request):
    if request.method == 'GET':
        states = States.objects.filter(country_id=167)
        context = {
            'states': states.values()
        }
        return Response(context, status=status.HTTP_200_OK)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
# @jwt_authentication_required
def getCitiesByState(request,state_name):
    if request.method == 'GET':
        state = States.objects.filter(name=state_name).first()
        if(state):
            cities = Cities.objects.filter(state_id=state.id)
            context = {
                'cities': cities.values()
            }
            return Response(context, status=status.HTTP_200_OK)
        else:
            return Response({'error': 'State not found'}, status=status.HTTP_404_NOT_FOUND)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@jwt_authentication_required
def addAffiliateApplicant(request):
    if request.method == 'POST':
        user = request.user
        user_name = user[0].get('name').replace(" ", "_")
        user_id = request.user_id
        domain = request.build_absolute_uri("/")
        container_name = str(user_id) + user_name
        campaign_id = request.data.get('campaign_id')
        # Create a new application
        application = Application_Form.objects.create(campaign_id=campaign_id)
        applicant_image = request.data.get('applicant_image')
        applicant_cnic_front = request.data.get('applicant_cnic_front')
        applicant_cnic_back = request.data.get('applicant_cnic_back')
        father_cnic_front = request.data.get('father_cnic_front')
        father_cnic_back = request.data.get('father_cnic_back')
        father_cnic_front = request.data.get('father_cnic_front')
        father_cnic_back = request.data.get('father_cnic_back')
        
        if isBase64(applicant_image):
            applicant_image = save_base64_image(applicant_image, container_name, domain)
        if isBase64(applicant_cnic_front):
            applicant_cnic_front = save_base64_image(applicant_cnic_front, container_name, domain)
        if isBase64(applicant_cnic_back):
            applicant_cnic_back = save_base64_image(applicant_cnic_back, container_name, domain)
        if isBase64(father_cnic_front):
            father_cnic_front = save_base64_image(father_cnic_front, container_name, domain)
        if isBase64(father_cnic_back):
            father_cnic_back = save_base64_image(father_cnic_back, container_name, domain)
        
        application.applicant_cnic = request.data.get('cnic')
        application.dob = request.data.get('date_of_birth')
        application.name = request.data.get('name')
        application.father_name = request.data.get('father_name')
        application.father_occupation = request.data.get('father_occupation')
        application.father_income = request.data.get('father_income')
        application.father_cnic = request.data.get('father_cnic')
        application.gender = request.data.get('gender')
        application.nationality = request.data.get('nationality')
        application.p_province = request.data.get('province')
        application.p_city = request.data.get('domicile')
        application.religion = request.data.get('religion')
        application.current_address = request.data.get('current_address')
        application.permanent_address = request.data.get('permanent_address')
        application.tel_no = request.data.get('tel_no')
        application.father_phone = request.data.get('father_cell_no')
        application.applicant_phone = request.data.get('applicant_cell_no')
        application.hafiz_quran = request.data.get('hafiz_quran')
        application.disability = request.data.get('disability')
        application.applicant_image = applicant_image
        application.applicant_cnic_front = applicant_cnic_front
        application.applicant_cnic_back = applicant_cnic_back
        application.father_cnic_front = father_cnic_front
        application.father_cnic_back = father_cnic_back
        application.emergency_contact_name = request.data.get('emergency_contact_name')
        application.emergency_contact_no = request.data.get('emergency_contact_cell_no')
        application.emergency_contact_address = request.data.get('emergency_contact_address')
        application.organization_id = 1
        application.is_completed = 1
        application.save()
        program = Program.objects.filter(id=request.data.get('program_id')).first()
        quota = Quota.objects.filter(id=request.data.get('quota_id')).first()
        application_program = ApplicationFormProgram.objects.create(
            application_form=application,
            program=program,
            quota=quota
        )
        application_program.save()
        # Process Academic Information
        academics = request.data.get('academics')
        for academic in academics:
            result = academic.get('result')
            if isBase64(result):
                result = save_base64_image(result, container_name, domain)
            
            Application_Form_Academics.objects.create(
                application_form=application,
                type=academic.get('type'),
                degree=academic.get('degree'),
                university=academic.get('board'),
                year=academic.get('year'),
                roll_no=academic.get('roll_no'),
                total_marks=academic.get('total_marks'),
                obtain_marks=academic.get('obtain_marks'),
                division=academic.get('division'),
                exam_pass_in=academic.get('exam_pass_in'),
                grade=academic.get('grade'),
                major_subject=academic.get('major_subject'),
                position=academic.get('position'),
                elective_subject_one=academic.get('elective_subject_one'),
                one_total_marks=academic.get('elective_subject_one_total_marks'),
                one_obtain_marks=academic.get('elective_subject_one_obtain_marks'),
                elective_subject_two=academic.get('elective_subject_two'),
                two_total_marks=academic.get('elective_subject_two_total_marks'),
                two_obtain_marks=academic.get('elective_subject_two_obtain_marks'),
                elective_subject_three=academic.get('elective_subject_three'),
                three_total_marks=academic.get('elective_subject_three_total_marks'),
                three_obtain_marks=academic.get('elective_subject_three_obtain_marks'),
                result=result
            )
        
        return Response({'success': 'Application submitted successfully'})
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def addAffiliateApplicants(request):
    if request.method == 'POST':
        user = request.user
        user_name = user[0].get('name').replace(" ", "_")
        user_id = request.user_id
        domain = request.build_absolute_uri("/")
        container_name = str(user_id) + user_name
        
        applications_data = request.data.get('applications', [])
        
        for app_data in applications_data:
            campaign_id = app_data.get('campaign_id')
            application = Application_Form.objects.create(campaign_id=campaign_id)
            
            # Process images
            applicant_image = app_data.get('applicant_image')
            applicant_cnic_front = app_data.get('applicant_cnic_front')
            applicant_cnic_back = app_data.get('applicant_cnic_back')
            father_cnic_front = app_data.get('father_cnic_front')
            father_cnic_back = app_data.get('father_cnic_back')
            
            if isBase64(applicant_image):
                applicant_image = save_base64_image(applicant_image, container_name, domain)
            if isBase64(applicant_cnic_front):
                applicant_cnic_front = save_base64_image(applicant_cnic_front, container_name, domain)
            if isBase64(applicant_cnic_back):
                applicant_cnic_back = save_base64_image(applicant_cnic_back, container_name, domain)
            if isBase64(father_cnic_front):
                father_cnic_front = save_base64_image(father_cnic_front, container_name, domain)
            if isBase64(father_cnic_back):
                father_cnic_back = save_base64_image(father_cnic_back, container_name, domain)
            
            application.applicant_cnic = app_data.get('cnic')
            application.dob = app_data.get('date_of_birth')
            application.name = app_data.get('name')
            application.father_name = app_data.get('father_name')
            application.father_occupation = app_data.get('father_occupation')
            application.father_income = app_data.get('father_income')
            application.father_cnic = app_data.get('father_cnic')
            application.gender = app_data.get('gender')
            application.nationality = app_data.get('nationality')
            application.p_province = app_data.get('province')
            application.p_city = app_data.get('domicile')
            application.religion = app_data.get('religion')
            application.current_address = app_data.get('current_address')
            application.permanent_address = app_data.get('permanent_address')
            application.tel_no = app_data.get('tel_no')
            application.father_phone = app_data.get('father_cell_no')
            application.applicant_phone = app_data.get('applicant_cell_no')
            application.hafiz_quran = app_data.get('hafiz_quran')
            application.disability = app_data.get('disability')
            application.applicant_image = applicant_image
            application.applicant_cnic_front = applicant_cnic_front
            application.applicant_cnic_back = applicant_cnic_back
            application.father_cnic_front = father_cnic_front
            application.father_cnic_back = father_cnic_back
            application.father_cnic_front = father_cnic_front
            application.father_cnic_back = father_cnic_back
            application.emergency_contact_name = app_data.get('emergency_contact_name')
            application.emergency_contact_no = app_data.get('emergency_contact_cell_no')
            application.emergency_contact_address = app_data.get('emergency_contact_address')
            application.organization_id = 1
            application.is_completed = 1
            application.save()
            
            # Process program and quota
            program = Program.objects.filter(id=app_data.get('program_id')).first()
            quota = Quota.objects.filter(id=app_data.get('quota_id')).first()
            ApplicationFormProgram.objects.create(
                application_form=application,
                program=program,
                quota=quota
            )
            
            # Process academics
            academics = app_data.get('academics', [])
            for academic in academics:
                result = academic.get('result')
                if isBase64(result):
                    result = save_base64_image(result, container_name, domain)
                
                Application_Form_Academics.objects.create(
                    application_form=application,
                    type=academic.get('type'),
                    degree=academic.get('degree'),
                    university=academic.get('board'),
                    year=academic.get('year'),
                    roll_no=academic.get('roll_no'),
                    total_marks=academic.get('total_marks'),
                    obtain_marks=academic.get('obtain_marks'),
                    division=academic.get('division'),
                    exam_pass_in=academic.get('exam_pass_in'),
                    grade=academic.get('grade'),
                    major_subject=academic.get('major_subject'),
                    position=academic.get('position'),
                    elective_subject_one=academic.get('elective_subject_one'),
                    one_total_marks=academic.get('elective_subject_one_total_marks'),
                    one_obtain_marks=academic.get('elective_subject_one_obtain_marks'),
                    elective_subject_two=academic.get('elective_subject_two'),
                    two_total_marks=academic.get('elective_subject_two_total_marks'),
                    two_obtain_marks=academic.get('elective_subject_two_obtain_marks'),
                    elective_subject_three=academic.get('elective_subject_three'),
                    three_total_marks=academic.get('elective_subject_three_total_marks'),
                    three_obtain_marks=academic.get('elective_subject_three_obtain_marks'),
                    result=result
                )
        
        return Response({'success': 'All applications submitted successfully'})
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def getApplicationbyCampaignCnicOrId(request):
    if request.method != 'POST':
        return Response({"error": "Invalid request method."}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    campaign_id = request.data.get('campaign_id')
    applicant_cnic = request.data.get('applicant_cnic')
    application_id = request.data.get('application_id')

    if not campaign_id or (not applicant_cnic and not application_id):
        return Response({"error": "Please provide campaign_id and either applicant_cnic or application_id."}, status=status.HTTP_400_BAD_REQUEST)

    if application_id:
        application = Application_Form.objects.filter(id=application_id, campaign_id=campaign_id).first()
    else:
        application = Application_Form.objects.filter(applicant_cnic=applicant_cnic, campaign_id=campaign_id).first()

    if not application:
        return Response({"error": "Application not found."}, status=status.HTTP_400_BAD_REQUEST)

    # Build core application data
    data = {
        'id': application.id,
        'batch_name': application.campaign.batch.name,
        'application_type': application.application_type,
        'step': application.step,
        'applicant_cnic': application.applicant_cnic,
        'dob': application.dob,
        'age': application.age,
        'exact_age_parts': _calculate_exact_age_parts(application.dob),
        'exact_age': _format_exact_age(_calculate_exact_age_parts(application.dob)),
        'name': application.name,
        'father_name': application.father_name,
        'father_occupation': application.father_occupation,
        'father_income': application.father_income,
        'father_cnic': application.father_cnic,
        'bzu_registration': application.bzu_registration_no,
        'gender': application.gender,
        'nationality': application.nationality,
        'province': application.p_province,
        'domicile': application.p_city,
        'domicile_district': application.domicile_district,
        'district_province': application.district_province,
        'district_city': application.district_city,
        'city_of_birth': application.city_of_birth,
        'religion': application.religion,
        'current_address': application.current_address,
        'permanent_address': application.permanent_address,
        'tel_no': application.tel_no,
        'father_phone': application.father_phone,
        'applicant_phone': application.applicant_phone,
        'place_of_stay': application.place_of_stay,
        'hafiz_quran': application.hafiz_quran,
        'applicant_image': application.applicant_image,
        'applicant_cnic_front': application.applicant_cnic_front,
        'applicant_cnic_back': application.applicant_cnic_back,
        'father_cnic_front': application.father_cnic_front,
        'father_cnic_back': application.father_cnic_back,
        'domicile_district': application.domicile_district,
        'district_province': application.district_province,
        'district_city': application.district_city,
        'city_of_birth': application.city_of_birth,
        'emergency_contact_name': application.emergency_contact_name,
        'emergency_contact_no': application.emergency_contact_no,
        'emergency_contact_address': application.emergency_contact_address,
        'need_transport': application.need_transport,
        'disability': application.disability,
        'is_completed': application.is_completed,
        'max_preferences': application.campaign.max_preferences,
        'is_agreed': application.is_agreed,
    }

    # Academics
    academics = Application_Form_Academics.objects.filter(application_form=application).order_by('id')
    academics_data = [{
        "type": a.type,
        "degree": a.degree,
        "board": a.university,
        "year": a.year,
        "roll_no": a.roll_no,
        "total_marks": a.total_marks,
        "obtain_marks": a.obtain_marks,
        "division": a.division,
        "exam_pass_in": a.exam_pass_in,
        "grade": a.grade,
        "percentage": a.percentage,
        "major_subject": a.major_subject,
        "position": a.position,
        "elective_subject_one": a.elective_subject_one,
        "elective_subject_one_total_marks": a.one_total_marks,
        "elective_subject_one_obtain_marks": a.one_obtain_marks,
        "elective_subject_two": a.elective_subject_two,
        "elective_subject_two_total_marks": a.two_total_marks,
        "elective_subject_two_obtain_marks": a.two_obtain_marks,
        "elective_subject_three": a.elective_subject_three,
        "elective_subject_three_total_marks": a.three_total_marks,
        "elective_subject_three_obtain_marks": a.three_obtain_marks,
        "result": a.result,
        "is_result_awaitng": a.is_result_awaitng,
    } for a in academics]

    # Programs
    programs = ApplicationFormProgram.objects.filter(application_form=application)\
        .annotate(program_name=F('program__name'), quota_name=F('quota__name'),
                  department_id=F('program__department_id'), department_name=F('program__department__name'),
                  faculty_id=F('program__department__faculty_id'),
                  campus_id=F('program__department__faculty__campus_id'),
                  program_level=F('program__program_level')).order_by('id')

    program_ids = [{
        "quota_id": p.quota_id,
        "program_id": p.program_id,
        "test_required": p.test_required,
        "test_name": p.test_name,
        "program_name": p.program_name,
        "department_name": p.department_name,
        "quota_name": p.quota_name
    } for p in programs]

    program_data = [{
        "program_id": p.program_id,
        "quota_id": p.quota_id,
        "quota_name": p.quota_name,
        "program_name": p.program_name,
    } for p in programs]

    # Tests
    tests = ApplicationFormTest.objects.filter(application_form=application).order_by('id')
    test_data = [{
        "type": t.type,
        "roll_no": t.roll_no,
        "total_marks": t.total_marks,
        "obtain_marks": t.obtain_marks,
        "test_date": t.test_date,
    } for t in tests]

    # Payment
    payment = Application_Form_Payments.objects.filter(application_form=application).first()
    payment_data = {
        "form_no": payment.form_no if payment else None,
        "voucher_no": payment.voucher_no if payment else None,
        "payment_method": payment.payment_method if payment else None,
        "is_paid": payment.is_paid if payment else None
    }

    # Entry Test
    entry_test = Entry_Test.objects.filter(id=application.campaign.entry_test_id).first()
    entry_test_data = {
        "entry_test_type": entry_test.type if entry_test else None,
        "entry_test_date": entry_test.date if entry_test else None,
        "entry_test_location": entry_test.location if entry_test else None
    }

    # ---------- PhD Proposal (if applicable) ----------
    phd_proposal_data = None
    if application.application_type in ['PH.D', 'Phd-5']:
      phd_proposal_data = {
    "proposal_topic": application.proposal_topic,
    "supervisor": application.supervisor,
    "proposal_attachment": application.proposal_attachment,
}


    # ---------- Research Publications ----------
    publications = ApplicationPublication.objects.filter(application_form=application).order_by('id')
    publications_data = [{
        "title": pub.title,
        "name_of_journal": pub.name_of_journal,
        "year": pub.year,
        "volume": pub.volume,
        "page_nos": pub.page_nos,
        "issue": pub.issue,
        "hec_recognized": pub.hec_recognized,
    } for pub in publications]

    return Response({
        'application': data,
        'academics': academics_data,
        'programs': program_ids,
        'program_data': program_data,
        'tests': test_data,
        'payment': payment_data,
        'entry_test': entry_test_data,
        'phd_proposal': phd_proposal_data,
        'publications': publications_data
    })

@api_view(['POST']) 
@jwt_authentication_required
@transaction.atomic
def submitBasicInfoCorrection(request):
    if request.method == 'POST':
        application_id = request.data.get('application_id')
        user = request.user
        user_name = user[0].get('name').replace(" ", "_")
        user_id = request.user_id
        domain = request.build_absolute_uri("/")
        container_name = str(user_id) + user_name
        application = Application_Form.objects.filter(id=application_id).first()

        if application is None:
            return Response({'error': 'Application not found'})

        step = request.data.get('step')
        changed_fields_old = {}
        changed_fields_new = {}

        tracked_fields = {
            'applicant_cnic': request.data.get('cnic'),
            'dob': request.data.get('date_of_birth'),
            'age': (
                str(_calculate_exact_age_parts(request.data.get('date_of_birth'))['years'])
                if _calculate_exact_age_parts(request.data.get('date_of_birth')) is not None
                else (request.data.get('age') if request.data.get('age') is not None else application.age)
            ),
            'name': request.data.get('name'),
            'father_name': request.data.get('father_name'),
            'father_occupation': request.data.get('father_occupation'),
            'father_cnic': request.data.get('father_cnic'),
            'bzu_registration_no': request.data.get('bzu_registration'),
            'gender': request.data.get('gender'),
            'nationality': request.data.get('nationality'),
            'p_province': request.data.get('province'),
            'p_city': request.data.get('domicile'),
            'religion': request.data.get('religion'),
            'current_address': request.data.get('current_address'),
            'permanent_address': request.data.get('permanent_address'),
            'tel_no': request.data.get('tel_no'),
            'father_phone': request.data.get('father_cell_no'),
            'applicant_phone': request.data.get('applicant_cell_no'),
            'place_of_stay': request.data.get('place_of_stay'),
            'hafiz_quran': request.data.get('hafiz_quran'),
            'need_transport': request.data.get('need_transport'),
            'disability': request.data.get('disability'),
            'emergency_contact_name': request.data.get('emergency_contact_name'),
            'emergency_contact_no': request.data.get('emergency_contact_cell_no'),
            'emergency_contact_address': request.data.get('emergency_contact_address'),
        }

        if step == 1:
            def handle_image(field_name, value):
                if isBase64(value):
                    return save_base64_image(value, container_name, domain)
                return value

            image_fields = {
                'applicant_image': request.data.get('applicant_image'),
                'applicant_cnic_front': request.data.get('applicant_cnic_front'),
                'applicant_cnic_back': request.data.get('applicant_cnic_back') if request.data.get('document_type') == 'cnic' else None
            }

            for field, new_value in tracked_fields.items():
                old_value = getattr(application, field, None)
                if str(old_value) != str(new_value):
                    changed_fields_old[field] = old_value
                    changed_fields_new[field] = new_value
                    setattr(application, field, new_value)

                    # Special case: If `hafiz_quran` changed, delete merit list applications
                    if field == 'hafiz_quran':
                        merit_list_applications = MeritListApplication.objects.filter(application_form=application)
                        if merit_list_applications.exists():
                            merit_list_applications.delete()

            for field, value in image_fields.items():
                if value is not None:
                    new_image = handle_image(field, value)
                    old_value = getattr(application, field, None)
                    if old_value != new_image:
                        changed_fields_old[field] = old_value
                        changed_fields_new[field] = new_image
                        setattr(application, field, new_image)

            application.save()

        if changed_fields_old or changed_fields_new:
            ApplicationLogs.objects.create(
                application_form=application,
                user_id=user_id,
                email=user[0].get('email'),
                message="Basic Information Updated",
                previous_data=changed_fields_old,
                new_data=changed_fields_new
            )

        return Response({'success': 'Application updated successfully'})

    return Response(status=status.HTTP_400_BAD_REQUEST)



@api_view(['POST'])
@jwt_authentication_required
@transaction.atomic
def submitAcademicsCorrection(request):
    if request.method == 'POST':
        application_id = request.data.get('application_id')
        user = request.user
        user_name = user[0].get('name').replace(" ", "_")
        user_id = request.user_id
        domain = request.build_absolute_uri("/")
        container_name = str(user_id) + user_name
        step = request.data.get('step')
        application = Application_Form.objects.filter(id=application_id).first()

        if application is None:
            return Response({'error': 'Application not found'})

        if step == 2:
            # ---------- Save PhD Proposal if required ----------
            if application.application_type in ['PH.D', 'Phd-5']:
                proposal_title = (
                    request.data.get('proposal_title') or
                    request.data.get('research_proposal_title')
                )
                proposal_attachment = (
                    request.data.get('proposal_attachment') or
                    request.data.get('research_proposal_attachment')
                )
                supervisor_id = request.data.get('supervisor')

                if proposal_attachment and isBase64(proposal_attachment):
                    proposal_attachment = save_base64_image(
                        proposal_attachment, container_name, domain
                    )

                application.proposal_topic = proposal_title
                application.supervisor = supervisor_id
                application.proposal_attachment = proposal_attachment

            # ---------- Academics Correction ----------
            academics = request.data.get('academics', [])
            old_academics = list(
                Application_Form_Academics.objects.filter(application_form=application).values()
            )
            old_academics_copy = old_academics.copy()  # For logging

            if old_academics:
                Application_Form_Academics.objects.filter(application_form=application).delete()

            new_academics = []
            for academic in academics:
                board = academic.get('board')
                university = academic.get('other_board') if board == "Other" else board

                try:
                    percentage = int(academic.get('obtain_marks')) / int(academic.get('total_marks')) * 100
                except (ValueError, ZeroDivisionError, TypeError):
                    percentage = None

                result = academic.get('result')
                if result and isBase64(result):
                    result = save_base64_image(result, container_name, domain)

                new_academic = {
                    'type': academic.get('type'),
                    'degree': academic.get('degree'),
                    'university': university,
                    'year': academic.get('year'),
                    'roll_no': academic.get('roll_no'),
                    'total_marks': academic.get('total_marks'),
                    'obtain_marks': academic.get('obtain_marks'),
                    'division': academic.get('division'),
                    'exam_pass_in': academic.get('exam_pass_in'),
                    'grade': academic.get('grade'),
                    'percentage': percentage,
                    'major_subject': academic.get('major_subject'),
                    'position': academic.get('position'),
                    'elective_subject_one': academic.get('elective_subject_one'),
                    'one_total_marks': academic.get('elective_subject_one_total_marks'),
                    'one_obtain_marks': academic.get('elective_subject_one_obtain_marks'),
                    'elective_subject_two': academic.get('elective_subject_two'),
                    'two_total_marks': academic.get('elective_subject_two_total_marks'),
                    'two_obtain_marks': academic.get('elective_subject_two_obtain_marks'),
                    'elective_subject_three': academic.get('elective_subject_three'),
                    'three_total_marks': academic.get('elective_subject_three_total_marks'),
                    'three_obtain_marks': academic.get('elective_subject_three_obtain_marks'),
                    'result': result,
                    'is_result_awaitng': academic.get('is_result_awaitng'),
                }

                Application_Form_Academics.objects.create(
                    application_form=application, **new_academic
                )
                new_academics.append(new_academic)

            # ---------- Publications ----------
            publications = request.data.get('publications', [])
            old_publications = list(
                ApplicationPublication.objects.filter(application_form=application).values()
            )
            old_publications_copy = old_publications.copy()  # For logging

            if old_publications:
                ApplicationPublication.objects.filter(application_form=application).delete()

            new_publications = []
            for pub in publications:
                publication = {
                    'title': pub.get('title'),
                    'name_of_journal': pub.get('name_of_journal'),
                    'year': pub.get('year'),
                    'volume': pub.get('volume'),
                    'page_nos': pub.get('page_nos'),
                    'issue': pub.get('issue'),
                    'hec_recognized': pub.get('hec_recognized')
                }
                ApplicationPublication.objects.create(application_form=application, **publication)
                new_publications.append(publication)

            application.save()

            # ---------- Change Log ----------
            def sort_key_academic(a):
                return f"{a.get('type', '')}-{a.get('degree', '')}"

            old_sorted_ac = sorted(old_academics_copy, key=sort_key_academic)
            new_sorted_ac = sorted(new_academics, key=sort_key_academic)

            changed_old, changed_new = [], []

            for old, new in zip(old_sorted_ac, new_sorted_ac):
                changes_old, changes_new = {}, {}
                for key in new:
                    old_val, new_val = old.get(key), new.get(key)
                    if str(old_val) != str(new_val):
                        changes_old[key] = old_val
                        changes_new[key] = new_val
                if changes_old or changes_new:
                    record_type = new.get('type', 'Unknown')
                    changed_old.append({'type': record_type, **changes_old})
                    changed_new.append({'type': record_type, **changes_new})

            def sort_key_pub(p):
                return f"{p.get('title', '')}-{p.get('year', '')}"

            old_sorted_pub = sorted(old_publications_copy, key=sort_key_pub)
            new_sorted_pub = sorted(new_publications, key=sort_key_pub)

            for old, new in zip(old_sorted_pub, new_sorted_pub):
                changes_old, changes_new = {}, {}
                for key in new:
                    old_val, new_val = old.get(key), new.get(key)
                    if str(old_val) != str(new_val):
                        changes_old[key] = old_val
                        changes_new[key] = new_val
                if changes_old or changes_new:
                    changed_old.append({'publication': old.get('title', 'Unknown'), **changes_old})
                    changed_new.append({'publication': new.get('title', 'Unknown'), **changes_new})

            if changed_old or changed_new:
                ApplicationLogs.objects.create(
                    application_form=application,
                    user_id=user_id,
                    email=user[0].get('email'),
                    message="Academic Information & Publications Correction",
                    previous_data=changed_old,
                    new_data=changed_new
                )

            MeritListApplication.objects.filter(application_form=application).delete()
            return Response({'success': 'Academics, Proposal & Publications updated successfully'})

    return Response(status=status.HTTP_400_BAD_REQUEST)




@api_view(['POST'])
@jwt_authentication_required
@transaction.atomic
def submitProgramCorrection(request):
    if request.method == 'POST':
        application_id = request.data.get('application_id')
        user = request.user
        user_name = user[0].get('name').replace(" ", "_")
        user_id = request.user_id

        application = Application_Form.objects.filter(id=application_id).first()
        if application is None:
            return Response({'error': 'Application not found'}, status=status.HTTP_404_NOT_FOUND)

        step = request.data.get('step')
        if step != 3:
            return Response({'error': 'Invalid step provided for program correction'}, status=status.HTTP_400_BAD_REQUEST)

        # Get old programs for logging
        old_programs_qs = ApplicationFormProgram.objects.filter(application_form=application)
        old_programs = list(old_programs_qs.values(
            'program_id', 'quota_id', 'test_required', 'test_name'
        ))

        old_program_data = []
        for item in old_programs:
            program = Program.objects.filter(id=item['program_id']).first()
            quota = Quota.objects.filter(id=item['quota_id']).first() if item['quota_id'] else None

            old_program_data.append({
                'program_name': program.name if program else 'Unknown',
                'quota_name': quota.name if quota else 'None',
                'test_required': item['test_required'],
                'test_name': item['test_name']
            })

        # Delete existing programs
        old_programs_qs.delete()

        # Save new programs
        programs = request.data.get('programs', [])
        new_program_data = []

        for program in programs:
            program_id = program.get('program_id')
            quota_id = program.get('quota_id')
            test_required = program.get('test_required')
            test_name = program.get('test_name')

            obj_program = Program.objects.filter(id=program_id).first()
            quota = Quota.objects.filter(id=quota_id).first() if quota_id else None

            if obj_program is None:
                continue  # Skip invalid programs

            ApplicationFormProgram.objects.create(
                application_form=application,
                program=obj_program,
                quota=quota,
                test_required=test_required,
                test_name=test_name
            )

            new_program_data.append({
                'program_name': obj_program.name,
                'quota_name': quota.name if quota else 'None',
                'test_required': test_required,
                'test_name': test_name
            })

        # Log the correction if there's any change
        if old_program_data != new_program_data:
            ApplicationLogs.objects.create(
                application_form=application,
                user_id=user_id,
                email=user[0].get('email'),
                message="Program Information Correction",
                previous_data=old_program_data,
                new_data=new_program_data
            )

        return Response({'success': 'Program correction submitted successfully'})
    
    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
@transaction.atomic
def submitTestCorrection(request):
    if request.method == 'POST':
        application_id = request.data.get('application_id')
        user = request.user
        user_name = user[0].get('name').replace(" ", "_")
        user_id = request.user_id
        domain = request.build_absolute_uri("/")
        container_name = str(user_id) + user_name
        step = request.data.get('step')

        application = Application_Form.objects.filter(id=application_id).first()
        if application is None:
            return Response({'error': 'Application not found'}, status=status.HTTP_404_NOT_FOUND)

        if step == 4:
            tests = request.data.get('tests', [])
            old_tests_qs = ApplicationFormTest.objects.filter(application_form=application)
            old_tests = list(old_tests_qs.values())
            old_tests_copy = old_tests.copy()  # For comparison/logging

            # Delete old test records
            old_tests_qs.delete()

            new_tests = []
            test_types_set = set()

            for test in tests:
                test_type = test.get('type')
                roll_no = test.get('roll_no')
                total_marks = test.get('total_marks')
                obtain_marks = test.get('obtain_marks')
                test_date = test.get('test_date')

                new_test = {
                    'type': test_type,
                    'roll_no': roll_no,
                    'total_marks': total_marks,
                    'obtain_marks': obtain_marks,
                    'test_date': test_date,
                }

                # Save new test
                ApplicationFormTest.objects.create(application_form=application, **new_test)
                new_tests.append(new_test)
                test_types_set.add(test_type)


            # Compare and log differences
            def sort_key(t): return f"{t.get('type', '')}-{t.get('roll_no', '')}"
            old_sorted = sorted(old_tests_copy, key=sort_key)
            new_sorted = sorted(new_tests, key=sort_key)

            changed_old = []
            changed_new = []

            for old, new in zip(old_sorted, new_sorted):
                changes_old = {}
                changes_new = {}

                for key in new:
                    old_val = old.get(key)
                    new_val = new.get(key)
                    if str(old_val) != str(new_val):
                        changes_old[key] = old_val
                        changes_new[key] = new_val

                if changes_old or changes_new:
                    changed_old.append({'type': new.get('type', 'Unknown'), **changes_old})
                    changed_new.append({'type': new.get('type', 'Unknown'), **changes_new})

            if changed_old or changed_new:
                ApplicationLogs.objects.create(
                    application_form=application,
                    user_id=user_id,
                    email=user[0].get('email'),
                    message="Test Information Correction",
                    previous_data=changed_old,
                    new_data=changed_new
                )

            # Remove from merit list if test types are not LAT or Campus Test
            allowed_tests = {"LAT", "Campus Test"}
            if not test_types_set.issubset(allowed_tests):
                print("Removing from merit list")
                MeritListApplication.objects.filter(application_form=application).delete()

            return Response({'success': 'Tests updated successfully'})

    return Response(status=status.HTTP_400_BAD_REQUEST)

def safe_json_serialize(value):
    """Ensure data is JSON serializable for response"""
    if value is None:
        return None
    
    # If it's already a dict/list, return as-is
    if isinstance(value, (dict, list)):
        return value
    
    # If it's a string, try to parse it (shouldn't happen with JSONField)
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
    
    # For other types, convert to string
    return str(value)

@api_view(['GET'])
# @jwt_authentication_required
def getApplicationLogs(request, application_id):
    if request.method != 'GET':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    try:
        application = Application_Form.objects.filter(id=application_id).first()
        if not application:
            return Response({'error': 'Application not found'}, status=status.HTTP_404_NOT_FOUND)

        # Use raw SQL to bypass Django's JSONField parsing
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id, application_form_id, user_id, email, message, 
                       previous_data, new_data, "createdAt", "updatedAt"
                FROM "ApplicationLogs" 
                WHERE application_form_id = %s
            """, [application_id])
            
            columns = [col[0] for col in cursor.description]
            results = cursor.fetchall()

        log_data = []
        for row in results:
            row_dict = dict(zip(columns, row))
            
            # Handle datetime serialization
            created_at = row_dict['createdAt'].isoformat() if row_dict['createdAt'] else None
            updated_at = row_dict['updatedAt'].isoformat() if row_dict['updatedAt'] else None
            
            # Safely handle JSON fields - they might be strings or already parsed
            def safe_json_parse(value):
                if value is None:
                    return None
                if isinstance(value, str):
                    try:
                        return json.loads(value)
                    except json.JSONDecodeError:
                        return value
                return value  # Already parsed or other type
            
            log_entry = {
                'id': row_dict['id'],
                'application_form': row_dict['application_form_id'],
                'user_id': row_dict['user_id'],
                'email': row_dict['email'],
                'message': row_dict['message'],
                'previous_data': safe_json_parse(row_dict['previous_data']),
                'new_data': safe_json_parse(row_dict['new_data']),
                'created_at': created_at,
                'updated_at': updated_at,
            }
            
            log_data.append(log_entry)
        context = {
            'logs':log_data
        }
        return Response(context, status=status.HTTP_200_OK)
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return Response({
            'error': 'Internal server error',
            'details': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

             
