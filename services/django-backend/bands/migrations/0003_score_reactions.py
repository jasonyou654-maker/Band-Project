import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("bands", "0002_example_scores"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="ScoreReaction",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.CharField(choices=[("favorite", "收藏"), ("like", "点赞")], max_length=8)),
                ("score", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="reactions", to="bands.score")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(fields=("score", "user", "kind"), name="bands_unique_score_reaction"),
                ],
            },
        ),
    ]
