import json
from pathlib import Path

from django.core.management.base import BaseCommand
from videos.models import Video


LEGACY_INACCESSIBLE_PREFIX = "https://commondatastorage.googleapis.com/gtv-videos-bucket/"


class Command(BaseCommand):
    help = "Seeds the database with verified accessible open-source MP4 videos for the TikTok-style feed."

    def handle(self, *args, **options):
        removed_count, _ = Video.objects.filter(
            video_url__startswith=LEGACY_INACCESSIBLE_PREFIX
        ).delete()

        opensource_path = Path(__file__).resolve().parent / "opensource_videos.json"
        with opensource_path.open("r", encoding="utf-8") as f:
            videos_to_seed = json.load(f)

        created_count = 0
        updated_count = 0

        for item in videos_to_seed:
            _, created = Video.objects.update_or_create(
                video_url=item["video_url"],
                defaults={
                    "title": item["title"],
                    "description": item["description"],
                    "creator_handle": item["creator_handle"],
                    "creator_name": item["creator_name"],
                    "creator_avatar": "",
                    "thumbnail_url": item["thumbnail_url"],
                    "duration_seconds": item["duration_seconds"],
                    "tags": item["tags"],
                    "likes_count": item["likes_count"],
                    "views_count": item["views_count"],
                    "is_active": True,
                },
            )
            if created:
                created_count += 1
            else:
                updated_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed complete: {created_count} created, {updated_count} updated, "
                f"{removed_count} inaccessible removed "
                f"(total active: {Video.objects.filter(is_active=True).count()})."
            )
        )
