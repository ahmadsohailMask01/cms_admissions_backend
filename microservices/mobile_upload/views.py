from django.contrib.auth.models import User
from rest_framework.decorators import api_view,authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.authtoken.models import Token
from django.db.models import F
from django.db.models import Q
from django.core.mail import send_mail
import base64
from microservices.mobile_upload.models import Mobile_Upload
from django.conf import settings
import uuid
import os
from azure.storage.blob import BlobServiceClient, BlobClient, ContainerClient
from azure.core.exceptions import ResourceExistsError
# Create your views here.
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
       
@api_view(['POST'])
def upload(request):
    if request.method == 'POST':
        user_id = request.data.get('user_id')
        domain = request.build_absolute_uri("/")
        application_id = request.data.get('application_id')
        type = request.data.get('type')
        image = request.data.get('image')
        image_name = save_base64_image(image, 'mobileupload',domain)
        mobile_upload = Mobile_Upload.objects.create(
            user_id=user_id,
            application_id=application_id,
            type=type,
            image=image_name
        )
        mobile_upload.save()
        context = {
            'success': 'Image uploaded successfully'
        }
        return Response(context)
    else :
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
def getImage(request):
    if request.method == 'POST':
        user_id = request.data.get('user_id')
        application_id = request.data.get('application_id')
        type = request.data.get('type')
        image = Mobile_Upload.objects.filter(user_id=user_id,application_id=application_id,type=type).first()
        if(image):
            context = {
                'image': image.image
            }
            image.delete()
            return Response(context)
        else:
            return Response(status=status.HTTP_400_BAD_REQUEST)
    else :
        return Response(status=status.HTTP_400_BAD_REQUEST)
    
