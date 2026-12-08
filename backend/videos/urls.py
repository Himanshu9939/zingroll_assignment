from django.urls import path
from . import views

urlpatterns = [
    path("health/", views.health_check, name="health-check"),
    path("feed/", views.feed_list, name="feed-list"),
    path("videos/<uuid:pk>/view/", views.record_view, name="record-view"),
    path("videos/<uuid:pk>/like/", views.toggle_like, name="toggle-like"),
]
