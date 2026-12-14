import json
import logging

from microservices.authentication.models import Additional_User_information

logger = logging.getLogger(__name__)


def handle_user_role_assigned(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))
        logger.info(f"User Role Assignment event received: {data}")

        user_id = data.get("payload").get("user_id")
        role_name = data.get("payload").get("role_name")
        role_id = data.get("payload").get("role_id")
        user_email = data.get("payload").get("user_email")
        user_name = data.get("payload").get("user_name")

        if not user_id:
            logger.warning("User ID missing in event")
            return

        # Avoid duplicate records
        existing = Additional_User_information.objects.filter(user=user_id).first()
        if existing:
            existing.role = role_name
            existing.save()
        else:
            Additional_User_information.objects.create(
                user=user_id,
                role=role_name,
                organization_id=1,
            )

        logger.info(f"Role assignment completed for user {user_id}")

    except Exception as e:
        logger.exception(f"Failed to handle user_created event: {e}")