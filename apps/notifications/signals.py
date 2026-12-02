"""Who gets told what. Other features never import this app: it listens for what they save.

- A new rating          -> the person rated (the score, never who gave it)
- A report is decided   -> the reporter; and the reported person too if it was upheld
- A new meetup          -> members of its Hub and people at its campus area (not the planner,
                           not anyone who blocked the planner, not inactive accounts)
Chat messages are deliberately not notified: the live chat already shows them.
"""
from django.contrib.auth.models import User
from django.db.models import Q
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from apps.discovery.models import Meetup
from apps.hubs.models import HubMembership
from apps.profile.models import Profile
from apps.ratings.models import Rating
from apps.safety.models import Report

from .models import Notification

Type = Notification.Type


def _clip(text):
    return text[:255]


@receiver(post_save, sender=Rating, dispatch_uid="notifications.rating")
def rating_received(sender, instance, created, **kwargs):
    if created:  # changing an existing rating stays quiet
        Notification.objects.create(
            user=instance.rated_user,
            notif_type=Type.RATING_UPDATE,
            message=f"You received a new rating: {instance.score} out of 5.",
        )


@receiver(post_save, sender=Report, dispatch_uid="notifications.report")
def report_decided(sender, instance, created, update_fields, **kwargs):
    # Filing a report notifies nobody; only a moderator's decision (saved as a status change) does.
    if created or not update_fields or "status" not in update_fields:
        return
    about = instance.reported_user.username
    if instance.status == Report.Status.REVIEWED:
        Notification.objects.create(
            user=instance.reporter, notif_type=Type.REPORT_UPDATE,
            message=f"Your report about {about} was reviewed and upheld.",
        )
        Notification.objects.create(
            user=instance.reported_user, notif_type=Type.REPORT_UPDATE,
            message="A report about you was upheld by a moderator. Your trust rating dropped by 10 points.",
        )
    elif instance.status == Report.Status.DISMISSED:
        Notification.objects.create(
            user=instance.reporter, notif_type=Type.REPORT_UPDATE,
            message=f"Your report about {about} was reviewed and dismissed.",
        )


@receiver(post_save, sender=Meetup, dispatch_uid="notifications.meetup")
def meetup_planned(sender, instance, created, **kwargs):
    if not created:
        return
    members = HubMembership.objects.filter(hub_id=instance.hub_id).values("user_id")
    neighbours = Profile.objects.filter(location_id=instance.location_id).values("user_id")
    audience = (
        User.objects.filter(is_active=True)
        .filter(Q(pk__in=members) | Q(pk__in=neighbours))  # subqueries: nobody is listed twice
        .exclude(pk=instance.created_by_id)
        .exclude(blocks_made__blocked_id=instance.created_by_id)
        .values_list("pk", flat=True)
    )
    when = timezone.localtime(instance.scheduled_time).strftime("%a %b %d, %I:%M %p")
    text = _clip(f"New meetup: {instance.hub.name} at {instance.location.name}, {when}.")
    Notification.objects.bulk_create(
        [Notification(user_id=pk, notif_type=Type.DISCOVERY_MATCH, message=text) for pk in audience]
    )
