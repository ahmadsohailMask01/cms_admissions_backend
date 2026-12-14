from django.utils.timezone import now
from microservices.fee_voucher.models import (
    FineOnAdmissionVoucher,
    AdmissionFeeVoucher
)
from microservices.application.models import (
    Selected_Applicants,
    Application_Form
)


def implement_fine_on_ams_vouchers():
    today = now().date()

    vouchers = AdmissionFeeVoucher.objects.filter(
        is_paid=0,
        due_date__lt=today      # due date is passed
    )

    for voucher in vouchers:
        fine_amount = 0

        # =========================
        # TRY: Selected Applicant
        # =========================
        if voucher.selected_applicant_id:
            selected_applicant = Selected_Applicants.objects.filter(
                id=voucher.selected_applicant_id
            ).first()

            if selected_applicant:
                fine = FineOnAdmissionVoucher.objects.filter(
                    campaign_id=selected_applicant.campaign_id,
                    department_id=selected_applicant.department_id
                ).first()

                if fine:
                    fine_amount = fine.fine_per_day

        # =========================
        # FALLBACK: Application Form
        # =========================
        if fine_amount == 0 and voucher.application_form_id:
            application_form = Application_Form.objects.filter(
                id=voucher.application_form_id
            ).first()

            if application_form:
                fine = FineOnAdmissionVoucher.objects.filter(
                    campaign_id=application_form.campaign_id
                ).order_by('id').first()

                if fine:
                    fine_amount = fine.fine_per_day

        # =========================
        # APPLY FINE (ONCE PER DAY)
        # =========================
        if (
            fine_amount > 0
        ):
            voucher.amount = (voucher.amount or 0) + fine_amount
            voucher.total_fine = (voucher.total_fine or 0) + fine_amount

            voucher.save(
                update_fields=[
                    'amount',
                    'total_fine'
                ]
            )