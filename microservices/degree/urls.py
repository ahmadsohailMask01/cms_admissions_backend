from django.urls import path
from . import views

urlpatterns = [
    path('get_degrees',views.getDegrees),
    path('get_degrees_by_department',views.getDegreesByDepartment, {'department_id': 'all'}),
    path('get_degrees_by_department/<department_id>',views.getDegreesByDepartment),
    path('get_programs_by_program_level_public/<program_level>',views.getProgramsbyProgramLevelPublic),
    path('get_programs_by_departments',views.getProgramsbyDepartments),
    path('add_program',views.addProgram),
    path('update_program',views.updateProgram),
    path('get_grouped_degrees_by_department/<department_id>',views.getGroupedDegreesByDepartment),
    path('get_programs_with_merit_list/<campaign_id>',views.getGroupedDegreesWithApprovedMeritLists),
    path('get_degree_levels',views.getDegreeLevels),
    # path('add_degree',views.addDegree),
    # path('update_degree',views.updateDegree),
    # path('delete_degree/<id>',views.deleteDegree),
    # path('get_Previous_Degree_Levels',views.getPreviousDegreeLevels),
    # path('getDegreeOrCertificateTitle/<PreviousDegreeLevel_id>',views.getDegreeOrCertificateTitle),
    # path('getSpecialization/<degreeCertificateTitleId>',views.getSpecialization),
    # path('get_degrees_by_department/<department_id>',views.getDegreesByDepartment),
    # path('get_degrees_by_departments',views.getDegreesByDepartments),
    # path('add_degrees',views.addDegrees),
    # path('get_degree/<degree_id>',views.getDegreeById),
]
