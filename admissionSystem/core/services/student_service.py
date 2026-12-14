from django.db import transaction
from core.kafka.producer import kafka_producer
from microservices.application.models import Selected_Applicants

def create_student(data, user_id):
    with transaction.atomic():
        selected_applicant = Selected_Applicants.objects.create(**data)

        transaction.on_commit(lambda: kafka_producer.send_event(
            "admission.student.created",
            {
                "id": selected_applicant.id,
                "program_id": selected_applicant.degree_id,
                "name": selected_applicant.application_form.first_name + ' ' + selected_applicant.application_form.last_name,
            }
        ))

    return selected_applicant
