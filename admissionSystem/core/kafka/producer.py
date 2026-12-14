# admissionSystem/core/kafka/producer.py
import os
import logging
import json
from confluent_kafka import Producer, KafkaError

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")


class KafkaProducerService:
    def __init__(self):
        self.bootstrap_servers = os.getenv("KAFKA_BROKERS", "localhost:9092")
        self.client_id = os.getenv("KAFKA_CLIENT_ID", "pcsir-admissions-backend")
        
        conf = {
            "bootstrap.servers": self.bootstrap_servers,
            "client.id": self.client_id,
        }
        self.producer = Producer(conf)
        logger.info(f"Kafka producer initialized (brokers={self.bootstrap_servers})")

    def send(self, topic, value, key=None):
        """
        Send a message to Kafka.
        :param topic: Kafka topic name
        :param value: dict or string (will be JSON-encoded if dict)
        :param key: optional message key
        """
        if isinstance(value, dict):
            value = json.dumps(value)

        def delivery_report(err, msg):
            if err is not None:
                logger.error(f"Message delivery failed: {err}")
            else:
                logger.info(f"Message delivered to {msg.topic()} [{msg.partition()}]")

        try:
            self.producer.produce(topic, value=value.encode("utf-8"), key=key, callback=delivery_report)
            self.producer.flush()  # Wait for delivery
        except KafkaError as e:
            logger.exception(f"Failed to send message: {e}")