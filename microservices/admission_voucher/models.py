from django.db import models
from microservices.campaign.models import Campaign
from microservices.authentication.models import Organization

# Create your models here.
class Admission_Voucher(models.Model):
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE,null=True,blank=True)
    first_name = models.CharField(max_length=50,null=True,blank=True)
    last_name = models.CharField(max_length=50,null=True,blank=True)
    mobile_number = models.CharField(max_length=50,null=True,blank=True)
    landline_number = models.CharField(max_length=50,null=True,blank=True)
    email = models.CharField(max_length=50,null=True,blank=True)
    country = models.CharField(max_length=50,null=True,blank=True)
    sale_type = models.CharField(max_length=50,null=True,blank=True)
    free_sale = models.CharField(max_length=50,null=True,blank=True)
    bank_draft = models.CharField(max_length=50,null=True,blank=True)
    voucher_no = models.CharField(max_length=50,null=True,blank=True)
    form_no = models.CharField(max_length=50,null=True,blank=True)
    price = models.CharField(max_length=50,null=True,blank=True)
    expiry_date = models.CharField(max_length=50,null=True,blank=True)
    description = models.CharField(max_length=150,null=True,blank=True)
    is_used = models.IntegerField(default=0)
    pos_user = models.CharField(max_length=50,null=True,blank=True)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE,null=True,blank=True)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'AdmissionVouchers'

class Payment_Gateway(models.Model):
    name = models.CharField(max_length=50)
    auth_url = models.CharField(max_length=150,null=True,blank=True)
    create_order_url = models.CharField(max_length=150,null=True,blank=True)
    client_id = models.CharField(max_length=150,null=True,blank=True)
    client_secret = models.CharField(max_length=150,null=True,blank=True)
    merchant_id = models.CharField(max_length=150,null=True,blank=True)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE,null=True,blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)