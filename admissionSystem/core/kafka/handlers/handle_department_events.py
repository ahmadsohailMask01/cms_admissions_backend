import json
import logging
from microservices.department.models import Department, Faculty

logger = logging.getLogger(__name__)


def department_creation_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))

        payload = data.get("payload", {})

        department_ref_id = payload.get("id")
        department_name = payload.get("name")
        department_code = payload.get("code")
        department_faculty_id = payload.get("faculty_id")

        faculty = Faculty.objects.filter(ref_id=department_faculty_id).first()
        if faculty:
            department_faculty_id = faculty.id
        else:
            logger.info("Faculty not found!")
            return

        if not department_ref_id or not department_name or not department_code or not department_faculty_id:
            logger.warning(f"Incomplete payload received: {data}")
            return
        
        department = Department.objects.create(name=department_name,code=department_code,ref_id=department_ref_id,faculty=faculty)

        logger.info(
            f"Department created: {department.ref_id}"
        )

    except Exception as e:
        logger.exception(f"Failed to handle department create event: {e}")

def department_updation_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))

        payload = data.get("payload", {})

        department_ref_id = payload.get("id")
        department_name = payload.get("name")
        department_code = payload.get("code")
        faculty_id = payload.get("faculty_id")

        if not department_ref_id or not faculty_id or not department_code or not department_name:
            logger.warning(f"Incomplete payload received: {data}")
            return
        
        faculty = Faculty.objects.filter(id=faculty_id).first()
        if not faculty:
            logger.info("Faculty not found!")
            return

        department = Department.objects.filter(
            ref_id=department_ref_id,
        ).first()

        reference_id = None

        if department:
            reference_id = department.ref_id
            department.name = department_name
            department.code = department_code
            department.faculty = faculty_id
            department.save()

        logger.info(
            f"Department updated: {reference_id}"
        )

    except Exception as e:
        logger.exception(f"Failed to handle department update event: {e}")

def department_deletion_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))

        payload = data.get("payload", {})

        department_ref_id = payload.get("id")

        if not department_ref_id:
            logger.warning(f"Incomplete payload received: {data}")
            return

        department = Department.objects.filter(
            ref_id=department_ref_id,
        ).first()

        if department:
            department.delete()
            logger.info(
                "Department deleted successfully"
            )

    except Exception as e:
        logger.exception(f"Failed to handle department delete event: {e}")