from django.conf import settings
from django.contrib.auth.models import User
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.discovery.models import MeetupRSVP

from .base import DiscoveryTestCase

URL = reverse("discovery:list")


class AccessTests(DiscoveryTestCase):
    def test_anonymous_visitors_are_sent_to_login(self):
        self.client.logout()
        self.assertRedirects(self.client.get(URL), f"{reverse('login:login')}?next={URL}")


class ContentTests(DiscoveryTestCase):
    def test_a_card_shows_the_hub_place_planner_and_counts(self):
        meetup = self.meetup(hub=self.uma, where=self.canteen, by=self.friend)
        self.rsvp(self.friend, meetup, MeetupRSVP.Status.GOING)
        self.rsvp(self.member, meetup, MeetupRSVP.Status.INTERESTED)
        page = self.client.get(URL)
        for text in ("Uma Musume", "Canteen", "Fred", "1 going", "1 interested"):
            self.assertContains(page, text)

    def test_who_is_coming_is_never_shown(self):
        meetup = self.meetup()
        self.rsvp(User.objects.create_user("zed", first_name="Zedrick"), meetup)
        page = self.client.get(URL)
        self.assertNotContains(page, "Zedrick")
        self.assertNotContains(page, "zed")

    def test_nearby_meetups_in_hubs_you_have_not_joined_are_marked_and_invite_you_in(self):
        self.set_my_place(self.library)
        self.meetup(hub=self.pogo, where=self.library)
        page = self.client.get(URL)
        self.assertContains(page, "Near you")
        self.assertContains(page, "Join Hub to RSVP")
        self.assertContains(page, reverse("hubs:detail", args=[self.pogo.id]))

    def test_a_meetup_that_has_started_says_so(self):
        self.meetup(hours=-0.5)
        self.assertContains(self.client.get(URL), "Happening now")

    def test_an_empty_list_says_so(self):
        self.assertContains(self.client.get(URL), "No meetups")

    def test_people_with_no_campus_area_are_nudged_to_set_one(self):
        profile_url = reverse("profile:profile")
        self.assertContains(self.client.get(URL), profile_url)
        self.set_my_place(self.library)
        self.assertNotContains(self.client.get(URL), "Set your campus area")

    def test_the_page_names_the_time_zone_the_times_are_in(self):
        self.meetup()
        self.assertContains(self.client.get(URL), settings.TIME_ZONE)

    def test_cards_use_article_header_and_definition_list(self):
        self.meetup()
        html = self.client.get(URL).content.decode()
        for tag in ("<article", "<header", "<dl"):
            with self.subTest(tag=tag):
                self.assertIn(tag, html)
        self.assertEqual(html.count("<h1"), 1)


class HubFilterTests(DiscoveryTestCase):
    def test_a_valid_filter_shows_only_that_hubs_meetups(self):
        self.set_my_place(self.library)
        self.meetup(hub=self.uma, where=self.canteen)
        self.meetup(hub=self.pogo, where=self.library)
        page = self.client.get(URL, {"hub": self.uma.id})
        self.assertEqual([m.hub_id for m in page.context["meetups"]], [self.uma.id])
        self.assertContains(page, "Uma Musume")

    def test_nonsense_filters_are_ignored_not_fatal(self):
        self.meetup()
        for bad in ("abc", "-5", "0", "99999999999999999999", "1; DROP TABLE hubs"):
            with self.subTest(hub=bad):
                response = self.client.get(URL, {"hub": bad})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(len(response.context["meetups"]), 1)


class QueryCountTests(DiscoveryTestCase):
    def test_query_count_does_not_grow_with_the_number_of_meetups(self):
        def queries():
            with CaptureQueriesContext(connection) as captured:
                self.client.get(URL)
            return len(captured)

        self.rsvp(self.friend, self.meetup())
        baseline = queries()
        for n in range(8):
            self.rsvp(self.friend, self.meetup(hours=n + 3))
        self.assertEqual(queries(), baseline)
