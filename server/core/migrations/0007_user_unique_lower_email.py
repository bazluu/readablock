from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0006_rename_verified_email_verified"),
    ]

    operations = [
        migrations.RunSQL(
            # Partial index: multiple users with a blank email are allowed
            # (LOWER('') would otherwise collide on one shared value).
            sql=(
                'CREATE UNIQUE INDEX "user_unique_lower_email" '
                'ON "auth_user" (LOWER("email")) WHERE "email" <> \'\';'
            ),
            reverse_sql='DROP INDEX "user_unique_lower_email";',
        ),
    ]
