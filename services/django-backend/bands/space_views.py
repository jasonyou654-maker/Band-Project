import hashlib
import secrets
from datetime import timedelta
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from django import forms
from django.contrib import messages
from django.db import transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .detail_views import PREVIEW_TYPES
from .forms import ScoreFileField
from .models import BandChart, BandInstrument, BandMessage, BandSpace


class SpaceForm(forms.ModelForm):
    name = forms.CharField(label="乐队名称", max_length=80)
    description = forms.CharField(
        label="简介（选填）", max_length=240, required=False,
        widget=forms.Textarea(attrs={"rows": 2}),
    )

    class Meta:
        model = BandSpace
        fields = ("name", "description")


class JoinForm(forms.Form):
    code = forms.RegexField(r"^[A-Za-z0-9_-]{32}\Z", label="邀请码", max_length=32)


def login_redirect():
    return redirect("bands:band_login")


def space_list(request, *, create_form=None, join_form=None, status=200):
    return render(request, "bands/spaces.html", {
        "spaces": request.user.band_spaces.order_by("name", "pk"),
        "create_form": create_form if create_form is not None else SpaceForm(),
        "join_form": join_form if join_form is not None else JoinForm(),
    }, status=status)


@require_GET
@never_cache
def spaces(request):
    if not request.user.is_authenticated:
        return login_redirect()
    return space_list(request)


@require_POST
@never_cache
def create(request):
    if not request.user.is_authenticated:
        return login_redirect()
    form = SpaceForm(request.POST)
    if not form.is_valid():
        return space_list(request, create_form=form, status=400)
    with transaction.atomic():
        space = form.save(commit=False)
        space.owner = request.user
        space.save()
        space.members.add(request.user)
    return redirect("bands:space", space_id=space.pk)


def code_digest(code):
    return hashlib.sha256(code.encode()).hexdigest()


@require_POST
@never_cache
def join(request):
    if not request.user.is_authenticated:
        return login_redirect()
    form = JoinForm(request.POST)
    if form.is_valid():
        digest = code_digest(form.cleaned_data["code"])
        with transaction.atomic():
            candidates = BandSpace.objects.filter(invite_digest=digest, invite_expires__gt=timezone.now())
            space = candidates.first()
            if space is not None:
                if space.members.filter(pk=request.user.pk).exists():
                    return redirect("bands:space", space_id=space.pk)
                if candidates.update(invite_digest=None, invite_expires=None):
                    space.members.add(request.user)
                    return redirect("bands:space", space_id=space.pk)
        form.add_error("code", "邀请码无效、已使用或已过期。")
    return space_list(request, join_form=form, status=400)


def member_space(request, space_id):
    return get_object_or_404(request.user.band_spaces, pk=space_id)


def show_space(request, space, *, code=None, status=200):
    instruments = dict(space.instruments.values_list("member_id", "name"))
    members = [(member, instruments.get(member.pk)) for member in space.members.order_by("first_name", "pk")]
    return render(request, "bands/space.html", {
        "space": space,
        "charts": space.charts.defer("content", "notation").order_by("-updated_at", "-pk"),
        "code": code,
        "members": members,
        "instrument": instruments.get(request.user.pk, ""),
        "chat": recent_chat(space),
    }, status=status)


@require_GET
@never_cache
def detail(request, space_id):
    if not request.user.is_authenticated:
        return login_redirect()
    return show_space(request, member_space(request, space_id))


@require_POST
@never_cache
def invite(request, space_id):
    if not request.user.is_authenticated:
        return login_redirect()
    space = get_object_or_404(BandSpace, pk=space_id, owner=request.user)
    code = secrets.token_urlsafe(24)
    space.invite_digest = code_digest(code)
    space.invite_expires = timezone.now() + timedelta(days=1)
    space.save(update_fields=("invite_digest", "invite_expires"))
    return show_space(request, space, code=code)


class InstrumentForm(forms.Form):
    instrument = forms.CharField(max_length=40, required=False)


class MessageForm(forms.Form):
    body = forms.CharField(max_length=1000)


class ChartForm(forms.ModelForm):
    title = forms.CharField(label="曲谱标题", max_length=120)
    notation = forms.CharField(label="和弦、歌词或排练记谱", required=False, max_length=16000,
                               widget=forms.Textarea(attrs={"rows": 12}))
    file = ScoreFileField(label="上传或替换原谱（选填）", max_length=255, required=False)
    revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)

    class Meta:
        model = BandChart
        fields = ("title", "notation", "revision")

    def clean(self):
        data = super().clean()
        if not (data.get("notation") or data.get("file") or self.instance.filename):
            raise forms.ValidationError("请填写谱稿或附上曲谱文件。")
        return data


def back_to_space(space):
    return redirect("bands:space", space_id=space.pk)


@require_POST
@never_cache
def set_instrument(request, space_id):
    if not request.user.is_authenticated:
        return login_redirect()
    space = member_space(request, space_id)
    form = InstrumentForm(request.POST)
    if not form.is_valid():
        messages.error(request, "乐器分工最多 40 个字。")
    else:
        BandInstrument.objects.update_or_create(space=space, member=request.user,
                                                defaults={"name": form.cleaned_data["instrument"]})
    return back_to_space(space)


def recent_chat(space):
    return reversed(list(space.chat.select_related("author").order_by("-pk")[:50]))


@require_GET
@never_cache
def chat_history(request, space_id):
    if not request.user.is_authenticated:
        raise Http404
    space = member_space(request, space_id)
    return render(request, "bands/space_chat.html", {"chat": recent_chat(space)})


@require_POST
@never_cache
def send_chat(request, space_id):
    if not request.user.is_authenticated:
        return login_redirect()
    space = member_space(request, space_id)
    form = MessageForm(request.POST)
    if not form.is_valid():
        messages.error(request, "消息须为 1 至 1000 个字符。")
    else:
        space.chat.create(author=request.user, body=form.cleaned_data["body"])
    return redirect(reverse("bands:space", args=[space.pk]) + "#chat")


@require_http_methods(["GET", "POST"])
@never_cache
def chart(request, space_id, chart_id=None):
    if not request.user.is_authenticated:
        return login_redirect()
    space = member_space(request, space_id)
    item = get_object_or_404(space.charts.defer("content"), pk=chart_id) if chart_id else BandChart(space=space)
    form = ChartForm(instance=item, initial={"revision": item.revision})
    status = 200
    if request.method == "POST":
        form = ChartForm(request.POST, request.FILES, instance=item)
        status = 400
        if form.is_valid():
            data = form.cleaned_data
            changes = {"title": data["title"], "notation": data["notation"]}
            if upload := data["file"]:
                changes.update(filename=upload.name, content=upload.read())
            if chart_id:
                changed = space.charts.filter(pk=chart_id, revision=data["revision"]).update(
                    **changes, revision=data["revision"] + 1, updated_at=timezone.now()
                )
                if not changed:
                    form.add_error(None, "队友刚保存了新版。请在新标签打开当前版本，合并后再保存。")
                    status = 409
            else:
                item = space.charts.create(**changes)
                changed = True
            if changed:
                messages.success(request, "谱稿已保存。")
                return redirect("bands:space_chart", space_id=space.pk, chart_id=item.pk)
    previewable = Path(item.filename).suffix.lower() in CHART_PREVIEWS
    return render(request, "bands/chart.html", {
        "space": space, "item": item, "form": form, "previewable": previewable,
    }, status=status)


CHART_PREVIEWS = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}


@require_GET
@never_cache
def chart_file(request, space_id, chart_id, *, attachment=False):
    if not request.user.is_authenticated:
        return login_redirect()
    space = member_space(request, space_id)
    item = get_object_or_404(space.charts.exclude(filename=""), pk=chart_id)
    revision = request.GET.get("revision")
    if revision is not None and revision != str(item.revision):
        raise Http404
    extension = Path(item.filename).suffix.lower()
    content_type = PREVIEW_TYPES.get(extension, ("", None))[1]
    if not attachment and extension == ".mxl":
        try:
            with ZipFile(BytesIO(item.content)) as archive:
                if sum(entry.file_size for entry in archive.infolist()) > 20 * 1024 * 1024:
                    raise Http404
        except BadZipFile as error:
            raise Http404 from error
    if not attachment and not content_type:
        raise Http404
    response = FileResponse(BytesIO(item.content), filename=item.filename, as_attachment=attachment or extension in {".mxl", ".musicxml", ".xml"},
                            content_type=content_type or "application/octet-stream")
    response["X-Frame-Options"] = "SAMEORIGIN"
    response["X-Content-Type-Options"] = "nosniff"
    return response
