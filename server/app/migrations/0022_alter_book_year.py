from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("app", "0021_bookcollection"),
    ]

    operations = [
        migrations.AlterField(
            model_name="book",
            name="year",
            field=models.IntegerField(null=True),
        ),
    ]
