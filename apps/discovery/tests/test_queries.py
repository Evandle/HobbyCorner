from datetime import timedelta

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.discovery.models import Meetup, MeetupRSVP
from apps.discovery.queries import MAX_SHOWN, upcoming_meetups
from apps.hubs.models import Hub

from .base import DiscoveryTestCase


class VisibilityTests(DiscoveryTestCase):
    def ids(self, **kwargs):
        return [m.pk for m in upcoming_meetups(self.member, **kwargs)]

    def test_meetups_in_hubs_you_joined_show_up_wherever_they_are(self):
        meetup = self.meetup(hub=self.uma, where=self.canteen)
        self.assertEqual(self.ids(), [meetup.pk])

    def test_meetups_at_your_place_show_up_even_in_hubs_you_have_not_joined(self):
        self.set_my_place(self.library)
        meetup = self.meetup(hub=self.pogo, where=self.library)
        found = list(upcoming_meetups(self.member))
        self.assertEqual([m.pk for m in found], [meetup.pk])
        self.assertTrue(found[0].is_nearby)
        self.assertFalse(found[0].is_member)

    def test_other_places_in_hubs_you_have_not_joined_stay_hidden(self):
        self.set_my_place(self.library)
        self.meetup(hub=self.pogo, where=self.canteen)
        self.assertEqual(self.ids(), [])

    def test_a_meetup_that_is_both_yours_and_nearby_appears_once(self):
        self.set_my_place(self.library)
        meetup = self.meetup(hub=self.uma, where=self.library)
        self.assertEqual(self.ids(), [meetup.pk])

    def test_without_a_profile_only_your_hubs_count(self):
        self.meetup(hub=self.pogo, where=self.library)
        mine = self.meetup(hub=self.uma, where=self.library)
        self.assertEqual(self.ids(), [mine.pk])

    def test_hubs_that_are_not_approved_never_show_up(self):
        for status in (Hub.Status.PENDING, Hub.Status.REJECTED):
            hub = self.make_hub(f"Hub {status}", members=[self.member], status=status)
            self.meetup(hub=hub)
        self.assertEqual(self.ids(), [])

    def test_a_hub_filter_narrows_the_list(self):
        self.set_my_place(self.library)
        in_uma = self.meetup(hub=self.uma)
        self.meetup(hub=self.pogo, where=self.library)
        self.assertEqual(self.ids(hub_id=self.uma.id), [in_uma.pk])


class WindowTests(DiscoveryTestCase):
    def listed(self, hours):
        meetup = self.meetup(hours=hours)
        found = meetup.pk in [m.pk for m in upcoming_meetups(self.member)]
        meetup.delete()
        return found

    def test_a_meetup_that_started_up_to_an_hour_ago_is_still_listed(self):
        self.assertTrue(self.listed(-0.5))

    def test_older_ones_are_gone(self):
        self.assertFalse(self.listed(-2))

    def test_up_to_14_days_ahead_is_listed_and_further_is_not(self):
        self.assertTrue(self.listed(24 * 13))
        self.assertFalse(self.listed(24 * 15))


class OrderingAndLimitTests(DiscoveryTestCase):
    def test_soonest_first(self):
        late, soon, middle = self.meetup(hours=5), self.meetup(hours=1), self.meetup(hours=3)
        self.assertEqual([m.pk for m in upcoming_meetups(self.member)], [soon.pk, middle.pk, late.pk])

    def test_a_limit_keeps_the_soonest(self):
        made = [self.meetup(hours=h) for h in (4, 1, 3, 2, 5)]
        soonest = [made[1].pk, made[3].pk, made[2].pk]
        self.assertEqual([m.pk for m in upcoming_meetups(self.member, limit=3)], soonest)

    def test_at_most_50_are_shown_by_default(self):
        now = timezone.now()
        Meetup.objects.bulk_create([
            Meetup(hub=self.uma, created_by=self.friend, location=self.canteen,
                   scheduled_time=now + timedelta(minutes=10 + n))
            for n in range(MAX_SHOWN + 5)
        ])
        self.assertEqual(len(list(upcoming_meetups(self.member))), MAX_SHOWN)


class CountsTests(DiscoveryTestCase):
    def test_counts_and_your_own_answer(self):
        busy, quiet = self.meetup(hours=1), self.meetup(hours=2)
        self.rsvp(self.friend, busy, MeetupRSVP.Status.GOING)
        self.rsvp(self.stranger, busy, MeetupRSVP.Status.INTERESTED)
        self.rsvp(self.member, busy, MeetupRSVP.Status.INTERESTED)
        found = {m.pk: m for m in upcoming_meetups(self.member)}
        self.assertEqual((found[busy.pk].going, found[busy.pk].interested), (1, 2))
        self.assertEqual(found[busy.pk].my_status, MeetupRSVP.Status.INTERESTED)
        self.assertEqual((found[quiet.pk].going, found[quiet.pk].interested, found[quiet.pk].my_status), (0, 0, None))

    def test_other_peoples_answers_are_not_mistaken_for_yours(self):
        meetup = self.meetup()
        self.rsvp(self.friend, meetup, MeetupRSVP.Status.GOING)
        self.assertIsNone(list(upcoming_meetups(self.member))[0].my_status)


class QueryCountTests(DiscoveryTestCase):
    def test_query_count_does_not_grow_with_the_number_of_meetups(self):
        def queries():
            with CaptureQueriesContext(connection) as captured:
                list(upcoming_meetups(self.member))
            return len(captured)

        self.rsvp(self.friend, self.meetup())
        baseline = queries()
        for n in range(10):
            self.rsvp(self.friend, self.meetup(hours=n + 3))
        self.assertEqual(queries(), baseline)
