import json
from pathlib import Path

from django.core.management.base import BaseCommand
from videos.models import Video


SAMPLE_VIDEOS = [
    {
        "title": "For Bigger Blazes",
        "description": "High-energy action reel showcasing fiery visuals and crisp motion.",
        "creator_handle": "@blazestudio",
        "creator_name": "Blaze Studio",
        "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerBlazes.mp4",
        "thumbnail_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/images/ForBiggerBlazes.jpg",
        "duration_seconds": 15,
        "tags": ["action", "cinema", "trending"],
        "likes_count": 1420,
        "views_count": 18400,
    },
    {
        "title": "For Bigger Escapes",
        "description": "Scenic getaway vibes and smooth transitions for your weekend escape.",
        "creator_handle": "@wanderlust_hq",
        "creator_name": "Wanderlust HQ",
        "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerEscapes.mp4",
        "thumbnail_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/images/ForBiggerEscapes.jpg",
        "duration_seconds": 15,
        "tags": ["travel", "escape", "vibes"],
        "likes_count": 980,
        "views_count": 12300,
    },
    {
        "title": "For Bigger Fun",
        "description": "Playful moments, bright colors, and fast-paced cuts.",
        "creator_handle": "@funfactory",
        "creator_name": "Fun Factory",
        "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerFun.mp4",
        "thumbnail_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/images/ForBiggerFun.jpg",
        "duration_seconds": 60,
        "tags": ["fun", "comedy", "shorts"],
        "likes_count": 2150,
        "views_count": 31900,
    },
    {
        "title": "For Bigger Joyrides",
        "description": "Hit the open road with sleek tracking shots and upbeat pacing.",
        "creator_handle": "@drivepulse",
        "creator_name": "Drive Pulse",
        "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerJoyrides.mp4",
        "thumbnail_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/images/ForBiggerJoyrides.jpg",
        "duration_seconds": 15,
        "tags": ["cars", "roadtrip", "speed"],
        "likes_count": 3100,
        "views_count": 44200,
    },
    {
        "title": "For Bigger Meltdowns",
        "description": "Dramatic slow-mo and unexpected twists packed into 15 seconds.",
        "creator_handle": "@plot_twist",
        "creator_name": "Plot Twist",
        "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerMeltdowns.mp4",
        "thumbnail_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/images/ForBiggerMeltdowns.jpg",
        "duration_seconds": 15,
        "tags": ["drama", "slowmo", "viral"],
        "likes_count": 875,
        "views_count": 9600,
    },
    {
        "title": "We Are Going On Bullrun",
        "description": "Momentum, energy, and market-style hype in a quick clip.",
        "creator_handle": "@bullrun_daily",
        "creator_name": "Bullrun Daily",
        "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/WeAreGoingOnBullrun.mp4",
        "thumbnail_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/images/WeAreGoingOnBullrun.jpg",
        "duration_seconds": 47,
        "tags": ["hype", "sports", "energy"],
        "likes_count": 1640,
        "views_count": 22700,
    },
    {
        "title": "Subaru Outback On Street And Dirt",
        "description": "From city streets to dusty trails—all-terrain showcase.",
        "creator_handle": "@trailcraft",
        "creator_name": "Trail Craft",
        "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/SubaruOutbackOnStreetAndDirt.mp4",
        "thumbnail_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/images/SubaruOutbackOnStreetAndDirt.jpg",
        "duration_seconds": 59,
        "tags": ["adventure", "offroad", "auto"],
        "likes_count": 2490,
        "views_count": 38500,
    },
    {
        "title": "Volkswagen GTI Review",
        "description": "Quick hot-hatch breakdown with crisp exhaust notes and cornering.",
        "creator_handle": "@hatchback_lab",
        "creator_name": "Hatchback Lab",
        "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/VolkswagenGTIReview.mp4",
        "thumbnail_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/images/VolkswagenGTIReview.jpg",
        "duration_seconds": 59,
        "tags": ["cars", "review", "tech"],
        "likes_count": 1920,
        "views_count": 27400,
    },
    {
        "title": "What Car Can You Get For A Grand",
        "description": "Budget car hunt challenge: can you actually find a gem?",
        "creator_handle": "@budget_wheels",
        "creator_name": "Budget Wheels",
        "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/WhatCarCanYouGetForAGrand.mp4",
        "thumbnail_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/images/WhatCarCanYouGetForAGrand.jpg",
        "duration_seconds": 59,
        "tags": ["challenge", "budget", "story"],
        "likes_count": 4120,
        "views_count": 61200,
    },
    {
        "title": "Big Buck Bunny Clip",
        "description": "Classic 3D animated short featuring vibrant forest scenes.",
        "creator_handle": "@blender_open",
        "creator_name": "Blender Open Movie",
        "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4",
        "thumbnail_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/images/BigBuckBunny.jpg",
        "duration_seconds": 60,
        "tags": ["animation", "3d", "classic"],
        "likes_count": 5300,
        "views_count": 89000,
    },
]


class Command(BaseCommand):
    help = "Seeds the database with sample and open-source MP4 videos for the TikTok-style feed."

    def handle(self, *args, **options):
        created_count = 0
        updated_count = 0

        videos_to_seed = list(SAMPLE_VIDEOS)
        opensource_path = Path(__file__).resolve().parent / "opensource_videos.json"
        if opensource_path.exists():
            with opensource_path.open("r", encoding="utf-8") as f:
                videos_to_seed.extend(json.load(f))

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
                f"Seed complete: {created_count} created, {updated_count} updated "
                f"(total active: {Video.objects.filter(is_active=True).count()})."
            )
        )
