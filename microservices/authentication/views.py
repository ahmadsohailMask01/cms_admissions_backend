import json
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login
from rest_framework.decorators import api_view,authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.authtoken.models import Token
from django.utils.crypto import get_random_string
from microservices.authentication.models import AuthSession, Organization,Additional_User_information, Roles,UserDepartments
from microservices.department.models import Department
from microservices.faculty.models import Faculty, FacultyMember, FacultyMemberProgram
from microservices.degree.models import Program, ProgramDepartments
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.conf import settings
import uuid
import os
from azure.storage.blob import BlobServiceClient, BlobClient, ContainerClient
from azure.core.exceptions import ResourceExistsError
import base64
from admissionSystem.utils.decorators import jwt_authentication_required 
from admissionSystem.utils.register_user import register_user
from admissionSystem.utils.login_user import login_user
from admissionSystem.utils.validate_user_session import validate_user_session
from admissionSystem.utils.update_email_pass import update_email_pass
from admissionSystem.utils.update_password import update_password
from admissionSystem.utils.decode_token import decode_token
from microservices.authentication.models import AuthUser
from microservices.campus.models import Campus
from django.db.models import F, Subquery, OuterRef
from django.db.models import Q
from django.contrib.postgres.aggregates import ArrayAgg
import requests
import urllib.parse
# Create your views here.
def generate_password():
    password = password = get_random_string(length=8, allowed_chars='abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPRSTUVWXYZ23456789')
    return password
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

def xor_encrypt(data: str, key: str) -> str:
    encrypted = ''.join(chr(ord(c) ^ ord(key[i % len(key)])) for i, c in enumerate(data))
    return base64.b64encode(encrypted.encode()).decode()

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
def send_registration_email(email, password, organization_id,token):
    subject = 'PCSIR Admissions Portal'
    from_email = settings.EMAIL_HOST_USER or 'no-reply@pcsir.gov.pk'
    recipient_list = [email]
    
    html_message = render_to_string('registration_email.html', {
        'email': email,
        'password': password,
        'organization_id': organization_id,
        'token':token,
    })
    plain_message = strip_tags(html_message)
    
    send_mail(subject, plain_message, from_email, recipient_list, html_message=html_message, fail_silently=False)

def send_password_reset_email(email, new_password):
    subject = 'PCSIR Admissions Portal'
    from_email = settings.EMAIL_HOST_USER or 'no-reply@pcsir.gov.pk'
    recipient_list = [email]
    
    html_message = render_to_string('password_reset_email.html', {
        'email': email,
        'new_password': new_password,
    })
    plain_message = strip_tags(html_message)
    
    send_mail(subject, plain_message, from_email, recipient_list, html_message=html_message, fail_silently=False)

def send_whatsapp_message(api_key, mobile, message):
    """
    Sends a WhatsApp message using myapi.pk
    :param api_key: Your myapi.pk API key
    :param mobile: Receiver's number in international format (e.g., 923001234567)
    :param message: The message to send (e.g., 'Hello World!')
    :return: Response from the server
    """
    base_url = "http://myapi.pk/api/send.php"
    payload = {
        "api_key": api_key,
        "mobile": mobile,
        "message": urllib.parse.quote(message)
    }

    full_url = f"{base_url}?api_key={payload['api_key']}&mobile={payload['mobile']}&message={payload['message']}"
    try:
        response = requests.get(full_url)
        return response.text  # or response.json() if the API returns JSON
    except requests.RequestException as e:
        return f"Request failed: {e}"

def format_phone_number(local_number):
    """
    Converts local Pakistani phone number (e.g., 03331112222) to international format (e.g., 923331112222)
    """
    if local_number.startswith("0"):
        return "92" + local_number[1:]
    return local_number  # Assume already formatted

@api_view(['POST'])
def register_applicant(request):
    try:
        # -------------------------
        # Extract Data
        # -------------------------
        email = request.data.get('email')
        first_name = request.data.get('first_name')
        last_name = request.data.get('last_name')
        phone = request.data.get('phone')
        campus_id = request.data.get('campus_id')
        organization_id = request.data.get('organization_id')

        # -------------------------
        # Validate Required Fields
        # -------------------------
        if not all([email, first_name, last_name, phone, organization_id, campus_id]):
            return Response(
                {"success": False, "error": "Missing required fields."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # -------------------------
        # Check Phone Already Exists
        # -------------------------
        whatsapp_unique = Additional_User_information.objects.filter(phone=phone).first()

        if whatsapp_unique:
            return Response(
                {"success": False, "error": "Phone number already exists."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # -------------------------
        # Verify Organization
        # -------------------------
        organization = Organization.objects.filter(id=organization_id).first()

        if not organization:
            return Response(
                {"success": False, "error": "Organization not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        # -------------------------
        # Generate Credentials
        # -------------------------
        name = f"{first_name} {last_name}"
        username = email
        password = generate_password()

        # -------------------------
        # Register User via API
        # -------------------------
        api_response = register_user(
            name=name,
            email=email,
            password=password,
            role_id=4,
            microservice_id=1
        )

        if not api_response:
            return Response(
                {"success": False, "error": "No response from authentication service."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        if not api_response.get("success"):
            return Response(
                {"success": False, "error": api_response.get("error", "User registration failed.")},
                status=status.HTTP_400_BAD_REQUEST
            )

        # -------------------------
        # Get User ID
        # -------------------------
        print("API RESPONSE: ", api_response)
        user_id = api_response.get("data", {}).get("data", {}).get("id")

        if not user_id:
            return Response(
                {"success": False, "error": "User ID not returned from API."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        print("User ID:", user_id)

        # -------------------------
        # Save Additional Information
        # -------------------------
        additional_information = Additional_User_information.objects.create(
            user=user_id,
            organization=organization,
            phone=phone,
            role="applicant",
            status=1,
            campus_id=campus_id
        )

        # -------------------------
        # Create Token
        # -------------------------
        data = {
            "email": email,
            "password": password
        }

        data_str = json.dumps(data)
        key = "secret123"
        token = xor_encrypt(data_str, key)

        # -------------------------
        # Send Email
        # -------------------------
        send_registration_email(email, password, organization_id, token)

        # -------------------------
        # Send WhatsApp (Optional)
        # -------------------------
        api_key = '923006304484-73ac8ca3-5343-4971-be54-50b0ae7a8e09'
        mobile = format_phone_number(phone)

        message = f"""
        Dear {name},

        You have been successfully registered as an applicant in the BZU Admission Portal.

        Your credentials:

        Email: {email}
        Password: {password}

        Best regards,
        Admission System Team
        """

        # Uncomment if needed
        # whats_response = send_whatsapp_message(api_key=api_key, mobile=mobile, message=message)
        # print("WhatsApp Response:", whats_response)

        # -------------------------
        # Success Response
        # -------------------------
        return Response(
            {
                "success": True,
                "message": "Registration successful. Credentials sent to email."
            },
            status=status.HTTP_201_CREATED
        )

    except Exception as e:
        print("Registration Error:", str(e))

        return Response(
            {
                "success": False,
                "error": f"An unexpected error occurred: {str(e)}"
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
    
@api_view(['POST'])
def login(request):
    if request.method == 'POST':
        email = request.data.get('email')
        password = request.data.get('password')
        response = login_user(email, password, 1)
        # response = {'message': 'Logged in successfully!', 'email': 'imabdulrafayy@gmail.com', 'accessToken': 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VyIjp7ImlkIjoxMywibmFtZSI6IkFiZHVsIFJhZmF5IiwiZW1haWwiOiJpbWFiZHVscmFmYXl5QGdtYWlsLmNvbSIsInJvbGVfaWQiOjEsImNyZWF0ZWRBdCI6IjIwMjQtMTEtMjFUMTA6MDU6MjMuMDI3WiIsInVwZGF0ZWRBdCI6IjIwMjQtMTEtMjFUMTA6MDU6MjMuMDI3WiJ9LCJyb2xlX2lkIjoxLCJwZXJtaXNzaW9ucyI6W10sInJlc291cmNlcyI6W10sIm1pY3Jvc2VydmljZXMiOltdLCJpYXQiOjE3MzM5ODg4MTgsImV4cCI6MTc0MTc2NDgxOH0.y9k1wVxJjpuCTEcY6Zy2MEoXzY7GhBGr4EqjcmyOVlE', 'refreshToken': 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VyIjp7ImlkIjoxMywibmFtZSI6IkFiZHVsIFJhZmF5IiwiZW1haWwiOiJpbWFiZHVscmFmYXl5QGdtYWlsLmNvbSIsInJvbGVfaWQiOjEsImNyZWF0ZWRBdCI6IjIwMjQtMTEtMjFUMTA6MDU6MjMuMDI3WiIsInVwZGF0ZWRBdCI6IjIwMjQtMTEtMjFUMTA6MDU6MjMuMDI3WiJ9LCJyb2xlX2lkIjoxLCJwZXJtaXNzaW9ucyI6W10sInJlc291cmNlcyI6W10sIm1pY3Jvc2VydmljZXMiOltdLCJpYXQiOjE3MzM5ODg4MTgsImV4cCI6MTczNDU5MzYxOH0.XSsG4C5cyj9sDOGSPwzPUSRRL5RJWJ28mLSoteu-fOg'}
        # print(response)
        if response.get('token'):
            token = response.get('token')
            # decoded_token = decode_token(token)
            # print(decoded_token)
            user = response.get('user')
            user_id = user.get('id')
            additional_info = Additional_User_information.objects.filter(user=user_id).first()
            campus = Campus.objects.filter(id=additional_info.campus_id).first()
            
            # -------------------------
            # Access Level Logic
            # -------------------------
            role_id = user.get('role_id')
            fm = FacultyMember.objects.filter(user_id=user_id, role_id=role_id).first()
            access_level = None

            if role_id and int(role_id) == 1:
                access_level = {
                    'type': 'super_admin',
                    'campus_ids': list(Campus.objects.values_list('id', flat=True)),
                    'faculty_ids': list(Faculty.objects.values_list('id', flat=True)),
                    'department_ids': list(Department.objects.values_list('id', flat=True)),
                    'program_ids': list(Program.objects.values_list('id', flat=True)),
                    'local_program_ids': list(Program.objects.values_list('id', flat=True))
                }
            elif fm:
                fmp = FacultyMemberProgram.objects.filter(faculty_member_id=fm.ref_id)
                if fmp.exists():
                    remote_program_ids = list(fmp.values_list('program_id', flat=True))
                    local_program_ids = list(Program.objects.filter(ref_id__in=remote_program_ids).values_list('id', flat=True))
                    dept_ids = list(ProgramDepartments.objects.filter(program_id__in=local_program_ids).values_list('department_id', flat=True).distinct())
                    access_level = {
                        'type': 'program',
                        'program_ids': remote_program_ids,
                        'local_program_ids': local_program_ids,
                        'department_ids': dept_ids
                    }
                elif fm.department_id:
                    local_dept = Department.objects.filter(ref_id=fm.department_id).first()
                    if local_dept:
                        access_level = {
                            'type': 'department',
                            'department_ids': [local_dept.id]
                        }
                elif fm.faculty_id:
                    local_faculty = Faculty.objects.filter(ref_id=fm.faculty_id).first()
                    if local_faculty:
                        access_level = {
                            'type': 'faculty',
                            'faculty_ids': [local_faculty.id]
                        }
                elif fm.campus_id:
                    local_campus = Campus.objects.filter(ref_id=fm.campus_id).first()
                    if local_campus:
                        access_level = {
                            'type': 'campus',
                            'campus_ids': [local_campus.id]
                        }

            context = {
                'token': token,
                'session_key': response.get('session_key'),
                'user': {
                    'id': user_id,
                    'fullName': user.get('fullName'),
                    'email': user.get('email'),
                    'campus_id': additional_info.campus_id,
                    'campus_name': campus.name if campus else None,
                    'role': additional_info.role,
                    'rolePermissions': user.get('rolePermissions') if user else None,
                    'access_level': access_level
                }
            }
            return Response(context)
        else:
            return Response({'error': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@jwt_authentication_required
def loginWithToken(request):
    if request.method == 'GET':
        user = request.user
        print(user)
        user_id = request.user_id
        role_id = user[0].get('role_id')
        name = user[0].get('name')
        email = user[0].get('email')
        # -------------------------
        # Access Level Logic
        # -------------------------
        fm = FacultyMember.objects.filter(user_id=user_id, role_id=role_id).first()
        access_level = None

        if role_id and int(role_id) == 1:
            access_level = {
                'type': 'super_admin',
                'campus_ids': list(Campus.objects.values_list('id', flat=True)),
                'faculty_ids': list(Faculty.objects.values_list('id', flat=True)),
                'department_ids': list(Department.objects.values_list('id', flat=True)),
                'program_ids': list(Program.objects.values_list('id', flat=True)),
                'local_program_ids': list(Program.objects.values_list('id', flat=True))
            }
        elif fm:
            fmp = FacultyMemberProgram.objects.filter(faculty_member_id=fm.ref_id)
            if fmp.exists():
                remote_program_ids = list(fmp.values_list('program_id', flat=True))
                local_program_ids = list(Program.objects.filter(ref_id__in=remote_program_ids).values_list('id', flat=True))
                dept_ids = list(ProgramDepartments.objects.filter(program_id__in=local_program_ids).values_list('department_id', flat=True).distinct())
                access_level = {
                    'type': 'program',
                    'program_ids': remote_program_ids,
                    'local_program_ids': local_program_ids,
                    'department_ids': dept_ids
                }
            elif fm.department_id:
                local_dept = Department.objects.filter(ref_id=fm.department_id).first()
                if local_dept:
                    access_level = {
                        'type': 'department',
                        'department_ids': [local_dept.id]
                    }
            elif fm.faculty_id:
                local_faculty = Faculty.objects.filter(ref_id=fm.faculty_id).first()
                if local_faculty:
                    access_level = {
                        'type': 'faculty',
                        'faculty_ids': [local_faculty.id]
                    }
            elif fm.campus_id:
                local_campus = Campus.objects.filter(ref_id=fm.campus_id).first()
                if local_campus:
                    access_level = {
                        'type': 'campus',
                        'campus_ids': [local_campus.id]
                    }

        context = {
            'user': {
                'id': user_id,
                'name': name,
                'email': email,
                'role': user[0].get('Role').get('name'),
                'role_id': role_id,
                'access_level': access_level
            },
            'rolePermissions':request.rolePermissions,
            'department_id': request.department_id,
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
    
@api_view(['POST'])
def register_organization(request):
    if request.method == 'POST':
        first_name = request.data.get('first_name')
        last_name = request.data.get('last_name')
        name = first_name + " " +last_name
        username = request.data.get('email')
        password = request.data.get('password')
        email = request.data.get('email')
        organization_name = request.data.get('organization_name')
        organization_short_name = request.data.get('organization_short_name')
        organization_phone_no = request.data.get('organization_phone_no')
        organization_address = request.data.get('organization_address')
        organization_city = request.data.get('organization_city')
        organization_country = request.data.get('organization_country')
        organization_postal_code = request.data.get('organization_postal_code')
        role = "super-admin"
        organization = Organization.objects.create(name=organization_name,short_name=organization_short_name,phone_no=organization_phone_no,address=organization_address,city=organization_city,country=organization_country,postal_code=organization_postal_code)
        organization.save()
        # user = User.objects.create_user(first_name=first_name,last_name=last_name,username=username, password=password, email=email,is_staff=True,is_active=True,is_superuser=True)
        # user.save()
        response = register_user(name, email, password, role_id=5, microservice_id=1)

        if not response.get("success"):
                return Response(
                    {"success": False, "error": response.get("error")},
                    status=status.HTTP_400_BAD_REQUEST
                )

        user_id = response.get("data", {}).get("id")
        if not user_id:
            return Response(
                    {"success": False, "error": "Failed to retrieve user ID from API response."},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        user_id = response.get('id')
        additional_user_information = Additional_User_information.objects.create(user_id=user_id,organization=organization,role=role)
        additional_user_information.save()
        # token = Token.objects.create(user=user)
        context = {
            'success': 'Organization registered successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['GET'])
def getAuthUsers(request):  
    if request.method == 'GET':
        users = AuthUser.objects.all()
        context = {
            'users': users.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def change_password(request):
    if request.method == 'POST':
        user = request.user
        current_password = request.data.get('current_password')
        new_password = request.data.get('new_password')
        if not user.check_password(current_password):
            return Response({'error': 'Current password is incorrect.'}, status=status.HTTP_400_BAD_REQUEST)
        user.set_password(new_password)
        user.save()
        context = {
            'success': 'Password changed successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def logout(request):
    if request.method == 'POST':
        request.user.auth_token.delete()
        context = {
            'success': 'Successfully logged out'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def addAdminUser(request):
    if request.method == 'POST':
        user = request.user
        user_id = request.user_id
        additional_user_information = Additional_User_information.objects.filter(user_id=user_id).first()
        organization = Organization.objects.filter(id=additional_user_information.organization_id).first()
        first_name = request.data.get('first_name')
        name = first_name
        email = request.data.get('email')
        role = request.data.get('role')
        password = request.data.get('password')
        department_ids = request.data.get('department_ids')
        response = register_user(name, email, password, role_id=role, microservice_id=1)

        if not response.get("success"):
                return Response(
                    {"success": False, "error": response.get("error")},
                    status=status.HTTP_400_BAD_REQUEST
                )

        user_id = response.get("data", {}).get("id")
        if not user_id:
            return Response(
                    {"success": False, "error": "Failed to retrieve user ID from API response."},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        additional_information = Additional_User_information.objects.create(
                user_id=user_id,
                organization=organization,
            )
        additional_information.save()
        for department_id in department_ids:
            user_department = UserDepartments.objects.create(user_id=user_id,department=department_id)
            user_department.save()
        context = {
            'success': 'Admin user added successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['DELETE'])
@jwt_authentication_required
def deleteAdminUser(request,id):
    if request.method == 'DELETE':
        user = request.user
        user = AuthUser.objects.filter(id=id).first()
        user.delete()
        context = {
            'success': 'Admin user deleted successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['PUT']) 
@jwt_authentication_required
def updateAdminUser(request):
    if request.method == 'PUT':
        id = request.data.get('id')
        user = AuthUser.objects.filter(id=id).first()
        user_id =user.id
        if not user:
            return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
        
        # Retrieve data from request
        first_name = request.data.get('first_name')
        username = request.data.get('email')
        email = request.data.get('email')
        role = request.data.get('role')
        department_ids = request.data.get('department_ids')

        # Update user fields
        if first_name is not None:
            user.name = first_name
        if email is not None:
            user.email = email
        if role is not None:
            user.role_id = role
        user.save()

        # Handle departments
        if department_ids is not None:
            # Delete old departments
            UserDepartments.objects.filter(user_id=user_id).delete()

            # Add new departments
            for department_id in department_ids:
                UserDepartments.objects.create(user_id=user_id, department=department_id)

        context = {
            'success': 'Admin user updated successfully'
        }
        return Response(context, status=status.HTTP_200_OK)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@jwt_authentication_required
def getAdminUsers(request):
    if request.method == 'GET':
        users = AuthUser.objects.filter(role_id=5).annotate(
            role=Subquery(
                Roles.objects.filter(id=OuterRef('role_id')).values('name')[:1]
            ),
        )
        
        # Prepare the response data manually
        response_data = []
        for user in users:
            department_ids = UserDepartments.objects.filter(user_id=user.id).values_list('department', flat=True)
            response_data.append({
                'id': user.id,
                'name': user.name,
                'email': user.email,
                'role': user.role,
                'role_id': user.role_id,
                'department_ids': list(department_ids)
            })

        return Response({'users': response_data}, status=status.HTTP_200_OK)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def get_user_info(request):
    if request.method == 'GET':
        user = request.user
        additional_information = Additional_User_information.objects.filter(user=user).first()
        organization = Organization.objects.filter(id=additional_information.organization_id).first()
        user_data = {
                'first_name': user.first_name,
                'last_name': user.last_name,
                'email': user.email,
                'phone': additional_information.phone if additional_information.phone else None,
                'organization_id': additional_information.organization_id if additional_information.organization_id else None,
                'organization_name': organization.name if organization else None,
                'profile_image_url': additional_information.image_url if additional_information.image_url else None,
                'is_staff': user.is_staff,
                'is_active': user.is_active,
                'role': additional_information.role
        }
        return Response({'user': user_data}, status=status.HTTP_200_OK)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def get_organization(request):
    if request.method == 'GET':
        user = request.user
        additional_information = Additional_User_information.objects.filter(user=user).first()
        organization = Organization.objects.filter(id=additional_information.organization_id).first()
        organization_data = {
            'first_name': user.first_name,
            'last_name': user.last_name,
            'organization_name': organization.name,
            'organization_short_name': organization.short_name,
            'organization_phone_no': organization.phone_no,
            'organization_address': organization.address,
            'organization_city': organization.city,
            'organization_country': organization.country,
            'organization_postal_code': organization.postal_code,
            'logo_url': organization.logo_url
        }
        return Response({'organization': organization_data}, status=status.HTTP_200_OK)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def edit_organization(request):
    if request.method == 'POST':
        user = request.user
        domain = request.build_absolute_uri("/")
        additional_information = Additional_User_information.objects.filter(user=user).first()
        organization = Organization.objects.filter(id=additional_information.organization_id).first()
        organization.name = request.data.get('organization_name')
        organization.short_name = request.data.get('organization_short_name')
        organization.phone_no = request.data.get('organization_phone_no')
        organization.address = request.data.get('organization_address')
        organization.city = request.data.get('organization_city')
        organization.country = request.data.get('organization_country')
        organization.postal_code = request.data.get('organization_postal_code')
        if(isBase64(request.data.get('logo_url'))):
            organization.logo_url = save_base64_image(request.data.get('logo_url'),str(user.id)+user.first_name+user.last_name,domain)  
        organization.save()
        user = User.objects.filter(id=user.id).first()
        user.first_name = request.data.get('first_name')
        user.last_name = request.data.get('last_name')
        user.save()
        context = {
            'success': 'Organization updated successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def edit_user_info(request):
    if request.method == 'POST':
        user = request.user
        domain = request.build_absolute_uri("/")
        additional_information = Additional_User_information.objects.filter(user=user).first()
        user = User.objects.filter(id=user.id).first()
        first_name = request.data.get('first_name')
        last_name = request.data.get('last_name')
        phone = request.data.get('phone')
        image = request.data.get('image')
        container_name = str(user.id)+user.first_name+user.last_name
        container_name =  container_name.lower()
        additional_information.phone = phone
        if(isBase64(image)):
            additional_information.image_url = save_base64_image(image,container_name,domain)
        additional_information.save()

        user.first_name = first_name
        user.last_name = last_name
        user.save()
        organization = Organization.objects.filter(id=additional_information.organization_id).first()
        user_data = {
                'first_name': user.first_name,
                'last_name': user.last_name,
                'email': user.email,
                'phone': additional_information.phone if additional_information.phone else None,
                'organization_id': additional_information.organization_id if additional_information.organization_id else None,
                'organization_name': organization.name if organization else None,
                'profile_image_url': additional_information.image_url if additional_information.image_url else None,
                'is_staff': user.is_staff,
                'is_active': user.is_active,
                'role': additional_information.role
        }
        context = {
            'success': 'User information updated successfully',
            'user': user_data
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)   

@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def forgot_password(request):
    if request.method == 'POST':
        email = request.data.get('email')
        user = User.objects.filter(email=email).first()
        if not user:
            return Response({'error': 'User not found.'}, status=status.HTTP_404_NOT_FOUND)
        new_password = generate_password()
        user.set_password(new_password)
        user.save()
        send_password_reset_email(email, new_password)
        context = {
            'success': 'Password reset email sent successfully'
        }
        return Response(context)


@api_view(['GET'])
@jwt_authentication_required
def test(request):
    if(request.method == 'GET'):
        context = {
            'success': 'Test successful',
            'user': request.user
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
def test_auth(request):
    if(request.method == 'GET'):
        name = 'Abdul Rafay'
        email= 'abdul.rafay+12@biafotech.com'
        password = '123456'
        response = register_user(name, email, password, 1, 1)
        context = {
            'success': 'Test successful',
            'user': response.get('id')
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@jwt_authentication_required
def getApplicantsByCnic(request):
    if request.method == 'GET':
        user = request.user
        cnic = request.query_params.get('cnic')
        if not cnic:
            return Response({'error': 'CNIC is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        additional_infos = Additional_User_information.objects.filter(cnic=cnic)
        if not additional_infos.exists():
            return Response({'error': 'Applicants not found'}, status=status.HTTP_404_NOT_FOUND)
        
        applicants = []
        for info in additional_infos:
            user_data = AuthUser.objects.filter(id=info.user_id).first()
            if user_data:
                applicants.append({
                    'id': user_data.id,
                    'name': user_data.name,
                    'email': user_data.email,
                    'phone': info.phone,
                    'cnic': info.cnic,
                })

        return Response({'applicants': applicants}, status=status.HTTP_200_OK)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def updateEmailPass(request):
    if request.method == 'POST':
        user = request.user
        email = request.data.get('email')
        newEmail = request.data.get('newEmail')
        password = generate_password()
        
        if not email or not newEmail or not password:
            return Response({'error': 'Email, new email, and password are required'}, status=status.HTTP_400_BAD_REQUEST)
        
        response = update_email_pass(request.user_id, email, newEmail, password)
        
        if response.get("success"):
            send_password_reset_email(newEmail, password)
            return Response({'success': 'Email and password updated successfully'}, status=status.HTTP_200_OK)
        else:
            return Response({'error': response.get("error")}, status=status.HTTP_400_BAD_REQUEST)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
    
@api_view(['POST'])
def forgotPasswordVerify(request):
    data = request.data

    first_name = data.get('firstName', '').strip()
    last_name = data.get('lastName', '').strip()
    full_name = f"{first_name} {last_name}"
    cnic = data.get('cnic')
    phone = data.get('phone')

    if not (first_name and last_name and cnic and phone):
        return Response({'error': 'All fields (firstName, lastName, cnic, phone) are required.'}, status=status.HTTP_400_BAD_REQUEST)

    # Step 1: Find Additional info by CNIC
    additional_info = Additional_User_information.objects.filter(cnic=cnic).first()
    if not additional_info:
        return Response({'error': 'CNIC not found.'}, status=status.HTTP_400_BAD_REQUEST)

    # Step 2: Get AuthUser using user_id (your custom user)
    user_id = additional_info.user
    # auth_user = AuthUser.objects.filter(id=user_id).first()
    # if not auth_user:
    #     return Response({'error': 'User not found.'}, status=status.HTTP_400_BAD_REQUEST)

    # Helper function to normalize names
    def normalize_name(name):
        return ' '.join(name.strip().lower().split())

    # Step 3: Match full name with normalized spaces and case
    # if normalize_name(auth_user.name) != normalize_name(full_name):
    #     return Response({'error': 'Name does not match.'}, status=status.HTTP_400_BAD_REQUEST)

    # Step 4: Match phone
    if additional_info.phone != phone:
        return Response({'error': 'Phone number does not match.'}, status=status.HTTP_400_BAD_REQUEST)

    return Response({'success': 'Verification successful.'}, status=status.HTTP_200_OK)

@api_view(['POST'])
def updatePass(request):
    data = request.data

    cnic = data.get('cnic')
    new_password = data.get('newPassword')

    if not (cnic and new_password):
        return Response({'error': 'CNIC and newPassword are required.'}, status=status.HTTP_400_BAD_REQUEST)

    additional_info = Additional_User_information.objects.filter(cnic=cnic).first()
    if not additional_info:
        return Response({'error': 'CNIC not found.'}, status=status.HTTP_400_BAD_REQUEST)
    # Step 1: Find AuthUser by email
    auth_user = AuthUser.objects.filter(id=additional_info.user).first()
    if not auth_user:
        return Response({'error': 'User not found.'}, status=status.HTTP_400_BAD_REQUEST)

    # Step 2: Update password
    response = update_password(auth_user.email, new_password)
    if response.get("success"):
        send_password_reset_email(auth_user.email, new_password)
        context = {
            'success': 'Password updated successfully',
            'email': auth_user.email,  # Include email in the response
            'password': new_password,  # Include new password in the response
        }
        return Response(context, status=status.HTTP_200_OK)
    else:
        return Response({'error': response.get("error")}, status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def getFilteredAuthSessionByRoleId(request):
    role_id = request.data.get('role_id')
    from_date = request.data.get('from_date')
    to_date = request.data.get('to_date')

    if not role_id:
        return Response({'error': 'User role not found.'}, status=status.HTTP_400_BAD_REQUEST)
    if not from_date or not to_date:
        return Response({'error': 'Both from_date and to_date are required.'}, status=status.HTTP_400_BAD_REQUEST)

    # Step 1: fetch sessions joined with users
    sessions = (
        AuthSession.objects
        .filter(
            user_id__in=AuthUser.objects.filter(role_id=role_id).values_list("id", flat=True),
            createdAt__range=[from_date, to_date]
        )
        .select_related(None)  # no FK, so skip select_related
        .values(
            "id", "user_id", "createdAt"
        )
        .order_by("id")
    )

    # Step 2: fetch users dict
    users = AuthUser.objects.filter(role_id=role_id).values("id", "name", "email", "role_id")
    users_dict = {u["id"]: u for u in users}

    # Step 3: fetch roles dict
    roles = Roles.objects.all().values("id", "name")
    roles_dict = {r["id"]: r["name"] for r in roles}

    # Step 4: merge data
    results = []
    for s in sessions:
        u = users_dict.get(s["user_id"])
        if not u:
            continue
        results.append({
            "user_id": u["id"],
            "name": u["name"],
            "email": u["email"],
            "role": roles_dict.get(u["role_id"], ""),  # role name
            "loginAt": s["createdAt"],
        })

    return Response(results, status=status.HTTP_200_OK)

@api_view(['GET'])
@jwt_authentication_required
def getRoles(request):
    if request.method == 'GET':
        roles = Roles.objects.all().values("id", "name", "description")
        context = {
            'roles': list(roles)
        }
        return Response(context, status=status.HTTP_200_OK)
    else:
        return Response({'error': 'Invalid request method.'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

@api_view(['POST'])
def validateUserSession(request):
    if request.method == 'POST':
        sessionKey = request.data.get('session_key')
        response = validate_user_session(sessionKey)
        print('Response: ', response)
        # response = {'message': 'Logged in successfully!', 'email': 'imabdulrafayy@gmail.com', 'accessToken': 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VyIjp7ImlkIjoxMywibmFtZSI6IkFiZHVsIFJhZmF5IiwiZW1haWwiOiJpbWFiZHVscmFmYXl5QGdtYWlsLmNvbSIsInR5cCI6IkpXVCJ9LCJyb2xlX2lkIjoxLCJwZXJtaXNzaW9ucyI6W10sInJlc291cmNlcyI6W10sIm1pY3Jvc2VydmljZXMiOltdLCJpYXQiOjE3MzM5ODg4MTgsImV4cCI6MTc0MTc2NDgxOH0.y9k1wVxJjpuCTEcY6Zy2MEoXzY7GhBGr4EqjcmyOVlE', 'refreshToken': 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VyIjp7ImlkIjoxMywibmFtZSI6IkFiZHVsIFJhZmF5IiwiZW1haWwiOiJpbWFiZHVscmFmYXl5QGdtYWlsLmNvbSIsInR5cCI6IkpXVCJ9LCJyb2xlX2lkIjoxLCJwZXJtaXNzaW9ucyI6W10sInJlc291cmNlcyI6W10sIm1pY3Jvc2VydmljZXMiOltdLCJpYXQiOjE3MzM5ODg4MTgsImV4cCI6MTczNDU5MzYxOH0.XSsG4C5cyj9sDOGSPwzPUSRRL5RJWJ28mLSoteu-fOg'}
        # print(response)
        if response.get('token'):
            token = response.get('token')
            # decoded_token = decode_token(token)
            # print(decoded_token)
            user = response.get('user')
            user_id = user.get('id')
            
            # Fetch additional user info safely
            additional_info = Additional_User_information.objects.filter(user=user_id).first()
            campus = None
            campus_id = None
            role = None
            if additional_info:
                campus_id = additional_info.campus_id
                campus = Campus.objects.filter(id=campus_id).first()
                role = additional_info.role
            
            # Fetch role_id from payload, fallback to AuthUser database record
            role_id = request.data.get('role_id')
            if not role_id:
                auth_user = AuthUser.objects.filter(id=user_id).first()
                role_id = auth_user.role_id if auth_user else None

            # -------------------------
            # Access Level Logic
            # -------------------------
            fm = FacultyMember.objects.filter(user_id=user_id, role_id=role_id).first() if role_id else None
            access_level = None

            if role_id and int(role_id) == 1:
                access_level = {
                    'type': 'super_admin',
                    'campus_ids': list(Campus.objects.values_list('id', flat=True)),
                    'faculty_ids': list(Faculty.objects.values_list('id', flat=True)),
                    'department_ids': list(Department.objects.values_list('id', flat=True)),
                    'program_ids': list(Program.objects.values_list('id', flat=True)),
                    'local_program_ids': list(Program.objects.values_list('id', flat=True))
                }
            elif fm:
                fmp = FacultyMemberProgram.objects.filter(faculty_member_id=fm.ref_id)
                if fmp.exists():
                    remote_program_ids = list(fmp.values_list('program_id', flat=True))
                    local_program_ids = list(Program.objects.filter(ref_id__in=remote_program_ids).values_list('id', flat=True))
                    dept_ids = list(ProgramDepartments.objects.filter(program_id__in=local_program_ids).values_list('department_id', flat=True).distinct())
                    access_level = {
                        'type': 'program',
                        'program_ids': remote_program_ids,
                        'local_program_ids': local_program_ids,
                        'department_ids': dept_ids
                    }
                elif fm.department_id:
                    local_dept = Department.objects.filter(ref_id=fm.department_id).first()
                    if local_dept:
                        access_level = {
                            'type': 'department',
                            'department_ids': [local_dept.id]
                        }
                elif fm.faculty_id:
                    local_faculty = Faculty.objects.filter(ref_id=fm.faculty_id).first()
                    if local_faculty:
                        access_level = {
                            'type': 'faculty',
                            'faculty_ids': [local_faculty.id]
                        }
                elif fm.campus_id:
                    local_campus = Campus.objects.filter(ref_id=fm.campus_id).first()
                    if local_campus:
                        access_level = {
                            'type': 'campus',
                            'campus_ids': [local_campus.id]
                        }

            context = {
                'token': token,
                'session_key': response.get('session_key'),
                'user': {
                    'id': user_id,
                    'fullName': user.get('name'),
                    'email': user.get('email'),
                    'campus_id': campus_id,
                    'campus_name': campus.name if campus else None,
                    'role': role,
                    'rolePermissions': None,
                    'access_level': access_level
                }
            }
            return Response(context)
        else:
            return Response({'error': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def getUserAccessLevel(request):
    if request.method == 'POST':
        user_id = request.data.get('user_id')
        role_id = request.data.get('role_id')
        
        if not user_id or not role_id:
            return Response({'error': 'user_id and role_id are required'}, status=status.HTTP_400_BAD_REQUEST)

        fm = FacultyMember.objects.filter(user_id=user_id, role_id=role_id).first()
        access_level = None
        faculty_member_info = None

        if role_id and int(role_id) == 1:
            programs = Program.objects.all()
            programs_info = [{'id': p.id, 'name': p.name, 'ref_id': p.ref_id} for p in programs]
            
            departments = Department.objects.all()
            departments_info = [{'id': d.id, 'name': d.name, 'ref_id': d.ref_id} for d in departments]
            
            faculties = Faculty.objects.all()
            faculties_info = [{'id': f.id, 'name': f.name, 'ref_id': f.ref_id} for f in faculties]
            
            campuses = Campus.objects.all()
            campuses_info = [{'id': c.id, 'name': c.name, 'ref_id': c.ref_id} for c in campuses]
            
            access_level = {
                'type': 'super_admin',
                'programs_info': programs_info,
                'departments_info': departments_info,
                'faculties_info': faculties_info,
                'campuses_info': campuses_info
            }
            if fm:
                faculty_member_info = {
                    'id': fm.id,
                    'ref_id': fm.ref_id,
                    'user_id': fm.user_id,
                    'campus_id': fm.campus_id,
                    'faculty_id': fm.faculty_id,
                    'department_id': fm.department_id,
                    'role_id': fm.role_id,
                    'is_visiting_faculty': fm.is_visiting_faculty,
                    'is_instructor': fm.is_instructor
                }
        elif fm:
            faculty_member_info = {
                'id': fm.id,
                'ref_id': fm.ref_id,
                'user_id': fm.user_id,
                'campus_id': fm.campus_id,
                'faculty_id': fm.faculty_id,
                'department_id': fm.department_id,
                'role_id': fm.role_id,
                'is_visiting_faculty': fm.is_visiting_faculty,
                'is_instructor': fm.is_instructor
            }
            fmp = FacultyMemberProgram.objects.filter(faculty_member_id=fm.ref_id)
            if fmp.exists():
                remote_program_ids = list(fmp.values_list('program_id', flat=True))
                local_program_ids = list(Program.objects.filter(ref_id__in=remote_program_ids).values_list('id', flat=True))
                
                programs = Program.objects.filter(id__in=local_program_ids)
                programs_info = [{'id': p.id, 'name': p.name, 'ref_id': p.ref_id} for p in programs]
                
                dept_ids = list(ProgramDepartments.objects.filter(program_id__in=local_program_ids).values_list('department_id', flat=True).distinct())
                departments = Department.objects.filter(id__in=dept_ids)
                departments_info = [{'id': d.id, 'name': d.name, 'ref_id': d.ref_id} for d in departments]
                
                faculty_ids = list(departments.values_list('faculty_id', flat=True).distinct())
                faculties = Faculty.objects.filter(id__in=faculty_ids)
                faculties_info = [{'id': f.id, 'name': f.name, 'ref_id': f.ref_id} for f in faculties]
                
                campus_ids = list(faculties.values_list('campus_id', flat=True).distinct())
                campuses = Campus.objects.filter(id__in=campus_ids)
                campuses_info = [{'id': c.id, 'name': c.name, 'ref_id': c.ref_id} for c in campuses]
                
                access_level = {
                    'type': 'program',
                    'programs_info': programs_info,
                    'departments_info': departments_info,
                    'faculties_info': faculties_info,
                    'campuses_info': campuses_info
                }
            elif fm.department_id:
                local_dept = Department.objects.filter(ref_id=fm.department_id).first()
                if local_dept:
                    departments_info = [{'id': local_dept.id, 'name': local_dept.name, 'ref_id': local_dept.ref_id}]
                    
                    faculties = Faculty.objects.filter(id=local_dept.faculty_id)
                    faculties_info = [{'id': f.id, 'name': f.name, 'ref_id': f.ref_id} for f in faculties]
                    
                    campus_ids = list(faculties.values_list('campus_id', flat=True).distinct())
                    campuses = Campus.objects.filter(id__in=campus_ids)
                    campuses_info = [{'id': c.id, 'name': c.name, 'ref_id': c.ref_id} for c in campuses]
                    
                    access_level = {
                        'type': 'department',
                        'departments_info': departments_info,
                        'faculties_info': faculties_info,
                        'campuses_info': campuses_info
                    }
            elif fm.faculty_id:
                local_faculty = Faculty.objects.filter(ref_id=fm.faculty_id).first()
                if local_faculty:
                    faculties_info = [{'id': local_faculty.id, 'name': local_faculty.name, 'ref_id': local_faculty.ref_id}]
                    
                    campuses = Campus.objects.filter(id=local_faculty.campus_id)
                    campuses_info = [{'id': c.id, 'name': c.name, 'ref_id': c.ref_id} for c in campuses]
                    
                    access_level = {
                        'type': 'faculty',
                        'faculties_info': faculties_info,
                        'campuses_info': campuses_info
                    }
            elif fm.campus_id:
                local_campus = Campus.objects.filter(ref_id=fm.campus_id).first()
                if local_campus:
                    campuses_info = [{'id': local_campus.id, 'name': local_campus.name, 'ref_id': local_campus.ref_id}]
                    
                    access_level = {
                        'type': 'campus',
                        'campuses_info': campuses_info
                    }

        return Response({
            'faculty_member_info': faculty_member_info,
            'access_level': access_level
        }, status=status.HTTP_200_OK)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)