from django.contrib.auth.models import User
from django.test import TestCase

from apps.hubs.models import Hub, HubMembership
from apps.locations.models import Location
from apps.notifications.models import Notification


class NotifyTestCase(TestCase):
    """me and pal share the Uma Musume Hub; other shares nothing; mod is staff."""

    def setUp(self):
        self.me = User.objects.create_user("me", first_name="Mia")
        self.pal = User.objects.create_user("pal", first_name="Pat")
        self.other = User.objects.create_user("other", first_name="Olly")
        self.mod = User.objects.create_user("mod", is_staff=True)
        self.hub = Hub.objects.create(name="Uma Musume", requested_by=self.pal, status=Hub.Status.APPROVED)
        for user in (self.me, self.pal):
            HubMembership.objects.create(user=user, hub=self.hub)
        self.library = Location.objects.get(name="Library")
        self.canteen = Location.objects.get(name="Canteen")
        self.client.force_login(self.me)

    def notes(self, user, kind=None):
        found = Notification.objects.filter(user=user)
        return found.filter(notif_type=kind) if kind else found
