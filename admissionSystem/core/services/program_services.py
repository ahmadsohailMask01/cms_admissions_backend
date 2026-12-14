from django.db import transaction
from core.kafka.producer import kafka_producer
from microservices.degree.models import Program

def create_program(data, user_id):
    with transaction.atomic():
        program = Program.objects.create(**data)

        transaction.on_commit(lambda: kafka_producer.send_event(
            "admission.program.created",
            {
                "id": program.id,
                "name": program.name,
                "code": program.code,
            },
            {"created_by": user_id}
        ))

    return program