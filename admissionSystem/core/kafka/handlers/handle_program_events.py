import json
import logging
from django.db import transaction
from microservices.degree.models import Program, Program_Versions, ProgramGroup, ProgramSession, ProgramDepartments
from microservices.department.models import Department

logger = logging.getLogger(__name__)


def program_creation_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))
        payload = data.get("payload", {})

        program_ref_id = payload.get("id")
        program_versions = payload.get("programVersions", [])
        department_programs = payload.get("departmentPrograms", [])

        if not program_ref_id or not program_versions or not department_programs:
            logger.warning(f"Incomplete payload received: {data}")
            return

        program_version_data = program_versions[0]

        level_map = {
            "Undergraduate": "Undergraduate (BS Programs)",
            "Graduate": "Graduate (MS, M-Phil Programs)",
            "Doctorate": "Doctorate (PhD Programs)",
        }

        type_map = {
            "semester": "NORMAL",
            "annual": "ANNUAL",
        }

        with transaction.atomic():

            # =========================
            # 1. PROGRAM (IDEMPOTENT)
            # =========================
            program, _ = Program.objects.update_or_create(
                ref_id=program_ref_id,
                defaults={
                    "name": program_version_data.get("name"),
                }
            )

            # =========================
            # 2. PROGRAM VERSION
            # =========================
            Program_Versions.objects.update_or_create(
                code=program_version_data.get("code"),
                defaults={
                    "program": program,
                    "name": program_version_data.get("name"),
                    "duration": program_version_data.get("duration"),
                    "duration_type": program_version_data.get("duration_type"),
                    "description": program_version_data.get("change_summary"),
                    "degree_abbreviation": program_version_data.get("abbriviation"),
                    "credit_hours": program_version_data.get("credit_hours"),
                    "status": program_version_data.get("is_active", True),
                    "program_level": level_map.get(
                        program_version_data.get("level"),
                        Program_Versions.UNDERGRADUATE
                    ),
                    "type": type_map.get(
                        program_version_data.get("type"),
                        Program_Versions.NORMAL
                    ),
                    "scope": program_version_data.get("scope"),
                    "effective_from": program_version_data.get("effective_from"),
                    "effective_till": program_version_data.get("effective_till"),
                }
            )

            # =========================
            # 3. DEPARTMENT SYNC (FULL)
            # =========================
            incoming_dept_ref_ids = [
                dept.get("department_id")
                for dept in department_programs
                if dept.get("department_id")
            ]
            
            department_instances = Department.objects.filter(ref_id__in=incoming_dept_ref_ids)
            program.departments.set(department_instances)

        logger.info(f"Program synced successfully: {program_ref_id}")

    except Exception as e:
        logger.exception(f"Failed to handle program create event: {e}")

def program_updation_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))
        payload = data.get("payload", {})

        program_ref_id = payload.get("id")
        program_versions = payload.get("programVersions", [])
        department_programs = payload.get("departmentPrograms", [])

        if not program_ref_id or not program_versions:
            logger.warning(f"Incomplete payload received: {data}")
            return

        program_version_data = program_versions[0]

        level_map = {
            "Undergraduate": "Undergraduate (BS Programs)",
            "Graduate": "Graduate (MS, M-Phil Programs)",
            "Doctorate": "Doctorate (PhD Programs)",
        }

        type_map = {
            "semester": "NORMAL",
            "annual": "ANNUAL",
        }

        with transaction.atomic():

            # =========================
            # 1. UPDATE PROGRAM
            # =========================
            program = Program.objects.filter(ref_id=program_ref_id).first()
            if not program:
                logger.warning(f"Program not found: {program_ref_id}")
                return

            program.name = program_version_data.get("name")
            program.save()

            # =========================
            # 2. UPSERT VERSION
            # =========================
            Program_Versions.objects.update_or_create(
                code=program_version_data.get("code"),
                defaults={
                    "program": program,
                    "name": program_version_data.get("name"),
                    "duration": program_version_data.get("duration"),
                    "duration_type": program_version_data.get("duration_type"),
                    "description": program_version_data.get("change_summary"),
                    "degree_abbreviation": program_version_data.get("abbriviation"),
                    "credit_hours": program_version_data.get("credit_hours"),
                    "status": program_version_data.get("is_active", True),
                    "program_level": level_map.get(
                        program_version_data.get("level"),
                        Program_Versions.UNDERGRADUATE
                    ),
                    "type": type_map.get(
                        program_version_data.get("type"),
                        Program_Versions.NORMAL
                    ),
                    "scope": program_version_data.get("scope"),
                    "effective_from": program_version_data.get("effective_from"),
                    "effective_till": program_version_data.get("effective_till"),
                }
            )

            # =========================
            # 3. SYNC DEPARTMENTS
            # =========================
            incoming_dept_ref_ids = [
                d.get("department_id")
                for d in department_programs
                if d.get("department_id")
            ]
            
            department_instances = Department.objects.filter(ref_id__in=incoming_dept_ref_ids)
            program.departments.set(department_instances)

        logger.info(f"Program updated successfully: {program_ref_id}")

    except Exception as e:
        logger.exception(f"Failed to handle program update event: {e}")

def program_deletion_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))
        payload = data.get("payload", {})

        program_ref_id = payload.get("id")

        if not program_ref_id:
            logger.warning(f"Incomplete payload received: {data}")
            return

        with transaction.atomic():

            program = Program.objects.filter(ref_id=program_ref_id).first()

            if not program:
                logger.warning(f"Program not found: {program_ref_id}")
                return

            # =========================
            # 1. DELETE DEPENDENCIES
            # =========================
            Program_Versions.objects.filter(program=program).delete()

            ProgramDepartments.objects.filter(
                program=program
            ).delete()

            # =========================
            # 2. DELETE PROGRAM
            # =========================
            program.delete()

        logger.info(f"Program deleted successfully: {program_ref_id}")

    except Exception as e:
        logger.exception(f"Failed to handle program delete event: {e}")