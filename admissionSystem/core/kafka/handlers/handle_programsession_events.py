import json
import logging
from django.db import transaction
from microservices.degree.models import ProgramSession, ProgramGroup, Program
from microservices.batch.models import Batch

logger = logging.getLogger(__name__)


def program_session_creation_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))
        payload = data.get("payload", {})

        ref_id = payload.get("id")
        session_id = payload.get("session_id")
        program_id = payload.get("program_id")
        program_group_id = payload.get("program_group_id")

        program = Program.objects.filter(ref_id=program_id).first()
        if program:
            program_id = program.id
        else:
            logger.info("Program not found!")
            return
        
        session = Batch.objects.filter(ref_id=session_id).first()
        if session:
            session_id = session.id
        else:
            logger.info("Session not found!")
            return

        program_group = ProgramGroup.objects.filter(ref_id=program_group_id).first()
        if program_group:
            program_group_id = program_group.id
        else:
            logger.info("ProgramGroup not found!")
            return

        if not ref_id or not session_id or not program_id:
            logger.warning(f"Incomplete payload: {data}")
            return

        with transaction.atomic():

            ProgramSession.objects.update_or_create(
                program_session_reference_id=ref_id,
                defaults={
                    "session_id": session_id,
                    "program_id": program_id,
                    "program_group_id": program_group_id,
                }
            )

        logger.info(f"ProgramSession created/synced: {ref_id}")

    except Exception as e:
        logger.exception(f"Failed create handler: {e}")

def program_session_updation_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))
        payload = data.get("payload", {})

        ref_id = payload.get("id")

        if not ref_id:
            logger.warning(f"Incomplete payload: {data}")
            return

        with transaction.atomic():

            ps = ProgramSession.objects.filter(
                program_session_reference_id=ref_id
            ).first()

            if not ps:
                logger.warning(f"ProgramSession not found: {ref_id}")
                return

            ps.session_id = payload.get("session_id", ps.session_id)
            ps.program_id = payload.get("program_id", ps.program_id)
            ps.program_group_id = payload.get("program_group_id", ps.program_group_id)

            ps.save()

        logger.info(f"ProgramSession updated: {ref_id}")

    except Exception as e:
        logger.exception(f"Failed update handler: {e}")

def program_session_deletion_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))
        payload = data.get("payload", {})

        ref_id = payload.get("id")

        if not ref_id:
            logger.warning(f"Incomplete payload: {data}")
            return

        with transaction.atomic():

            ProgramSession.objects.filter(
                program_session_reference_id=ref_id
            ).delete()

        logger.info(f"ProgramSession deleted: {ref_id}")

    except Exception as e:
        logger.exception(f"Failed delete handler: {e}")