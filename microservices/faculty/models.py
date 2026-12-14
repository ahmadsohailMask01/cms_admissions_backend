from django.db import models
from microservices.campus.models import Campus

# Create your models here.
class Faculty(models.Model):
    campus = models.ForeignKey(Campus, on_delete=models.CASCADE)  # ForeignKey should replace this if Campus is related
    name = models.CharField(max_length=255)  # Assuming max length for name
    ref_id = models.BigIntegerField(null=True, blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    class Meta:
        db_table = 'Faculties'

class FacultyMember(models.Model):
    user_id = models.IntegerField(null=True, blank=True)
    campus_id = models.IntegerField(null=True, blank=True)
    faculty_id = models.IntegerField(null=True, blank=True)
    department_id = models.IntegerField(null=True, blank=True)
    role_id = models.IntegerField(null=True, blank=True)
    is_visiting_faculty = models.BooleanField(null=True, blank=True, default=False)
    is_instructor = models.BooleanField(null=True, blank=True, default=False)
    created_by = models.IntegerField(null=True, blank=True)
    updated_by = models.IntegerField(null=True, blank=True)
    deleted_by = models.IntegerField(null=True, blank=True)
    ref_id = models.BigIntegerField(null=True, blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'FacultyMembers'

class FacultyMemberProgram(models.Model):
    faculty_member_id = models.IntegerField(null=True, blank=True)
    program_id = models.IntegerField(null=True, blank=True)
    created_by = models.IntegerField(null=True, blank=True)
    updated_by = models.IntegerField(null=True, blank=True)
    deleted_by = models.IntegerField(null=True, blank=True)
    ref_id = models.BigIntegerField(null=True, blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'FacultyMemberPrograms'
