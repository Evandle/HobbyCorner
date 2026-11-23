from django.contrib.auth.models import User
from datetime import timedelta

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.chat.models import Message
from apps.discovery.models import Meetup
from apps.locations.models import Location
from apps.hubs.models import Hub, HubMembership


class DashboardJoinedHubsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("member")
        self.owner = User.objects.create_user("owner")
        self.client.force_login(self.user)

    def make_hub(self, name, status=Hub.Status.APPROVED):
        return Hub.objects.create(name=name, status=status, requested_by=self.owner)

    def joined_names(self):
        response = self.client.get(reverse("home:home"))
        return [hub.name for hub in response.context["joined_hubs"]]

    def test_dashboard_lists_the_hubs_the_user_joined_alphabetically(self):
        for name in ("Uma Musume", "Cosplay Crafts"):
            HubMembership.objects.create(user=self.user, hub=self.make_hub(name))
        self.make_hub("Not Joined")
        self.assertEqual(self.joined_names(), ["Cosplay Crafts", "Uma Musume"])

    def test_dashboard_hides_hubs_that_are_not_approved(self):
        pending = self.make_hub("Pending Hub", status=Hub.Status.PENDING)
        HubMembership.objects.create(user=self.user, hub=pending)
        self.assertEqual(self.joined_names(), [])

    def test_dashboard_with_no_hubs_points_to_the_hub_list(self):
        response = self.client.get(reverse("home:home"))
        self.assertContains(response, reverse("hubs:list"))


class DashboardInterestsTests(TestCase):
    def test_dashboard_shows_the_interests_from_the_profile(self):
        from apps.profile.models import Interest, Profile

        user = User.objects.create_user("member")
        profile = Profile.objects.create(user=user, university_email="member@example.com")
        profile.interests.add(Interest.objects.create(name="Cosplay"))
        self.client.force_login(user)
        self.assertContains(self.client.get(reverse("home:home")), "Cosplay")


class DashboardActivityTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("member")
        self.other = User.objects.create_user("other")
        self.client.force_login(self.user)

    def hub(self, name, joined=True):
        hub = Hub.objects.create(name=name, requested_by=self.other, status=Hub.Status.APPROVED)
        if joined:
            HubMembership.objects.create(user=self.user, hub=hub)
        return hub

    def talk(self, hub, text, hours_ago=0):
        message = Message.objects.create(hub=hub, sender=self.other, content=text)
        if hours_ago:
            Message.objects.filter(pk=message.pk).update(created_at=timezone.now() - timedelta(hours=hours_ago))

    def counts(self):
        response = self.client.get(reverse("home:home"))
        return {hub.name: hub.recent_messages for hub in response.context["joined_hubs"]}

    def test_counts_are_messages_from_the_last_24_hours_in_hubs_you_joined(self):
        uma, pogo, away = self.hub("Uma Musume"), self.hub("Pokemon Go"), self.hub("Not Joined", joined=False)
        for n in range(3):
            self.talk(uma, f"fresh {n}", hours_ago=n)
        self.talk(uma, "yesterday", hours_ago=30)
        self.talk(away, "elsewhere")
        self.assertEqual(self.counts(), {"Pokemon Go": 0, "Uma Musume": 3})

    def test_the_card_lists_only_active_hubs_with_a_link_to_their_chat(self):
        uma, quiet = self.hub("Uma Musume"), self.hub("Quiet Hub")
        self.talk(uma, "hello")
        page = self.client.get(reverse("home:home"))
        self.assertContains(page, "Recent Hub activity")
        self.assertContains(page, reverse("chat:room", args=[uma.id]))
        self.assertNotContains(page, reverse("chat:room", args=[quiet.id]))

    def test_with_no_activity_the_card_says_so(self):
        self.hub("Quiet Hub")
        self.assertContains(self.client.get(reverse("home:home")), "No new messages in the last 24 hours")

    def test_query_count_does_not_grow_with_the_number_of_hubs(self):
        def queries():
            with CaptureQueriesContext(connection) as captured:
                self.client.get(reverse("home:home"))
            return len(captured)

        self.client.get(reverse("home:home"))  # first visit creates the profile
        baseline = queries()
        for n in range(6):
            self.talk(self.hub(f"Hub {n}"), "hi")
        self.assertEqual(queries(), baseline)


class DashboardNearbyTests(TestCase):
    def setUp(self):
        from apps.profile.models import Profile

        self.user = User.objects.create_user("member")
        self.other = User.objects.create_user("other")
        self.library = Location.objects.get(name="Library")
        self.canteen = Location.objects.get(name="Canteen")
        self.profile = Profile.objects.create(user=self.user, university_email="member@example.com")
        self.client.force_login(self.user)

    def hub(self, name, joined=True):
        hub = Hub.objects.create(name=name, requested_by=self.other, status=Hub.Status.APPROVED)
        if joined:
            HubMembership.objects.create(user=self.user, hub=hub)
        return hub

    def meetup(self, hub, hours=2, where=None):
        return Meetup.objects.create(
            hub=hub, created_by=self.other, location=where or self.canteen,
            scheduled_time=timezone.now() + timedelta(hours=hours),
        )

    def shown(self):
        return self.client.get(reverse("home:home")).context["nearby_meetups"]

    def test_the_card_shows_the_next_three_soonest_first(self):
        hub = self.hub("Uma Musume")
        made = [self.meetup(hub, hours=h) for h in (5, 1, 4, 2, 3)]
        self.assertEqual([m.pk for m in self.shown()], [made[1].pk, made[3].pk, made[4].pk])

    def test_it_follows_the_same_visibility_rules_as_the_discover_page(self):
        mine = self.meetup(self.hub("Uma Musume"))
        pogo = self.hub("Pokemon Go", joined=False)
        self.meetup(pogo, where=self.canteen)                       # not mine, not near me: hidden
        near = self.meetup(pogo, where=self.library, hours=3)       # not mine, but at my place
        self.profile.location = self.library
        self.profile.save()
        self.assertEqual([m.pk for m in self.shown()], [mine.pk, near.pk])

    def test_meetups_that_are_long_over_are_not_shown(self):
        self.meetup(self.hub("Uma Musume"), hours=-5)
        self.assertEqual(self.shown(), [])

    def test_the_card_links_to_discover_and_names_the_place(self):
        hub = self.hub("Uma Musume")
        self.meetup(hub, where=self.canteen)
        page = self.client.get(reverse("home:home"))
        self.assertContains(page, reverse("discovery:list"))
        self.assertContains(page, "Canteen")
        self.assertContains(page, f"{reverse('discovery:list')}?hub={hub.id}")

    def test_with_nothing_planned_the_card_says_so(self):
        self.assertContains(self.client.get(reverse("home:home")), "No meetups coming up")

    def test_query_count_does_not_grow_with_the_number_of_meetups(self):
        def queries():
            with CaptureQueriesContext(connection) as captured:
                self.client.get(reverse("home:home"))
            return len(captured)

        hub = self.hub("Uma Musume")
        self.meetup(hub)
        baseline = queries()
        for n in range(8):
            self.meetup(hub, hours=n + 3)
        self.assertEqual(queries(), baseline)
