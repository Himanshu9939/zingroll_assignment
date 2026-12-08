import math
import random
import uuid

from django.db.models import F
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Video
from .serializers import VideoSerializer


@api_view(["GET"])
def health_check(request):
    return Response(
        {
            "status": "ok",
            "video_count": Video.objects.filter(is_active=True).count(),
        }
    )


@api_view(["GET"])
def feed_list(request):
    """
    Returns a shuffled, infinitely loopable feed of active videos.

    - If `seed` is omitted, a fresh random seed is generated so every API refresh
      produces a newly shuffled feed.
    - If `seed` is provided, the catalog is deterministically shuffled for that seed
      so pagination remains consistent within a scroll session.
    - When `page` exceeds `total_pages`, it wraps back to the top of the shuffled
      catalog (`cycle` increments), ensuring the feed never ends.
    """
    seed = (request.query_params.get("seed") or "").strip()
    if not seed:
        seed = uuid.uuid4().hex[:12]

    try:
        page = max(1, int(request.query_params.get("page", 1)))
    except ValueError:
        page = 1

    try:
        page_size = min(20, max(1, int(request.query_params.get("page_size", 5))))
    except ValueError:
        page_size = 5

    all_ids = list(Video.objects.filter(is_active=True).order_by("id").values_list("id", flat=True))
    total_count = len(all_ids)

    if total_count == 0:
        return Response(
            {
                "seed": seed,
                "page": page,
                "effective_page": 1,
                "page_size": page_size,
                "total_count": 0,
                "total_pages": 0,
                "cycle": 1,
                "looped": False,
                "next_page": None,
                "results": [],
            }
        )

    rng = random.Random(seed)
    rng.shuffle(all_ids)

    total_pages = math.ceil(total_count / page_size)
    cycle = ((page - 1) // total_pages) + 1
    effective_page = ((page - 1) % total_pages) + 1
    start = (effective_page - 1) * page_size
    end = start + page_size
    page_ids = all_ids[start:end]

    # If the last page has fewer than page_size items and total_count >= page_size,
    # we keep exact page slicing so every video appears once per cycle before looping.
    videos_by_id = {v.id: v for v in Video.objects.filter(id__in=page_ids)}
    ordered_videos = [videos_by_id[vid] for vid in page_ids if vid in videos_by_id]

    serializer = VideoSerializer(ordered_videos, many=True)

    return Response(
        {
            "seed": seed,
            "page": page,
            "effective_page": effective_page,
            "page_size": page_size,
            "total_count": total_count,
            "total_pages": total_pages,
            "cycle": cycle,
            "looped": page > total_pages,
            "next_page": page + 1,
            "results": serializer.data,
        }
    )


@api_view(["POST"])
def record_view(request, pk):
    video = get_object_or_404(Video, pk=pk, is_active=True)
    Video.objects.filter(pk=video.pk).update(views_count=F("views_count") + 1)
    video.refresh_from_db(fields=["views_count"])
    return Response({"id": str(video.id), "views_count": video.views_count}, status=status.HTTP_200_OK)


@api_view(["POST"])
def toggle_like(request, pk):
    video = get_object_or_404(Video, pk=pk, is_active=True)
    action = (request.data.get("action") or "like").lower()
    if action == "unlike":
        if video.likes_count > 0:
            Video.objects.filter(pk=video.pk, likes_count__gt=0).update(likes_count=F("likes_count") - 1)
    else:
        Video.objects.filter(pk=video.pk).update(likes_count=F("likes_count") + 1)
    video.refresh_from_db(fields=["likes_count"])
    return Response({"id": str(video.id), "likes_count": video.likes_count}, status=status.HTTP_200_OK)
