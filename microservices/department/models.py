from django.db import models
from microservices.faculty.models import Faculty

# Create your models here.
class Department(models.Model):
    faculty = models.ForeignKey(Faculty, on_delete=models.CASCADE)
    name = models.CharField(max_length=255)
    code = models.CharField(max_length=100, null=True, blank=True)
    ref_id = models.BigIntegerField(null=True, blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    class Meta:
        db_table = 'Departments'

class DepartmentHistory(models.Model):
    department = models.ForeignKey(Department, on_delete=models.CASCADE)
    old_name = models.CharField(max_length=50)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)