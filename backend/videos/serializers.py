from rest_framework import serializers
from .models import Video


class VideoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Video
        fields = [
            "id",
            "title",
            "description",
            "creator_handle",
            "creator_name",
            "creator_avatar",
            "video_url",
            "thumbnail_url",
            "duration_seconds",
            "tags",
            "likes_count",
            "views_count",
            "created_at",
        ]
