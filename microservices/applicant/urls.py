from django.urls import path
from . import views

urlpatterns = [
    path('get_applicants',views.getUsersByCompany),
    path('change_applicant_status/<int:applicant_id>',views.changeApplicantStatus),
    path('update_phone_cnic', views.updatePhoneCnic),
    path('update_settings', views.updateOrganizationDetails),
    path('get_settings', views.getOrganizationDetails),
    path('get_settings_public', views.getOrganizationDetailsPublic),
]
