import json
import logging
from microservices.faculty.models import FacultyMember

logger = logging.getLogger(__name__)

def facultymember_creation_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))
        payload = data.get("payload", {})

        ref_id = payload.get("id")
        faculty_member_data = payload.get("facultyMember")
        if not isinstance(faculty_member_data, dict):
            faculty_member_data = payload

        if not ref_id:
            ref_id = faculty_member_data.get("id")

        if not ref_id:
            logger.warning(f"Incomplete payload received: {data}")
            return

        FacultyMember.objects.update_or_create(
            ref_id=ref_id,
            defaults={
                "user_id": faculty_member_data.get("user_id"),
                "campus_id": faculty_member_data.get("campus_id"),
                "faculty_id": faculty_member_data.get("faculty_id"),
                "department_id": faculty_member_data.get("department_id"),
                "role_id": faculty_member_data.get("role_id"),
                "is_visiting_faculty": faculty_member_data.get("is_visiting_faculty"),
                "is_instructor": faculty_member_data.get("is_instructor"),
                "created_by": payload.get("created_by") or faculty_member_data.get("created_by"),
                "updated_by": payload.get("updated_by") or faculty_member_data.get("updated_by"),
                "deleted_by": payload.get("deleted_by") or faculty_member_data.get("deleted_by"),
            }
        )

        logger.info(f"FacultyMember created/updated with ref_id: {ref_id}")

    except Exception as e:
        logger.exception(f"Failed to handle FacultyMember create event: {e}")

def facultymember_updation_handler(msg):
    # Same as creation for now, update_or_create handles both
    facultymember_creation_handler(msg)

def facultymember_deletion_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))
        payload = data.get("payload", {})

        ref_id = payload.get("id")
        if not ref_id:
            faculty_member_data = payload.get("facultyMember")
            if isinstance(faculty_member_data, dict):
                ref_id = faculty_member_data.get("id")

        if not ref_id:
            logger.warning(f"Incomplete payload received: {data}")
            return

        FacultyMember.objects.filter(ref_id=ref_id).delete()
        logger.info(f"FacultyMember deleted with ref_id: {ref_id}")

    except Exception as e:
        logger.exception(f"Failed to handle FacultyMember delete event: {e}")
