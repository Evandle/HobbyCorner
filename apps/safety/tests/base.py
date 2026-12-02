from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from apps.hubs.models import Hub, HubMembership
from apps.safety.models import Block


class SafetyTestCase(TestCase):
    """me and pal share the Uma Musume Hub; stranger shares nothing; mod is staff."""

    def setUp(self):
        self.me = User.objects.create_user("me", first_name="Mia")
        self.pal = User.objects.create_user("pal", first_name="Pat")
        self.stranger = User.objects.create_user("stranger", first_name="Sid")
        self.mod = User.objects.create_user("mod", is_staff=True)
        self.hub = Hub.objects.create(name="Uma Musume", requested_by=self.pal, status=Hub.Status.APPROVED)
        for user in (self.me, self.pal):
            HubMembership.objects.create(user=user, hub=self.hub)
        self.client.force_login(self.me)

    def person_url(self, user):
        return reverse("safety:person", args=[user.username])

    def block(self, blocker, blocked):
        return Block.objects.create(blocker=blocker, blocked=blocked)
