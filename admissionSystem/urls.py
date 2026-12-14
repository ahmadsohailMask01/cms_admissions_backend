"""
URL configuration for admissionSystem project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/admissions/auth/', include('microservices.authentication.urls')),
    path('api/admissions/campus/', include('microservices.campus.urls')),
    path('api/admissions/faculty/', include('microservices.faculty.urls')),
    path('api/admissions/department/', include('microservices.department.urls')),
    path('api/admissions/degree/', include('microservices.degree.urls')),
    path('api/admissions/committee/', include('microservices.committee.urls')),
    path('api/admissions/form/', include('microservices.form.urls')),
    path('api/admissions/campaign/', include('microservices.campaign.urls')),
    path('api/admissions/application/', include('microservices.application.urls')),
    path('api/admissions/submit_application/', include('microservices.submit_application.urls')),
    path('api/admissions/applicant/', include('microservices.applicant.urls')),
    path('api/admissions/entrytest/', include('microservices.entrytest.urls')),
    path('api/admissions/admission_voucher/', include('microservices.admission_voucher.urls')),
    path('api/admissions/fee_voucher/', include('microservices.fee_voucher.urls')),
    path('api/admissions/mobile_upload/', include('microservices.mobile_upload.urls')),
    path('api/admissions/quota/', include('microservices.quota.urls')),
    path('api/admissions/batch/', include('microservices.batch.urls')),
    path('api/dashboard/admissions/', include('microservices.executive_dashboard.urls')),
    path('api/dashboard/ams/', include('microservices.executive_dashboard.urls')),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)