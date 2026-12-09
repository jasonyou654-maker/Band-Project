from contextlib import contextmanager
from io import BytesIO
from pathlib import Path

import pypdfium2 as pdfium
from django import forms
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .detail_views import PDF_RENDER_LOCK, PREVIEW_TYPES
from .space_views import login_redirect, member_space

RENDER_WIDTH = 1400
RENDER_HEIGHT = 1800


class NoteForm(forms.Form):
    body = forms.CharField(label="批注", max_length=1000, widget=forms.Textarea(attrs={"rows": 3}))
    revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    x = forms.IntegerField(min_value=0, max_value=1000, required=False, widget=forms.HiddenInput)
    y = forms.IntegerField(min_value=0, max_value=1000, required=False, widget=forms.HiddenInput)

    def clean(self):
        data = super().clean()
        if (data.get("x") is None) != (data.get("y") is None):
            raise forms.ValidationError("请重新选择批注位置。")
        return data


@contextmanager
def open_pdf(content):
    with PDF_RENDER_LOCK:
        try:
            with pdfium.PdfDocument(bytes(content)) as document:
                yield document
        except (pdfium.PdfiumError, ValueError, OverflowError) as error:
            raise Http404("PDF 无法读取。") from error


def get_chart(request, space_id, chart_id):
    space = member_space(request, space_id)
    return space, get_object_or_404(space.charts.defer("content"), pk=chart_id)


def reader_url(space_id, chart_id, page):
    return reverse("bands:space_reader", args=(space_id, chart_id, page))


@require_http_methods(["GET", "POST"])
@never_cache
def reader(request, space_id, chart_id, page=1):
    if not request.user.is_authenticated:
        return login_redirect()
    space, item = get_chart(request, space_id, chart_id)
    kind = PREVIEW_TYPES.get(Path(item.filename).suffix.lower(), ("", ""))[0]
    total = 1
    if kind == "pdf":
        try:
            with open_pdf(item.content) as document:
                total = len(document)
        except Http404:
            kind = ""
    if not 1 <= page <= total:
        raise Http404
    form = NoteForm(initial={"revision": item.revision})
    status = 200
    if request.method == "POST":
        form = NoteForm(request.POST)
        status = 400
        if form.is_valid():
            data = form.cleaned_data
            if data["x"] is not None and kind not in {"pdf", "image"}:
                form.add_error(None, "该格式仅支持整页批注。")
            else:
                with transaction.atomic():
                    current = space.charts.select_for_update().only("revision").get(pk=item.pk)
                    if current.revision == data["revision"] == item.revision:
                        item.notes.create(author=request.user, page=page, **data)
                        return redirect(reader_url(space.pk, item.pk, page) + "#annotations")
                form.add_error(None, "谱稿已更新。请打开当前版本后再提交批注。")
                status = 409

    notes = list(item.notes.filter(revision=item.revision, page=page).select_related("author").order_by("pk"))
    return render(request, "bands/reader.html", {
        "space": space, "item": item, "kind": kind, "page": page,
        "file_format": Path(item.filename).suffix[1:].upper(),
        "total": total, "form": form, "notes": notes,
        "previous": reader_url(space.pk, item.pk, page - 1) if page > 1 else None,
        "following": reader_url(space.pk, item.pk, page + 1) if page < total else None,
        "older_count": item.notes.exclude(revision=item.revision).count(),
    }, status=status)


@require_GET
@never_cache
def pdf_page(request, space_id, chart_id, revision, page):
    if not request.user.is_authenticated:
        raise Http404
    space = member_space(request, space_id)
    item = get_object_or_404(space.charts, pk=chart_id, revision=revision, filename__iendswith=".pdf")
    output = BytesIO()
    with open_pdf(item.content) as document:
        if not 1 <= page <= len(document):
            raise Http404
        sheet = document[page - 1]
        try:
            width, height = sheet.get_size()
            if not (0 < width < float("inf") and 0 < height < float("inf")):
                raise Http404
            bitmap = sheet.render(scale=min(RENDER_WIDTH / width, RENDER_HEIGHT / height))
            try:
                bitmap.to_pil().convert("RGB").save(output, format="JPEG", quality=92)
            finally:
                bitmap.close()
        finally:
            sheet.close()
    return HttpResponse(output.getvalue(), content_type="image/jpeg")


@require_POST
@never_cache
def remove_note(request, space_id, chart_id, note_id):
    if not request.user.is_authenticated:
        return login_redirect()
    space, item = get_chart(request, space_id, chart_id)
    note = get_object_or_404(item.notes, pk=note_id, author=request.user, revision=item.revision)
    page = note.page
    note.delete()
    return redirect(reader_url(space.pk, item.pk, page) + "#annotations")
