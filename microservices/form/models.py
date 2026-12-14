from django.db import models
from microservices.authentication.models import Organization

# Create your models here.
class Field(models.Model):
    name = models.CharField(max_length=50)
    step = models.IntegerField()
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'Fields'
class Form(models.Model):
    name = models.CharField(max_length=50)
    description = models.CharField(max_length=150,null=True,blank=True)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE,null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'Forms'

class Form_Steps(models.Model):
    step_name = models.CharField(max_length=50)
    form = models.ForeignKey(Form, on_delete=models.CASCADE,null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'Form_Steps'
    
class Form_Field(models.Model):
    form = models.ForeignKey(Form, on_delete=models.CASCADE)
    field = models.ForeignKey(Field, on_delete=models.CASCADE)
    is_required = models.IntegerField(default=0)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'Form_Fields'

class Form_Step_Field(models.Model):
    form = models.ForeignKey(Form, on_delete=models.CASCADE)
    form_step = models.ForeignKey(Form_Steps, on_delete=models.CASCADE)
    name = models.CharField(max_length=50)
    mandatory = models.BooleanField(default=False)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'Form_Step_Fields'
