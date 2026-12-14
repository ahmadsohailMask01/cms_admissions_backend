from django.urls import path
from . import views

urlpatterns = [
    path('add_faculty', views.create_faculty),
    path('get_faculties',views.getFaculties),
    path('get_faculties_by_campus/<int:campus_id>',views.getFacultiesbyCampus),
    path('resolve_access_level', views.resolve_access_level),
]
