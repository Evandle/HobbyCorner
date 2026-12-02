from datetime import timedelta

from django.db.models import Count, Exists, OuterRef, Q, Subquery
from django.utils import timezone

from apps.hubs.models import Hub, HubMembership
from apps.locations.models import Location

from .models import Meetup, MeetupRSVP

PLANNING_WINDOW = timedelta(days=14)   # how far ahead meetups can be planned and shown
STILL_OPEN_FOR = timedelta(hours=1)    # a meetup stays listed ("Happening now") this long after it starts
MAX_SHOWN = 50


def upcoming_meetups(user, hub_id=None, limit=MAX_SHOWN):
    """Meetups to show `user`: in Hubs they joined, or at the campus area on their
    profile (even in Hubs they haven't joined, so Discovery can introduce new Hubs).

    Each meetup carries: going, interested (counts), my_status (the user's own
    answer or None), is_member and is_nearby (True/False).
    """
    now = timezone.now()
    my_hubs = HubMembership.objects.filter(user=user).values("hub_id")
    my_places = Location.objects.filter(profiles__user=user).values("pk")
    status = MeetupRSVP.Status

    meetups = (
        Meetup.objects.filter(
            hub__status=Hub.Status.APPROVED,
            scheduled_time__gte=now - STILL_OPEN_FOR,
            scheduled_time__lte=now + PLANNING_WINDOW,
        )
        # Subqueries (not joins), so a meetup can never appear twice.
        .filter(Q(hub_id__in=my_hubs) | Q(location_id__in=my_places))
        .exclude(created_by__blocked_by__blocker=user)
        .select_related("hub", "location", "created_by")
        .annotate(
            going=Count("rsvps", filter=Q(rsvps__status=status.GOING)),
            interested=Count("rsvps", filter=Q(rsvps__status=status.INTERESTED)),
            my_status=Subquery(
                MeetupRSVP.objects.filter(meetup=OuterRef("pk"), user=user).values("status")[:1]
            ),
            is_member=Exists(HubMembership.objects.filter(hub=OuterRef("hub_id"), user=user)),
            is_nearby=Exists(
                Location.objects.filter(pk=OuterRef("location_id"), profiles__user=user)
            ),
        )
        .order_by("scheduled_time", "id")
    )
    if hub_id:
        meetups = meetups.filter(hub_id=hub_id)
    return meetups[:limit]
