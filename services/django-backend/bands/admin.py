from django.contrib import admin

from .models import Score


@admin.register(Score)
class ScoreAdmin(admin.ModelAdmin):
    list_display = ("title", "instrument", "difficulty", "uploader", "downloads")
    list_filter = ("instrument", "difficulty", "is_example")
    search_fields = ("title", "artist", "uploader__username")
    readonly_fields = ("uploader", "filename", "downloads", "is_example")

    def has_add_permission(self, request):
        return False

    def get_queryset(self, request):
        return super().get_queryset(request).defer("content")
