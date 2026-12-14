import os
import threading
from django.apps import AppConfig
from django.core.management import call_command


class MyAppConfig(AppConfig):
    name = 'admissionSystem'

    def ready(self):
        if os.environ.get('RUN_MAIN') != 'true':
            return

        def start_consumer():
            try:
                print("🚀 Starting kafka_consumer...")
                call_command('kafka_consumer')
            except Exception as e:
                print(f"❌ kafka_consumer crashed: {e}")

        def start_publisher():
            try:
                print("🚀 Starting kafka_outbox_publisher...")
                call_command('kafka_outbox_publisher')
            except Exception as e:
                print(f"❌ kafka_outbox_publisher crashed: {e}")

        threading.Thread(target=start_consumer, daemon=True).start()
        threading.Thread(target=start_publisher, daemon=True).start()