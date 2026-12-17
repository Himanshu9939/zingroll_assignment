from rest_framework import serializers
from .models import ActivityEvent, AppUser


class AppUserSerializer(serializers.ModelSerializer):
    event_count = serializers.IntegerField(read_only=True, required=False)

    class Meta:
        model = AppUser
        fields = [
            "id",
            "username",
            "email",
            "full_name",
            "country",
            "city",
            "device_type",
            "platform",
            "is_active",
            "created_at",
            "last_active_at",
            "event_count",
        ]


class ActivityEventSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    video_title = serializers.CharField(source="video.title", read_only=True, default=None)

    class Meta:
        model = ActivityEvent
        fields = [
            "id",
            "user",
            "username",
            "event_type",
            "video",
            "video_title",
            "search_query",
            "watch_duration_seconds",
            "session_id",
            "metadata",
            "created_at",
        ]
