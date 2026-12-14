from django.contrib.auth.models import User
from rest_framework.decorators import api_view,authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.authtoken.models import Token
from django.db.models import F
from django.db.models import Q
from microservices.campus.models import Campus
from microservices.department.models import Department
from microservices.faculty.models import Faculty
from microservices.authentication.models import Organization,Additional_User_information
from admissionSystem.utils.decorators import jwt_authentication_required
# Create your views here.
@api_view(['GET'])
@jwt_authentication_required
def get_campuses(request):
    if request.method == 'GET':
        user = request.user
        user_id = request.user_id
        department_id = getattr(request, 'department_id', None)  # Safe access
        if department_id:
            department = Department.objects.filter(id=department_id).first()
            faculty = Faculty.objects.filter(id=department.faculty_id).first()
            campuses = Campus.objects.filter(id=faculty.campus_id)
        else:
            campuses = Campus.objects.all()
            
            campus_ids = request.GET.get('campus_ids')
            if campus_ids is not None:
                if campus_ids:
                    campus_ids_list = [int(id) for id in campus_ids.split(',') if id.isdigit()]
                    campuses = campuses.filter(id__in=campus_ids_list)
                else:
                    campuses = campuses.none()
        context = {
            "campuses": campuses.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
def getCampusesPublic(request):
    if request.method == 'GET':
        campuses = Campus.objects.all()
        context = {
            "campuses": campuses.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
# @api_view(['GET'])
# def getTestSamples(request):
#     if request.method == 'GET':
#         test_samples = TestSample.objects.all()
#         context = {
#             "test_samples": test_samples.values()
#         }
#         return Response(context)
    
@api_view(['POST'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
@jwt_authentication_required
def add_campus(request):
    if request.method == 'POST':
        name = request.data.get('name')
        description = request.data.get('description')
        address = request.data.get('address')
        contact_no = request.data.get('contact_no')
        user = request.user
        user_id = request.user_id
        user_additional_information = Additional_User_information.objects.filter(user=user_id).first()
        organization = Organization.objects.filter(id=user_additional_information.organization_id).first()
        campus = Campus.objects.create(name=name,organization_id=organization.id,address=address,contact_info=contact_no)
        campus.save()
        context = {
            'success': 'Campus added successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['POST'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def update_campus(request):
#     if request.method == 'POST':
#         id = request.data.get('id')
#         name = request.data.get('name')
#         description = request.data.get('description')
#         address = request.data.get('address')
#         contact_no = request.data.get('contact_no')
#         campus = Campus.objects.filter(id=id).first()
#         old_name = campus.name
#         campus.name = name
#         campus.description = description
#         campus.address = address
#         campus.contact_no = contact_no
#         campus.save()
#         campus_history = CampusHistory.objects.create(campus=campus,old_name=old_name)
#         campus_history.save()
#         context = {
#             'success': 'Campus updated successfully'
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['GET'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def delete_campus(request,campus_id):
#     if request.method == 'GET':
#         campus = Campus.objects.filter(id=campus_id).first()
#         campus.delete()
#         context = {
#             'success': 'Campus deleted successfully'
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
    
@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def getCampusbyId(request,campus_id):
    if request.method == 'GET':
        campus = Campus.objects.filter(id=campus_id)
        context = {
            'campus': campus.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
# @api_view(['POST'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def assignDepartmentsToCampus(request):
#     if request.method == 'POST':
#         campus_id = request.data.get('campus_id')
#         department_ids = request.data.get('department_ids')  # corrected variable name
#         campus = Campus.objects.filter(id=campus_id).first()

#         if campus:
#             # Delete existing campus-department associations
#             Campus_Department.objects.filter(campus=campus).delete()

#             # Create new campus-department associations
#             for department_id in department_ids:
#                 department = Department.objects.filter(id=department_id).first()
#                 if department:
#                     campus_department = Campus_Department.objects.create(campus=campus, department=department)
#                     campus_department.save()

#             context = {
#                 'success': 'Departments assigned successfully'
#             }
#             return Response(context)
#         else:
#             context = {
#                 'error': 'Campus not found'
#             }
#             return Response(context, status=status.HTTP_404_NOT_FOUND)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['GET'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def assignedDepartmentsinCampus(request,campus_id):
#     if request.method == 'GET':
#        campus_departments = Campus_Department.objects.filter(campus=campus_id).annotate(department_name=F('department__name'))
#        departments = []
#        for campus_department in campus_departments:
#             departments.append(campus_department.department_id)
            
#        context = {
#               'campus_department': campus_departments.values(),
#          }  
#        return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
# @api_view(['POST'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def addCampuses(request):
#     if(request.method == 'POST'):
#         user = request.user
#         user_additional_information = Additional_User_information.objects.filter(user=user).first()
#         organization_id = user_additional_information.organization_id
#         campuses = request.data.get('campuses')
#         organization = Organization.objects.filter(id=organization_id).first()
#         for campus in campuses:
#             name = campus.get('name')
#             description = campus.get('description')
#             campus = Campus.objects.create(name=name,description=description,organization=organization)
#             campus.save()
#         context = {
#             'success': 'Campuses added successfully'
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
