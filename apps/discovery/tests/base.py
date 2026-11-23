from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone

from apps.discovery.models import Meetup, MeetupRSVP
from apps.hubs.models import Hub, HubMembership
from apps.locations.models import Location
from apps.profile.models import Profile


class DiscoveryTestCase(TestCase):
    """member + friend are in Uma Musume; only friend is in Pokemon Go; stranger is in neither."""

    def setUp(self):
        self.member = User.objects.create_user("member", first_name="Mia")
        self.friend = User.objects.create_user("friend", first_name="Fred")
        self.stranger = User.objects.create_user("stranger")
        self.library = Location.objects.get(name="Library")
        self.canteen = Location.objects.get(name="Canteen")
        self.uma = self.make_hub("Uma Musume", members=[self.member, self.friend])
        self.pogo = self.make_hub("Pokemon Go", members=[self.friend])
        self.client.force_login(self.member)

    def make_hub(self, name, members=(), status=Hub.Status.APPROVED):
        hub = Hub.objects.create(name=name, requested_by=self.friend, status=status)
        for user in members:
            HubMembership.objects.create(user=user, hub=hub)
        return hub

    def meetup(self, hub=None, where=None, hours=2, by=None):
        return Meetup.objects.create(
            hub=hub or self.uma,
            created_by=by or self.friend,
            location=where or self.canteen,
            scheduled_time=timezone.now() + timedelta(hours=hours),
        )

    def rsvp(self, user, meetup, status=MeetupRSVP.Status.GOING):
        return MeetupRSVP.objects.create(meetup=meetup, user=user, status=status)

    def set_my_place(self, location):
        Profile.objects.update_or_create(
            user=self.member,
            defaults={"university_email": "member@example.com", "location": location},
        )
