from django.urls import path

from . import views

app_name = "discovery"

urlpatterns = [
    path("", views.meetup_list, name="list"),
    path("new/", views.plan_meetup, name="new"),
    path("<int:meetup_id>/rsvp/", views.rsvp_meetup, name="rsvp"),
    path("<int:meetup_id>/cancel/", views.cancel_meetup, name="cancel"),
]
