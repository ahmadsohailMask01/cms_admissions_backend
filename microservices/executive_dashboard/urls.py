from django.urls import path
from . import views

urlpatterns = [
    path('summary', views.admissions_summary_view, name='admissions_summary'),
    path('summary/', views.admissions_summary_view, name='admissions_summary_slash'),
    path('summary/unit-wise', views.admissions_unit_wise_view, name='admissions_unit_wise'),
    path('summary/unit-wise/', views.admissions_unit_wise_view, name='admissions_unit_wise_slash'),
    path('organization/summary', views.organization_summary_view, name='organization_summary'),
    path('organization/summary/', views.organization_summary_view, name='organization_summary_slash'),
]
