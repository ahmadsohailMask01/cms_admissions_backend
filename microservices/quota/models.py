from django.db import models

# Create your models here.
class Quota (models.Model):
    name = models.CharField(max_length=50)
    description = models.CharField(max_length=150,null=True,blank=True) 
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    class Meta:
        db_table = 'Admission_Quota'