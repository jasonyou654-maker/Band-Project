from io import BytesIO
from pathlib import Path
from threading import Lock
from zipfile import BadZipFile, ZipFile

from django.contrib.staticfiles import finders
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.cache import cache_control, never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from .models import Score, ScoreReaction


PREVIEW_TYPES = {
    ".pdf": ("pdf", "application/pdf"),
    ".png": ("image", "image/png"),
    ".jpg": ("image", "image/jpeg"),
    ".jpeg": ("image", "image/jpeg"),
    ".musicxml": ("notation", "application/vnd.recordare.musicxml+xml"),
    ".xml": ("notation", "application/vnd.recordare.musicxml+xml"),
    ".mxl": ("notation", "application/vnd.recordare.musicxml"),
}


PDF_RENDER_LOCK = Lock()


def reaction_state(score, user):
    selected = set(score.reactions.filter(user=user).values_list("kind", flat=True)) if user.is_authenticated else set()
    return {
        "favorite": ScoreReaction.Kind.FAVORITE in selected,
        "like": ScoreReaction.Kind.LIKE in selected,
        "likes": score.reactions.filter(kind=ScoreReaction.Kind.LIKE).count(),
    }


@require_GET
@never_cache
@ensure_csrf_cookie
def detail(request, score_id):
    score = get_object_or_404(Score.objects.defer("content").select_related("uploader"), pk=score_id)
    extension = Path(score.filename).suffix.lower()
    vendor = "bands/vendor/opensheetmusicdisplay-2.1.2.min.js"
    return render(request, "bands/detail.html", {
        "score": score,
        "spaces": request.user.band_spaces.order_by("name", "pk") if request.user.is_authenticated else (),
        "format": extension[1:].upper(),
        "preview_kind": PREVIEW_TYPES.get(extension, ("", ""))[0],
        "reactions": reaction_state(score, request.user),
        "author": (score.uploader.first_name or score.uploader.username) if score.uploader else (
            "Studio17" if score.is_example else "社区成员"
        ),
        "osmd_local": vendor if finders.find(vendor) else None,
    })


@require_GET
def preview(request, score_id):
    score = get_object_or_404(Score, pk=score_id)
    extension = Path(score.filename).suffix.lower()
    if extension not in PREVIEW_TYPES:
        raise Http404
    if extension == ".mxl":
        try:
            with ZipFile(BytesIO(score.content)) as archive:
                if sum(entry.file_size for entry in archive.infolist()) > 20 * 1024 * 1024:
                    raise Http404
        except BadZipFile as error:
            raise Http404 from error
    response = FileResponse(BytesIO(score.content), filename=score.filename, content_type=PREVIEW_TYPES[extension][1])
    response["Content-Disposition"] = response.get("Content-Disposition", "inline")
    response["X-Content-Type-Options"] = "nosniff"
    response["X-Frame-Options"] = "SAMEORIGIN"
    return response


@require_GET
@cache_control(public=True, max_age=300)
def pdf_thumbnail(request, score_id):
    import pypdfium2 as pdfium

    score = get_object_or_404(Score, pk=score_id, filename__iendswith=".pdf")
    result = BytesIO()
    # PDFium calls must be serialized within each process.
    with PDF_RENDER_LOCK:
        try:
            with pdfium.PdfDocument(bytes(score.content)) as document:
                if not len(document):
                    raise Http404
                page = document[0]
                try:
                    width, height = page.get_size()
                    if not (0 < width < float("inf") and 0 < height < float("inf")):
                        raise Http404
                    bitmap = page.render(scale=min(720 / width, 1080 / height), draw_annots=False)
                    try:
                        bitmap.to_pil().convert("RGB").save(result, format="JPEG", quality=85)
                    finally:
                        bitmap.close()
                finally:
                    page.close()
        except (pdfium.PdfiumError, ValueError, OverflowError) as error:
            raise Http404 from error
    return HttpResponse(result.getvalue(), content_type="image/jpeg")


@require_POST
@never_cache
def reaction(request, score_id, kind):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "请先登录。"}, status=401)
    if kind not in ScoreReaction.Kind.values:
        raise Http404
    score = get_object_or_404(Score.objects.only("pk"), pk=score_id)
    selected = request.POST.get("selected")
    if selected not in {"0", "1"}:
        return JsonResponse({"error": "操作无效。"}, status=400)
    if selected == "1":
        score.reactions.get_or_create(user=request.user, kind=kind)
    else:
        score.reactions.filter(user=request.user, kind=kind).delete()
    return JsonResponse(reaction_state(score, request.user))
