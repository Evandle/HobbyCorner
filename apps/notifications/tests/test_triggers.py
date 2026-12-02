from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from apps.notifications.models import Notification
from apps.profile.models import Profile
from apps.safety.models import Report

from .base import NotifyTestCase

Type = Notification.Type


def when(**delta):
    return (timezone.localtime() + timedelta(**delta)).strftime("%Y-%m-%dT%H:%M")


class RatingTriggerTests(NotifyTestCase):
    def rate(self, score):
        return self.client.post(reverse("ratings:rate", args=[self.pal.username]), {"score": score})

    def test_being_rated_notifies_you_with_the_score_but_not_who(self):
        self.rate(4)
        note = self.notes(self.pal, Type.RATING_UPDATE).get()
        self.assertIn("4 out of 5", note.message)
        for giveaway in ("Mia", "me"):
            self.assertNotIn(giveaway, note.message.split())

    def test_the_rater_is_not_notified(self):
        self.rate(4)
        self.assertEqual(self.notes(self.me).count(), 0)

    def test_changing_a_rating_does_not_notify_again(self):
        self.rate(4)
        self.rate(2)
        self.assertEqual(self.notes(self.pal, Type.RATING_UPDATE).count(), 1)

    def test_a_refused_rating_notifies_nobody(self):
        self.rate(9)
        self.assertFalse(Notification.objects.exists())


class ReportTriggerTests(NotifyTestCase):
    def setUp(self):
        super().setUp()
        self.report = Report.objects.create(reporter=self.me, reported_user=self.pal, reason="Rude")
        Notification.objects.all().delete()

    def decide(self, action):
        self.client.force_login(self.mod)
        self.client.post(reverse(f"safety:{action}", args=[self.report.id]))

    def test_filing_a_report_notifies_nobody(self):
        self.client.post(reverse("safety:report", args=[self.other.username]), {"reason": "x"})
        self.assertFalse(Notification.objects.exists())

    def test_a_report_entered_already_decided_notifies_nobody(self):
        Report.objects.create(reporter=self.me, reported_user=self.pal, reason="x", status="reviewed")
        self.assertFalse(Notification.objects.exists())

    def test_editing_a_decided_report_does_not_notify_again(self):
        self.decide("uphold")
        before = Notification.objects.count()
        self.report.refresh_from_db()
        self.report.reason = "edited later"
        self.report.save()
        self.assertEqual(Notification.objects.count(), before)

    def test_an_upheld_report_tells_both_people(self):
        self.decide("uphold")
        self.assertIn("upheld", self.notes(self.me, Type.REPORT_UPDATE).get().message)
        self.assertIn("10 points", self.notes(self.pal, Type.REPORT_UPDATE).get().message)
        self.assertEqual(self.notes(self.mod).count(), 0)

    def test_a_dismissed_report_tells_only_the_reporter(self):
        self.decide("dismiss")
        self.assertIn("dismissed", self.notes(self.me, Type.REPORT_UPDATE).get().message)
        self.assertEqual(self.notes(self.pal).count(), 0)


class MeetupTriggerTests(NotifyTestCase):
    def plan(self, where=None):
        return self.client.post(reverse("discovery:new"), {
            "hub": self.hub.pk, "location": (where or self.canteen).pk, "scheduled_time": when(days=2),
        })

    def place(self, user, location):
        Profile.objects.create(user=user, university_email=f"{user.username}@example.com", location=location)

    def test_hub_members_are_told_but_the_planner_is_not(self):
        self.plan()
        note = self.notes(self.pal, Type.DISCOVERY_MATCH).get()
        self.assertIn("Uma Musume", note.message)
        self.assertIn("Canteen", note.message)
        self.assertEqual(self.notes(self.me).count(), 0)

    def test_people_at_that_campus_area_are_told_even_without_the_hub(self):
        self.place(self.other, self.canteen)
        self.plan()
        self.assertEqual(self.notes(self.other, Type.DISCOVERY_MATCH).count(), 1)

    def test_people_elsewhere_are_not_told(self):
        self.place(self.other, self.library)
        self.plan()
        self.assertEqual(self.notes(self.other).count(), 0)

    def test_someone_who_is_both_a_member_and_nearby_is_told_once(self):
        self.place(self.pal, self.canteen)
        self.plan()
        self.assertEqual(self.notes(self.pal).count(), 1)

    def test_people_who_blocked_the_planner_are_not_told(self):
        from apps.safety.models import Block

        Block.objects.create(blocker=self.pal, blocked=self.me)
        self.plan()
        self.assertEqual(self.notes(self.pal).count(), 0)

    def test_inactive_accounts_are_not_told(self):
        self.pal.is_active = False
        self.pal.save()
        self.plan()
        self.assertEqual(self.notes(self.pal).count(), 0)

    def test_a_refused_plan_notifies_nobody(self):
        self.client.post(reverse("discovery:new"), {"hub": self.hub.pk, "location": self.canteen.pk, "scheduled_time": when(days=-1)})
        self.assertFalse(Notification.objects.exists())
