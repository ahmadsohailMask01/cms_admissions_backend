from django.urls import path
from . import views

urlpatterns = [
    
    path('get_departments',views.get_departments),
    path('get_departments_with_programs',views.getAllDepartmentswithPrograms),
    path('get_departments_by_faculty/<int:faculty_id>',views.getDepartmentsByFaculty),
    path('add_department',views.addDepartment),
    path('update_department',views.updateDepartment),
    # path('add_department',views.add_department),
    # path('update_department',views.update_department),
    # path('delete_department/<int:department_id>',views.delete_department),
    # path('getDepartmentbyId/<int:department_id>',views.getDepartmentById),
    # path('get_departments_by_campaign/<int:campaign_id>',views.getDepartemntsByCampaignId),
    path('get_departments_by_campuses',views.getDepartmentsByCampuses),
    path('get_departments_by_campus/<int:campus_id>',views.getDepartmentByCampus),
    # path('get_departments_by_campuses',views.getDepartmentsByCampuses),
    # path('add_departments',views.addDepartments),
    path('get_users_departments',views.getUsersDepartments),
    path('get_departments_by_campaign/<int:campaign_id>',views.getDepartmentsbyCampaign),
]
