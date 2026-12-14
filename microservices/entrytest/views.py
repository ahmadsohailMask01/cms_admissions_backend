import csv
from django.contrib.auth.models import User
from django.http import HttpResponse, StreamingHttpResponse
from rest_framework.decorators import api_view,authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.authtoken.models import Token
from django.db.models import F
from django.db.models import Q,Count
from microservices.entrytest.models import Entry_Test, EntryTestPrograms,Slip_Template
from microservices.application.models import Application_Form, ApplicationFormProgram,ApplicationFormTest
from microservices.fee_voucher.models import AdmissionFeeVoucher
from microservices.authentication.models import Organization,Additional_User_information
from microservices.campaign.models import Campaign
import base64
from django.conf import settings
import uuid
import os
from admissionSystem.utils.decorators import jwt_authentication_required


# Create your views here.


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
@jwt_authentication_required
def getEntryTests(request):
    user = request.user
    organization_id = 1
    organization = Organization.objects.filter(id=organization_id).first()
    entry_tests = Entry_Test.objects.filter(organization=organization)
    response_data = []

    for test in entry_tests:
        program_ids = list(EntryTestPrograms.objects.filter(entry_test=test).values_list('program_id', flat=True))
        response_data.append({
            'id': test.id,
            'campaign_id': test.campaign_id,
            'title': test.title,
            'description': test.description,
            'type': test.type,
            'date': test.date,
            'total_score': test.total_score,
            'location_type': test.location_type,
            'location': test.location,
            'program_ids': program_ids if program_ids else [],
        })

    return Response({'entry_tests': response_data})

@api_view(['POST'])
@jwt_authentication_required
def addEntryTest(request):
    user = request.user
    organization_id = 1

    title = request.data.get('title')
    description = request.data.get('description')
    type = request.data.get('type')
    date = request.data.get('date')
    total_score = request.data.get('total_score')
    location_type = request.data.get('location_type')
    location = request.data.get('location')
    campaign_id = request.data.get('campaign_id')
    program_ids = request.data.get('program_ids', [])

    organization = Organization.objects.filter(id=organization_id).first()
    entry_test = Entry_Test.objects.create(
        title=title,
        description=description,
        organization=organization,
        type=type,
        date=date,
        total_score=total_score,
        location_type=location_type,
        location=location,
        campaign_id=campaign_id
    )

    for program_id in program_ids:
        EntryTestPrograms.objects.create(entry_test=entry_test, program_id=program_id)

    return Response({'success': 'Entry Test added successfully'})


@api_view(['POST'])
@jwt_authentication_required
def updateEntryTest(request):
    id = request.data.get('id')
    title = request.data.get('title')
    description = request.data.get('description')
    type = request.data.get('type')
    date = request.data.get('date')
    total_score = request.data.get('total_score')
    location_type = request.data.get('location_type')
    location = request.data.get('location')
    campaign_id = request.data.get('campaign_id')
    program_ids = request.data.get('program_ids', [])

    entry_test = Entry_Test.objects.filter(id=id).first()
    if not entry_test:
        return Response({'error': 'Entry Test not found'}, status=status.HTTP_404_NOT_FOUND)

    # Update fields
    entry_test.title = title
    entry_test.description = description
    entry_test.type = type
    entry_test.date = date
    entry_test.total_score = total_score
    entry_test.location_type = location_type
    entry_test.location = location
    entry_test.campaign_id = campaign_id
    entry_test.save()

    # Remove old program mappings
    EntryTestPrograms.objects.filter(entry_test=entry_test).delete()

    # Add new program mappings
    for program_id in program_ids:
        EntryTestPrograms.objects.create(entry_test=entry_test, program_id=program_id)

    return Response({'success': 'Entry Test updated successfully'})

@api_view(['GET'])
@jwt_authentication_required
def deleteEntryTest(request,entry_test_id):
    if(request.method == 'GET'):
        entry_test = Entry_Test.objects.filter(id=entry_test_id).first()
        entry_test.delete()
        context = {
            'success': 'Entry Test deleted successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@jwt_authentication_required
def getEntryTestById(request,entry_test_id):
    if(request.method == 'GET'):
        entry_test = Entry_Test.objects.filter(id=entry_test_id)
        context = {
            'entry_test': entry_test.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
    
@api_view(['POST'])
@jwt_authentication_required
def getEntryTestByCampaigns(request):
    if request.method == 'POST':
        entry_tests = []
        campaign_ids = request.data.get('campaign_ids')

        if campaign_ids is None:
            return Response({'error': 'campaign_ids is required'}, status=status.HTTP_400_BAD_REQUEST)

        for campaign_id in campaign_ids:
            campaign = Campaign.objects.filter(id=campaign_id).first()

            if campaign is not None:
                campaign_entry_tests = Entry_Test.objects.filter(campaign=campaign).annotate(campaign_name=F('campaign__name'))
                entry_tests.extend(campaign_entry_tests.values())
        context = {
            'entry_tests': entry_tests
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
class Echo:
    def write(self, value):
        return value   
@api_view(['GET'])
# @jwt_authentication_required
def export_entry_test_applications_csv(request, entry_test_id):
    """
    Export CSV of applications for a specific entry test that meet the criteria:
    - Applied to programs linked to the entry test
    - Have vouchers that are paid (is_paid=1)
    - Have 'Campus Test' in ApplicationFormTest type
    """
    try:
        entry_test = Entry_Test.objects.filter(id=entry_test_id).first()
        if not entry_test:
            return Response({'error': 'Entry Test not found'}, status=status.HTTP_404_NOT_FOUND)

        # Get programs linked to the entry test
        program_ids = EntryTestPrograms.objects.filter(
            entry_test=entry_test
        ).values_list('program_id', flat=True)

        if not program_ids:
            return Response({'error': 'No programs found for this entry test'}, status=status.HTTP_404_NOT_FOUND)

        # Application forms applied to relevant programs
        apps_with_programs = ApplicationFormProgram.objects.filter(
            program_id__in=program_ids
        ).values_list('application_form_id', flat=True)

        # Application forms with 'Campus Test'
        apps_with_test = ApplicationFormTest.objects.filter(
            type__icontains='Campus Test'
        ).values_list('application_form_id', flat=True)

        # Applications where all vouchers are paid
        fully_paid_app_ids = AdmissionFeeVoucher.objects.values('application_form_id')\
            .annotate(total=Count('id'), paid=Count('id', filter=Q(is_paid=1)))\
            .filter(total=F('paid'))\
            .values_list('application_form_id', flat=True)

        # Final application form IDs meeting all criteria
        valid_app_ids = set(apps_with_programs) & set(apps_with_test) & set(fully_paid_app_ids)

        # Get applications with prefetching related objects
        applications = Application_Form.objects.filter(
            id__in=valid_app_ids
        ).prefetch_related(
            'applicationformtest_set',
            'applicationformprogram_set',
            'admissionfeevoucher_set'
        ).distinct()

        # CSV streaming setup
        pseudo_buffer = Echo()
        writer = csv.writer(pseudo_buffer)

        def row_generator():
            # Write header
            yield writer.writerow([
                'Form Number',
                'Name',
                'CNIC',
                'Father Name',
                'Phone',
                'Date of Birth',
                'Gender',
                'City',
                'Province',
                'Father Phone',
                'Emergency Contact',
                'Emergency Contact No'
            ])

            # Write application rows
            for app in applications:
                yield writer.writerow([
                    app.id,
                    app.name or '',
                    app.applicant_cnic or '',
                    app.father_name or '',
                    app.applicant_phone or '',
                    app.dob or '',
                    app.gender or '',
                    app.p_city or '',
                    app.p_province or '',
                    app.father_phone or '',
                    app.emergency_contact_name or '',
                    app.emergency_contact_no or ''
                ])

        response = StreamingHttpResponse(row_generator(), content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="entry_test_{entry_test_id}_applications.csv"'
        return response

    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
@jwt_authentication_required
def getEntryTestByCampaigns(request):
    if request.method == 'POST':
        campaign_ids = request.data.get('campaign_ids')
        if not campaign_ids:
            return Response({'error': 'Campaign IDs are required'}, status=status.HTTP_400_BAD_REQUEST)

        entry_tests = Entry_Test.objects.filter(campaign_id__in=campaign_ids)
        context = {
            'entry_tests': entry_tests.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)


# #######################Slip template Crud####################################

# @api_view(['GET'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def getTestTemplates(request):
#     if(request.method == 'GET'):
#         user = request.user
#         user_additional_information = Additional_User_information.objects.filter(user=user).first()
#         organization_id = user_additional_information.organization_id
#         slip_templates = Slip_Template.objects.filter(organization_id=organization_id)
#         context = {
#             'slip_templates': slip_templates.values()
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['POST'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def addTestTemplate(request):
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
#         website = request.data.get('website')
#         organization = Organization.objects.filter(id=organization_id).first()
#         template = Slip_Template.objects.create(name=name,description=description,logo=logo,phone=phone,email=email,website=website,organization=organization)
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
# def updateTestTemplate(request,slip_template_id):
#     if(request.method == 'POST'):
#         id = slip_template_id
#         name = request.data.get('name')
#         description = request.data.get('description')
#         logo = request.data.get('logo')
#         phone = request.data.get('phone')
#         email = request.data.get('email')
#         website = request.data.get('website')
#         template = Slip_Template.objects.filter(id=id).first()
#         template.name = name
#         if(isBase64(logo)):
#             domain = request.build_absolute_uri("/")
#             logo = save_base64_image(logo, 'slip_template_logos',domain)
#             template.logo = logo
#         template.phone = phone
#         template.email = email
#         template.website = website
#         template.description = description
#         template.save()
#         context = {
#             'success': 'Slip Template updated successfully'
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['GET'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def deleteTestTemplate(request,slip_template_id):
#     if(request.method == 'GET'):
#         template = Slip_Template.objects.filter(id=slip_template_id).first()
#         template.delete()
#         context = {
#             'success': 'Slip Template deleted successfully'
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['GET'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def getTestTemplateById(request,slip_template_id):
#     if(request.method == 'GET'):
#         template = Slip_Template.objects.filter(id=slip_template_id)
#         context = {
#             'slip_template': template.values()
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
