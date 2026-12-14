from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.db.models import F
from .models import Department  # Assuming Faculty is defined in models
from admissionSystem.utils.decorators import jwt_authentication_required
from microservices.faculty.models import Faculty
from microservices.authentication.models import Additional_User_information
from microservices.authentication.models import UserDepartments
from django.db import transaction
from microservices.campaign.models import Campaign,Campaign_Program
from admissionSystem.core.kafka.producer import KafkaProducerService
from django.forms import model_to_dict
@api_view(['GET'])
@jwt_authentication_required
def get_departments(request):
    if request.method == 'GET':
        user = request.user
        # user_id = request.user_id  # Make sure user[0] is valid
        user_id = request.user_id
        
        department_id = getattr(request, 'department_id', None)  # Safe access
        
        if department_id:
            departments = Department.objects.filter(id=department_id).annotate(faculty_name=F('faculty__name'))
        else:
            departments = Department.objects.all().annotate(faculty_name=F('faculty__name'))
            
            # Apply hierarchical restrictions from query params (injected by interceptor)
            department_ids = request.GET.get('department_ids')
            if department_ids is not None:
                if department_ids:
                    dept_ids_list = [int(id) for id in department_ids.split(',') if id.isdigit()]
                    departments = departments.filter(id__in=dept_ids_list)
                else:
                    departments = departments.none()
                
            faculty_ids = request.GET.get('faculty_ids')
            if faculty_ids is not None:
                if faculty_ids:
                    fac_ids_list = [int(id) for id in faculty_ids.split(',') if id.isdigit()]
                    departments = departments.filter(faculty_id__in=fac_ids_list)
                else:
                    departments = departments.none()
                
            campus_ids = request.GET.get('campus_ids')
            if campus_ids is not None:
                if campus_ids:
                    campus_ids_list = [int(id) for id in campus_ids.split(',') if id.isdigit()]
                    departments = departments.filter(faculty__campus_id__in=campus_ids_list)
                else:
                    departments = departments.none()
        context = {
            "departments": departments.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@jwt_authentication_required
def getDepartmentsByFaculty(request,faculty_id):
    if request.method == 'GET':
        department_id = getattr(request, 'department_id', None)  # Safe access
        if department_id:
            departments = Department.objects.filter(id=department_id)
        else:        
            departments = Department.objects.filter(faculty_id=faculty_id)
        
        context = {
            "departments": departments.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def getDepartmentsByCampuses(request):
    if request.method == 'POST': 
        department_id = getattr(request, 'department_id', None)  # Safe access
        campus_ids = request.data.get('campus_ids')
        if department_id:
            departments = Department.objects.filter(id=department_id)
        else:       
            departments = Department.objects.filter(faculty__campus_id__in=campus_ids)
        context = {
            "departments": departments.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['GET'])
@jwt_authentication_required
def getDepartmentByCampus(request,campus_id):
    if request.method == 'GET':
        department_id = getattr(request, 'department_id', None)  # Safe access
        if department_id:
            departments = Department.objects.filter(id=department_id)
        else:
            departments = Department.objects.filter(faculty__campus_id=campus_id)
        context = {
            "departments": departments.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@jwt_authentication_required
def getAllDepartmentswithPrograms(request):
    if request.method == 'GET':
        try:
            user = request.user
            user_id = request.user_id
            
            # Check for unrestricted parameter for testing
            unrestricted = request.GET.get('unrestricted', 'false').lower() == 'true'
            
            if unrestricted:
                # Get ALL departments with programs (no access control)
                departments = Department.objects.all().prefetch_related('programs').all()
            else:
                # Restricted mode - based on user's campus/faculty
                additional_info = Additional_User_information.objects.filter(user=user_id).first()
                
                if not additional_info or not additional_info.campus_id:
                    return Response({"departments": [], "error": "No campus assigned to user"})
                
                campus_wise_faculty = Faculty.objects.filter(campus_id=additional_info.campus_id).first()
                
                if not campus_wise_faculty:
                    return Response({"departments": [], "error": "No faculty found for campus"})
                
                departments = Department.objects.filter(faculty_id=campus_wise_faculty.id).prefetch_related('programs').all()
            
            data = []
            for department in departments:
                programs_list = []
                
                for program in department.programs.all():
                    program_dict = {
                        'id': program.id,
                        'name': program.name,
                        'campus_id': department.faculty.campus_id if department.faculty else None,
                        'faculty_id': department.faculty_id if department.faculty else None,
                    }
                    programs_list.append(program_dict)

                data.append({
                    "id": department.id,
                    "name": department.name,
                    "programs": programs_list
                })
            
            return Response({"departments": data})
        except Exception as e:
            return Response({"departments": [], "error": str(e)}, status=500)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['GET'])
@jwt_authentication_required
def getUsersDepartments(request):
    if request.method == 'GET':
        user = request.user
        user_id = request.user_id
        userDepartments = UserDepartments.objects.filter(user_id=user_id)
        data = []
        for userDepartment in userDepartments:
            department = Department.objects.filter(id=userDepartment.department).first()
            data.append({
                'id': department.id,
                'name': department.name
            })
        context = {
            'departments': data
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
@transaction.atomic
def addDepartment(request):
    if request.method == 'POST':
        user = request.user
        user_id = request.user_id
        name = request.data.get('name')
        description = request.data.get('description')
        faculty_id = request.data.get('faculty_id')
        department = Department.objects.create(name=name, faculty_id=faculty_id)
        department_dict = model_to_dict(department)
        producer = KafkaProducerService()
        producer.send('admissions.department.created', {**department_dict}, key=str(department.id))
        department.save()
        context = {
            'success': 'Department added successfully'
        }

        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def updateDepartment(request):
    if request.method == 'POST':
        id = request.data.get('id')
        name = request.data.get('name')
        faculty_id = request.data.get('faculty_id')
        department = Department.objects.filter(id=id).first()
        department.name = name
        department.faculty_id = faculty_id
        department.save()
        context = {
            'success': 'Department updated successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@jwt_authentication_required
def getDepartmentsbyCampaign(request, campaign_id):
    department_id = getattr(request, 'department_id', None)  # Safe access

    # Validate campaign
    campaign = Campaign.objects.filter(id=campaign_id).first()
    if not campaign:
        return Response({"error": "Campaign not found"}, status=status.HTTP_404_NOT_FOUND)

    # Return departments related to the campaign
    departments = Department.objects.filter(
        programs__campaign_program__campaign=campaign
    )

    dept_id = department_id or request.GET.get('department_id')
    if dept_id:
        departments = departments.filter(id=dept_id)

    get_department_ids = request.GET.get('department_ids')
    if get_department_ids:
        allowed_dept_ids = [int(id) for id in get_department_ids.split(',') if id.isdigit()]
        if allowed_dept_ids:
            departments = departments.filter(id__in=allowed_dept_ids)

    get_faculty_ids = request.GET.get('faculty_ids')
    if get_faculty_ids:
        allowed_fac_ids = [int(id) for id in get_faculty_ids.split(',') if id.isdigit()]
        if allowed_fac_ids:
            departments = departments.filter(faculty_id__in=allowed_fac_ids)

    get_campus_ids = request.GET.get('campus_ids')
    if get_campus_ids:
        allowed_campus_ids = [int(id) for id in get_campus_ids.split(',') if id.isdigit()]
        if allowed_campus_ids:
            departments = departments.filter(faculty__campus_id__in=allowed_campus_ids)

    departments = departments.distinct().annotate(faculty_name=F('faculty__name')).values('id', 'name', 'faculty_name').order_by('name')

    return Response({"departments": list(departments)})




# Old Code
# from django.contrib.auth.models import User
# from rest_framework.decorators import api_view,authentication_classes, permission_classes
# from rest_framework.authentication import TokenAuthentication
# from rest_framework.permissions import IsAuthenticated
# from rest_framework.response import Response
# from rest_framework import status
# from rest_framework.authtoken.models import Token
# from django.db.models import F
# from django.db.models import Q
# from microservices.department.models import Department,DepartmentHistory
# from microservices.campus.models import Campus_Department,Campus
# from microservices.authentication.models import Organization,Additional_User_information,UserDepartments
# from microservices.campaign.models import Campaign


# # Create your views here.
# @api_view(['GET'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def get_departments(request):
#     if request.method == 'GET':
#         user = request.user
#         user_additional_information = Additional_User_information.objects.filter(user=user).first()
#         organization_id = user_additional_information.organization_id
#         departments = Department.objects.filter(organization_id=organization_id)
#         context = {
#             'departments': departments.values()
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
    
# @api_view(['POST'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def add_department (request):
#     if request.method == 'POST':
#         user = request.user
#         user_additional_information = Additional_User_information.objects.filter(user=user).first()
#         organization_id = user_additional_information.organization_id
#         name = request.data.get('name')
#         description = request.data.get('description')
#         organization = Organization.objects.filter(id=organization_id).first()
#         department = Department.objects.create(name=name,description=description,organization=organization)
#         department.save()
#         context = {
#             'success': 'Department added successfully'
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
    
# @api_view(['POST'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def update_department(request):
#     if request.method == 'POST':
#         id = request.data.get('id')
#         name = request.data.get('name')
#         description = request.data.get('description')
#         department = Department.objects.filter(id=id).first()
#         old_name = department.name
#         department.name = name
#         department.description = description
#         department.save()
#         department_history = DepartmentHistory.objects.create(department=department,old_name=old_name)
#         department_history.save()
#         context = {
#             'success': 'Department updated successfully'
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
    
# @api_view(['GET'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def delete_department(request,department_id):
#     if request.method == 'GET':
#         department = Department.objects.filter(id=department_id).first()
#         department.delete()
#         context = {
#             'success': 'Department deleted successfully'
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
    
# @api_view(['GET'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def getDepartmentById(request,department_id):
#     if request.method == 'GET':
#         department = Department.objects.filter(id=department_id)
#         context = {
#             'department': department.values()
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['GET'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def getDepartmentsByCampus(request,campus_id):
#     if request.method == 'GET':
#         campus = Campus.objects.filter(id=campus_id).first()
#         campus_departments = Campus_Department.objects.filter(campus=campus).annotate(department_name=F('department__name'))
#         context = {
#            'departments': campus_departments.values()
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['POST'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def getDepartmentsByCampuses(request):
#     if request.method == 'POST':
#         campus_ids = request.data.get('campus_ids')
        
#         unique_department_ids = set()
#         unique_departments_list = []

#         for campus_department in Campus_Department.objects.filter(campus_id__in=campus_ids).annotate(department_name=F('department__name')):
#             department_id = campus_department.department_id
#             if department_id not in unique_department_ids:
#                 unique_department_ids.add(department_id)
#                 unique_departments_list.append({
#                     'id': campus_department.id,
#                     'campus_id': campus_department.campus_id,
#                     'department_id': department_id,
#                     'created_at': campus_department.created_at,
#                     'updated_at': campus_department.updated_at,
#                     'department_name': campus_department.department_name
#                 })

#         context = {
#             'departments': unique_departments_list
#         }

#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['POST'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def addDepartments(request):
#     if(request.method == 'POST'):
#         user = request.user
#         user_additional_information = Additional_User_information.objects.filter(user=user).first()
#         organization_id = user_additional_information.organization_id
#         departments = request.data.get('departments')
#         organization = Organization.objects.filter(id=organization_id).first()
#         for department in departments:
#             name = department.get('name')
#             description = department.get('description')
#             department = Department.objects.create(name=name,description=description,organization=organization)
#             department.save()
#         context = {
#             'success': 'Departments added successfully'
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
    
# @api_view(['GET'])
# def getDepartemntsByCampaignId(request,campaign_id):
#     if request.method == 'GET':
#         campaign = Campaign.objects.filter(id=campaign_id).first()
#         campus = campaign.campus
#         campus_departments = Campus_Department.objects.filter(campus=campus).annotate(department_name=F('department__name'))
#         context = {
#            'departments': campus_departments.values()
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['GET'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def getUsersDepartments(request):
#     if request.method == 'GET':
#         user = request.user
#         userDepartments = UserDepartments.objects.filter(user=user)
#         data = []
#         for userDepartment in userDepartments:
#             department = Department.objects.filter(id=userDepartment.department).first()
#             data.append({
#                 'id': department.id,
#                 'name': department.name
#             })
#         context = {
#             'departments': data
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
#         context = {
#            'departments': campus_departments.values()
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['GET'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def getUsersDepartments(request):
#     if request.method == 'GET':
#         user = request.user
#         userDepartments = UserDepartments.objects.filter(user=user)
#         data = []
#         for userDepartment in userDepartments:
#             department = Department.objects.filter(id=userDepartment.department).first()
#             data.append({
#                 'id': department.id,
#                 'name': department.name
#             })
#         context = {
#             'departments': data
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
