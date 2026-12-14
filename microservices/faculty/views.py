from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Prefetch, F
from .models import Faculty, FacultyMember, FacultyMemberProgram
from microservices.department.models import Department
from microservices.degree.models import Program
from microservices.campus.models import Campus
from admissionSystem.utils.decorators import jwt_authentication_required

@api_view(['GET'])
@jwt_authentication_required
def getFaculties(request):
    if request.method == 'GET':
        user_id = request.user_id
        department_id = getattr(request, 'department_id', None)
        if department_id:
            department = Department.objects.filter(id=department_id).first()
            faculties = Faculty.objects.filter(id=department.faculty_id).annotate(campus_name=F('campus__name'))
        else:
            faculties = Faculty.objects.all().annotate(campus_name=F('campus__name'))
            
            # Apply hierarchical restrictions from query params (injected by interceptor)
            faculty_ids = request.GET.get('faculty_ids')
            if faculty_ids is not None:
                if faculty_ids:
                    faculty_ids_list = [int(id) for id in faculty_ids.split(',') if id.isdigit()]
                    faculties = faculties.filter(id__in=faculty_ids_list)
                else:
                    faculties = faculties.none()
            
            campus_ids = request.GET.get('campus_ids')
            if campus_ids is not None:
                if campus_ids:
                    campus_ids_list = [int(id) for id in campus_ids.split(',') if id.isdigit()]
                    faculties = faculties.filter(campus_id__in=campus_ids_list)
                else:
                    faculties = faculties.none()
                
            department_ids = request.GET.get('department_ids')
            if department_ids is not None:
                if department_ids:
                    dept_ids_list = [int(id) for id in department_ids.split(',') if id.isdigit()]
                    faculties = faculties.filter(department__id__in=dept_ids_list)
                else:
                    faculties = faculties.none()
                
            program_ids = request.GET.get('program_ids')
            if program_ids is not None:
                if program_ids:
                    prog_ids_list = [int(id) for id in program_ids.split(',') if id.isdigit()]
                    matching_dept_ids = Program.objects.filter(id__in=prog_ids_list).values_list('departments__id', flat=True)
                    faculties = faculties.filter(department__id__in=matching_dept_ids)
                else:
                    faculties = faculties.none()
                
        context = {
            "faculties": faculties.values()
        }
        return Response(context)
    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@jwt_authentication_required
def getFacultiesbyCampus(request, campus_id):
    if request.method == 'GET':
        department_id = getattr(request, 'department_id', None)
        if department_id:
            department = Department.objects.filter(id=department_id).first()
            faculties = Faculty.objects.filter(id=department.faculty_id)
        else:
            faculties = Faculty.objects.filter(campus_id=campus_id)
            
            # Apply hierarchical restrictions
            query_campus_ids = request.GET.get('campus_ids')
            if query_campus_ids is not None:
                if query_campus_ids:
                    campus_ids_list = [int(id) for id in query_campus_ids.split(',') if id.isdigit()]
                    faculties = faculties.filter(campus_id__in=campus_ids_list)
                else:
                    faculties = faculties.none()
            
            query_faculty_ids = request.GET.get('faculty_ids')
            if query_faculty_ids is not None:
                if query_faculty_ids:
                    faculty_ids_list = [int(id) for id in query_faculty_ids.split(',') if id.isdigit()]
                    faculties = faculties.filter(id__in=faculty_ids_list)
                else:
                    faculties = faculties.none()
                
            query_department_ids = request.GET.get('department_ids')
            if query_department_ids is not None:
                if query_department_ids:
                    dept_ids_list = [int(id) for id in query_department_ids.split(',') if id.isdigit()]
                    faculties = faculties.filter(department__id__in=dept_ids_list)
                else:
                    faculties = faculties.none()
                
            query_program_ids = request.GET.get('program_ids')
            if query_program_ids is not None:
                if query_program_ids:
                    prog_ids_list = [int(id) for id in query_program_ids.split(',') if id.isdigit()]
                    matching_dept_ids = Program.objects.filter(id__in=prog_ids_list).values_list('departments__id', flat=True)
                    faculties = faculties.filter(department__id__in=matching_dept_ids)
                else:
                    faculties = faculties.none()
                
        context = {
            "faculties": faculties.values()
        }
        return Response(context)
    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@jwt_authentication_required
def getAllFacultieswithDepartmentsandPrograms(request):
    if request.method == 'GET':
        # Query faculties with related departments and programs
        faculties = Faculty.objects.prefetch_related(
            Prefetch(
                'department',
                queryset=Department.objects.prefetch_related(
                    Prefetch('programs', queryset=Program.objects.all())
                )
            )
        ).annotate(campus_name=F('campus__name'))

        # Apply hierarchical restrictions
        query_faculty_ids = request.GET.get('faculty_ids')
        if query_faculty_ids is not None:
            if query_faculty_ids:
                faculty_ids_list = [int(id) for id in query_faculty_ids.split(',') if id.isdigit()]
                faculties = faculties.filter(id__in=faculty_ids_list)
            else:
                faculties = faculties.none()
            
        query_campus_ids = request.GET.get('campus_ids')
        if query_campus_ids is not None:
            if query_campus_ids:
                campus_ids_list = [int(id) for id in query_campus_ids.split(',') if id.isdigit()]
                faculties = faculties.filter(campus_id__in=campus_ids_list)
            else:
                faculties = faculties.none()

        query_department_ids = request.GET.get('department_ids')
        if query_department_ids is not None:
            if query_department_ids:
                dept_ids_list = [int(id) for id in query_department_ids.split(',') if id.isdigit()]
                faculties = faculties.filter(department__id__in=dept_ids_list)
            else:
                faculties = faculties.none()
            
        query_program_ids = request.GET.get('program_ids')
        if query_program_ids is not None:
            if query_program_ids:
                prog_ids_list = [int(id) for id in query_program_ids.split(',') if id.isdigit()]
                matching_dept_ids = Program.objects.filter(id__in=prog_ids_list).values_list('departments__id', flat=True)
                faculties = faculties.filter(department__id__in=matching_dept_ids)
            else:
                faculties = faculties.none()

        # Build the response data
        faculties_data = []
        for faculty in faculties:
            faculty_data = {
                'id': faculty.id,
                'name': faculty.name,
                'campus_name': faculty.campus_name,
                'departments': []
            }

            allowed_dept_ids = None
            if query_department_ids:
                allowed_dept_ids = [int(id) for id in query_department_ids.split(',') if id.isdigit()]
            elif query_program_ids:
                prog_ids_list = [int(id) for id in query_program_ids.split(',') if id.isdigit()]
                allowed_dept_ids = list(Program.objects.filter(id__in=prog_ids_list).values_list('departments__id', flat=True))

            for department in faculty.department.all():
                if allowed_dept_ids is not None and department.id not in allowed_dept_ids:
                    continue
                    
                programs_queryset = department.programs.all()
                if query_program_ids:
                    prog_ids_list = [int(id) for id in query_program_ids.split(',') if id.isdigit()]
                    programs_queryset = programs_queryset.filter(id__in=prog_ids_list)

                department_data = {
                    'id': department.id,
                    'name': department.name,
                    'programs': list(programs_queryset.values('id', 'name'))
                }
                faculty_data['departments'].append(department_data)

            faculties_data.append(faculty_data)

        context = {
            "faculties": faculties_data
        }
        return Response(context)
    return Response({"error": "Bad request."}, status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def create_faculty(request):
    try:
        campus_id = request.data.get('campus_id')
        name = request.data.get('name')

        # Validate required fields
        if not all([campus_id, name]):
            return Response(
                {"error": "Campus and name are required fields."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Check if campus exists
        try:
            campus = Campus.objects.get(id=campus_id)
        except Campus.DoesNotExist:
            return Response(
                {"error": "Campus not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        # Apply hierarchical restriction check for creation
        query_campus_ids = request.GET.get('campus_ids')
        if query_campus_ids:
            allowed_campus_ids = [int(id) for id in query_campus_ids.split(',') if id.isdigit()]
            if int(campus_id) not in allowed_campus_ids:
                return Response(
                    {"error": "You do not have permission to create a faculty in this campus."},
                    status=status.HTTP_403_FORBIDDEN
                )

        # Create faculty
        faculty = Faculty.objects.create(
            campus=campus,
            name=name
        )

        return Response({
            "message": "Faculty created successfully.",
            "data": {
                "id": faculty.id,
                "campus": faculty.campus.id,
                "name": faculty.name,
                "createdAt": faculty.createdAt,
                "updatedAt": faculty.updatedAt
            }
        }, status=status.HTTP_201_CREATED)

    except Exception as e:
        return Response(
            {"error": str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

@api_view(['POST'])
@jwt_authentication_required
def resolve_access_level(request):
    try:
        user_id = request.data.get('user_id')
        role_ids = request.data.get('role_ids')

        if not user_id:
            return Response(
                {"error": "user_id is required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not isinstance(role_ids, list):
            return Response(
                {"error": "role_ids must be a valid array (list)."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Check if Super Admin role (1) is present
        has_super_admin = any(str(r) == '1' for r in role_ids)
        if has_super_admin:
            role_ids = [1]

        try:
            user_id = int(user_id)
        except (ValueError, TypeError):
            pass

        # Normalize role_ids to integers for database queries
        role_ids_ints = []
        for r in role_ids:
            try:
                role_ids_ints.append(int(r))
            except (ValueError, TypeError):
                continue



        def serialize_campus(c):
            return {
                "id": c.id,
                "name": c.name,
                "ref_id": c.ref_id
            }

        def serialize_faculty(f):
            return {
                "id": f.id,
                "name": f.name,
                "ref_id": f.ref_id
            }

        def serialize_department(d):
            return {
                "id": d.id,
                "name": d.name,
                "ref_id": d.ref_id
            }

        def serialize_program(p):
            return {
                "id": p.id,
                "name": p.name,
                "ref_id": p.ref_id
            }

        roles_access = {}

        for role_id in role_ids:
            try:
                r_id = int(role_id)
            except (ValueError, TypeError):
                r_id = role_id

            if r_id == 1:
                campuses = list(Campus.objects.all())
                faculties = list(Faculty.objects.all())
                departments = list(Department.objects.all())
                programs = list(Program.objects.all())
                roles_access[str(role_id)] = {
                    "type": "super_admin",
                    "campuses": [serialize_campus(c) for c in campuses],
                    "faculties": [serialize_faculty(f) for f in faculties],
                    "departments": [serialize_department(d) for d in departments],
                    "programs": [serialize_program(p) for p in programs]
                }
                continue

            fm = FacultyMember.objects.filter(user_id=user_id, role_id=r_id).first()
            if not fm:
                # If Faculty Member Record is not found for this specific role, return None (prevent login)
                roles_access[str(role_id)] = None
                continue

            campuses = []
            faculties = []
            departments = []
            programs = []
            access_level_type = "unknown"

            # 1- Fetch facultymember and devise access level: department -> faculty -> campus
            if fm.department_id:
                access_level_type = "department"
                dept = Department.objects.filter(ref_id=fm.department_id).first()
                if dept:
                    departments = [dept]
                    if dept.faculty:
                        faculties = [dept.faculty]
                        if dept.faculty.campus:
                            campuses = [dept.faculty.campus]
                # If dept does not exist, everything remains empty (no fallback)
            elif fm.faculty_id:
                access_level_type = "faculty"
                fac = Faculty.objects.filter(ref_id=fm.faculty_id).first()
                if fac:
                    faculties = [fac]
                    if fac.campus:
                        campuses = [fac.campus]
                    departments = list(Department.objects.filter(faculty=fac))
            elif fm.campus_id:
                access_level_type = "campus"
                cam = Campus.objects.filter(ref_id=fm.campus_id).first()
                if cam:
                    campuses = [cam]
                    faculties = list(Faculty.objects.filter(campus=cam))
                    departments = list(Department.objects.filter(faculty__in=faculties))
            else:
                # Case D: No Campus, Faculty, or Department Assigned (Unrestricted Access)
                access_level_type = "super_admin"
                campuses = list(Campus.objects.all())
                faculties = list(Faculty.objects.all())
                departments = list(Department.objects.all())

            # 2- Fetch facultyMemberPrograms against that facultymember_id and include programs also in access_level
            fmp_qs = FacultyMemberProgram.objects.filter(faculty_member_id=fm.ref_id)
            if fmp_qs.exists():
                # Scenario 1: Explicit program-specific access exists for this user/role
                access_level_type = "program"
                program_ids = list(fmp_qs.values_list('program_id', flat=True))
                programs = list(Program.objects.filter(id__in=program_ids))
            else:
                # Scenario 2: No Explicit Program Assignment Exists.
                # Programs must be fetched according to the resolved hierarchy scope.
                if fm.department_id:
                    local_dept = Department.objects.filter(ref_id=fm.department_id).first()
                    if local_dept:
                        programs = list(Program.objects.filter(departments__id=local_dept.id))
                    else:
                        programs = []
                elif fm.faculty_id:
                    local_fac = Faculty.objects.filter(ref_id=fm.faculty_id).first()
                    if local_fac:
                        programs = list(Program.objects.filter(departments__faculty_id=local_fac.id))
                    else:
                        programs = []
                elif fm.campus_id:
                    local_cam = Campus.objects.filter(ref_id=fm.campus_id).first()
                    if local_cam:
                        programs = list(Program.objects.filter(departments__faculty__campus_id=local_cam.id))
                    else:
                        programs = []
                else:
                    # Global Access (No hierarchy restrictions exist)
                    programs = list(Program.objects.all())

            roles_access[str(role_id)] = {
                "type": access_level_type,
                "campuses": [serialize_campus(c) for c in campuses],
                "faculties": [serialize_faculty(f) for f in faculties],
                "departments": [serialize_department(d) for d in departments],
                "programs": [serialize_program(p) for p in programs]
            }

        return Response({
            "success": True,
            "user_id": user_id,
            "roles_access": roles_access
        }, status=status.HTTP_200_OK)

    except Exception as e:
        return Response(
            {"error": str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )