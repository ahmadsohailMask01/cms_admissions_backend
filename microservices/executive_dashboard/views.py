import logging
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from django.http import JsonResponse
from rest_framework import status

from .services import (
    get_admissions_dashboard_summary,
    get_admissions_dashboard_unit_wise
)

logger = logging.getLogger(__name__)


def build_success_response(data, message="Data fetched successfully", status_code=200):
    return JsonResponse({
        "success": True,
        "statusCode": status_code,
        "message": message,
        "data": data
    }, status=status_code)


def build_error_response(message="An error occurred", status_code=500, data=None):
    return JsonResponse({
        "success": False,
        "statusCode": status_code,
        "message": str(message),
        "data": data
    }, status=status_code)


@api_view(['GET'])
@permission_classes([AllowAny])
def admissions_summary_view(request):
    """
    GET /api/dashboard/admissions/summary
    Query Params:
      - unit_id: Optional integer/string (e.g., 1, 2)
      - center_id: Optional integer/string
      - date_from: Optional string (YYYY-MM-DD)
      - date_to: Optional string (YYYY-MM-DD)
      - fiscal_year: Optional string (e.g., '2025-2026')
    """
    try:
        unit_id = request.GET.get('unit_id', '').strip() or None
        center_id = request.GET.get('center_id', '').strip() or None
        date_from = request.GET.get('date_from', '').strip() or None
        date_to = request.GET.get('date_to', '').strip() or None
        fiscal_year = request.GET.get('fiscal_year', '').strip() or None

        data = get_admissions_dashboard_summary(
            unit_id=unit_id,
            center_id=center_id,
            date_from=date_from,
            date_to=date_to,
            fiscal_year=fiscal_year
        )
        return build_success_response(
            data=data,
            message="Admissions dashboard summary fetched successfully"
        )
    except Exception as e:
        logger.exception("Error fetching admissions dashboard summary: %s", str(e))
        return build_error_response(
            message=f"Failed to fetch admissions summary: {str(e)}",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([AllowAny])
def admissions_unit_wise_view(request):
    """
    GET /api/dashboard/admissions/summary/unit-wise
    Query Params:
      - date_from: Optional string (YYYY-MM-DD)
      - date_to: Optional string (YYYY-MM-DD)
      - fiscal_year: Optional string (e.g., '2025-2026')
    """
    try:
        date_from = request.GET.get('date_from', '').strip() or None
        date_to = request.GET.get('date_to', '').strip() or None
        fiscal_year = request.GET.get('fiscal_year', '').strip() or None

        data = get_admissions_dashboard_unit_wise(
            date_from=date_from,
            date_to=date_to,
            fiscal_year=fiscal_year
        )
        return build_success_response(
            data=data,
            message="Unit-wise admissions dashboard data fetched successfully"
        )
    except Exception as e:
        logger.exception("Error fetching unit-wise admissions dashboard data: %s", str(e))
        return build_error_response(
            message=f"Failed to fetch unit-wise admissions data: {str(e)}",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([AllowAny])
def organization_summary_view(request):
    """
    GET /api/dashboard/organization/summary
    Consolidated format containing admissions summary block.
    """
    try:
        unit_id = request.GET.get('unit_id', '').strip() or None
        center_id = request.GET.get('center_id', '').strip() or None
        date_from = request.GET.get('date_from', '').strip() or None
        date_to = request.GET.get('date_to', '').strip() or None
        fiscal_year = request.GET.get('fiscal_year', '').strip() or None

        ams_data = get_admissions_dashboard_summary(
            unit_id=unit_id,
            center_id=center_id,
            date_from=date_from,
            date_to=date_to,
            fiscal_year=fiscal_year
        )

        response_data = {
            "admissions": {
                "total_applications": ams_data.get("total_applications", 0),
                "completed_applications": ams_data.get("completed_applications", 0),
                "selected_applicants": ams_data.get("selected_applicants", 0),
                "admitted_marked_as_student": ams_data.get("admitted_marked_as_student", 0),
                "total_fee_collected": ams_data.get("total_fee_collected", 0.0),
                "total_fee_pending": ams_data.get("total_fee_pending", 0.0),
                "completion_percentage": ams_data.get("completion_percentage", 0.0)
            }
        }

        return build_success_response(
            data=response_data,
            message="Organization dashboard summary fetched successfully"
        )
    except Exception as e:
        logger.exception("Error fetching organization dashboard summary: %s", str(e))
        return build_error_response(
            message=f"Failed to fetch organization summary: {str(e)}",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
