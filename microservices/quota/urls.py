from django.urls import path
from . import views

urlpatterns = [
    path('get_quotas', views.getQuotas),
    path('create_qouta', views.createQuota),
    path('update_quota', views.updateQuota),
    path('delete_quota/<int:quota_id>', views.deleteQuota),
]
