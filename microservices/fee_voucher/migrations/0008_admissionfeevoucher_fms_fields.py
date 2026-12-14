from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("fee_voucher", "0007_remove_student_program_id_remove_student_session_id_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="admissionfeevoucher",
            name="fms_voucher_id",
            field=models.IntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="admissionfeevoucher",
            name="fms_voucher_code",
            field=models.CharField(blank=True, max_length=50, null=True),
        ),
    ]
