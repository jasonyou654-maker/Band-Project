from pathlib import Path
from uuid import uuid4

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from .models import AccountEmail, Score


SCORE_TYPES = {
    ".pdf": b"%PDF-",
    ".musicxml": None,
    ".xml": None,
    ".mxl": b"PK\x03\x04",
    ".mid": b"MThd",
    ".midi": b"MThd",
    ".png": b"\x89PNG\r\n\x1a\n",
    ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff",
}


class ScoreFileField(forms.FileField):
    def clean(self, data, initial=None):
        upload = super().clean(data, initial)
        if not upload:
            return upload
        extension = Path(upload.name).suffix.lower()
        if extension not in SCORE_TYPES:
            raise forms.ValidationError("请选择 PDF、MusicXML、MXL、MIDI、PNG 或 JPG。")
        if upload.size > 10 * 1024 * 1024:
            raise forms.ValidationError("曲谱文件不能超过 10 MB。")
        header = upload.read(4096)
        upload.seek(0)
        prefix = SCORE_TYPES[extension]
        if prefix is None:
            if b"<score-partwise" not in header and b"<score-timewise" not in header:
                raise forms.ValidationError("请选择有效的 MusicXML 曲谱。")
        elif not header.startswith(prefix):
            raise forms.ValidationError("文件内容与扩展名不符。")
        return upload


class ScoreForm(forms.ModelForm):
    file = ScoreFileField(max_length=255)
    share_permission = forms.BooleanField(
        error_messages={"required": "请确认你有权公开分享这份曲谱。"}
    )

    class Meta:
        model = Score
        fields = ("title", "artist", "instrument", "difficulty", "description")

class EmailRegistrationForm(UserCreationForm):
    email = forms.EmailField(max_length=254)
    first_name = forms.CharField(max_length=40)

    class Meta(UserCreationForm.Meta):
        fields = ("email", "first_name")

    def clean_email(self):
        address = self.cleaned_data["email"].lower()
        if get_user_model().objects.filter(email__iexact=address).exists():
            raise forms.ValidationError("这个邮箱已被使用。")
        return address

    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = uuid4().hex
        if commit:
            user.save()
            AccountEmail.objects.create(user=user, address=user.email)
        return user
