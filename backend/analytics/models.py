import uuid
from django.db import models
from django.utils import timezone


class AppUser(models.Model):
    DEVICE_CHOICES = [
        ("mobile", "Mobile"),
        ("tablet", "Tablet"),
        ("desktop", "Desktop"),
    ]
    PLATFORM_CHOICES = [
        ("ios", "iOS"),
        ("android", "Android"),
        ("web", "Web"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    username = models.CharField(max_length=64, unique=True, db_index=True)
    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=120, blank=True, default="")
    country = models.CharField(max_length=64, blank=True, default="")
    city = models.CharField(max_length=64, blank=True, default="")
    device_type = models.CharField(max_length=16, choices=DEVICE_CHOICES, default="mobile")
    platform = models.CharField(max_length=16, choices=PLATFORM_CHOICES, default="android")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    last_active_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-last_active_at"]
        verbose_name = "App User"
        verbose_name_plural = "App Users"

    def __str__(self) -> str:
        return f"{self.username} ({self.email})"


class ActivityEvent(models.Model):
    EVENT_SEARCH = "search"
    EVENT_VIEW = "view"
    EVENT_LIKE = "like"
    EVENT_UNLIKE = "unlike"
    EVENT_WATCH_TIME = "watch_time"
    EVENT_SHARE = "share"
    EVENT_SKIP = "skip"
    EVENT_SCROLL = "scroll"
    EVENT_PAGE_LOAD = "page_load"
    EVENT_SHUFFLE = "shuffle"
    EVENT_FILTER = "filter"
    EVENT_SIGNUP = "signup"
    EVENT_LOGIN = "login"
    EVENT_LOGOUT = "logout"
    EVENT_PROFILE_UPDATE = "profile_update"

    EVENT_TYPE_CHOICES = [
        # Search
        (EVENT_SEARCH, "Search"),
        # Video engagement
        (EVENT_VIEW, "View"),
        (EVENT_LIKE, "Like"),
        (EVENT_UNLIKE, "Unlike"),
        (EVENT_WATCH_TIME, "Watch Time"),
        (EVENT_SHARE, "Share"),
        (EVENT_SKIP, "Skip"),
        # Feed & navigation
        (EVENT_SCROLL, "Scroll"),
        (EVENT_PAGE_LOAD, "Page Load"),
        (EVENT_SHUFFLE, "Shuffle"),
        (EVENT_FILTER, "Filter"),
        # Session & account
        (EVENT_SIGNUP, "Signup"),
        (EVENT_LOGIN, "Login"),
        (EVENT_LOGOUT, "Logout"),
        (EVENT_PROFILE_UPDATE, "Profile Update"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        AppUser,
        on_delete=models.CASCADE,
        related_name="activity_events",
    )
    event_type = models.CharField(
        max_length=32,
        choices=EVENT_TYPE_CHOICES,
        db_index=True,
    )
    video = models.ForeignKey(
        "videos.Video",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activity_events",
    )
    search_query = models.CharField(max_length=255, blank=True, default="", db_index=True)
    watch_duration_seconds = models.PositiveIntegerField(null=True, blank=True)
    session_id = models.CharField(max_length=64, blank=True, default="", db_index=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "-created_at"], name="idx_event_user_created"),
            models.Index(fields=["event_type", "-created_at"], name="idx_event_type_created"),
        ]

    def __str__(self) -> str:
        return f"{self.user.username} • {self.event_type} @ {self.created_at:%Y-%m-%d %H:%M}"
