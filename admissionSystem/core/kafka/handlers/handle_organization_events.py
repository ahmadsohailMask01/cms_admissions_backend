import json
import logging
from microservices.authentication.models import Organization

logger = logging.getLogger(__name__)


def organization_creation_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))

        payload = data.get("payload", {})

        organization_acad_ref_id = payload.get("id")
        organization_name = payload.get("name")

        if not organization_acad_ref_id or not organization_name:
            logger.warning(f"Incomplete payload received: {data}")
            return

        organization = Organization.objects.create(
            ref_id=organization_acad_ref_id,
            name=organization_name,
        )

        logger.info(
            f"Organization created: {organization.ref_id}"
        )

    except Exception as e:
        logger.exception(f"Failed to handle organization create event: {e}")

def organization_updation_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))

        payload = data.get("payload", {})

        organization_acad_ref_id = payload.get("id")
        organization_name = payload.get("name")

        if not organization_acad_ref_id or not organization_name:
            logger.warning(f"Incomplete payload received: {data}")
            return

        organization = Organization.objects.filter(
            ref_id=organization_acad_ref_id,
        ).first()
        reference_id = None
        if organization:
            reference_id = organization.ref_id
            organization.name = organization_name
            organization.save()

        logger.info(
            f"Organization updated: {reference_id}"
        )

    except Exception as e:
        logger.exception(f"Failed to handle organization update event: {e}")

def organization_delete_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))

        payload = data.get("payload", {})

        organization_acad_ref_id = payload.get("id")

        if not organization_acad_ref_id:
            logger.warning(f"Incomplete payload received: {data}")
            return

        organization = Organization.objects.filter(
            ref_id=organization_acad_ref_id,
        ).first()

        if organization:
            organization.delete()

        logger.info(
            "Organization deleted successfully"
        )

    except Exception as e:
        logger.exception(f"Failed to handle organization delete event: {e}")