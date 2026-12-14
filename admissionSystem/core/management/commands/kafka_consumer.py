# admissionSystem/core/management/commands/kafka_consumer.py
import signal
import threading
import sys
from django.core.management.base import BaseCommand
from admissionSystem.core.kafka.consumer import KafkaConsumerService
from admissionSystem.core.kafka.handlers.handle_user_events import (
    handle_user_created,
    handle_user_updated,
    handle_user_deleted,
)
from admissionSystem.core.kafka.handlers.handle_user_role_events import (
    handle_user_role_assigned,
)
from admissionSystem.core.kafka.handlers.handle_organization_events import (organization_creation_handler, organization_updation_handler, organization_delete_handler)
from admissionSystem.core.kafka.handlers.handle_campus_events import (campus_creation_handler, campus_updation_handler, campus_deletion_handler)
from admissionSystem.core.kafka.handlers.handle_department_events import (department_creation_handler, department_updation_handler, department_deletion_handler)
from admissionSystem.core.kafka.handlers.handle_faculty_events import (faculty_creation_handler, faculty_updation_handler, faculty_deletion_handler)
from admissionSystem.core.kafka.handlers.handle_program_events import (program_creation_handler, program_updation_handler, program_deletion_handler)
from admissionSystem.core.kafka.handlers.handle_session_events import (session_creation_handler, session_updation_handler, session_deletion_handler)
from admissionSystem.core.kafka.handlers.handle_programsession_events import (program_session_creation_handler, program_session_updation_handler, program_session_deletion_handler)
from admissionSystem.core.kafka.handlers.handle_facultymember_events import (facultymember_creation_handler, facultymember_updation_handler, facultymember_deletion_handler)
from admissionSystem.core.kafka.handlers.handle_facultymemberprogram_events import (facultymemberprogram_creation_handler, facultymemberprogram_updation_handler, facultymemberprogram_deletion_handler)

# Temporary handler for academics events
import json

def temp_handler(event):
    try:
        # Raw values
        topic = event.topic()
        partition = event.partition()
        offset = event.offset()

        key = event.key()
        value = event.value()
        headers = event.headers()

        # Decode key (if exists)
        if key:
            key = key.decode("utf-8")

        # Decode value (usually JSON)
        if value:
            value = value.decode("utf-8")
            try:
                value = json.loads(value)
            except json.JSONDecodeError:
                pass  # keep raw string if not JSON

        print("📚 Kafka Event Received:")
        print(f"   Topic: {topic}")
        print(f"   Partition: {partition}")
        print(f"   Offset: {offset}")
        print(f"   Key: {key}")
        print(f"   Headers: {headers}")
        print(f"   Payload: {value}")

    except Exception as e:
        print(f"❌ Error processing event: {e}")


class Command(BaseCommand):
    help = "Run Kafka consumer for auth + academics events"

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS("🚀 Kafka consumer starting"))

        consumer = KafkaConsumerService()

        # =========================
        # AUTH handlers (existing)
        # =========================
        consumer.register_handler("auth.user.created", handle_user_created)
        consumer.register_handler("auth.user.updated", handle_user_updated)
        consumer.register_handler("auth.user.deleted", handle_user_deleted)
        consumer.register_handler("auth.user.role.assigned", handle_user_role_assigned)

        # =========================
        # ACADEMICS handlers (explicit per topic)
        # =========================

        # Campus
        consumer.register_handler("academics.campus.created", campus_creation_handler)
        consumer.register_handler("academics.campus.updated", campus_updation_handler)
        consumer.register_handler("academics.campus.deleted", campus_deletion_handler)

        # Department
        consumer.register_handler("academics.department.created", department_creation_handler)
        consumer.register_handler("academics.department.updated", department_updation_handler)
        consumer.register_handler("academics.department.deleted", department_deletion_handler)

        # Faculty
        consumer.register_handler("academics.faculty.created", faculty_creation_handler)
        consumer.register_handler("academics.faculty.updated", faculty_updation_handler)
        consumer.register_handler("academics.faculty.deleted", faculty_deletion_handler)

        # Organization
        consumer.register_handler("academics.organization.created", organization_creation_handler)
        consumer.register_handler("academics.organization.updated", organization_updation_handler)
        consumer.register_handler("academics.organization.deleted", organization_delete_handler)

        # Program
        consumer.register_handler("academics.program.created", program_creation_handler)
        consumer.register_handler("academics.program.updated", program_updation_handler)
        consumer.register_handler("academics.program.deleted", program_deletion_handler)

        # Program Group
        consumer.register_handler("academics.programgroup.created", temp_handler)
        consumer.register_handler("academics.programgroup.updated", temp_handler)
        consumer.register_handler("academics.programgroup.deleted", temp_handler)

        # Session (keeping your original "delete")
        consumer.register_handler("academics.session.created", session_creation_handler)
        consumer.register_handler("academics.session.updated", session_updation_handler)
        consumer.register_handler("academics.session.delete", session_deletion_handler)

        # Program Session
        consumer.register_handler("academics.programsession.created", program_session_creation_handler)
        consumer.register_handler("academics.programsession.deleted", program_session_deletion_handler)

        # Faculty Member
        consumer.register_handler("academics.facultymember.created", facultymember_creation_handler)
        consumer.register_handler("academics.facultymember.updated", facultymember_updation_handler)
        consumer.register_handler("academics.facultymember.deleted", facultymember_deletion_handler)

        # Faculty Member Program
        consumer.register_handler("academics.facultymemberprogram.created", facultymemberprogram_creation_handler)
        consumer.register_handler("academics.facultymemberprogram.updated", facultymemberprogram_updation_handler)
        consumer.register_handler("academics.facultymemberprogram.deleted", facultymemberprogram_deletion_handler)

        # =========================
        # Graceful shutdown
        # =========================
        def shutdown(signum, frame):
            self.stdout.write(self.style.WARNING("🛑 Shutting down Kafka consumer..."))
            consumer.close()
            sys.exit(0)

        try:
            if threading.current_thread() is threading.main_thread():
                signal.signal(signal.SIGINT, shutdown)
                signal.signal(signal.SIGTERM, shutdown)
        except ValueError:
            # Running inside a thread (e.g., Django runserver)
            pass

        # =========================
        # Start consumer (single call)
        # =========================
        consumer.start([
            # Auth
            "auth.user.created",
            "auth.user.updated",
            "auth.user.deleted",
            "auth.user.role.assigned",

            # Academics
            "academics.campus.created",
            "academics.campus.updated",
            "academics.campus.deleted",

            "academics.department.created",
            "academics.department.updated",
            "academics.department.deleted",

            "academics.faculty.created",
            "academics.faculty.updated",
            "academics.faculty.deleted",

            "academics.organization.created",
            "academics.organization.updated",
            "academics.organization.deleted",

            "academics.program.created",
            "academics.program.updated",
            "academics.program.deleted",

            "academics.programgroup.created",
            "academics.programgroup.updated",
            "academics.programgroup.deleted",

            "academics.session.created",
            "academics.session.updated",
            "academics.session.toggled",
            "academics.session.delete",

            "academics.programsession.created",
            "academics.programsession.deleted",

            "academics.facultymember.created",
            "academics.facultymember.updated",
            "academics.facultymember.deleted",

            "academics.facultymemberprogram.created",
            "academics.facultymemberprogram.updated",
            "academics.facultymemberprogram.deleted",
        ])