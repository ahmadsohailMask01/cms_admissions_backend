# admissionSystem/core/management/commands/kafka_outbox_publisher.py

import time
import signal
import threading
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from microservices.kafka.models import KafkaOutbox
from admissionSystem.core.kafka.producer import KafkaProducerService
import logging

logger = logging.getLogger(__name__)

RUNNING = True


def shutdown_handler(signum, frame):
    global RUNNING
    RUNNING = False


class Command(BaseCommand):
    help = "Kafka Outbox Publisher"

    def handle(self, *args, **options):
        try:
            if threading.current_thread() is threading.main_thread():
                signal.signal(signal.SIGTERM, shutdown_handler)
                signal.signal(signal.SIGINT, shutdown_handler)
            else:
                print("⚠️ Running in thread → signals disabled for kafka_outbox_publisher")
        except ValueError:
            pass

        producer = KafkaProducerService()
        self.stdout.write("🚀 Kafka Outbox Publisher started")

        while RUNNING:
            # 1️⃣ Claim events (FAST DB transaction)
            with transaction.atomic():
                events = (
                    KafkaOutbox.objects
                    .select_for_update(skip_locked=True)
                    .filter(status="PENDING", retries__lt=5)
                    .order_by("created_at")[:50]
                )

                event_ids = [e.id for e in events]

                KafkaOutbox.objects.filter(id__in=event_ids).update(
                    status="PROCESSING"
                )

            # 2️⃣ Send outside transaction
            for event in events:
                try:
                    producer.send(
                        event.topic,
                        {
                            "eventType":event.topic,
                            "payload": event.payload
                        },
                        key=event.key
                    )

                    KafkaOutbox.objects.filter(id=event.id).update(
                        status="SENT",
                        sent_at=timezone.now()
                    )

                except Exception as e:
                    KafkaOutbox.objects.filter(id=event.id).update(
                        retries=event.retries + 1,
                        last_error=str(e),
                        status="FAILED" if event.retries + 1 >= 5 else "PENDING"
                    )

                    logger.exception(
                        "Kafka publish failed (outbox_id=%s)", event.id
                    )

            time.sleep(1)

        self.stdout.write("🛑 Kafka Outbox Publisher stopped")