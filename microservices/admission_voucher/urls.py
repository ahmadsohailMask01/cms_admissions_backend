from django.urls import path
from . import views

urlpatterns = [
    path('get_admission_vouchers',views.getAdmissionVouchers),
    path('add_admission_voucher',views.addAdmissionVoucher),
    path('delete_voucher/<int:voucher_id>',views.deleteVoucher),
    path('validate_voucher',views.validateVoucher),
    path('get_voucher_by_campaigns',views.getVouchersByCampaigns),
    path('get_voucher_by_form_no',views.getVouchersByFormNo),
    path('get_voucher_by_voucher_no',views.getVouchersByVoucherNo),
    path('get_vouchers_by_mobile',views.getVoucherByMobileNumber),
    path('get_filtered_vouchers',views.getFilteredVouchers),
    #payment routes
    path('get_payment_gateways',views.getPaymentGateways),
    path('add_payment_gateway',views.createPaymentGateway),
    path('update_payment_gateway/<int:payment_gateway_id>',views.updatePaymentGateway),
    path('delete_payment_gateway/<int:payment_gateway_id>',views.deletePaymentGateway),
    path('get_payment_gateway_by_id/<int:payment_gateway_id>',views.getPaymentGateway),
]
