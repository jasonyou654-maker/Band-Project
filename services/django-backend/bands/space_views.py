import hashlib
import secrets
from datetime import timedelta
from urllib.parse import urlencode

from django import forms
from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from .models import BandScore, BandSpace, Score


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
    return redirect(reverse("bands:index") + "?" + urlencode({"login": 1, "band": 1}))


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


def show_space(request, space, *, code=None):
    links = space.score_links.select_related("score").defer("score__content").order_by("-pk")
    return render(request, "bands/space.html", {
        "space": space,
        "links": links,
        "code": code,
        "members": space.members.order_by("first_name", "pk"),
    })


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


@require_POST
@never_cache
def add_score(request, space_id, score_id):
    if not request.user.is_authenticated:
        return login_redirect()
    space = member_space(request, space_id)
    score = get_object_or_404(Score.objects.only("pk"), pk=score_id)
    _, added = BandScore.objects.get_or_create(space=space, score=score, defaults={"added_by": request.user})
    messages.success(request, "已加入共享曲谱。" if added else "这份曲谱已在清单中。")
    return redirect("bands:space", space_id=space.pk)


@require_POST
@never_cache
def remove_score(request, space_id, score_id):
    if not request.user.is_authenticated:
        return login_redirect()
    space = member_space(request, space_id)
    links = space.score_links.filter(score_id=score_id)
    if space.owner_id != request.user.pk:
        links = links.filter(added_by=request.user)
    get_object_or_404(links).delete()
    return redirect("bands:space", space_id=space.pk)
