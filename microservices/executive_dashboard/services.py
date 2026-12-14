from datetime import datetime, time
from django.utils import timezone
from django.db.models import Count, Q

from microservices.campus.models import Campus
from microservices.campaign.models import Campaign
from microservices.application.models import Application_Form, Selected_Applicants
from microservices.degree.models import Program, Degree_Level
from microservices.fee_voucher.models import AdmissionFeeVoucher
from microservices.admission_voucher.models import Admission_Voucher


def parse_date_range(date_from_str=None, date_to_str=None, fiscal_year_str=None):
    """
    Parses date_from, date_to, or fiscal_year into timezone-aware datetime objects (start_dt, end_dt).
    Fiscal year format example: '2025-2026' -> 2025-07-01 to 2026-06-30
    """
    start_dt = None
    end_dt = None

    if fiscal_year_str and '-' in fiscal_year_str:
        try:
            parts = fiscal_year_str.split('-')
            start_year = int(parts[0].strip())
            end_year = int(parts[1].strip())
            start_dt = timezone.make_aware(datetime(start_year, 7, 1, 0, 0, 0))
            end_dt = timezone.make_aware(datetime(end_year, 6, 30, 23, 59, 59))
        except Exception:
            pass

    if not start_dt and date_from_str:
        try:
            d = datetime.strptime(date_from_str.strip(), "%Y-%m-%d").date()
            start_dt = timezone.make_aware(datetime.combine(d, time.min))
        except Exception:
            pass

    if not end_dt and date_to_str:
        try:
            d = datetime.strptime(date_to_str.strip(), "%Y-%m-%d").date()
            end_dt = timezone.make_aware(datetime.combine(d, time.max))
        except Exception:
            pass

    return start_dt, end_dt


def get_campus_filter_q(unit_id=None, center_id=None):
    target_id = unit_id or center_id
    if not target_id:
        return None
    try:
        target_int = int(target_id)
        return Q(id=target_int) | Q(ref_id=target_int)
    except ValueError:
        return Q(name__icontains=str(target_id))


def safe_float(val):
    if val is None:
        return 0.0
    try:
        clean_str = str(val).replace(',', '').strip()
        return float(clean_str)
    except (ValueError, TypeError):
        return 0.0


def calculate_metrics_for_campus(campus_ids=None, start_dt=None, end_dt=None):
    """
    Computes admission dashboard metrics for a list of campus IDs (or all if None).
    Note: In Admission System, selection & fee payment marks applicant as student.
    Enrollment/Semester management is handled separately in the Academics sub-module.
    """
    # 1. Base Querysets
    app_q = Q()
    voucher_q = Q()
    selected_q = Q()
    campaign_q = Q()
    admission_voucher_q = Q()

    if campus_ids is not None:
        app_q &= Q(campaign__campus_id__in=campus_ids) | Q(first_preference__departments__faculty__campus_id__in=campus_ids)
        voucher_q &= (
            Q(campaign__campus_id__in=campus_ids) |
            Q(selected_applicant__campus_id__in=campus_ids) |
            Q(application_form__campaign__campus_id__in=campus_ids)
        )
        selected_q &= Q(campus_id__in=campus_ids) | Q(campaign__campus_id__in=campus_ids)
        campaign_q &= Q(campus_id__in=campus_ids)
        admission_voucher_q &= Q(campaign__campus_id__in=campus_ids)

    if start_dt:
        app_q &= Q(createdAt__gte=start_dt)
        voucher_q &= Q(createdAt__gte=start_dt)
        selected_q &= Q(createdAt__gte=start_dt)
        admission_voucher_q &= Q(createdAt__gte=start_dt)
    if end_dt:
        app_q &= Q(createdAt__lte=end_dt)
        voucher_q &= Q(createdAt__lte=end_dt)
        selected_q &= Q(createdAt__lte=end_dt)
        admission_voucher_q &= Q(createdAt__lte=end_dt)

    applications_qs = Application_Form.objects.filter(app_q).distinct()
    selected_qs = Selected_Applicants.objects.filter(selected_q).distinct()
    fee_vouchers_qs = AdmissionFeeVoucher.objects.filter(voucher_q).distinct()
    campaigns_qs = Campaign.objects.filter(campaign_q).distinct()
    admission_vouchers_qs = Admission_Voucher.objects.filter(admission_voucher_q).distinct()

    # 2. Application Counts
    total_applications = applications_qs.count()
    completed_applications = applications_qs.filter(is_completed=1).count()
    draft_applications = total_applications - completed_applications
    verified_applications = applications_qs.filter(is_verified=1).count()
    
    # Selected Applicants in Admissions
    selected_applicants_count = selected_qs.count() if selected_qs.exists() else applications_qs.filter(is_selected=1).count()

    # In Admissions: Selected applicant who has paid admission fee is marked as student
    admitted_marked_as_student = selected_qs.filter(Q(is_paid=True) | Q(is_added=True)).count()
    if admitted_marked_as_student == 0 and fee_vouchers_qs.filter(is_paid=1).exists():
        admitted_marked_as_student = fee_vouchers_qs.filter(is_paid=1).values('selected_applicant_id').distinct().count()

    total_active_campaigns = campaigns_qs.filter(is_admission_open=1).count() if campaigns_qs.exists() else campaigns_qs.count()

    # 3. Financial Totals (PKR)
    paid_fee_vouchers = fee_vouchers_qs.filter(is_paid=1, is_cancel=False)
    unpaid_fee_vouchers = fee_vouchers_qs.filter(is_paid=0, is_cancel=False)

    fee_collected = sum(safe_float(v.amount) for v in paid_fee_vouchers.only('amount'))
    fee_pending = sum(safe_float(v.amount) for v in unpaid_fee_vouchers.only('amount'))

    # Admission prospectus / application vouchers
    prospectus_voucher_revenue = sum(safe_float(v.price) for v in admission_vouchers_qs.only('price'))
    total_revenue_collected = round(fee_collected + prospectus_voucher_revenue, 2)
    total_revenue_pending = round(fee_pending, 2)

    # 4. Rates & Percentages
    completion_rate = round((completed_applications / total_applications * 100), 2) if total_applications > 0 else 0.0
    total_expected_revenue = total_revenue_collected + total_revenue_pending
    fee_realization_rate = round((total_revenue_collected / total_expected_revenue * 100), 2) if total_expected_revenue > 0 else 0.0

    # 5. Demographics
    male_count = applications_qs.filter(gender__iexact='male').count()
    female_count = applications_qs.filter(gender__iexact='female').count()
    other_gender_count = max(0, total_applications - (male_count + female_count))

    # Top provinces
    province_counts = (
        applications_qs.exclude(p_province__isnull=True)
        .exclude(p_province__exact='')
        .values('p_province')
        .annotate(count=Count('id'))
        .order_by('-count')[:6]
    )
    demographics_by_province = [
        {"province": item['p_province'], "count": item['count']}
        for item in province_counts
    ]

    # 6. Applications by Degree Level
    degree_level_data = []
    degree_levels = Degree_Level.objects.all()
    for dl in degree_levels:
        count = applications_qs.filter(first_preference__degree_level=dl).count()
        if count > 0:
            degree_level_data.append({
                "degree_level": dl.name or f"Level {dl.id}",
                "count": count
            })

    # 7. Top Programs in Admission System
    top_programs_qs = (
        applications_qs.exclude(first_preference__isnull=True)
        .values('first_preference_id', 'first_preference__name')
        .annotate(applications_count=Count('id'))
        .order_by('-applications_count')[:5]
    )
    top_programs = [
        {
            "program_id": item['first_preference_id'],
            "program_name": item['first_preference__name'] or "Unknown Program",
            "applications_count": item['applications_count']
        }
        for item in top_programs_qs
    ]

    # Active programs count
    if campus_ids is not None:
        total_active_programs = Program.objects.filter(departments__faculty__campus_id__in=campus_ids).distinct().count()
    else:
        total_active_programs = Program.objects.count()

    # 8. Monthly Trends (Last 6-12 months)
    monthly_trend_map = {}
    recent_apps = applications_qs.order_by('createdAt')
    for app in recent_apps:
        if app.createdAt:
            m_key = app.createdAt.strftime("%Y-%m")
            if m_key not in monthly_trend_map:
                monthly_trend_map[m_key] = {"month": m_key, "applications": 0, "completed": 0}
            monthly_trend_map[m_key]["applications"] += 1
            if app.is_completed == 1:
                monthly_trend_map[m_key]["completed"] += 1

    monthly_trend = list(monthly_trend_map.values())[-6:] if monthly_trend_map else []

    # 9. Key Metrics Cards for Executive Dashboard (Section 5.8 format)
    key_metrics = [
        {"label": "Total Applications", "value": total_applications, "unit": "applications"},
        {"label": "Selected Applicants", "value": selected_applicants_count, "unit": "applicants"},
        {"label": "Admitted Applicants (Marked as Student)", "value": admitted_marked_as_student, "unit": "applicants"},
        {"label": "Application Completion Rate", "value": completion_rate, "unit": "%"},
        {"label": "Admission Fee Collected", "value": total_revenue_collected, "unit": "PKR"},
        {"label": "Admission Fee Pending", "value": total_revenue_pending, "unit": "PKR"}
    ]

    return {
        "total_applications": total_applications,
        "completed_applications": completed_applications,
        "draft_applications": draft_applications,
        "verified_applications": verified_applications,
        "selected_applicants": selected_applicants_count,
        "admitted_marked_as_student": admitted_marked_as_student,
        "total_active_programs": total_active_programs,
        "total_active_campaigns": total_active_campaigns,
        "total_fee_collected": total_revenue_collected,
        "total_fee_pending": total_revenue_pending,
        "completion_percentage": completion_rate,
        "fee_realization_percentage": fee_realization_rate,
        "gender_breakdown": {
            "male": male_count,
            "female": female_count,
            "other": other_gender_count
        },
        "demographics_by_province": demographics_by_province,
        "applications_by_degree_level": degree_level_data,
        "top_programs": top_programs,
        "key_metrics": key_metrics,
        "monthly_trend": monthly_trend
    }


def get_admissions_dashboard_summary(unit_id=None, center_id=None, date_from=None, date_to=None, fiscal_year=None):
    """
    Returns high-level summary for the Admission System sub-module.
    If unit_id/center_id provided, filters to that unit.
    """
    start_dt, end_dt = parse_date_range(date_from, date_to, fiscal_year)

    campus_ids = None
    target_unit = None

    if unit_id or center_id:
        filter_q = get_campus_filter_q(unit_id, center_id)
        matching_campuses = Campus.objects.filter(filter_q)
        if matching_campuses.exists():
            campus_ids = list(matching_campuses.values_list('id', flat=True))
            target_unit = matching_campuses.first()
        else:
            try:
                raw_id = int(unit_id or center_id)
                campus_ids = [raw_id]
            except ValueError:
                campus_ids = []

    metrics = calculate_metrics_for_campus(campus_ids=campus_ids, start_dt=start_dt, end_dt=end_dt)

    response_data = {
        "module_name": "Admission System (LMS Admissions Sub-Module)",
        "total_records": metrics["total_applications"],
        "active_records": metrics["draft_applications"],
        "completed_records": metrics["completed_applications"],
        "pending_records": metrics["draft_applications"] + (metrics["total_applications"] - metrics["verified_applications"]),
        **metrics
    }

    if target_unit:
        response_data["unit_info"] = {
            "unit_id": target_unit.id,
            "unit_name": target_unit.name,
            "unit_code": getattr(target_unit, 'ref_id', None) or f"CAMP-{target_unit.id}",
            "unit_type": getattr(target_unit, 'type', 'Center/Institute')
        }

    return response_data


def get_admissions_dashboard_unit_wise(date_from=None, date_to=None, fiscal_year=None):
    """
    Returns overall summary along with breakdown per unit/campus.
    """
    start_dt, end_dt = parse_date_range(date_from, date_to, fiscal_year)

    # 1. Overall summary
    overall_summary = get_admissions_dashboard_summary(
        date_from=date_from,
        date_to=date_to,
        fiscal_year=fiscal_year
    )

    # 2. Unit-wise breakdown
    campuses = Campus.objects.all().order_by('id')
    unit_wise_list = []

    for campus in campuses:
        campus_metrics = calculate_metrics_for_campus(
            campus_ids=[campus.id],
            start_dt=start_dt,
            end_dt=end_dt
        )

        unit_wise_list.append({
            "unit_id": campus.id,
            "unit_name": campus.name,
            "unit_code": getattr(campus, 'ref_id', None) or f"CAMP-{campus.id}",
            "unit_type": getattr(campus, 'type', 'Center/Institute'),
            **campus_metrics
        })

    return {
        "summary": overall_summary,
        "unit_wise": unit_wise_list
    }
