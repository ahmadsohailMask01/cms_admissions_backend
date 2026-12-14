from django.contrib.auth.models import User
from rest_framework.decorators import api_view,authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.authtoken.models import Token
from django.db.models import F
from django.db.models import Q
from microservices.authentication.models import Organization,Additional_User_information
from admissionSystem.utils.decorators import jwt_authentication_required
from microservices.application.models import Application_Form
import base64
from django.conf import settings
import uuid
import os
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
@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def getUsersByCompany(request):
    if(request.method == 'GET'):
        user = request.user
        user_additional_information = Additional_User_information.objects.filter(user=user).first()
        organization_id = user_additional_information.organization_id
        users = User.objects.filter(additional_user_information__organization_id=organization_id,is_staff=0).annotate(applicant_first_name=F('first_name'),applicant_last_name=F('last_name'),applicant_email=F('email'),applicant_phone=F('additional_user_information__phone'),status=F('additional_user_information__status'))
        context = {
            'applicants': users.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def changeApplicantStatus(request,applicant_id):
    if(request.method == 'POST'):
        id = applicant_id
        user = User.objects.filter(id=id).first()
        additional_user_information = Additional_User_information.objects.filter(user=user).first()
        sstatus = request.data.get('status')
        additional_user_information.status = sstatus
        additional_user_information.save()
        context = {
            'success': 'Status updated successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def updatePhoneCnic(request):
    if request.method == 'POST':
        user = request.user
        user_id = request.data.get('id')
        phone = request.data.get('phone')
        cnic = request.data.get('cnic')

        if not phone and not cnic:
            return Response({"error": "At least one of Phone or CNIC is required."}, status=status.HTTP_400_BAD_REQUEST)

        additional_info = Additional_User_information.objects.filter(user_id=user_id).first()
        if not additional_info:
            return Response({"error": "User additional information not found."}, status=status.HTTP_404_NOT_FOUND)

        # Check uniqueness only if phone is being updated and is different
        if phone and phone != additional_info.phone:
            if Additional_User_information.objects.filter(phone=phone).exclude(user_id=user_id).exists():
                return Response({"error": "Phone number is already in use."}, status=status.HTTP_400_BAD_REQUEST)
            additional_info.phone = phone

        # Check uniqueness only if cnic is being updated and is different
        if cnic and cnic != additional_info.cnic:
            if Additional_User_information.objects.filter(cnic=cnic).exclude(user_id=user_id).exists():
                return Response({"error": "CNIC is already in use."}, status=status.HTTP_400_BAD_REQUEST)
            additional_info.cnic = cnic
            application_form = Application_Form.objects.filter(user_id=user_id)
            if application_form.exists():
                application_form.update(applicant_cnic=cnic)
        additional_info.save()

        return Response({"success": "Phone and/or CNIC updated successfully."}, status=status.HTTP_200_OK)

    return Response(status=status.HTTP_405_METHOD_NOT_ALLOWED)
@api_view(['POST'])
@jwt_authentication_required
def updateOrganizationDetails(request):
    if request.method == 'POST':
        email = request.data.get('email')
        whatsapp_api_key = request.data.get('whatsappKey')
        ad_url = request.data.get('fileBase64')
        phones = request.data.get('phoneNumbers')
        lifetimesms_api_token = request.data.get('lifetimesmsApiToken')
        lifetimesms_api_secret = request.data.get('lifetimesmsApiSecret')
        organization = Organization.objects.filter(id=1).first()
        if not organization:
            return Response({"error": "Organization not found."}, status=status.HTTP_404_NOT_FOUND)
        # Check uniqueness only if email is being updated and is different
        organization.email = email if email else organization.email
        organization.whatsapp_api_key = whatsapp_api_key if whatsapp_api_key else organization.whatsapp_api_key
        if ad_url and isBase64(ad_url):
            domain = request.build_absolute_uri('/')
            organization.ad_url = save_base64_image(ad_url, 'organization_ads', domain)
        else:
            organization.ad_url = ad_url if ad_url else organization.ad_url
        organization.phones = phones if phones else organization.phones
        organization.lifetimesms_api_token = lifetimesms_api_token if lifetimesms_api_token else organization.lifetimesms_api_token
        organization.lifetimesms_api_secret = lifetimesms_api_secret if lifetimesms_api_secret else organization.lifetimesms_api_secret
        organization.save()
        return Response({"success": "Organization details updated successfully."}, status=status.HTTP_200_OK)
    else:
        return Response(status=status.HTTP_405_METHOD_NOT_ALLOWED)

@api_view(['GET'])
@jwt_authentication_required
def getOrganizationDetails(request):
    if request.method == 'GET':
        organization = Organization.objects.filter(id=1).first()
        if not organization:
            return Response({"error": "Organization not found."}, status=status.HTTP_404_NOT_FOUND)
        
        organization_data = {
            "email": organization.email,
            "whatsapp_api_key": organization.whatsapp_api_key,
            "ad_url": organization.ad_url,
            "phones": organization.phones,
            "lifetimesms_api_token": organization.lifetimesms_api_token,
            "lifetimesms_api_secret": organization.lifetimesms_api_secret
        }
        return Response(organization_data, status=status.HTTP_200_OK)
    else:
        return Response(status=status.HTTP_405_METHOD_NOT_ALLOWED)
@api_view(['GET'])
def getOrganizationDetailsPublic(request):
    if request.method == 'GET':
        organization = Organization.objects.filter(id=1).first()
        if not organization:
            return Response({"error": "Organization not found."}, status=status.HTTP_404_NOT_FOUND)
        
        organization_data = {
            "email": organization.email,
            "ad_url": organization.ad_url,
            "phones": organization.phones
        }
        return Response(organization_data, status=status.HTTP_200_OK)
    else:
        return Response(status=status.HTTP_405_METHOD_NOT_ALLOWED)