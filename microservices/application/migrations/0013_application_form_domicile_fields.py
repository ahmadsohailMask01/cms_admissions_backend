from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('application', '0012_selected_applicants_program_group'),
    ]

    operations = [
        migrations.AddField(
            model_name='application_form',
            name='domicile_district',
            field=models.CharField(blank=True, max_length=100, null=True),
        ),
        migrations.AddField(
            model_name='application_form',
            name='district_province',
            field=models.CharField(blank=True, max_length=100, null=True),
        ),
        migrations.AddField(
            model_name='application_form',
            name='district_city',
            field=models.CharField(blank=True, max_length=100, null=True),
        ),
    ]
