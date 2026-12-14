from django.db import models

# Create your models here.
# admissionSystem/core/models.py
from django.db import models

class KafkaOutbox(models.Model):
    STATUS_CHOICES = (
        ("PENDING", "PENDING"),
        ("PROCESSING", "PROCESSING"),
        ("SENT", "SENT"),
        ("FAILED", "FAILED"),
    )

    topic = models.CharField(max_length=255)
    key = models.CharField(max_length=255, null=True, blank=True)
    payload = models.JSONField()

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="PENDING",
    )

    retries = models.PositiveIntegerField(default=0)
    last_error = models.TextField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "KafkaOutbox"
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["created_at"]),
        ]