from django.db import models

class Committee(models.Model):
    name = models.CharField(max_length=100)
    designation = models.CharField(max_length=100)
    roles = models.TextField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'Committees'
        


