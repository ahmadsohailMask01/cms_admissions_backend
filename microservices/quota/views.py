from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.db.models import F
from .models import Quota  # Assuming Faculty is defined in models
from admissionSystem.utils.decorators import jwt_authentication_required
from microservices.kafka.models import KafkaOutbox
from admissionSystem.utils.date_utils import convert_model_dict_to_json_serializable
from django.forms import model_to_dict

# Create your views here.
@api_view(['GET'])
@jwt_authentication_required
def getQuotas(request):
    if request.method == 'GET':
        user = request.user
        quotas = Quota.objects.all()
        context = {
            'quotas': quotas.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def createQuota(request):
    if(request.method == 'POST'):
        name = request.data.get('name')
        description = request.data.get('description')
        quota = Quota.objects.create(name=name, description=description)
        # quota = Quota(name=name, description=description)
        KafkaOutbox.objects.create(topic="admission.quota.created",key=str(quota.id),payload=convert_model_dict_to_json_serializable({'quota': model_to_dict(quota)}))
        quota.save()
        context = {
            'success': 'Quota created successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['PUT'])
@jwt_authentication_required
def updateQuota(request):
    if(request.method == 'PUT'):
        id = request.data.get('id')
        name = request.data.get('name')
        description = request.data.get('description')
        quota = Quota.objects.filter(id=id).first()
        quota.name = name
        quota.description = description
        KafkaOutbox.objects.create(topic="admission.quota.updated",key=str(quota.id),payload=convert_model_dict_to_json_serializable({"quota": model_to_dict(quota)}))
        quota.save()
        context = {
            'success': 'Quota updated successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['DELETE'])
@jwt_authentication_required
def deleteQuota(request,quota_id):
    if(request.method == 'DELETE'):
        quota = Quota.objects.filter(id=quota_id).first()
        print("Quota ID: ", quota.id)
        KafkaOutbox.objects.create(topic="admission.quota.deleted",key=str(quota.id),payload={"quota": {"id": quota.id}})
        quota.delete()
        context = {
            'success': 'Quota deleted successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)