from django.contrib import admin
from .models import ActivityEvent, AppUser


@admin.register(AppUser)
class AppUserAdmin(admin.ModelAdmin):
    list_display = ("username", "email", "country", "city", "device_type", "platform", "is_active", "last_active_at")
    list_filter = ("device_type", "platform", "country", "is_active")
    search_fields = ("username", "email", "full_name", "city")


@admin.register(ActivityEvent)
class ActivityEventAdmin(admin.ModelAdmin):
    list_display = ("user", "event_type", "video", "search_query", "watch_duration_seconds", "session_id", "created_at")
    list_filter = ("event_type", "created_at")
    search_fields = ("user__username", "user__email", "search_query", "session_id")
    raw_id_fields = ("user", "video")
