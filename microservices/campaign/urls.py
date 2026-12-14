from django.urls import path
from . import views

urlpatterns = [
    path('get_campaigns',views.getCampaigns),
    path('get_campaign_types',views.getCampaignTypes),
    path('add_campaign',views.addCampaign),
    path('delete_campaign/<int:id>',views.deleteCampaign),
    path('update_campaign',views.updateCampaign),
    path('get_active_campaigns',views.getActiveCampaigns),
    path('get_active_and_admission_open_campaigns',views.getActiveAndAdmissionOpenCampaigns),
    path('get_active_campaigns_no_auth',views.getCampaignsNoAuth),
    path('assgin_degrees_to_campaign',views.assignDegreesToCampaing),
    path('get_degrees_in_campaign/<int:campaign_id>',views.getDegreesByCampaignId),
    path('assign_criteria_to_degree',views.assignCriteria),
    path('get_criteria_in_degree',views.getCriteria),
    path('copy_campaign/<int:campaign_id>',views.copyCampaign),
    path('seat_breakup_report/<int:campaign_id>',views.seatBreakupReport),
    path('get_fee_structure/<int:campaign_id>',views.getAdmissionFeeStructures),
    path('add_fee_structure',views.createAdmissionFeeStructure),
    path('update_fee_structure',views.updateAdmissionFeeStructure),
    path('delete_fee_structure/<int:fee_structure_id>',views.deleteAdmissionFeeStructure),
    path('admission_summary_report/<int:campaign_id>',views.admissionSummaryReport),
    path('get_draft_structure/<int:campaign_id>',views.getAdmissionDraftStructures),
    path('add_draft_structure',views.createAdmissionDraftStructure),
    path('update_draft_structure',views.updateAdmissionDraftStructure),
    path('delete_draft_structure/<int:fee_structure_id>',views.deleteAdmissionDraftStructure),
    path('campaign_applicants_allow', views.allow_campaign_applicant),  
    path('campaign_applicants_user/<int:user_id>', views.get_campaign_applicants_by_user),  
    path('campaign_applicants_disallow/<int:applicant_id>', views.disallow_campaign_applicant),
    path('get_campaign_applicants/<int:campaign_id>', views.getCampaignApplicants)
]
