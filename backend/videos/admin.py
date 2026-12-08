from django.contrib import admin
from .models import Video


@admin.register(Video)
class VideoAdmin(admin.ModelAdmin):
    list_display = ("title", "creator_handle", "duration_seconds", "views_count", "likes_count", "is_active")
    list_filter = ("is_active",)
    search_fields = ("title", "creator_handle", "description")
