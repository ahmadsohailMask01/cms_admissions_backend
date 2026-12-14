from django.core.management.color import no_style
from django.db import migrations


def sync_sequences(apps, schema_editor):
    connection = schema_editor.connection
    if connection.vendor != "postgresql":
        return

    PreviousProgramLevels = apps.get_model("submit_application", "Previous_Program_Levels")
    PreviousPrograms = apps.get_model("submit_application", "Previous_Programs")
    sql_list = connection.ops.sequence_reset_sql(
        no_style(), [PreviousProgramLevels, PreviousPrograms]
    )
    if sql_list:
        with connection.cursor() as cursor:
            for sql in sql_list:
                cursor.execute(sql)


class Migration(migrations.Migration):

    dependencies = [
        ("submit_application", "0002_previous_program_levels_alter_previous_programs_name_and_more"),
    ]

    operations = [
        migrations.RunPython(sync_sequences, migrations.RunPython.noop),
    ]
