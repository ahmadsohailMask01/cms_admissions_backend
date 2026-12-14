import json
import logging
from microservices.department.models import Faculty
from microservices.campus.models import Campus

logger = logging.getLogger(__name__)


def faculty_creation_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))

        payload = data.get("payload", {})

        faculty_ref_id = payload.get("id")
        faculty_name = payload.get("name")
        faculty_campus_id = payload.get("campus_id")

        campus = Campus.objects.filter(ref_id=faculty_campus_id).first()
        if campus:
            faculty_campus_id = campus.id

        if not faculty_ref_id or not faculty_campus_id or not faculty_name:
            logger.warning(f"Incomplete payload received: {data}")
            return
        
        campus = Campus.objects.filter(id=faculty_campus_id).first()
        if not campus:
            logger.info("Campus not found!")
            return
        
        faculty = Faculty.objects.create(name=faculty_name,ref_id=faculty_ref_id,campus=campus)

        logger.info(
            f"Faculty created: {faculty.ref_id}"
        )

    except Exception as e:
        logger.exception(f"Failed to handle faculty create event: {e}")

def faculty_updation_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))

        payload = data.get("payload", {})

        faculty_ref_id = payload.get("id")
        faculty_name = payload.get("name")
        campus_id = payload.get("campus_id")

        if not faculty_ref_id or not faculty_name or not campus_id:
            logger.warning(f"Incomplete payload received: {data}")
            return
        
        campus = Campus.objects.filter(id=campus_id).first()
        if not campus:
            logger.info("Campus not found!")
            return

        faculty = Faculty.objects.filter(
            ref_id=faculty_ref_id,
        ).first()

        reference_id = None

        if faculty:
            reference_id = faculty.ref_id
            faculty.name = faculty_name
            faculty.campus = campus_id
            faculty.save()

        logger.info(
            f"Faculty updated: {reference_id}"
        )

    except Exception as e:
        logger.exception(f"Failed to handle faculty update event: {e}")

def faculty_deletion_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))

        payload = data.get("payload", {})

        faculty_ref_id = payload.get("id")

        if not faculty_ref_id:
            logger.warning(f"Incomplete payload received: {data}")
            return

        faculty = Faculty.objects.filter(
            ref_id=faculty_ref_id
        ).first()

        if faculty:
            faculty.delete()

        logger.info(
            "Faculty deleted successfully"
        )

    except Exception as e:
        logger.exception(f"Failed to handle faculty delete event: {e}")