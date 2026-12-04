from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0005_usermeta_free_access'),
    ]

    operations = [
        migrations.RenameField(
            model_name='usermeta',
            old_name='verified',
            new_name='email_verified',
        ),
    ]
