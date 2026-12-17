from django.urls import path
from . import views

urlpatterns = [
    path("users/", views.users_list_create, name="analytics-users"),
    path("events/", views.events_list_create, name="analytics-events"),
]
