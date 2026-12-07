from pathlib import Path

from django import forms

from .models import Score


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


class ScoreForm(forms.ModelForm):
    file = forms.FileField(max_length=255)
    share_permission = forms.BooleanField(
        error_messages={"required": "请确认你有权公开分享这份曲谱。"}
    )

    class Meta:
        model = Score
        fields = ("title", "artist", "instrument", "difficulty", "description")

    def clean_file(self):
        upload = self.cleaned_data["file"]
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
