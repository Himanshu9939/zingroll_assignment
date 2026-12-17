from django.db.models import Count
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import ActivityEvent, AppUser
from .serializers import ActivityEventSerializer, AppUserSerializer


@api_view(["GET", "POST"])
def users_list_create(request):
    if request.method == "GET":
        qs = AppUser.objects.annotate(event_count=Count("activity_events"))
        country = request.query_params.get("country", "").strip()
        if country:
            qs = qs.filter(country__iexact=country)
        device_type = request.query_params.get("device_type", "").strip()
        if device_type:
            qs = qs.filter(device_type__iexact=device_type)
        platform = request.query_params.get("platform", "").strip()
        if platform:
            qs = qs.filter(platform__iexact=platform)
        limit = min(max(int(request.query_params.get("limit", 50)), 1), 200)
        return Response(AppUserSerializer(qs[:limit], many=True).data)

    serializer = AppUserSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    user = serializer.save()
    return Response(AppUserSerializer(user).data, status=status.HTTP_201_CREATED)


@api_view(["GET", "POST"])
def events_list_create(request):
    if request.method == "GET":
        qs = ActivityEvent.objects.select_related("user", "video")
        user_id = request.query_params.get("user_id", "").strip()
        if user_id:
            qs = qs.filter(user_id=user_id)
        username = request.query_params.get("username", "").strip()
        if username:
            qs = qs.filter(user__username__iexact=username)
        event_type = request.query_params.get("event_type", "").strip()
        if event_type:
            qs = qs.filter(event_type=event_type)
        limit = min(max(int(request.query_params.get("limit", 50)), 1), 200)
        return Response(ActivityEventSerializer(qs[:limit], many=True).data)

    serializer = ActivityEventSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    event = serializer.save()
    AppUser.objects.filter(id=event.user_id).update(last_active_at=timezone.now())
    return Response(ActivityEventSerializer(event).data, status=status.HTTP_201_CREATED)
