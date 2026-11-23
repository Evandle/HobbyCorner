from datetime import datetime, timedelta
from unittest import mock
from zoneinfo import ZoneInfo

from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from apps.discovery.models import Meetup, MeetupRSVP
from apps.discovery.queries import PLANNING_WINDOW

from .base import DiscoveryTestCase

URL = reverse("discovery:new")
STAMP = "%Y-%m-%dT%H:%M"


def when(**delta):
    return (timezone.localtime() + timedelta(**delta)).strftime(STAMP)


class PlanMeetupTestCase(DiscoveryTestCase):
    def plan(self, **overrides):
        data = {"hub": self.uma.pk, "location": self.canteen.pk, "scheduled_time": when(days=2)}
        data.update(overrides)
        return self.client.post(URL, data)


class AccessTests(PlanMeetupTestCase):
    def test_anonymous_visitors_are_sent_to_login(self):
        self.client.logout()
        self.assertRedirects(self.client.get(URL), f"{reverse('login:login')}?next={URL}")
        self.assertEqual(self.client.post(URL, {}).status_code, 302)
        self.assertFalse(Meetup.objects.exists())

    def test_people_in_no_hub_are_sent_to_find_one(self):
        self.client.force_login(self.stranger)
        self.assertRedirects(self.client.get(URL), reverse("hubs:list"), fetch_redirect_response=False)
        self.assertEqual(self.client.post(URL, {"hub": self.uma.pk}).status_code, 302)
        self.assertFalse(Meetup.objects.exists())


class FormTests(PlanMeetupTestCase):
    def test_only_your_own_approved_hubs_can_be_picked(self):
        self.make_hub("Waiting Hub", members=[self.member], status="pending")
        form = self.client.get(URL).context["form"]
        self.assertEqual([hub.name for hub in form.fields["hub"].queryset], ["Uma Musume"])

    def test_the_page_uses_a_date_time_picker_and_names_the_time_zone(self):
        page = self.client.get(URL)
        self.assertContains(page, 'type="datetime-local"')
        self.assertContains(page, timezone.get_current_timezone_name())

    def test_the_hub_can_be_preselected_from_the_link(self):
        form = self.client.get(URL, {"hub": self.uma.pk}).context["form"]
        self.assertEqual(form.initial.get("hub"), self.uma.pk)

    def test_a_nonsense_preselection_is_ignored(self):
        for bad in ("abc", "-1", "99999999999999999999", str(self.pogo.pk)):
            with self.subTest(hub=bad):
                response = self.client.get(URL, {"hub": bad})
                self.assertEqual(response.status_code, 200)
                self.assertIsNone(response.context["form"].initial.get("hub"))


class CreatingTests(PlanMeetupTestCase):
    def test_a_valid_plan_is_saved_and_the_planner_is_going(self):
        response = self.plan()
        self.assertRedirects(response, reverse("discovery:list"), fetch_redirect_response=False)
        meetup = Meetup.objects.get()
        self.assertEqual((meetup.hub, meetup.location, meetup.created_by), (self.uma, self.canteen, self.member))
        rsvp = MeetupRSVP.objects.get()
        self.assertEqual((rsvp.meetup, rsvp.user, rsvp.status), (meetup, self.member, MeetupRSVP.Status.GOING))

    def test_if_the_planners_answer_cannot_be_saved_no_half_planned_meetup_is_left(self):
        self.client.raise_request_exception = False
        with mock.patch("apps.discovery.views.MeetupRSVP.objects.create", side_effect=RuntimeError("boom")):
            response = self.plan()
        self.assertEqual(response.status_code, 500)
        self.assertFalse(Meetup.objects.exists())

    def test_the_planner_cannot_be_forged(self):
        self.plan(created_by=self.friend.pk)
        self.assertEqual(Meetup.objects.get().created_by, self.member)

    def test_you_cannot_plan_for_hubs_you_have_not_joined_or_that_are_not_approved(self):
        waiting = self.make_hub("Waiting Hub", members=[self.member], status="pending")
        for hub in (self.pogo, waiting):
            with self.subTest(hub=hub.name):
                self.assertIn("hub", self.plan(hub=hub.pk).context["form"].errors)
        self.assertFalse(Meetup.objects.exists())

    def test_a_place_is_required_and_must_exist(self):
        for bad in ("", "999999"):
            with self.subTest(location=bad):
                self.assertIn("location", self.plan(location=bad).context["form"].errors)
        self.assertFalse(Meetup.objects.exists())

    def test_the_time_must_be_in_the_future(self):
        self.assertIn("scheduled_time", self.plan(scheduled_time=when(hours=-1)).context["form"].errors)
        self.assertFalse(Meetup.objects.exists())

    def test_the_time_must_be_within_14_days(self):
        self.assertIn("scheduled_time", self.plan(scheduled_time=when(days=15)).context["form"].errors)
        self.assertEqual(self.plan(scheduled_time=when(days=13)).status_code, 302)

    def test_blank_or_garbled_times_are_refused(self):
        for bad in ("", "tomorrow", "2030-13-45T99:99"):
            with self.subTest(time=bad):
                self.assertIn("scheduled_time", self.plan(scheduled_time=bad).context["form"].errors)
        self.assertFalse(Meetup.objects.exists())

    def test_the_same_meetup_cannot_be_planned_twice(self):
        stamp = when(days=2)
        self.assertEqual(self.plan(scheduled_time=stamp).status_code, 302)
        response = self.plan(scheduled_time=stamp)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].non_field_errors())
        self.assertEqual(Meetup.objects.count(), 1)

    @override_settings(TIME_ZONE="Asia/Manila")
    def test_the_time_typed_is_read_in_the_sites_time_zone(self):
        local = datetime.now(ZoneInfo("Asia/Manila")).replace(hour=18, minute=0, second=0, microsecond=0) + timedelta(days=2)
        self.plan(scheduled_time=local.strftime(STAMP))
        self.assertEqual(Meetup.objects.get().scheduled_time, local)


class WindowConstantTests(DiscoveryTestCase):
    def test_planning_is_allowed_exactly_as_far_ahead_as_discovery_shows(self):
        self.assertEqual(PLANNING_WINDOW, timedelta(days=14))
