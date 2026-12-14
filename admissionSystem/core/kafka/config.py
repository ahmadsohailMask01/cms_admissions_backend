from django.conf import settings

BASE_CONF = {
    "bootstrap.servers": settings.KAFKA_BROKERS,
    "client.id": settings.KAFKA_CLIENT_ID,
}

PRODUCER_CONF = {
    **BASE_CONF,
    "enable.idempotence": True,
    "acks": "all",
    "retries": 8,
    "max.in.flight.requests.per.connection": 1,
}

CONSUMER_CONF = {
    **BASE_CONF,
    "group.id": settings.KAFKA_CONSUMER_GROUP,
    "auto.offset.reset": "earliest",
}