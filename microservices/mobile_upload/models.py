from django.db import models
# Create your models here.
class Mobile_Upload(models.Model):
    user_id = models.IntegerField()
    application_id = models.IntegerField()
    type = models.CharField(max_length=50)
    image = models.CharField(max_length=1000)
    createdAt = models.DateTimeField(auto_now_add=True)
    updatedAt = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'Mobile_Uploads'
