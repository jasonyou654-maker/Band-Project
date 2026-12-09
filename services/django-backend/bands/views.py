from io import BytesIO
from pathlib import Path

from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.http import FileResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .detail_views import PREVIEW_TYPES
from .forms import SCORE_TYPES, EmailRegistrationForm, ScoreForm
from .models import AccountEmail, Score, ScoreReaction


def identity(user):
    return {"name": user.first_name or user.username} if user.is_authenticated else None


def form_error(form):
    return JsonResponse({"error": next(iter(form.errors.values()))[0]}, status=400)


def score_data(score):
    author = "Studio17" if score.is_example else "社区成员"
    if score.uploader:
        author = score.uploader.first_name or score.uploader.username
    extension = Path(score.filename).suffix.lower()
    preview_kind = PREVIEW_TYPES.get(extension, ("", ""))[0]
    preview_url = None
    if preview_kind:
        route = "bands:pdf_thumbnail" if preview_kind == "pdf" else "bands:preview"
        preview_url = reverse(route, args=[score.pk])
    return {
        "id": score.pk,
        "title": score.title,
        "artist": score.artist,
        "instrument": score.instrument,
        "instrument_label": score.get_instrument_display(),
        "difficulty_label": score.get_difficulty_display(),
        "description": score.description,
        "author": author,
        "is_example": score.is_example,
        "format": extension[1:].upper(),
        "downloads": score.downloads,
        "preview_kind": preview_kind,
        "preview_url": preview_url,
        "detail_url": reverse("bands:detail", args=[score.pk]),
        "download_url": reverse("bands:download_score", args=[score.pk]),
    }


@require_GET
def home(request):
    if any(key in request.GET for key in ("login", "publish", "saved")):
        if request.GET.get("band") == "1":
            return redirect("bands:band_login")
        return redirect(reverse("bands:index") + "?" + request.GET.urlencode())
    return render(request, "bands/home.html")


@require_GET
@never_cache
@ensure_csrf_cookie
def band_login(request):
    if request.user.is_authenticated:
        return redirect("bands:spaces")
    return render_library(request, band_login=True)


@require_GET
@never_cache
@ensure_csrf_cookie
def index(request):
    return render_library(request)


@require_GET
@never_cache
@ensure_csrf_cookie
def account(request):
    if not request.user.is_authenticated:
        return redirect(reverse("bands:index") + "?login=1&account=1")
    return render_library(request, account_page=True)


def render_library(request, *, account_page=False, band_login=False):
    return render(request, "bands/index.html", {
        "account_page": account_page,
        "band_login": band_login,
        "bootstrap": {
            "band_login": band_login,
            "account_page": account_page,
            "account_email": request.user.email if account_page else "",
            "user": identity(request.user),
            "instruments": list(Score.Instrument.choices),
            "difficulties": list(Score.Difficulty.choices),
            "file_types": ",".join(SCORE_TYPES),
        },
    })


@require_http_methods(["GET", "POST"])
@never_cache
def scores(request):
    if request.method == "POST":
        if not request.user.is_authenticated:
            return JsonResponse({"error": "请先登录再发布曲谱。"}, status=401)
        form = ScoreForm(request.POST, request.FILES)
        if not form.is_valid():
            return form_error(form)
        score = form.save(commit=False)
        upload = form.cleaned_data["file"]
        score.uploader = request.user
        score.filename = upload.name
        score.content = upload.read()
        score.save()
        return JsonResponse({"score": score_data(score)}, status=201)

    queryset = Score.objects.defer("content").select_related("uploader")
    saved = request.GET.get("saved") == "1"
    uploaded = request.GET.get("mine") == "1"
    if (saved or uploaded) and not request.user.is_authenticated:
        return JsonResponse({"error": "请先登录查看个人曲谱。"}, status=401)
    if saved:
        queryset = queryset.filter(reactions__user=request.user, reactions__kind=ScoreReaction.Kind.FAVORITE)
    if uploaded:
        queryset = queryset.filter(uploader=request.user)
    query = request.GET.get("q", "").strip()[:120]
    instrument = request.GET.get("instrument", "")
    if query:
        queryset = queryset.filter(
            Q(title__icontains=query) | Q(artist__icontains=query) | Q(description__icontains=query)
        )
    if instrument:
        queryset = queryset.filter(instrument=instrument)
    ordering = ("-downloads", "-pk") if request.GET.get("sort") == "popular" else ("-pk",)
    page = Paginator(queryset.order_by(*ordering), 12).get_page(request.GET.get("page", 1))
    return JsonResponse({
        "scores": [score_data(score) for score in page],
        "total": page.paginator.count,
        "page": page.number,
        "pages": page.paginator.num_pages,
    })


@require_GET
@never_cache
def download_score(request, score_id):
    score = get_object_or_404(Score, pk=score_id)
    Score.objects.filter(pk=score.pk).update(downloads=F("downloads") + 1)
    return FileResponse(
        BytesIO(score.content),
        as_attachment=True,
        filename=score.filename,
        content_type="application/octet-stream",
    )


@require_POST
@never_cache
def sign_in(request):
    data = request.POST.copy()
    identifier = data.get("username", "").strip()
    if "@" in identifier and len(identifier) <= 254:
        account_email = AccountEmail.objects.select_related("user").filter(address=identifier.lower()).first()
        if account_email is not None:
            data["username"] = account_email.user.get_username()
    form = AuthenticationForm(request, data=data)
    if not form.is_valid():
        return JsonResponse({"error": "邮箱、用户名或密码有误。"}, status=400)
    login(request, form.get_user())
    return JsonResponse({"user": identity(request.user)})


@require_POST
@never_cache
def sign_up(request):
    email_registration = "email" in request.POST or not request.POST.get("username")
    form_class = EmailRegistrationForm if email_registration else UserCreationForm
    form = form_class(request.POST)
    if not form.is_valid():
        return form_error(form)
    try:
        with transaction.atomic():
            user = form.save()
    except IntegrityError:
        message = "这个邮箱已被使用。" if email_registration else "这个用户名已被使用。"
        return JsonResponse({"error": message}, status=400)
    login(request, user)
    return JsonResponse({"user": identity(user)}, status=201)


@require_POST
def sign_out(request):
    logout(request)
    return JsonResponse({"user": None})
