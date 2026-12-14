import json
import logging
from microservices.faculty.models import FacultyMemberProgram

logger = logging.getLogger(__name__)

def facultymemberprogram_creation_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))
        payload = data.get("payload", {})

        ref_id = payload.get("id")
        if not ref_id:
            logger.warning(f"Incomplete payload received: {data}")
            return

        FacultyMemberProgram.objects.update_or_create(
            ref_id=ref_id,
            defaults={
                "faculty_member_id": payload.get("faculty_member_id"),
                "program_id": payload.get("program_id"),
                "created_by": payload.get("created_by"),
                "updated_by": payload.get("updated_by"),
                "deleted_by": payload.get("deleted_by"),
            }
        )

        logger.info(f"FacultyMemberProgram created/updated with ref_id: {ref_id}")

    except Exception as e:
        logger.exception(f"Failed to handle FacultyMemberProgram create event: {e}")

def facultymemberprogram_updation_handler(msg):
    facultymemberprogram_creation_handler(msg)

def facultymemberprogram_deletion_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))
        payload = data.get("payload", {})

        ref_id = payload.get("id")
        if not ref_id:
            logger.warning(f"Incomplete payload received: {data}")
            return

        FacultyMemberProgram.objects.filter(ref_id=ref_id).delete()
        logger.info(f"FacultyMemberProgram deleted with ref_id: {ref_id}")

    except Exception as e:
        logger.exception(f"Failed to handle FacultyMemberProgram delete event: {e}")
