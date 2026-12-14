from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from .models import Batch, SessionCategories

from admissionSystem.utils.decorators import jwt_authentication_required

# Retrieve all batches
@api_view(['GET'])
@jwt_authentication_required
def getBatches(request):
    if request.method == 'GET':
        department_id = getattr(request, 'department_id', None)  # Safe access
        if department_id:
            batches = Batch.objects.filter(is_active=True)
        else:
            batches = Batch.objects.all()
        
        # Fetch all session categories for mapping
        categories = {cat.id: cat.name for cat in SessionCategories.objects.all()}
        
        batches_data = list(batches.values())
        for b in batches_data:
            # Map DB fields to frontend expected fields
            b['batch_code'] = b.get('code')
            b['status'] = 'Active' if b.get('is_active') else 'Inactive'
            b['session_category_name'] = categories.get(b.get('session_category_id'))

        context = {
            'batches': batches_data
        }
        return Response(context, status=status.HTTP_200_OK)

    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

# Create a new batch
@api_view(['POST'])
@jwt_authentication_required
def createBatch(request):
    if request.method == 'POST':
        name = request.data.get('name')
        year = request.data.get('year')
        type = request.data.get('type')
        batch_code = request.data.get('batch_code')
        status_val = request.data.get('status')
        session_category_id = request.data.get('session_category_id')

        batch = Batch(
            name=name,
            year=year,
            type=type,
            code=batch_code,
            is_active=(status_val == 'Active'),
            session_category_id=session_category_id
        )
        batch.save()
        context = {
            'success': 'Batch created successfully',
            'batch_id': batch.id
        }
        return Response(context, status=status.HTTP_201_CREATED)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

# Update an existing batch
@api_view(['PUT'])
@jwt_authentication_required
def updateBatch(request):
    if request.method == 'PUT':
        batch_id = request.data.get('id')
        name = request.data.get('name')
        year = request.data.get('year')
        type = request.data.get('type')
        batch_code = request.data.get('batch_code')
        status_val = request.data.get('status')
        session_category_id = request.data.get('session_category_id')

        batch = Batch.objects.filter(id=batch_id).first()
        if not batch:
            return Response({'error': 'Batch not found'}, status=status.HTTP_404_NOT_FOUND)

        batch.name = name
        batch.year = year
        batch.type = type
        batch.code = batch_code
        batch.is_active = (status_val == 'Active')
        batch.session_category_id = session_category_id
        batch.save()

        context = {
            'success': 'Batch updated successfully'
        }
        return Response(context, status=status.HTTP_200_OK)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

# Delete a batch
@api_view(['DELETE'])
@jwt_authentication_required
def deleteBatch(request, batch_id):
    if request.method == 'DELETE':
        batch = Batch.objects.filter(id=batch_id).first()
        if not batch:
            return Response({'error': 'Batch not found'}, status=status.HTTP_404_NOT_FOUND)

        batch.delete()
        context = {
            'success': 'Batch deleted successfully'
        }
        return Response(context, status=status.HTTP_200_OK)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
def getBatchesPublic(request):
    if request.method == 'GET':
        batches = Batch.objects.filter(is_active=True)
        
        # Fetch all session categories for mapping
        categories = {cat.id: cat.name for cat in SessionCategories.objects.all()}
        
        batches_data = list(batches.values())
        for b in batches_data:
            # Map DB fields to frontend expected fields
            b['batch_code'] = b.get('code')
            b['status'] = 'Active' if b.get('is_active') else 'Inactive'
            b['session_category_name'] = categories.get(b.get('session_category_id'))

        context = {
            'batches': batches_data
        }
        return Response(context, status=status.HTTP_200_OK)


    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
