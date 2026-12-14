import uuid 
from django.db import models
from microservices.department.models import Department

# Create your models here.
class Degree_Level(models.Model):
    name = models.CharField(max_length=50,null=True,blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

class Program(models.Model):
    name = models.CharField(max_length=255)  # Name of the program
    departments = models.ManyToManyField(Department, through='ProgramDepartments', related_name='programs')
    degree_level = models.ForeignKey(Degree_Level, on_delete=models.CASCADE,null=True,blank=True)
    ref_id = models.BigIntegerField(null=True, blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'Programs'

class ProgramDepartments(models.Model):
    department = models.ForeignKey(Department, on_delete=models.CASCADE, null=True, blank=True)
    program = models.ForeignKey(Program, on_delete=models.CASCADE, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'ProgramDepartments'

class ProgramSession(models.Model):
    program_session_reference_id = models.BigIntegerField(null=True, blank=True)

    session_id = models.BigIntegerField(null=True, blank=True)
    program_id = models.BigIntegerField(null=True, blank=True)
    program_group_id = models.BigIntegerField(null=True, blank=True)

    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'ProgramSession'

class Program_Versions(models.Model):
    UNDERGRADUATE = 'Undergraduate (BS Programs)'
    GRADUATE = 'Graduate (MS, M-Phil Programs)'
    DOCTORATE = 'Doctorate (PhD Programs)'
    FIFTH = '5th Year Programs'
    PROGRAM_LEVEL_CHOICES = [
        (UNDERGRADUATE, 'Undergraduate (BS Programs)'),
        (GRADUATE, 'Graduate (MS, M-Phil Programs)'),
        (DOCTORATE, 'Doctorate (PhD Programs)'),
        (FIFTH, '5th Semester'),
    ]

    ANNUAL = 'ANNUAL'
    NORMAL = 'NORMAL'
    TYPE_CHOICES = [
        (ANNUAL, 'ANNUAL'),
        (NORMAL, 'NORMAL'),
    ]
    program = models.ForeignKey(Program, on_delete=models.CASCADE, null=True, blank=True)
    code = models.CharField(max_length=50, unique=True)  # Assuming unique code for programs
    name = models.CharField(max_length=255)  # Name of the program
    duration = models.IntegerField(help_text="Duration in years")  # Duration in years or semesters
    duration_type = models.CharField(max_length=50,null=True,blank=True)
    description = models.TextField(blank=True, null=True)  # Optional description
    degree_abbreviation = models.CharField(max_length=20)  # Degree abbreviation, e.g., BS, MS
    credit_hours = models.IntegerField(null=True,blank=True)  # Theory credit hours for the program
    status = models.BooleanField(default=True)  # Active/inactive status
    degree_level = models.ForeignKey(Degree_Level, on_delete=models.CASCADE,null=True,blank=True)
    program_level = models.CharField(
        max_length=50, 
        choices=PROGRAM_LEVEL_CHOICES, 
        default=UNDERGRADUATE
    )  # Program level choice
    type = models.CharField(
        max_length=10, 
        choices=TYPE_CHOICES, 
        default=NORMAL
    )
    cost_center = models.CharField(max_length=50,null=True,blank=True)
    cost_center_description = models.CharField(max_length=50,null=True,blank=True)
    scope = models.CharField(max_length=150, null=True, blank=True)
    effective_from = models.CharField(max_length=255, null=True, blank=True)
    effective_till = models.CharField(max_length=255, null=True, blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "Program_Versions"

class Previous_Degree_Level(models.Model):
    name = models.CharField(max_length=50,null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'Previous_Degree_Levels'

class Degree_Certificate_Title(models.Model):
    degree_level= models.ForeignKey(Previous_Degree_Level, on_delete=models.CASCADE,blank=True,null=True)
    degree_certificate_title = models.CharField(max_length=50,null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'Degree_Certificate_Titles'

class Specialization(models.Model):
    degree_certificate_title= models.ForeignKey(Degree_Certificate_Title, on_delete=models.CASCADE,blank=True,null=True)
    specialization= models.CharField(max_length=50,null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'Specializations'

class DegreeHistory(models.Model):
    program = models.ForeignKey(Program, on_delete=models.CASCADE)
    old_name = models.CharField(max_length=50)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

class ProgramGroup(models.Model):
    group = models.CharField(max_length=255)
    ref_id = models.BigIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)