import json
import logging

from microservices.authentication.models import Additional_User_information

logger = logging.getLogger(__name__)


def handle_user_created(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))
        logger.info(f"User created event received: {data}")

        user_id = data.get("payload").get("id")
        phone = data.get("payload").get("phone")
        campus_id = data.get("payload").get("campus_id")
        role = data.get("payload").get("role")
        is_active_user = data.get("payload").get("is_active")

        if not user_id:
            logger.warning("User ID missing in event")
            return

        # Avoid duplicate records
        existing = Additional_User_information.objects.filter(user=user_id).first()
        if existing:
            logger.info(f"Additional info already exists for user {user_id}")
            return

        Additional_User_information.objects.create(
            user=user_id,
            organization_id=1,
            phone=phone,
            status=is_active_user,
            campus_id=campus_id,
            role=role,
        )

        logger.info(f"Additional_User_information created for user {user_id}")

    except Exception as e:
        logger.exception(f"Failed to handle user_created event: {e}")

def handle_user_updated(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))
        logger.info(f"User updated event received: {data}")

        user_id = data.get("payload").get("id")
        phone = data.get("payload").get("phone")
        is_active_user = data.get("payload").get("is_active")

        if not user_id:
            logger.warning("User ID missing in event")
            return

        # Avoid duplicate records
        existing = Additional_User_information.objects.filter(user=user_id).first()
        if existing:
            existing.user = user_id
            existing.phone = phone
            existing.status = is_active_user
            existing.campus_id = data.get("payload").get("campus_id")
            existing.role = data.get("payload").get("role")
            existing.save()
            logger.info(f"Record updated for user {user_id}")
            return

        Additional_User_information.objects.create(
            user=user_id,
            organization_id=1,
            phone=phone,
            status=is_active_user,
            campus_id=data.get("payload").get("campus_id"),
            role=data.get("payload").get("role"),
        )

        logger.info(f"Additional_User_information created for user {user_id}")

    except Exception as e:
        logger.exception(f"Failed to handle user_updated event: {e}")

def handle_user_deleted(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))
        logger.info(f"User deleted event received: {data}")

        user_id = data.get("payload").get("id")

        if not user_id:
            logger.warning("User ID missing in event")
            return

        # Avoid duplicate records
        Additional_User_information.objects.filter(user=user_id).delete()

        logger.info(f"Additional_User_information deleted for user {user_id}")

    except Exception as e:
        logger.exception(f"Failed to handle user_deleted event: {e}")