from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from .models import Committee

# ✅ GET all committees
@api_view(['GET'])
def get_committees(request):
    committees = Committee.objects.all().order_by('-created_at')
    data = list(committees.values())
    return Response({"committees": data}, status=status.HTTP_200_OK)


# ✅ GET single committee by ID
@api_view(['GET'])
def get_committee(request, id):
    try:
        committee = Committee.objects.get(id=id)
        data = {
            "id": committee.id,
            "name": committee.name,
            "designation": committee.designation,
            "roles": committee.roles,
            "created_at": committee.created_at,
            "updated_at": committee.updated_at,
        }
        return Response(data, status=status.HTTP_200_OK)
    except Committee.DoesNotExist:
        return Response({"error": "Committee not found"}, status=status.HTTP_404_NOT_FOUND)


# ✅ CREATE a new committee
@api_view(['POST'])
def add_committee(request):
    try:
        name = request.data.get('name')
        designation = request.data.get('designation')
        roles = request.data.get('roles')

        if not name or not designation:
            return Response({"error": "Name and designation are required"}, status=status.HTTP_400_BAD_REQUEST)

        committee = Committee.objects.create(
            name=name,
            designation=designation,
            roles=roles
        )
        committee.save()
        return Response({"success": "Committee created successfully", "id": committee.id}, status=status.HTTP_201_CREATED)
    except Exception as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


# ✅ UPDATE committee
@api_view(['PUT'])
def update_committee(request, id):
    try:
        committee = Committee.objects.get(id=id)
        committee.name = request.data.get('name', committee.name)
        committee.designation = request.data.get('designation', committee.designation)
        committee.roles = request.data.get('roles', committee.roles)
        committee.save()

        return Response({"success": "Committee updated successfully"}, status=status.HTTP_200_OK)
    except Committee.DoesNotExist:
        return Response({"error": "Committee not found"}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


# ✅ DELETE committee
@api_view(['DELETE'])
def delete_committee(request, id):
    try:
        committee = Committee.objects.get(id=id)
        committee.delete()
        return Response({"success": "Committee deleted successfully"}, status=status.HTTP_200_OK)
    except Committee.DoesNotExist:
        return Response({"error": "Committee not found"}, status=status.HTTP_404_NOT_FOUND)