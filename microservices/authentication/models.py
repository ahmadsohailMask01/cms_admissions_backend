from django.db import models
from django.contrib.auth.models import User
# Create your models here.    
class Organization(models.Model):
    name = models.CharField(max_length=50)
    short_name = models.CharField(max_length=50,null=True,blank=True)
    phone_no = models.CharField(max_length=50,null=True,blank=True)
    address = models.CharField(max_length=150,null=True,blank=True)
    city = models.CharField(max_length=50,null=True,blank=True)
    country = models.CharField(max_length=50,null=True,blank=True)
    postal_code = models.CharField(max_length=50,null=True,blank=True)
    logo_url = models.CharField(max_length=2000,null=True,blank=True)
    description = models.CharField(max_length=150,null=True,blank=True)
    phones = models.TextField(null=True,blank=True)
    email = models.CharField(max_length=50,null=True,blank=True)
    ad_url = models.CharField(max_length=2000,null=True,blank=True)
    whatsapp_api_key = models.CharField(max_length=2000,null=True,blank=True)
    lifetimesms_api_token = models.CharField(max_length=2000,null=True,blank=True)
    lifetimesms_api_secret = models.CharField(max_length=2000,null=True,blank=True)
    ref_id = models.BigIntegerField(null=True, blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'Organizations'

class AuthUser(models.Model):
    name = models.CharField()
    email = models.CharField()
    password = models.CharField()
    otp = models.CharField()
    role_id = models.IntegerField()
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    is_password_updated = models.BooleanField(default=False)
    
    class Meta:
        db_table = 'Users'

class Roles(models.Model):
    name = models.CharField()
    description = models.CharField()
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'Roles'
    
class Additional_User_information(models.Model):
    user = models.BigIntegerField(null=True, blank=True)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE,null=True,blank=True)
    phone = models.CharField(max_length=50,null=True,blank=True)
    role = models.CharField(max_length=50,null=True,blank=True)
    status = models.CharField(max_length=50,null=True,blank=True)
    image_url = models.CharField(max_length=1000,null=True,blank=True)
    cnic = models.CharField(max_length=50,null=True,blank=True)
    campus_id = models.BigIntegerField(null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'Additional_User_informations'

class UserDepartments(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    department = models.IntegerField(null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'UserDepartments'

class UserLogs(models.Model):
    user = models.IntegerField()
    performed_by = models.IntegerField()
    
    ACTION_CHOICES = [
        ('CREATE', 'CREATE'),
        ('UPDATE', 'UPDATE'),
        ('DELETE', 'DELETE'),
    ]
    action = models.CharField(max_length=10, choices=ACTION_CHOICES)
    
    previous_data = models.JSONField(null=True, blank=True)
    new_data = models.JSONField(null=True, blank=True)
    
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'UserLogs'

class AuthSession(models.Model):
    user_id = models.IntegerField()
    access_token = models.CharField(max_length=255)
    refresh_token = models.CharField(max_length=255)
    microservice_id = models.IntegerField()
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'AuthSessions'
