from django.db import models
from microservices.authentication.models import Organization


class Campus(models.Model):
    AFFILIATED = 'AFFILIATED'
    NORMAL = 'NORMAL'
    
    TYPE_CHOICES = [
        (AFFILIATED, 'Affiliated'),
        (NORMAL, 'Normal'),
    ]
    
    organization_id = models.IntegerField()
    name = models.CharField(max_length=255)  # Assuming max length for the name field
    type = models.CharField(
        max_length=10,  # Define the max length to fit the enum values
        choices=TYPE_CHOICES,
        default=NORMAL
    )
    address = models.TextField(blank=True, null=True)  # If address is optional
    contact_info = models.TextField(blank=True, null=True)  # If contact info is optional
    ref_id = models.BigIntegerField(null=True, blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'Campuses'


class CampusHistory(models.Model):
    campus = models.ForeignKey(Campus, on_delete=models.CASCADE)
    old_name = models.CharField(max_length=50)
    created_at = models.DateTimeField(auto_now_add=True)

class TestSample(models.Model):
    test_name = models.CharField(max_length=50)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'test_samples'