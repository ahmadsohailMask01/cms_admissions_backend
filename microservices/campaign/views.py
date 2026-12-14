from django.contrib.auth.models import User
from rest_framework.decorators import api_view,authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.authtoken.models import Token
from django.db.models import F, OuterRef, Subquery
from django.db import IntegrityError, connection, transaction
from django.core.management.color import no_style
from django.db.models import Q
from microservices.campaign.models import AdmissionDraftStructure, Campaign,Campaign_Type,Campaign_Program, CampaignApplicants,CampaingProgramCriteria,AdmissionFeeStructure,Campaign_Sessions
from microservices.authentication.models import AuthUser, Organization,Additional_User_information
from microservices.campus.models import Campus
from microservices.department.models import Department
from microservices.degree.models import Program, Program_Versions
from microservices.entrytest.models import Entry_Test
from admissionSystem.utils.decorators import jwt_authentication_required
from microservices.batch.models import Batch
from microservices.fee_voucher.models import AdmissionFeeVoucher
from microservices.quota.models import Quota
from microservices.kafka.models import KafkaOutbox
from admissionSystem.utils.date_utils import convert_model_dict_to_json_serializable
from django.forms import model_to_dict
import io
import csv
from django.http import HttpResponse, JsonResponse
from collections import defaultdict

# Create your views here.
@api_view(['GET'])
@jwt_authentication_required
def getCampaigns(request):
    if(request.method == 'GET'):
        user = request.user
        #user_id = request.user_id
        user_id = request.user_id
        organization_id = 1
        department_id = getattr(request, 'department_id', None)  # Safe access
        if department_id:
            campaigns = Campaign.objects.filter(organization_id=organization_id,status=1).annotate(batch_name= F('batch__name'))
        else:
            campaigns = Campaign.objects.filter(organization_id=organization_id).annotate(batch_name= F('batch__name'))
            
        # Apply hierarchical restrictions from query params (injected by interceptor)
        campus_ids = request.GET.get('campus_ids')
        if campus_ids:
            campus_ids_list = [int(id) for id in campus_ids.split(',') if id.isdigit()]
            campaigns = campaigns.filter(campus_id__in=campus_ids_list)
            
        faculty_ids = request.GET.get('faculty_ids')
        department_ids = request.GET.get('department_ids')
        program_ids = request.GET.get('program_ids')

        if faculty_ids or department_ids or program_ids:
            prog_ids = []
            if program_ids:
                prog_ids.extend([int(id) for id in program_ids.split(',') if id.isdigit()])
            elif department_ids:
                dept_ids = [int(id) for id in department_ids.split(',') if id.isdigit()]
                prog_ids.extend(Program.objects.filter(departments__id__in=dept_ids).values_list('id', flat=True))
            elif faculty_ids:
                fac_ids = [int(id) for id in faculty_ids.split(',') if id.isdigit()]
                dept_ids = Department.objects.filter(faculty_id__in=fac_ids).values_list('id', flat=True)
                prog_ids.extend(Program.objects.filter(departments__id__in=dept_ids).values_list('id', flat=True))

            if prog_ids:
                # Filter campaigns that offer at least one of these programs
                allowed_campaign_ids = Campaign_Program.objects.filter(program_id__in=prog_ids).values_list('campaign_id', flat=True)
                campaigns = campaigns.filter(id__in=allowed_campaign_ids)
            
        context = {
            'campaigns': campaigns.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@jwt_authentication_required
def getCampaignTypes(request):
    if(request.method == 'GET'):
        campaign_types = Campaign_Type.objects.all()
        context = {
            'campaign_types': campaign_types.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@jwt_authentication_required
def addCampaign(request):
    if(request.method == 'POST'):
        user = request.user
        user_id = request.user_id
        organization_id = 1
        name = request.data.get('name')
        start_date = request.data.get('start_date')
        end_date = request.data.get('end_date')
        batch_id = request.data.get('batch_id')
        prospectus_type = request.data.get('prospectus_type')
        online_price = request.data.get('online_price')
        cash_price = request.data.get('cash_price')
        campus_id = request.data.get('campus_id')
        print('Campus ID: ', campus_id)
        max_preferences = request.data.get('max_preferences')
        sstatus = request.data.get('status')
        price_per_test = request.data.get('price_per_test')
        extra_price_per_preference = request.data.get('extra_price_per_preference')
        included_preferences = request.data.get('included_preferences')
        organization = Organization.objects.filter(id=organization_id).first()
        batch = Batch.objects.filter(id=batch_id).first()
        is_admission_open = request.data.get('is_admission_open', 0)
        description = request.data.get('description', '')
        campaign = Campaign.objects.create(name=name,status=sstatus,start_date=start_date,end_date=end_date,organization=organization,batch=batch,prospectus_type=prospectus_type,online_price=online_price,cash_price=cash_price,max_preferences=max_preferences,price_per_test=price_per_test,extra_price_per_preference=extra_price_per_preference,included_preferences=included_preferences,is_admission_open=is_admission_open,description=description,campus_id=campus_id)
        campaign_session = Campaign_Sessions.objects.create(campaign_id=campaign,session_id=batch)
        KafkaOutbox.objects.create(topic="admission.campaign.created",key=str(campaign.id),payload=convert_model_dict_to_json_serializable({"campaign": model_to_dict(campaign)}))
        campaign.save()
        KafkaOutbox.objects.create(topic="admission.campaign_session.assigned",key=str(campaign_session.id),payload=convert_model_dict_to_json_serializable({"campaign_session": model_to_dict(campaign_session)}))
        campaign_session.save()
        context = {
            'success': 'Campaign added successfully'
        }
        return Response(context)
@api_view(['DELETE'])
@jwt_authentication_required
def deleteCampaign(request,id):
    if(request.method == 'DELETE'):
        campaign = Campaign.objects.filter(id=id).first()
        campaign_id_to_delete = campaign.id
        campaign.delete()
        KafkaOutbox.objects.create(topic="admission.campaign.deleted",key=str(campaign_id_to_delete))
        context = {
            'success': 'Campaign deleted successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['PUT'])
@jwt_authentication_required
def updateCampaign(request):
    if request.method == 'PUT':
        campaign_id = request.data.get('id')
        batch_id = request.data.get('batch_id')

        # Fetch objects
        campaign = Campaign.objects.filter(id=campaign_id).first()
        if not campaign:
            return Response({"error": "Campaign not found"}, status=404)

        batch = Batch.objects.filter(id=batch_id).first()
        if not batch:
            return Response({"error": "Batch not found"}, status=404)

        # Update campaign fields
        campaign.name = request.data.get('name')
        campaign.start_date = request.data.get('start_date')
        campaign.end_date = request.data.get('end_date')
        campaign.status = request.data.get('status')
        campaign.batch = batch
        campaign.prospectus_type = request.data.get('prospectus_type')
        campaign.online_price = request.data.get('online_price')
        campaign.cash_price = request.data.get('cash_price')
        campaign.max_preferences = request.data.get('max_preferences')
        campaign.price_per_test = request.data.get('price_per_test')
        campaign.extra_price_per_preference = request.data.get('extra_price_per_preference')
        campaign.included_preferences = request.data.get('included_preferences')
        campaign.is_admission_open = request.data.get('is_admission_open', 0)
        campaign.description = request.data.get('description', '')
        campaign.campus_id = request.data.get('campus_id')

        campaign.save()

        # Handle Campaign Sessions (update OR create)
        campaign_sess = Campaign_Sessions.objects.filter(campaign_id=campaign).first()

        if campaign_sess:
            campaign_sess.session_id = batch  # ✅ pass instance
            campaign_sess.save()
        else:
            campaign_sess = Campaign_Sessions.objects.create(
                campaign_id=campaign,   # ✅ pass instance
                session_id=batch        # ✅ pass instance
            )

        # Kafka event
        KafkaOutbox.objects.create(
            topic="admission.campaign_session.assigned",
            key=str(campaign_sess.id),
            payload={"campaign_session": model_to_dict(campaign_sess)}
        )

        return Response({
            "success": "Campaign updated successfully"
        }, status=200)

    return Response(status=400)
@api_view(['GET'])
@jwt_authentication_required
def getActiveCampaigns(request):
    if(request.method == 'GET'):
        user = request.user
        user_id = request.user_id
        organization_id = 1
        campaigns = Campaign.objects.filter(organization_id=organization_id,status=1).annotate(batch_name= F('batch__name'))
        
        # Apply hierarchical restrictions from query params (injected by interceptor)
        campus_ids = request.GET.get('campus_ids')
        if campus_ids:
            campus_ids_list = [int(id) for id in campus_ids.split(',') if id.isdigit()]
            campaigns = campaigns.filter(campus_id__in=campus_ids_list)
            
        context = {
            'campaigns': campaigns.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['GET'])
def getCampaignsNoAuth(request):
    if(request.method == 'GET'):
        organization_id = 1
        campaigns = Campaign.objects.filter(organization_id=organization_id,status=1,is_admission_open=0).annotate(batch_name= F('batch__name'))
        context = {
            'campaigns': campaigns.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['GET'])
@jwt_authentication_required
def getActiveAndAdmissionOpenCampaigns(request):
    if request.method == 'GET':
        user = request.user
        #user_id = request.user_id
        user_id = request.user_id
        additional_info = Additional_User_information.objects.filter(user=user_id).first()
        organization_id = 1

        # Campaigns: either active & admission open OR student is allowed
        campaigns = Campaign.objects.filter(
            organization_id=organization_id,
            campus_id=additional_info.campus_id
        ).filter(
            Q(status=1, is_admission_open=1) 
            # |
            # Q(campaignapplicants__user_id=user_id, campaignapplicants__is_allowed=1)
        ).annotate(
            batch_name=F('batch__name'),
            campus_name=F('campus__name')
        ).distinct()

        context = {
            'campaigns': list(campaigns.values(
                'id',
                'name',
                'batch_name',
                'campus_name',
                'status',
                'is_admission_open',
                'start_date',
                'end_date',
                'description'
            ))
        }

        return Response(context, status=200)

    return Response(status=400)

@api_view(['POST'])
@jwt_authentication_required
def assignDegreesToCampaing(request):
    if request.method == 'POST':
        campaign_id = request.data.get('campaign_id')
        degrees = request.data.get('degrees')

        # Fetch the campaign
        campaign = Campaign.objects.filter(id=campaign_id).first()
        if not campaign:
            return Response({'error': 'Campaign not found'}, status=status.HTTP_404_NOT_FOUND)
        
        # Delete old campaign degrees
        Campaign_Program.objects.filter(campaign=campaign).delete()

        # Process degrees
        if degrees:
            for degre in degrees:
                degree = Program.objects.filter(id=degre.get('degree_id')).first()
                test_required = degre.get('test_required')
                seats = degre.get('seats')

                if degree:
                    # Create new Campaign_Program entry
                    campaign_degree = Campaign_Program.objects.create(
                        campaign=campaign,
                        program=degree,
                        test_required=test_required,
                        seats=seats
                    )
                    KafkaOutbox.objects.create(topic="admission.campaign_program.assigned",key=str(campaign_degree.id),payload=convert_model_dict_to_json_serializable({"campaign_program": model_to_dict(campaign_degree)}))
                    campaign_degree.save()

        return Response({'success': 'Degrees assigned successfully'})
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@jwt_authentication_required
def getDegreesByCampaignId(request, campaign_id):
    if request.method == 'GET':
        campaign = Campaign.objects.filter(id=campaign_id).first()
        if not campaign:
            return Response(
                {'error': 'Campaign not found'},
                status=status.HTTP_404_NOT_FOUND
            )

        campaign_degrees_qs = Campaign_Program.objects.filter(
            campaign=campaign
        ).select_related('program').prefetch_related('program__departments__faculty__campus')
        
        degrees_data = []
        for cd in campaign_degrees_qs:
            program = cd.program
            first_dept = program.departments.first()
            program_level = Program_Versions.objects.filter(program=program).values_list('program_level', flat=True).first()
            
            degrees_data.append({
                "id": cd.id,
                "campaign_id": cd.campaign_id,
                "program_id": cd.program_id,
                "test_required": cd.test_required,
                "seats": cd.seats,
                "createdAt": cd.createdAt,
                "updatedAt": cd.updatedAt,
                "degree_id": program.id,
                "degree_name": program.name,
                "department_id": first_dept.id if first_dept else None,
                "department_name": ", ".join([d.name for d in program.departments.all()]),
                "faculty_id": first_dept.faculty_id if first_dept and first_dept.faculty else None,
                "faculty_name": first_dept.faculty.name if first_dept and first_dept.faculty else None,
                "campus_id": first_dept.faculty.campus_id if first_dept and first_dept.faculty and first_dept.faculty.campus else None,
                "program_level": program_level
            })

        return Response({'degrees': degrees_data})

    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
@transaction.atomic
def assignCriteria(request):
    if(request.method == 'POST'):
        campaign_id = request.data.get('campaign_id')
        program_id = request.data.get('program_id')
        fields = request.data.get('fields')
        old_criterias = CampaingProgramCriteria.objects.filter(campaign_id=campaign_id,program_id=program_id)
        for field in fields:
            min_marks_val = round(float(field.get('min_marks', 0) or 0), 2)
            if min_marks_val > 100:
                return Response({'error': 'Minimum marks percentage must not exceed 100%'}, status=status.HTTP_400_BAD_REQUEST)
            subjects = field.get('subjects') or []
            if isinstance(subjects, list):
                for subj in subjects:
                    if isinstance(subj, dict) and subj.get('marks'):
                        try:
                            if float(subj.get('marks')) > 100:
                                return Response({'error': 'Subject percentage must not exceed 100%'}, status=status.HTTP_400_BAD_REQUEST)
                        except (ValueError, TypeError):
                            pass
        if(old_criterias):
            old_criterias.delete()
        for field in fields:
            quota_id = field.get('quota_id')
            seats = field.get('seats')
            test_required = field.get('test_required')   
            test_name = field.get('test_name')
            required_program = field.get('required_program')
            required_subjects = field.get('subjects')
            min_marks = round(float(field.get('min_marks', 0) or 0), 2)
            matric_weights = round(float(field.get('matric_weights', 0) or 0), 2)
            inter_weights = round(float(field.get('inter_weights', 0) or 0), 2)
            bsc_weights = round(float(field.get('bsc_weights', 0) or 0), 2)
            bs_weights = round(float(field.get('bs_weights', 0) or 0), 2)
            ma_weights = round(float(field.get('ma_weights', 0) or 0), 2)
            mphil_weights = round(float(field.get('mphil_weights', 0) or 0), 2)
            phd_weights = round(float(field.get('phd_weights', 0) or 0), 2)
            test_weights = round(float(field.get('test_weights', 0) or 0), 2)
            max_age = round(float(field.get('max_age', 0) or 0), 2)
            test_datetime = field.get('test_datetime')
            test_venue = field.get('test_venue')
            description = field.get('description')
            enable_course_work_option = int(field.get('enable_course_work_option', 0))
            criteria = CampaingProgramCriteria.objects.create(
                quota_id = quota_id,
                campaign_id = campaign_id,
                program_id = program_id,
                seats = seats,
                test_required = test_required,
                test_name = test_name,
                required_program = required_program,
                required_subjects = required_subjects,
                min_marks = min_marks,
                matric_weights = matric_weights,
                inter_weights = inter_weights,
                bsc_weights = bsc_weights,
                bs_weights = bs_weights,
                ma_weights = ma_weights,
                mphil_weights = mphil_weights,
                phd_weights = phd_weights,
                test_weights = test_weights,
                max_age = max_age,
                test_datetime = test_datetime,
                test_venue = test_venue,
                description = description,
                enable_course_work_option = enable_course_work_option
            )
            criteria.save()
        context = {
            'success': 'Criteria assigned successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def getCriteria(request):
    if(request.method == 'POST'):
        campaign_id = request.data.get('campaign_id')
        program_id = request.data.get('program_id')
        criteria = CampaingProgramCriteria.objects.filter(campaign_id=campaign_id,program_id=program_id)
        context = {
            'criteria': criteria.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@jwt_authentication_required
def copyCampaign(request,campaign_id):
    if(request.method == 'GET'):
        old_campaign = Campaign.objects.filter(id=campaign_id).first()
        if old_campaign:
            campaign_name = "Copy of " + old_campaign.name
            campaign = Campaign.objects.create(
                name = campaign_name,
                start_date = old_campaign.start_date,
                end_date = old_campaign.end_date,
                status = 0,
                organization = old_campaign.organization,
                batch = old_campaign.batch,
                prospectus_type = old_campaign.prospectus_type,
                online_price = old_campaign.online_price,
                cash_price = old_campaign.cash_price,
                max_preferences = old_campaign.max_preferences,
                price_per_test = old_campaign.price_per_test,
                extra_price_per_preference = old_campaign.extra_price_per_preference,
                included_preferences = old_campaign.included_preferences,
                is_admission_open = 0,
                description = old_campaign.description
            )
            campaign_session = Campaign_Sessions.objects.create(campaign_id=campaign.id,session_id=old_campaign.batch_id)
            KafkaOutbox.objects.create(topic="admission.campaign_session.assigned",key=str(campaign_session.id),payload=convert_model_dict_to_json_serializable({"campaign_session": model_to_dict(campaign_session)}))
            campaign_session.save()
            KafkaOutbox.objects.create(topic="admission.campaign.created",key=str(campaign.id),payload=convert_model_dict_to_json_serializable({"campaign": model_to_dict(campaign)}))
            campaign.save()
            programs = Campaign_Program.objects.filter(campaign=old_campaign)
            for program in programs:
                campaign_program =Campaign_Program.objects.create(
                    campaign = campaign,
                    program = program.program,
                    test_required = program.test_required,
                    seats = program.seats
                )
                KafkaOutbox.objects.create(topic="admission.campaign_program.assigned",key=str(campaign_program.id),payload=convert_model_dict_to_json_serializable({"campaign_program":model_to_dict(campaign_program)}))
                campaign_program.save()
                criteria = CampaingProgramCriteria.objects.filter(campaign_id=old_campaign.id,program_id=program.program.id)
                for criterion in criteria:
                    campaign_program_criteria = CampaingProgramCriteria.objects.create(
                        quota_id = criterion.quota_id,
                        campaign_id = campaign.id,
                        program_id = campaign_program.program.id,
                        seats = criterion.seats,
                        test_required = criterion.test_required,
                        test_name = criterion.test_name,
                        required_program = criterion.required_program,
                        required_subjects = criterion.required_subjects,
                        min_marks = criterion.min_marks,
                        matric_weights = criterion.matric_weights,
                        inter_weights = criterion.inter_weights,
                        bsc_weights = criterion.bsc_weights,
                        bs_weights = criterion.bs_weights,
                        ma_weights = criterion.ma_weights,
                        mphil_weights = criterion.mphil_weights,
                        phd_weights = criterion.phd_weights,
                        test_weights = criterion.test_weights,
                        max_age = criterion.max_age,
                        test_datetime = criterion.test_datetime,
                        test_venue = criterion.test_venue,
                        description = criterion.description
                    )
                    campaign_program_criteria.save()
            context = {
                'success': 'Campaign copied successfully'
            }
            return Response(context)
        else:
            context = {
                'error': 'Campaign not found'
            }
            return Response(context,status=status.HTTP_404_NOT_FOUND)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
def seatBreakupReport(request, campaign_id):
    if request.method != 'GET':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    # Get campaign
    campaign = Campaign.objects.filter(id=campaign_id).first()
    if not campaign:
        return Response({'error': 'Campaign not found'}, status=status.HTTP_404_NOT_FOUND)

    # Fetch quotas
    all_quotas = list(Quota.objects.all())
    quota_names = [quota.name for quota in all_quotas]

    # Fetch criteria
    criteria = CampaingProgramCriteria.objects.filter(campaign=campaign).select_related('program', 'quota')

    program_seat_data = defaultdict(lambda: {quota: 0 for quota in quota_names})
    program_name_map = {}

    for criterion in criteria:
        program = criterion.program
        if not program:
            continue

        quota = criterion.quota.name if criterion.quota else "General"
        if quota not in quota_names:
            quota_names.append(quota)  # catch edge case

        program_name = program.name
        program_name_map[program.id] = program_name
        program_seat_data[program.id][quota] += criterion.seats or 0

    # Sorting: base name alphabetical, Morning before Evening
    def sort_key(item):
        program_name = program_name_map[item[0]]
        base_name = program_name.replace('(Morning)', '').replace('(Evening)', '').strip().lower()
        is_morning = 'morning' in program_name.lower()
        return (base_name, 0 if is_morning else 1)

    sorted_programs = sorted(program_seat_data.items(), key=sort_key)

    # Write CSV
    output = io.StringIO()
    writer = csv.writer(output)

    headers = ['Program Name'] + quota_names + ['Total Seats']
    writer.writerow(headers)

    # Totals per quota
    total_by_quota = {quota: 0 for quota in quota_names}
    grand_total = 0

    # Rows
    for program_id, seat_counts in sorted_programs:
        program_name = program_name_map[program_id]
        row = [program_name]
        total_seats = 0

        for quota in quota_names:
            seats = seat_counts.get(quota, 0)
            row.append(seats)
            total_by_quota[quota] += seats
            total_seats += seats

        row.append(total_seats)
        grand_total += total_seats
        writer.writerow(row)

    # Total row
    total_row = ['Total'] + [total_by_quota[quota] for quota in quota_names] + [grand_total]
    writer.writerow(total_row)

    # Return CSV
    output.seek(0)
    response = HttpResponse(output, content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename=seat_breakup_for_{campaign.name}.csv'
    return response


@api_view(['GET'])
def admissionSummaryReport(request, campaign_id):
    if request.method != 'GET':
        return Response(status=status.HTTP_400_BAD_REQUEST)

    # Get campaign
    campaign = Campaign.objects.filter(id=campaign_id).first()
    if not campaign:
        return Response({'error': 'Campaign not found'}, status=status.HTTP_404_NOT_FOUND)

    # Fetch quotas
    all_quotas = list(Quota.objects.all())
    quota_names = [quota.name for quota in all_quotas]

    # Fetch criteria with related program and department
    criteria = CampaingProgramCriteria.objects.filter(
        campaign=campaign
    ).select_related('program', 'quota').prefetch_related('program__departments')

    # Data structures for organizing data
    department_data = defaultdict(lambda: {
        'name': '',
        'total_seats': 0,
        'filled_seats': 0,
        'quotas': {quota: {'total_seats': 0, 'filled_seats': 0} for quota in quota_names},
        'programs': defaultdict(lambda: {
            'name': '',
            'total_seats': 0,
            'filled_seats': 0,
            'quotas': {quota: {'total_seats': 0, 'filled_seats': 0} for quota in quota_names}
        })
    })

    # Process criteria
    for criterion in criteria:
        program = criterion.program
        if not program:
            continue
        
        program_departments = program.departments.all()
        if not program_departments:
            continue
            
        campaign_program = Campaign_Program.objects.filter(campaign=campaign, program=program).first()
        if not campaign_program:
            continue
            
        # Use first department for grouping in summary report to avoid double counting
        department = program_departments[0]
        quota = criterion.quota.name if criterion.quota else "General"
        
        # Handle edge case where quota might not be in quota_names
        if quota not in quota_names:
            quota_names.append(quota)
            # Add quota to existing data structures
            for dept_data in department_data.values():
                dept_data['quotas'][quota] = {'total_seats': 0, 'filled_seats': 0}
                for prog_data in dept_data['programs'].values():
                    prog_data['quotas'][quota] = {'total_seats': 0, 'filled_seats': 0}

        total_seats = criterion.seats or 0
        
        # Get filled seats count
        filled_seats = AdmissionFeeVoucher.objects.filter(
            campaign_id=campaign_id,
            program_id=program.id,
            quota_id=criterion.quota.id if criterion.quota else None,
            is_paid=1,
            is_cancel=False,
        ).distinct('selected_applicant_id').count()

        # Update department data
        department_data[department.id]['name'] = department.name
        department_data[department.id]['total_seats'] += total_seats
        department_data[department.id]['filled_seats'] += filled_seats
        department_data[department.id]['quotas'][quota]['total_seats'] += total_seats
        department_data[department.id]['quotas'][quota]['filled_seats'] += filled_seats

        # Update program data
        department_data[department.id]['programs'][program.id]['name'] = program.name
        department_data[department.id]['programs'][program.id]['total_seats'] += total_seats
        department_data[department.id]['programs'][program.id]['filled_seats'] += filled_seats
        department_data[department.id]['programs'][program.id]['quotas'][quota]['total_seats'] += total_seats
        department_data[department.id]['programs'][program.id]['quotas'][quota]['filled_seats'] += filled_seats

    # Sorting function for programs: base name alphabetical, Morning before Evening
    def sort_programs_key(item):
        program_name = item[1]['name']
        base_name = program_name.replace('(Morning)', '').replace('(Evening)', '').strip().lower()
        is_morning = 'morning' in program_name.lower()
        return (base_name, 0 if is_morning else 1)

    # Build response data
    response_data = {
        'campaign_name': campaign.name,
        'campaign_id': campaign_id,
        'quota_names': quota_names,
        'departments': [],
        'grand_total': {
            'total_seats': 0,
            'filled_seats': 0,
            'quotas': {quota: {'total_seats': 0, 'filled_seats': 0} for quota in quota_names}
        }
    }

    # Sort departments by name
    sorted_departments = sorted(department_data.items(), key=lambda x: x[1]['name'].lower())

    for dept_id, dept_data in sorted_departments:
        if not dept_data['name']:
            continue

        # Sort programs within department
        sorted_programs = sorted(dept_data['programs'].items(), key=sort_programs_key)
        
        programs_list = []
        for prog_id, prog_data in sorted_programs:
            if not prog_data['name']:
                continue
                
            program_info = {
                'id': prog_id,
                'name': prog_data['name'],
                'total_seats': prog_data['total_seats'],
                'filled_seats': prog_data['filled_seats'],
                'quotas': prog_data['quotas']
            }
            programs_list.append(program_info)

        department_info = {
            'id': dept_id,
            'name': dept_data['name'],
            'total_seats': dept_data['total_seats'],
            'filled_seats': dept_data['filled_seats'],
            'quotas': dept_data['quotas'],
            'programs': programs_list
        }
        
        response_data['departments'].append(department_info)

        # Update grand totals
        response_data['grand_total']['total_seats'] += dept_data['total_seats']
        response_data['grand_total']['filled_seats'] += dept_data['filled_seats']
        for quota in quota_names:
            response_data['grand_total']['quotas'][quota]['total_seats'] += dept_data['quotas'][quota]['total_seats']
            response_data['grand_total']['quotas'][quota]['filled_seats'] += dept_data['quotas'][quota]['filled_seats']

    return JsonResponse(response_data, safe=False)
@api_view(['GET'])
@jwt_authentication_required
def getAdmissionFeeStructures(request, campaign_id):
    if request.method == 'GET':
        fee_structures = (
            AdmissionFeeStructure.objects.filter(campaign_id=campaign_id)
            .annotate(program_name=F('program__name'), quota_name=F('quota__name'))
            .order_by('program_name', 'quota_name', 'id')
        )
        context = {
            'fee_structures': fee_structures.values()
        }
        return Response(context, status=status.HTTP_200_OK)
    return Response(status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@jwt_authentication_required
def createAdmissionFeeStructure(request):
    if request.method == 'POST':
        campaign_id = request.data.get('campaign_id')
        program_id = request.data.get('program_id')
        quota_id = request.data.get('quota_id') or None
        total_fee = request.data.get('total_fee')

        if not (campaign_id and program_id and total_fee is not None):
            msg = 'Missing required fields'
            return Response({'error': msg, 'message': msg}, status=status.HTTP_400_BAD_REQUEST)

        if quota_id is not None and not Quota.objects.filter(id=quota_id).exists():
            msg = 'Selected quota / admission category not found'
            return Response({'error': msg, 'message': msg}, status=status.HTTP_400_BAD_REQUEST)

        dup_qs = AdmissionFeeStructure.objects.filter(campaign_id=campaign_id, program_id=program_id)
        if quota_id is not None:
            dup_qs = dup_qs.filter(quota_id=quota_id)
        else:
            dup_qs = dup_qs.filter(quota__isnull=True)

        if dup_qs.exists():
            msg = 'Fee structure already exists for this program and quota category'
            return Response({'error': msg, 'message': msg}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                fee_structure = AdmissionFeeStructure.objects.create(
                    campaign_id=campaign_id,
                    program_id=program_id,
                    quota_id=quota_id,
                    total_fee=total_fee,
                )
        except IntegrityError as exc:
            if connection.vendor == 'postgresql' and '_pkey' in str(exc).lower():
                sql_list = connection.ops.sequence_reset_sql(no_style(), [AdmissionFeeStructure])
                if sql_list:
                    with connection.cursor() as cursor:
                        for sql in sql_list:
                            cursor.execute(sql)
                with transaction.atomic():
                    fee_structure = AdmissionFeeStructure.objects.create(
                        campaign_id=campaign_id,
                        program_id=program_id,
                        quota_id=quota_id,
                        total_fee=total_fee,
                    )
            else:
                raise

        return Response({
            'success': 'Admission Fee Structure created successfully',
            'id': fee_structure.id
        }, status=status.HTTP_201_CREATED)
    return Response(status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@jwt_authentication_required
def updateAdmissionFeeStructure(request):
    if request.method == 'POST':
        structure_id = request.data.get('id')
        campaign_id = request.data.get('campaign_id')
        program_id = request.data.get('program_id')
        quota_id = request.data.get('quota_id') if 'quota_id' in request.data else None
        total_fee = request.data.get('total_fee')

        fee_structure = AdmissionFeeStructure.objects.filter(id=structure_id).first()
        if not fee_structure:
            msg = 'Fee structure not found'
            return Response({'error': msg, 'message': msg}, status=status.HTTP_404_NOT_FOUND)

        if 'quota_id' not in request.data:
            quota_id = fee_structure.quota_id
        elif not quota_id:
            quota_id = None

        if quota_id is not None and not Quota.objects.filter(id=quota_id).exists():
            msg = 'Selected quota / admission category not found'
            return Response({'error': msg, 'message': msg}, status=status.HTTP_400_BAD_REQUEST)

        dup_qs = AdmissionFeeStructure.objects.filter(
            campaign_id=campaign_id,
            program_id=program_id,
        ).exclude(id=structure_id)
        if quota_id is not None:
            dup_qs = dup_qs.filter(quota_id=quota_id)
        else:
            dup_qs = dup_qs.filter(quota__isnull=True)

        if dup_qs.exists():
            msg = 'Fee structure already exists for this program and quota category'
            return Response({'error': msg, 'message': msg}, status=status.HTTP_400_BAD_REQUEST)

        fee_structure.campaign_id = campaign_id
        fee_structure.program_id = program_id
        fee_structure.quota_id = quota_id
        fee_structure.total_fee = total_fee
        fee_structure.save()

        return Response({'success': 'Admission Fee Structure updated successfully'}, status=status.HTTP_200_OK)
    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['DELETE'])
@jwt_authentication_required
def deleteAdmissionFeeStructure(request, fee_structure_id):
    if request.method == 'DELETE':
        fee_structure = AdmissionFeeStructure.objects.filter(id=fee_structure_id).first()
        if not fee_structure:
            return Response({'error': 'Fee structure not found'}, status=status.HTTP_404_NOT_FOUND)

        fee_structure.delete()
        return Response({'success': 'Admission Fee Structure deleted successfully'}, status=status.HTTP_200_OK)
    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@jwt_authentication_required
def getAdmissionDraftStructures(request,campaign_id):
    if request.method == 'GET':
        fee_structures = AdmissionDraftStructure.objects.filter(campaign_id=campaign_id).annotate(program_name=F('program__name'))
        context = {
            'draft_structures': fee_structures.values()
        }
        return Response(context, status=status.HTTP_200_OK)
    return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@jwt_authentication_required
def createAdmissionDraftStructure(request):
    if request.method == 'POST':
        campaign_id = request.data.get('campaign_id')
        program_id = request.data.get('program_id')
        total_fee = request.data.get('total_fee')

        if not (campaign_id and program_id and total_fee is not None):
            return Response({'error': 'Missing required fields'}, status=status.HTTP_400_BAD_REQUEST)
        old_fee_structure = AdmissionDraftStructure.objects.filter(campaign_id=campaign_id, program_id=program_id).first()
        if old_fee_structure:
            return Response({'error': 'Fee structure already exists'}, status=status.HTTP_400_BAD_REQUEST)
        fee_structure = AdmissionDraftStructure(
            campaign_id=campaign_id,
            program_id=program_id,
            total_fee=total_fee
        )
        fee_structure.save()

        return Response({
            'success': 'Admission Fee Structure created successfully',
            'id': fee_structure.id
        }, status=status.HTTP_201_CREATED)
    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def updateAdmissionDraftStructure(request):
    if request.method == 'POST':
        structure_id = request.data.get('id')
        campaign_id = request.data.get('campaign_id')
        program_id = request.data.get('program_id')
        total_fee = request.data.get('total_fee')

        fee_structure = AdmissionDraftStructure.objects.filter(id=structure_id).first()
        if not fee_structure:
            return Response({'error': 'Fee structure not found'}, status=status.HTTP_404_NOT_FOUND)

        fee_structure.campaign_id = campaign_id
        fee_structure.program_id = program_id
        fee_structure.total_fee = total_fee
        fee_structure.save()

        return Response({'success': 'Admission Fee Structure updated successfully'}, status=status.HTTP_200_OK)
    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['DELETE'])
@jwt_authentication_required
def deleteAdmissionDraftStructure(request, fee_structure_id):
    if request.method == 'DELETE':
        fee_structure = AdmissionDraftStructure.objects.filter(id=fee_structure_id).first()
        if not fee_structure:
            return Response({'error': 'Fee structure not found'}, status=status.HTTP_404_NOT_FOUND)

        fee_structure.delete()
        return Response({'success': 'Admission Fee Structure deleted successfully'}, status=status.HTTP_200_OK)
    return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@jwt_authentication_required
def allow_campaign_applicant(request):
    try:
        user = request.user
        login_user_id = request.user_id

        campaign_id = request.data.get('campaign_id')
        user_id = request.data.get('user_id')

        if not campaign_id or not user_id:
            return Response({'error': 'campaign_id and user_id are required'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            applicant, created = CampaignApplicants.objects.get_or_create(
                campaign_id=campaign_id,
                user_id=user_id,
                defaults={
                    'is_allowed': 1,
                    'allowed_by': login_user_id
                }
            )

            if not created:
                applicant.is_allowed = 1
                applicant.allowed_by = login_user_id
                applicant.not_allowed_by = None  # reset if previously disallowed
                applicant.save()

        return Response({
            'success': 'Applicant allowed successfully',
            'id': applicant.id,
            'action': 'created' if created else 'updated'
        }, status=status.HTTP_200_OK)

    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# 2. Get by user_id
@api_view(['GET'])
@jwt_authentication_required
def get_campaign_applicants_by_user(request, user_id):
    applicants = CampaignApplicants.objects.filter(user_id=user_id).select_related('campaign')
    if not applicants.exists():
        return Response({'error': 'No applicants found for this user'}, status=status.HTTP_404_NOT_FOUND)

    data = []
    for a in applicants:
        allowed_by_name = None
        not_allowed_by_name = None

        if a.allowed_by:
            allowed_user = AuthUser.objects.filter(id=a.allowed_by).first()
            allowed_by_name = allowed_user.name if allowed_user else None

        if a.not_allowed_by:
            disallowed_user = AuthUser.objects.filter(id=a.not_allowed_by).first()
            not_allowed_by_name = disallowed_user.name if disallowed_user else None

        data.append({
            'id': a.id,
            'campaign_id': a.campaign_id,
            'campaign_name': a.campaign.name if a.campaign else None,
            'is_allowed': a.is_allowed,
            'allowed_by': allowed_by_name,
            'not_allowed_by': not_allowed_by_name,
            'createdAt': a.createdAt,
        })

    return Response(data, status=status.HTTP_200_OK)


# 3. Disallow Update
@api_view(['POST'])
@jwt_authentication_required
def disallow_campaign_applicant(request, applicant_id):
    try:
        user = request.user
        login_user_id = request.user_id

        applicant = CampaignApplicants.objects.filter(user_id=applicant_id).first()
        if not applicant:
            return Response({'error': 'Applicant not found'}, status=status.HTTP_404_NOT_FOUND)

        applicant.is_allowed = 0
        applicant.not_allowed_by = login_user_id
        applicant.save()

        return Response({'success': 'Applicant disallowed successfully'}, status=status.HTTP_200_OK)

    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
@jwt_authentication_required
def getCampaignApplicants(request, campaign_id):
    applicants = CampaignApplicants.objects.filter(campaign_id=campaign_id)
    if not applicants.exists():
        return Response({'error': 'No applicants found for this campaign'}, status=status.HTTP_404_NOT_FOUND)

    data = []
    for a in applicants:
        user = AuthUser.objects.filter(id=a.user_id).first()
        additional_info = Additional_User_information.objects.filter(user_id=a.user_id).first()
        data.append({
            'id': a.id,
            'user_id': a.user_id,
            'user_name': user.name if user else None,
            'cnic': additional_info.cnic if additional_info else None,
            'phone': additional_info.phone if additional_info else None,
            'is_allowed': a.is_allowed,
            'allowed_by': AuthUser.objects.filter(id=a.allowed_by).first().name if a.allowed_by else None,
            'createdAt': a.createdAt,
        })

    return Response(data, status=status.HTTP_200_OK)