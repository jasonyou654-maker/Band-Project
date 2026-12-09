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


class ScoreReaction(models.Model):
    class Kind(models.TextChoices):
        FAVORITE = "favorite", "收藏"
        LIKE = "like", "点赞"

    score = models.ForeignKey("bands.Score", on_delete=models.CASCADE, related_name="reactions")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    kind = models.CharField(max_length=8, choices=Kind.choices)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("score", "user", "kind"), name="bands_unique_score_reaction")
        ]



class AccountEmail(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    address = models.EmailField(unique=True)


class BandSpace(models.Model):
    name = models.CharField(max_length=80)
    description = models.CharField(max_length=240, blank=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="band_spaces")
    invite_digest = models.CharField(max_length=64, null=True, unique=True)
    invite_expires = models.DateTimeField(null=True)

    def __str__(self):
        return self.name


class BandScore(models.Model):
    space = models.ForeignKey(BandSpace, on_delete=models.CASCADE, related_name="score_links")
    score = models.ForeignKey(Score, on_delete=models.CASCADE)
    added_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("space", "score"), name="bands_unique_space_score")
        ]


class BandInstrument(models.Model):
    space = models.ForeignKey(BandSpace, on_delete=models.CASCADE, related_name="instruments")
    member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    name = models.CharField(max_length=40)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("space", "member"), name="bands_unique_member_instrument")
        ]


class BandChart(models.Model):
    space = models.ForeignKey(BandSpace, on_delete=models.CASCADE, related_name="charts")
    title = models.CharField(max_length=120)
    notation = models.TextField(blank=True, max_length=16000)
    filename = models.CharField(max_length=255, blank=True)
    content = models.BinaryField(default=bytes)
    revision = models.PositiveIntegerField(default=1)
    updated_at = models.DateTimeField(auto_now=True)


class BandMessage(models.Model):
    space = models.ForeignKey(BandSpace, on_delete=models.CASCADE, related_name="chat")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    body = models.CharField(max_length=1000)
    sent_at = models.DateTimeField(auto_now_add=True)


class BandChartNote(models.Model):
    chart = models.ForeignKey(BandChart, on_delete=models.CASCADE, related_name="notes")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    revision = models.PositiveIntegerField()
    page = models.PositiveIntegerField()
    x = models.PositiveSmallIntegerField(null=True)
    y = models.PositiveSmallIntegerField(null=True)
    body = models.CharField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=("chart", "revision", "page"), name="bands_chart_note_page")]
