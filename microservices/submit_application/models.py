from django.db import models
from microservices.application.models import Application_Form
# Create your models here.

class Subject(models.Model):
    name = models.CharField(max_length=255, unique=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'Previous_Subjects'
        
class University(models.Model):
    name = models.CharField(max_length=255, unique=True)
    type = models.CharField(max_length=255)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'Previous_Universities'
        
class Previous_Program_Levels(models.Model):
    code = models.CharField(max_length=100, unique=True)
    name = models.CharField(max_length=255, unique=True)
    heading = models.CharField(max_length=255, null=True, blank=True)
    sort_order = models.IntegerField(default=0)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'Previous_Program_Levels'
        ordering = ['sort_order', 'id']

class Previous_Programs(models.Model):
    program_level = models.ForeignKey(
        Previous_Program_Levels,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='programs'
    )
    name = models.CharField(max_length=255)
    type = models.CharField(max_length=255)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'Previous_Programs'
        constraints = [
            models.UniqueConstraint(
                fields=['name', 'type'],
                name='unique_previous_program_name_type'
            )
        ]

class States(models.Model):
    name = models.CharField()
    short_name = models.CharField()
    country_id = models.IntegerField()
    status = models.IntegerField()
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'States'


class Cities(models.Model):
    name = models.CharField() 
    country_id = models.IntegerField()
    status = models.IntegerField()
    state_id = models.IntegerField()
    
    class Meta:
        db_table = "Cities"