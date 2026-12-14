from django.urls import path
from . import views

urlpatterns = [
    path('get_entry_tests',views.getEntryTests),
    path('add_entry_test',views.addEntryTest),
    path('update_entry_test',views.updateEntryTest),
    path('delete_entry_test/<int:entry_test_id>',views.deleteEntryTest),
    path('get_entry_test_by_id/<int:entry_test_id>',views.getEntryTestById),
    path('get_entry_tests_by_campaigns',views.getEntryTestByCampaigns),
    path('export_entry_test_applications_csv/<int:entry_test_id>',views.export_entry_test_applications_csv),
    path('get_entry_test_by_campaigns',views.getEntryTestByCampaigns),
    #slip template routes 
    # path('get_slip_templates',views.getTestTemplates),
    # path('add_slip_template',views.addTestTemplate),
    # path('update_slip_template/<int:slip_template_id>',views.updateTestTemplate),
    # path('delete_slip_template/<int:slip_template_id>',views.deleteTestTemplate),
    # path('get_slip_template_by_id/<int:slip_template_id>',views.getTestTemplateById),
]

