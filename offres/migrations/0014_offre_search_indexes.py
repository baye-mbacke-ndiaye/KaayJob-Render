from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("offres", "0013_actionadmin"),
    ]

    operations = [
        migrations.AddIndex(
            model_name="offre",
            index=models.Index(fields=["statut", "date_limite"], name="offre_public_idx"),
        ),
        migrations.AddIndex(
            model_name="offre",
            index=models.Index(fields=["type_contrat", "date_limite"], name="offre_type_idx"),
        ),
        migrations.AddIndex(
            model_name="offre",
            index=models.Index(fields=["localisation", "date_limite"], name="offre_lieu_idx"),
        ),
    ]
