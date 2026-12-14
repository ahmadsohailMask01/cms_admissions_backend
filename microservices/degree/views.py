from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.db.models import F,Prefetch
from django.forms.models import model_to_dict
from microservices.campaign.models import Campaign, Campaign_Program
from microservices.application.models import MeritLists
from microservices.department.models import Department
from .models import Program, ProgramGroup, Program_Versions, ProgramSession  # Assuming Faculty is defined in models

from admissionSystem.utils.decorators import jwt_authentication_required
import re
from collections import defaultdict
from django.db import transaction
from django.core.cache import cache
from .models import Degree_Level
@api_view(['GET'])
@jwt_authentication_required
def getDegrees(request):
    if request.method == 'GET':
        user = request.user
        user_id = request.user_id  # Make sure user[0] is valid
        degrees = Program.objects.prefetch_related('departments').all()
        
        # Apply hierarchical restrictions from query params
        program_ids = request.GET.get('program_ids')
        if program_ids is not None:
            if program_ids:
                prog_ids_list = [int(id) for id in program_ids.split(',') if id.isdigit()]
                degrees = degrees.filter(id__in=prog_ids_list)
            else:
                degrees = degrees.none()
            
        department_ids = request.GET.get('department_ids')
        if department_ids is not None:
            if department_ids:
                dept_ids_list = [int(id) for id in department_ids.split(',') if id.isdigit()]
                degrees = degrees.filter(departments__id__in=dept_ids_list)
            else:
                degrees = degrees.none()
            
        faculty_ids = request.GET.get('faculty_ids')
        if faculty_ids is not None:
            if faculty_ids:
                fac_ids_list = [int(id) for id in faculty_ids.split(',') if id.isdigit()]
                degrees = degrees.filter(departments__faculty_id__in=fac_ids_list)
            else:
                degrees = degrees.none()
            
        campus_ids = request.GET.get('campus_ids')
        if campus_ids is not None:
            if campus_ids:
                campus_ids_list = [int(id) for id in campus_ids.split(',') if id.isdigit()]
                degrees = degrees.filter(departments__faculty__campus_id__in=campus_ids_list)
            else:
                degrees = degrees.none()
            
        degrees = degrees.distinct()
        
        degrees_list = []
        for d in degrees:
            d_dict = model_to_dict(d, exclude=['departments'])
            department_names = ", ".join([dept.name for dept in d.departments.all()])
            # Use ProgramSession to find the group
            session = ProgramSession.objects.filter(program_id=d.id).first()
            program_group = ProgramGroup.objects.filter(id=session.program_group_id).first() if session else None

            program_version = Program_Versions.objects.filter(program_id=d.id).first()
            program_version_dict = model_to_dict(program_version) if program_version else {}
            degrees_list.append({
                **d_dict,
                'degree_id': d.id,
                **program_version_dict,
                'program_version_id': program_version.id if program_version else None,
                "department_name": department_names,
                "group": program_group.group if program_group and program_group.group else None,
            })
        context = {
            "degrees": degrees_list
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@jwt_authentication_required
def getDegreesByDepartment(request, department_id='all'):
    try:
        campaign_id = request.GET.get("campaign_id")

        # Base queryset - filter by department in M2M if specified
        dept_str = str(department_id).strip().lower() if department_id is not None else ""
        if not dept_str or dept_str in ["all", "0", "none", "null", "undefined"]:
            programs = Program.objects.all().prefetch_related('departments')
        else:
            programs = Program.objects.filter(departments__id=department_id).prefetch_related('departments')

        # Filter by campaign if campaign_id is provided
        if campaign_id:
            program_ids = Campaign_Program.objects.filter(
                campaign_id=campaign_id
            ).values_list('program_id', flat=True)
            programs = programs.filter(id__in=program_ids)

        # Apply hierarchical restrictions from query params
        get_program_ids = request.GET.get('program_ids')
        if get_program_ids:
            allowed_prog_ids = [int(id) for id in get_program_ids.split(',') if id.isdigit()]
            if allowed_prog_ids:
                programs = programs.filter(id__in=allowed_prog_ids)

        get_department_ids = request.GET.get('department_ids')
        if get_department_ids:
            allowed_dept_ids = [int(id) for id in get_department_ids.split(',') if id.isdigit()]
            if allowed_dept_ids:
                programs = programs.filter(departments__id__in=allowed_dept_ids)

        get_faculty_ids = request.GET.get('faculty_ids')
        if get_faculty_ids:
            allowed_fac_ids = [int(id) for id in get_faculty_ids.split(',') if id.isdigit()]
            if allowed_fac_ids:
                programs = programs.filter(departments__faculty_id__in=allowed_fac_ids)

        get_campus_ids = request.GET.get('campus_ids')
        if get_campus_ids:
            allowed_camp_ids = [int(id) for id in get_campus_ids.split(',') if id.isdigit()]
            if allowed_camp_ids:
                programs = programs.filter(departments__faculty__campus_id__in=allowed_camp_ids)

        programs = programs.distinct()

        programs_list = []
        for p in programs:
            p_dict = model_to_dict(p, exclude=['departments'])
            department_names = ", ".join([dept.name for dept in p.departments.all()])
            # Use ProgramSession to find the group
            session = ProgramSession.objects.filter(program_id=p.id).first()
            program_group = ProgramGroup.objects.filter(id=session.program_group_id).first() if session else None

            program_version = Program_Versions.objects.filter(program_id=p.id).first()
            program_version_dict = model_to_dict(program_version) if program_version else {}
            programs_list.append({
                **program_version_dict,
                **p_dict,
                "id": p.id,
                "name": p.name,
                "degree_id": p.id,
                "degree_name": p.name,
                "program_id": p.id,
                "program_name": p.name,
                "program_version_id": program_version.id if program_version else None,
                "department_name": department_names,
                "group": program_group.group if program_group and program_group.group else None,
            })

        return Response({
            "degrees": programs_list
        })

    except Exception as e:
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
# @jwt_authentication_required
def getProgramsbyDepartments(request): 
    if request.method == 'POST':
        department_ids = request.data.get('department_ids')
        programs = Program.objects.filter(departments__id__in=department_ids).distinct().prefetch_related('departments')
        program_list = []
        for p in programs:
            p_dict = model_to_dict(p, exclude=['departments'])
            department_names = ", ".join([dept.name for dept in p.departments.all()])
            # Use ProgramSession to find the group
            session = ProgramSession.objects.filter(program_id=p.id).first()
            program_group = ProgramGroup.objects.filter(id=session.program_group_id).first() if session else None

            program_version = Program_Versions.objects.filter(program_id=p.id).first()
            program_version_dict = model_to_dict(program_version) if program_version else {}
            program_list.append({
                **p_dict,
                **program_version_dict,
                "department_name": department_names,
                "group": program_group.group if program_group and program_group.group else None,
            })
        context = {
            "programs": program_list
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
def getProgramsbyProgramLevelPublic(request, program_level):
    if request.method == 'GET':
        programs = Program.objects.filter(program_level=program_level).prefetch_related('departments')
        program_list = []
        for p in programs:
            p_dict = model_to_dict(p, exclude=['departments'])
            department_names = ", ".join([dept.name for dept in p.departments.all()])
            # Use ProgramSession to find the group
            session = ProgramSession.objects.filter(program_id=p.id).first()
            program_group = ProgramGroup.objects.filter(id=session.program_group_id).first() if session else None

            program_version = Program_Versions.objects.filter(program_id=p.id).first()
            program_version_dict = model_to_dict(program_version) if program_version else {}
            program_list.append({
                **p_dict,
                **program_version_dict,
                "department_name": department_names,
                "group": program_group.group if program_group and program_group.group else None,
            })
        context = {
            "programs": program_list
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def addProgram(request):
    if request.method == 'POST':
        user = request.user
        user_id = request.user_id  # in case you want to log or track user actions

        try:
            code = request.data.get('code')
            name = request.data.get('name')
            duration = request.data.get('duration')
            description = request.data.get('description', '')
            department_id = request.data.get('department_id')
            degree_abbreviation = request.data.get('degree_abbreviation')
            credit_hours = request.data.get('credit_hours')
            status = request.data.get('status', True)
            program_level = request.data.get('program_level')
            duration_type = request.data.get('duration_type')
            type = request.data.get('type')
            group = request.data.get('group')
            cost_center = request.data.get('cost_center')
            cost_center_description = request.data.get('cost_center_description')

            degree_level = Degree_Level.objects.filter(name=program_level).first()

            # Create program
            program = Program.objects.create(
                name=name,
                program_level=program_level,
                degree_level=degree_level,
            )
            
            # Link departments (handle multiple if provided, else just one)
            if department_id:
                if isinstance(department_id, list):
                    program.departments.set(department_id)
                else:
                    program.departments.add(department_id)

            # Create link via ProgramSession
            pg = ProgramGroup.objects.filter(group=group).first()
            if not pg:
                pg = ProgramGroup.objects.create(group=group)
            
            ProgramSession.objects.update_or_create(
                program_id=program.id,
                defaults={"program_group_id": pg.id}
            )

            Program_Versions.objects.create(program=program,code=code,duration=duration,description=description,degree_abbreviation=degree_abbreviation,credit_hours=credit_hours,status=status,program_level=program_level,type=type,cost_center=cost_center,cost_center_description=cost_center_description,duration_type=duration_type,name=name).save()
            program.save()

            return Response({'success': 'Program added successfully'})
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def updateProgram(request):
    if request.method != 'POST':
        return Response({'error': 'Invalid request method'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        # Extract payload
        program_id = request.data.get('id')
        if not program_id:
            return Response({'error': 'Program ID is required'}, status=status.HTTP_400_BAD_REQUEST)

        code = request.data.get('code')
        name = request.data.get('name')
        duration = request.data.get('duration')
        duration_type = request.data.get('duration_type')
        description = request.data.get('description', '')
        department_id = request.data.get('department_id')  # must not be null
        if not department_id:
            return Response({'error': 'department_id is required'}, status=status.HTTP_400_BAD_REQUEST)

        degree_abbreviation = request.data.get('degree_abbreviation', '')
        credit_hours = request.data.get('credit_hours')
        program_status = request.data.get('status', True)
        program_level = request.data.get('program_level', '')
        program_type = request.data.get('type', '')
        group = request.data.get('group', '')
        cost_center = request.data.get('cost_center', '')
        cost_center_description = request.data.get('cost_center_description', '')

        # Convert numeric fields
        try:
            duration = int(duration) if duration is not None else 0
        except ValueError:
            return Response({'error': 'duration must be an integer'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            credit_hours = int(credit_hours) if credit_hours is not None else 0
        except ValueError:
            return Response({'error': 'credit_hours must be an integer'}, status=status.HTTP_400_BAD_REQUEST)

        # Check Program exists
        program = Program.objects.filter(id=program_id).first()
        if not program:
            return Response({'error': 'Program not found'}, status=status.HTTP_404_NOT_FOUND)

        # Atomic update
        with transaction.atomic():
            # Update Program
            program.name = name or program.name
            program.save()

            # Update departments
            if department_id:
                if isinstance(department_id, list):
                    program.departments.set(department_id)
                else:
                    program.departments.set([department_id])

            # Update or create ProgramSession link
            pg = ProgramGroup.objects.filter(group=group).first()
            if not pg:
                pg = ProgramGroup.objects.create(group=group)
            
            ProgramSession.objects.update_or_create(
                program_id=program.id,
                defaults={"program_group_id": pg.id}
            )


            # Update or create Program_Versions
            program_version = Program_Versions.objects.filter(program=program).first()
            if program_version:
                program_version.code = code or program_version.code
                program_version.name = name or program_version.name
                program_version.duration = duration
                program_version.duration_type = duration_type or program_version.duration_type
                program_version.description = description
                program_version.degree_abbreviation = degree_abbreviation
                program_version.credit_hours = credit_hours
                program_version.status = program_status
                program_version.program_level = program_level
                program_version.type = program_type
                program_version.cost_center = cost_center
                program_version.cost_center_description = cost_center_description
                program_version.save()
            else:
                Program_Versions.objects.create(
                    program=program,
                    code=code or '',
                    name=name or '',
                    duration=duration,
                    duration_type=duration_type or '',
                    description=description,
                    degree_abbreviation=degree_abbreviation,
                    credit_hours=credit_hours,
                    status=program_status,
                    program_level=program_level,
                    type=program_type,
                    cost_center=cost_center,
                    cost_center_description=cost_center_description
                )

        return Response({'success': 'Program updated successfully'}, status=status.HTTP_200_OK)

    except Exception as e:
        import traceback
        print(traceback.format_exc())
        return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

def extract_program_details(program_name, group):
    session_patterns = ["Morning", "Evening", "Weekend", "Afternoon", "Day","Weekend"]
    session = group
    base_name = program_name

    match = re.search(r'\(([^)]+)\)\s*$', program_name)
    if match and match.group(1) in session_patterns:
        # session = match.group(1)
        base_name = program_name[:match.start()].strip()

    return {"base_name": base_name, "session": session}

@api_view(['GET'])
def getGroupedDegreesByDepartment(request, department_id):
    try:
        campaign_id = request.GET.get("campaign_id")

        programs = Program.objects.filter(departments__id=department_id).prefetch_related('departments')

        if campaign_id:
            program_ids = Campaign_Program.objects.filter(
                campaign_id=campaign_id
            ).values_list('program_id', flat=True)
            programs = programs.filter(id__in=program_ids)

        grouped = defaultdict(lambda: {
            "program_ids": [],
            "sessions": [],
            "group": None
        })

        for degree in programs:
            # Use ProgramSession to find the group
            session = ProgramSession.objects.filter(program_id=degree.id).first()
            program_group = ProgramGroup.objects.filter(id=session.program_group_id).first() if session else None
            
            group_value = program_group.group if program_group else None


            # ✅ PASS group explicitly
            details = extract_program_details(degree.name, group_value)
            base_name = details["base_name"]
            session = details["session"]

            grouped[base_name]["program_ids"].append(degree.id)
            grouped[base_name]["sessions"].append({
                "program_id": degree.id,
                "session": session
            })

            grouped[base_name]["group"] = group_value

        response = []
        for base_name, data in grouped.items():
            response.append({
                "name": base_name,
                "id": data["program_ids"],
                "group": data["group"],  # ONLY group from ProgramGroup
                "sessions": data["sessions"]
            })

        return Response({"grouped_degrees": response}, status=status.HTTP_200_OK)

    except Exception as e:
        return Response(
            {"error": str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

@api_view(['GET'])
def getGroupedDegreesWithApprovedMeritLists(request, campaign_id):
    try:
        # 1️⃣ Get active campaign
        active_campaign = Campaign.objects.filter(id=campaign_id).first()
        if not active_campaign:
            return Response({"error": "No active campaign found"}, status=404)

        # 2️⃣ Cache key specific to this campaign
        cache_key = f"grouped_degrees_campaign_{active_campaign.id}"
        cached_response = cache.get(cache_key)
        if cached_response:
            return Response(cached_response)

        # 3️⃣ Get program IDs linked to campaign
        campaign_program_ids = Campaign_Program.objects.filter(
            campaign=active_campaign
        ).values_list('program_id', flat=True)

        # 4️⃣ Fetch ProgramSessions and ProgramGroups
        programs = Program.objects.filter(id__in=campaign_program_ids).select_related(
            'degree_level'
        )
        
        # We need to manually handle group linking since prefetch_related won't work easily here
        program_sessions = ProgramSession.objects.filter(program_id__in=campaign_program_ids)
        program_groups_map = {pg.id: pg for pg in ProgramGroup.objects.filter(id__in=program_sessions.values_list('program_group_id', flat=True))}
        
        sessions_by_program = defaultdict(list)
        for ps in program_sessions:
            sessions_by_program[ps.program_id].append(program_groups_map.get(ps.program_group_id))


        # 5️⃣ Fetch all approved merit lists at once
        merit_lists = MeritLists.objects.filter(
            program_id__in=campaign_program_ids,
            is_approve=1,
            campaign_id=active_campaign.id
        ).order_by('-id')

        # 6️⃣ Group merit lists by program_id
        merit_lists_by_program = defaultdict(list)
        for ml in merit_lists:
            merit_lists_by_program[ml.program_id].append({
                "id": ml.id,
                "name": ml.name,
                "list_number": ml.list_number,
                "last_date": ml.last_date,
                "type": ml.type,
                "program_id": ml.program_id,
                "campaign_id": ml.campaign_id,
                "is_approve": ml.is_approve,
                "url_token": ml.url_token,
                "created_at": ml.createdAt.isoformat() if ml.createdAt else None,
            })

        # 7️⃣ Group programs by base_name & gather details
        grouped = defaultdict(lambda: {
            "program_ids": [],
            "sessions": [],
            "department_name": "",
            "faculty_name": "",
            "merit_lists": [],
            "groups": []   # new: include program groups
        })

        for program in programs:
            details = extract_program_details(program.name, None)  # program.group removed
            base_name = details["base_name"]
            session = details["session"]

            group_data = grouped[base_name]
            group_data["program_ids"].append(program.id)
            group_data["sessions"].append({
                "program_id": program.id,
                "session": session
            })

            if not group_data["department_name"]:
                group_data["department_name"] = ", ".join([dept.name for dept in program.departments.all()])
            
            first_dept = program.departments.first()
            if not group_data["faculty_name"] and first_dept and first_dept.faculty:
                group_data["faculty_name"] = first_dept.faculty.name

            # Add merit lists
            group_data["merit_lists"].extend(merit_lists_by_program.get(program.id, []))

            # Add program groups dynamically
            for pg in sessions_by_program.get(program.id, []):
                if pg:
                    group_data["groups"].append(model_to_dict(pg))


        # 8️⃣ Prepare final response
        response_data = {
            "campaign_name": active_campaign.name,
            "grouped_degrees": []
        }
        for base_name, data in grouped.items():
            response_data["grouped_degrees"].append({
                "name": base_name,
                "program_ids": data["program_ids"],
                "sessions": data["sessions"],
                "department_name": data["department_name"],
                "faculty_name": data["faculty_name"],
                "merit_lists": data["merit_lists"],
                "groups": data["groups"]   # attached program groups
            })

        # 9️⃣ Cache response for 60 seconds
        cache.set(cache_key, response_data, timeout=60)

        return Response(response_data, status=200)

    except Exception as e:
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
# Old code for degree
# from django.contrib.auth.models import User
# from rest_framework.decorators import api_view,authentication_classes, permission_classes
# from rest_framework.authentication import TokenAuthentication
# from rest_framework.permissions import IsAuthenticated
# from rest_framework.response import Response
# from rest_framework import status
# from rest_framework.authtoken.models import Token
# from django.db.models import F
# from django.db.models import Q
# from microservices.degree.models import Program,Degree_Level,Previous_Degree_Level,Degree_Certificate_Title,Specialization,DegreeHistory
# from microservices.authentication.models import Organization,Additional_User_information
# from microservices.department.models import Department
# from microservices.campus.models import Campus

# # Create your views here.
# @api_view(['GET'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def getDegrees(request):
#     if request.method == 'GET':
#         user = request.user
#         user_additional_information = Additional_User_information.objects.filter(user=user).first()
#         organization_id = user_additional_information.organization_id
#         organization = Organization.objects.filter(id=organization_id).first()
#         degrees = Program.objects.filter(organization=organization).annotate(department_name=F('department__name'))
#         context = {
#             'degrees': degrees.values()
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
    
# @api_view(['POST'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def addDegree(request):
#     if request.method == 'POST':
#         user = request.user
#         user_additional_information = Additional_User_information.objects.filter(user=user).first()
#         organization_id = user_additional_information.organization_id
#         program_name = request.data.get('program_name')
#         description = request.data.get('description')
#         department_id = request.data.get('department_id')
#         degree_level_id = request.data.get('degree_level_id')
#         campus_id = request.data.get('campus_id')
#         duration = request.data.get('duration')
#         duration_type = request.data.get('duration_type')
#         program_short_code = request.data.get('program_short_code')
#         credit_hours = request.data.get('credit_hours')
#         category = request.data.get('category')
#         sstatus = request.data.get('status')
#         degree_level = Degree_Level.objects.filter(id=degree_level_id).first()
#         department = Department.objects.filter(id=department_id).first()
#         campus = Campus.objects.filter(id=campus_id).first()
#         organization = Organization.objects.filter(id=organization_id).first()
#         degree = Degree.objects.create(program_name=program_name,description=description,department=department,degree_level=degree_level,duration=duration,status=sstatus,category=category,program_short_code=program_short_code,credit_hours=credit_hours,campus=campus,organization=organization,duration_type=duration_type)
#         degree.save()
#         context = {
#             'success': 'Degree added successfully'
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['GET'])
@jwt_authentication_required
def getDegreeLevels(request):
    if request.method == 'GET':
        degree_levels = Degree_Level.objects.all()
        context = {
            'degree_levels': degree_levels.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['POST'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def updateDegree(request):
#     if request.method == 'POST':
#         id = request.data.get('id')
#         program_name = request.data.get('program_name')
#         description = request.data.get('description')
#         department_id = request.data.get('department_id')
#         degree_level_id = request.data.get('degree_level_id')
#         campus_id = request.data.get('campus_id')
#         duration = request.data.get('duration')
#         program_short_code = request.data.get('program_short_code')
#         credit_hours = request.data.get('credit_hours')
#         category = request.data.get('category')
#         sstatus = request.data.get('status')
#         degree_level = Degree_Level.objects.filter(id=degree_level_id).first()
#         department = Department.objects.filter(id=department_id).first()
#         degree = Degree.objects.filter(id=id).first()
#         campus = Campus.objects.filter(id=campus_id).first()
#         duration_type = request.data.get('duration_type')
#         old_name = degree.program_name
#         degree.program_name = program_name
#         degree.description = description
#         degree.department = department
#         degree.degree_level = degree_level
#         degree.duration = duration
#         degree.status = sstatus
#         degree.category = category
#         degree.duration_type = duration_type
#         degree.program_short_code = program_short_code
#         degree.credit_hours = credit_hours
#         degree.campus = campus
#         degree.save()
#         degree_history = DegreeHistory.objects.create(degree=degree,old_name=old_name)
#         degree_history.save()
#         context = {
#             'success': 'Degree updated successfully'
#         }
#         return Response(context)
# @api_view(['GET'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def deleteDegree(request,id):
#     if request.method == 'GET':
#         degree = Degree.objects.filter(id=id).first()
#         degree.delete()
#         context = {
#             'success': 'Degree deleted successfully'
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
    
# @api_view(['GET'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def getPreviousDegreeLevels(request):
#     if request.method == 'GET':
#         previous_degree_levels = Previous_Degree_Level.objects.all()
#         context = {
#             'previous_degree_levels': previous_degree_levels.values()
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
    
# @api_view(['GET'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def getDegreeOrCertificateTitle(request,PreviousDegreeLevel_id):
#     if request.method == 'GET':
#         degree_certificate_titles = Degree_Certificate_Title.objects.filter(degree_level_id=PreviousDegreeLevel_id).all()
#         context = {
#             'degree_certificate_title': degree_certificate_titles.values()
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['GET'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def getSpecialization(request,degreeCertificateTitleId):
#     if request.method == 'GET':
#         specialization = Specialization.objects.filter(degree_certificate_title_id=degreeCertificateTitleId).all()
#         context = {
#             'Specializations': specialization.values()
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['GET'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def getDegreesByDepartment(request,department_id):
#     if request.method == 'GET':
#         degrees = Degree.objects.filter(department_id=department_id).all()
#         context = {
#             'degrees': degrees.values()
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['POST'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def getDegreesByDepartments(request):
#     if request.method == 'POST':
#         department_ids = request.data.get('department_ids')
#         degrees = Degree.objects.filter(department_id__in=department_ids).all()
#         context = {
#             'degrees': degrees.values()
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['POST'])
# @authentication_classes([TokenAuthentication])
# @permission_classes([IsAuthenticated])
# def addDegrees(request):
#     if request.method =='POST':
#         user = request.user
#         user_additional_information = Additional_User_information.objects.filter(user=user).first()
#         organization_id = user_additional_information.organization_id
#         degrees = request.data.get('degrees')
#         organization = Organization.objects.filter(id=organization_id).first()
#         for degree in degrees:
#             department = Department.objects.filter(name=degree.get('department')).first()
#             if(department is None):
#                 department = Department.objects.create(name=degree.get('department'),organization=organization)
#                 department.save()
#             degree_level = Degree_Level.objects.filter(name=degree.get('degree_level')).first()
#             if(degree_level is None):
#                 degree_level = Degree_Level.objects.create(name=degree.get('degree_level'))
#                 degree_level.save()
#             campus = Campus.objects.filter(name=degree.get('campus')).first()
#             if(campus is None):
#                 campus = Campus.objects.create(name=degree.get('campus'),organization=organization)
#                 campus.save()
#             program_name = degree.get('program_name')
#             description = degree.get('description')
#             department_id = department.id
#             degree_level_id = degree_level.id
#             campus_id = campus.id
#             duration = degree.get('duration')
#             program_short_code = degree.get('program_short_code')
#             credit_hours = degree.get('credit_hours')
#             duration_type = degree.get('duration_type')
#             degree_level = Degree_Level.objects.filter(id=degree_level_id).first()
#             department = Department.objects.filter(id=department_id).first()
#             campus = Campus.objects.filter(id=campus_id).first()
#             degree = Degree.objects.create(program_name=program_name,description=description,department=department,degree_level=degree_level,duration=duration,status=1,program_short_code=program_short_code,credit_hours=credit_hours,campus=campus,organization=organization,duration_type=duration_type)
#             degree.save()
#         context = {
#             'success': 'Degrees added successfully'
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['GET'])
# def getDegreeById(request, degree_id):
#     if request.method == 'GET':
#         degree = Degree.objects.filter(id=degree_id).first()
#         if degree is not None:
#             degree_data = {
#                 'id': str(degree.id),
#                 'program_name': degree.program_name,
#                 'degree_level': degree.degree_level.name if degree.degree_level else None,  # Assuming Degree_Level has a 'name' field
#                 'description': degree.description,
#                 'duration': degree.duration,
#                 'duration_type': degree.duration_type,
#                 'status': degree.status,
#                 'campus_id': degree.campus.id if degree.campus else None,
#                 'program_short_code': degree.program_short_code,
#                 'credit_hours': degree.credit_hours,
#                 'department': degree.department.name,  # Assuming Department has a 'name' field
#                 'campus': degree.campus.name if degree.campus else None,  # Assuming Campus has a 'name' field
#                 'organization': degree.organization.name if degree.organization else None,  # Assuming Organization has a 'name' field
#                 'created_at': degree.created_at.isoformat(),
#                 'updated_at': degree.updated_at.isoformat(),
#             }
#             return Response(degree_data)
#         else:
#             return Response({'error': 'Degree not found'}, status=status.HTTP_404_NOT_FOUND)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
#                 'id': str(degree.id),
#                 'program_name': degree.program_name,
#                 'degree_level': degree.degree_level.name if degree.degree_level else None,  # Assuming Degree_Level has a 'name' field
#                 'description': degree.description,
#                 'duration': degree.duration,
#                 'duration_type': degree.duration_type,
#                 'status': degree.status,
#                 'campus_id': degree.campus.id if degree.campus else None,
#                 'program_short_code': degree.program_short_code,
#                 'credit_hours': degree.credit_hours,
#                 'department': degree.department.name,  # Assuming Department has a 'name' field
#                 'campus': degree.campus.name if degree.campus else None,  # Assuming Campus has a 'name' field
#                 'organization': degree.organization.name if degree.organization else None,  # Assuming Organization has a 'name' field
#                 'created_at': degree.created_at.isoformat(),
#                 'updated_at': degree.updated_at.isoformat(),
#             }
#             return Response(degree_data)
#         else:
#             return Response({'error': 'Degree not found'}, status=status.HTTP_404_NOT_FOUND)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
