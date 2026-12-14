import json
import logging
from django.db import transaction
from microservices.batch.models import Batch, SessionCategories
from microservices.campus.models import Campus

logger = logging.getLogger(__name__)


def session_creation_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))
        payload = data.get("payload", {})

        session_ref_id = payload.get("id")
        campus_ref_id = payload.get("campus_id")
        category_ref_id = payload.get("session_category_id")

        if not session_ref_id:
            logger.warning(f"Incomplete payload: {data}")
            return

        campus = Campus.objects.filter(ref_id=campus_ref_id).first()
        category = SessionCategories.objects.filter(ref_id=category_ref_id).first()

        with transaction.atomic():

            Batch.objects.update_or_create(
                ref_id=session_ref_id,
                defaults={
                    "name": payload.get("name"),
                    "year": str(payload.get("year")) if payload.get("year") else None,
                    "type": payload.get("type"),
                    "code": payload.get("code"),
                    "campus_id": campus.id if campus else None,
                    "session_category_id": category.id if category else None,
                    "is_active": payload.get("is_active", False)
                }
            )

        logger.info(f"Batch created: {session_ref_id}")

    except Exception as e:
        logger.exception(f"Failed to handle batch create event: {e}")

def session_updation_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))
        payload = data.get("payload", {})

        session_ref_id = payload.get("id")
        campus_ref_id = payload.get("campus_id")
        category_ref_id = payload.get("session_category_id")

        if not session_ref_id:
            logger.warning(f"Incomplete payload: {data}")
            return

        campus = Campus.objects.filter(ref_id=campus_ref_id).first()
        category = SessionCategories.objects.filter(ref_id=category_ref_id).first()

        with transaction.atomic():

            batch = Batch.objects.filter(ref_id=session_ref_id).first()

            if not batch:
                logger.warning(f"Batch not found: {session_ref_id}")
                return

            batch.name = payload.get("name", batch.name)
            batch.year = str(payload.get("year", batch.year))
            batch.type = payload.get("type", batch.type)
            batch.code = payload.get("code", batch.code)
            batch.campus_id = campus.id if campus else batch.campus_id
            batch.session_category_id = category.id if category else batch.session_category_id
            batch.is_active = payload.get("is_active", batch.is_active)

            batch.save()

        logger.info(f"Batch updated: {session_ref_id}")

    except Exception as e:
        logger.exception(f"Failed to handle batch update event: {e}")

def session_deletion_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))
        payload = data.get("payload", {})

        session_ref_id = payload.get("id")

        if not session_ref_id:
            logger.warning(f"Incomplete payload: {data}")
            return

        with transaction.atomic():

            batch = Batch.objects.filter(ref_id=session_ref_id).first()

            if not batch:
                logger.warning(f"Batch not found: {session_ref_id}")
                return

            batch.delete()

        logger.info(f"Batch deleted: {session_ref_id}")

    except Exception as e:
        logger.exception(f"Failed to handle batch delete event: {e}")


def session_category_creation_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))
        payload = data.get("payload", {})

        category_ref_id = payload.get("id")

        if not category_ref_id:
            logger.warning(f"Incomplete payload: {data}")
            return

        with transaction.atomic():
            SessionCategories.objects.update_or_create(
                ref_id=category_ref_id,
                defaults={
                    "name": payload.get("name"),
                    "code": payload.get("code"),
                    "description": payload.get("description"),
                    "is_active": payload.get("is_active", False)
                }
            )

        logger.info(f"Session Category created: {category_ref_id}")

    except Exception as e:
        logger.exception(f"Failed to handle session category create event: {e}")

def session_category_updation_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))
        payload = data.get("payload", {})

        category_ref_id = payload.get("id")

        if not category_ref_id:
            logger.warning(f"Incomplete payload: {data}")
            return

        with transaction.atomic():
            category = SessionCategories.objects.filter(ref_id=category_ref_id).first()
            if not category:
                logger.warning(f"Session Category not found: {category_ref_id}")
                return

            category.name = payload.get("name", category.name)
            category.code = payload.get("code", category.code)
            category.description = payload.get("description", category.description)
            category.is_active = payload.get("is_active", category.is_active)
            category.save()

        logger.info(f"Session Category updated: {category_ref_id}")

    except Exception as e:
        logger.exception(f"Failed to handle session category update event: {e}")

def session_category_deletion_handler(msg):
    try:
        data = json.loads(msg.value().decode("utf-8"))
        payload = data.get("payload", {})

        category_ref_id = payload.get("id")

        if not category_ref_id:
            logger.warning(f"Incomplete payload: {data}")
            return

        with transaction.atomic():
            category = SessionCategories.objects.filter(ref_id=category_ref_id).first()
            if not category:
                logger.warning(f"Session Category not found: {category_ref_id}")
                return
            category.delete()

        logger.info(f"Session Category deleted: {category_ref_id}")

    except Exception as e:
        logger.exception(f"Failed to handle session category delete event: {e}")
