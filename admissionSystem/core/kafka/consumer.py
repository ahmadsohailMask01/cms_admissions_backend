# admissionSystem/core/kafka/consumer.py
import os
import logging
import json
from confluent_kafka import Consumer, KafkaError

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

class KafkaConsumerService:
    def __init__(self):
        # Read connection info from env vars
        self.bootstrap_servers = os.getenv("KAFKA_BROKERS", "localhost:9092")
        self.group_id = os.getenv("KAFKA_CONSUMER_GROUP", "django-consumer-group")
        self.client_id = os.getenv("KAFKA_CLIENT_ID", "pcsir-admissions-backend")

        self.consumer = None
        self.running = False
        self.handlers = {}

    def register_handler(self, topic, handler):
        self.handlers[topic] = handler
        logger.info(f"Handler registered for topic: {topic}")

    def start(self, topics):
        conf = {
            "bootstrap.servers": self.bootstrap_servers,
            "group.id": self.group_id,
            "client.id": self.client_id,
            "auto.offset.reset": "earliest",
        }

        self.consumer = Consumer(conf)
        self.consumer.subscribe(topics)
        self.running = True
        logger.info(f"Kafka consumer started for topics: {topics} (brokers={self.bootstrap_servers})")

        try:
            while self.running:
                msg = self.consumer.poll(timeout=1.0)
                if msg is None:
                    continue
                if msg.error():
                    if msg.error().code() == KafkaError._PARTITION_EOF:
                        continue
                    else:
                        logger.error(f"Kafka error: {msg.error()}")
                        continue

                topic = msg.topic()
                handler = self.handlers.get(topic)
                if handler:
                    try:
                        handler(msg)
                    except Exception as e:
                        logger.exception(f"Handler failed: {e}")

                self.consumer.commit(asynchronous=False)

        finally:
            self.close()

    def close(self):
        logger.info("Closing Kafka consumer...")
        self.running = False
        if self.consumer:
            self.consumer.close()