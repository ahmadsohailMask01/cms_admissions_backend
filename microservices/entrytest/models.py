from django.db import models
from microservices.authentication.models import Organization

# Create your models here.
class Slip_Template(models.Model):
    name = models.CharField(max_length=50,null=True,blank=True)
    logo = models.CharField(max_length=1000,null=True,blank=True)
    phone = models.CharField(max_length=50,null=True,blank=True)
    email = models.CharField(max_length=50,null=True,blank=True)
    website = models.CharField(max_length=50,null=True,blank=True)
    description = models.CharField(max_length=15000,null=True,blank=True)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE,null=True,blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

class Entry_Test(models.Model):
    campaign_id = models.IntegerField(null=True,blank=True)
    type = models.CharField(max_length=50,null=True,blank=True)
    title = models.CharField(max_length=50,null=True,blank=True)
    description = models.CharField(max_length=150,null=True,blank=True)
    date = models.CharField(max_length=50,null=True,blank=True)
    total_score = models.CharField(max_length=50,null=True,blank=True)
    location_type = models.CharField(max_length=50,null=True,blank=True)
    location = models.CharField(max_length=50,null=True,blank=True)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE,null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'Entry_Tests'

class EntryTestPrograms(models.Model):
    entry_test = models.ForeignKey(Entry_Test, on_delete=models.CASCADE)
    program_id = models.IntegerField(null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'EntryTestPrograms'