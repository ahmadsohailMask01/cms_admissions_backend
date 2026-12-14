import json
import logging
from microservices.campus.models import Campus
from microservices.authentication.models import Organization

logger = logging.getLogger(__name__)


def campus_creation_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))

        payload = data.get("payload", {})

        campus_ref_id = payload.get("id")
        campus_name = payload.get("name")
        organization_id = payload.get("organization_id")

        organization = Organization.objects.filter(ref_id=organization_id).first()
        if organization:
            organization_id = organization.id

        if not campus_ref_id or not campus_name or not organization_id:
            logger.warning(f"Incomplete payload received: {data}")
            return

        campus = Campus.objects.create(name=campus_name,organization_id=organization_id,ref_id=campus_ref_id)

        logger.info(
            f"Campus created: {campus.ref_id}"
        )

    except Exception as e:
        logger.exception(f"Failed to handle campus create event: {e}")

def campus_updation_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))

        payload = data.get("payload", {})

        campus_ref_id = payload.get("id")
        campus_name = payload.get("name")
        organization_id = payload.get("organization_id")

        if not campus_ref_id or not organization_id or not campus_name:
            logger.warning(f"Incomplete payload received: {data}")
            return

        campus = Campus.objects.filter(
            ref_id=campus_ref_id,
        ).first()

        reference_id = None

        if campus:
            reference_id = campus.ref_id
            campus.name = campus_name
            campus.organization_id = organization_id
            campus.save()

        logger.info(
            f"Campus updated: {reference_id}"
        )

    except Exception as e:
        logger.exception(f"Failed to handle campus update event: {e}")

def campus_deletion_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))

        payload = data.get("payload", {})

        campus_ref_id = payload.get("id")

        if not campus_ref_id:
            logger.warning(f"Incomplete payload received: {data}")
            return

        campus = Campus.objects.filter(
            ref_id=campus_ref_id,
        ).first()

        if campus:
            campus.delete()

        logger.info(
            "Campus deleted successfully"
        )

    except Exception as e:
        logger.exception(f"Failed to handle campus delete event: {e}")