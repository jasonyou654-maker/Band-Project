from django.conf import settings
from django.db import models


class Score(models.Model):
    class Instrument(models.TextChoices):
        BAND = "band", "乐队总谱"
        KEYS = "keys", "键盘"
        GUITAR = "guitar", "吉他"
        BASS = "bass", "贝斯"
        DRUMS = "drums", "鼓"
        VOICE = "voice", "人声"
        OTHER = "other", "其他"

    class Difficulty(models.TextChoices):
        BEGINNER = "beginner", "入门"
        INTERMEDIATE = "intermediate", "进阶"
        ADVANCED = "advanced", "高阶"

    title = models.CharField(max_length=120)
    artist = models.CharField(max_length=120, blank=True)
    instrument = models.CharField(max_length=12, choices=Instrument.choices)
    difficulty = models.CharField(max_length=12, choices=Difficulty.choices)
    description = models.CharField(max_length=500, blank=True)
    uploader = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    is_example = models.BooleanField(default=False)
    filename = models.CharField(max_length=255)
    content = models.BinaryField()
    downloads = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.title
