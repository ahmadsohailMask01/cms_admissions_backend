from django.urls import path
from . import views

urlpatterns = [
    path('get_campuses',views.get_campuses),
    path('get_campuses_public',views.getCampusesPublic),
    path('add_campus',views.add_campus),
    # path('update_campus',views.update_campus),
    # path('delete_campus/<int:campus_id>',views.delete_campus),
    path('getCampusbyId/<int:campus_id>',views.getCampusbyId),
    # path('assignDepartmentsToCampus',views.assignDepartmentsToCampus),
    # path('assignedDepartmentsinCampus/<campus_id>',views.assignedDepartmentsinCampus),
    # path('add_campuses',views.addCampuses),
    # path('test_samples',views.getTestSamples),
]