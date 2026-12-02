from django.urls import reverse

from apps.safety.models import Report

from .base import SafetyTestCase


class ReportTests(SafetyTestCase):
    def url(self, user=None):
        return reverse("safety:report", args=[(user or self.pal).username])

    def file(self, reason="Spamming the chat", **kwargs):
        return self.client.post(self.url(**kwargs), {"reason": reason})

    def test_anonymous_visitors_are_sent_to_login(self):
        self.client.logout()
        self.assertEqual(self.file().status_code, 302)
        self.assertFalse(Report.objects.exists())

    def test_the_form_opens(self):
        self.assertEqual(self.client.get(self.url()).status_code, 200)

    def test_a_report_is_saved_as_pending_from_the_logged_in_person(self):
        response = self.file()
        self.assertRedirects(response, self.person_url(self.pal), fetch_redirect_response=False)
        report = Report.objects.get()
        self.assertEqual((report.reporter, report.reported_user, report.status), (self.me, self.pal, "pending"))

    def test_reporter_and_status_cannot_be_forged(self):
        self.client.post(self.url(), {"reason": "x", "reporter": self.mod.pk, "status": "reviewed"})
        report = Report.objects.get()
        self.assertEqual((report.reporter, report.status), (self.me, "pending"))

    def test_a_reason_is_required_and_limited_to_500_characters(self):
        for reason in ("", "   ", "x" * 501):
            with self.subTest(length=len(reason)):
                self.assertEqual(self.file(reason).status_code, 200)
        self.assertFalse(Report.objects.exists())
        self.assertEqual(self.file("x" * 500).status_code, 302)

    def test_you_cannot_report_yourself_or_people_you_cannot_see(self):
        self.assertEqual(self.client.get(self.url(self.me)).status_code, 404)
        self.assertEqual(self.file(user=self.stranger).status_code, 404)
        self.assertFalse(Report.objects.exists())

    def test_only_one_open_report_per_person_at_a_time(self):
        self.file("first")
        self.file("second")
        self.assertEqual(Report.objects.count(), 1)

    def test_after_it_is_dealt_with_you_can_report_again(self):
        self.file("first")
        Report.objects.update(status="dismissed")
        self.file("again")
        self.assertEqual(Report.objects.count(), 2)


class ModerationTests(SafetyTestCase):
    def setUp(self):
        super().setUp()
        self.report = Report.objects.create(reporter=self.me, reported_user=self.pal, reason="Rude")

    def decide(self, action, report=None):
        return self.client.post(reverse(f"safety:{action}", args=[(report or self.report).id]))

    def test_only_staff_can_open_the_review_page_or_decide(self):
        self.assertEqual(self.client.get(reverse("safety:review")).status_code, 403)
        self.assertEqual(self.decide("uphold").status_code, 403)
        self.assertEqual(self.decide("dismiss").status_code, 403)
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, "pending")

    def test_staff_see_pending_reports_only(self):
        Report.objects.create(reporter=self.pal, reported_user=self.me, reason="Old", status="dismissed")
        self.client.force_login(self.mod)
        page = self.client.get(reverse("safety:review"))
        self.assertEqual([r.reason for r in page.context["pending"]], ["Rude"])

    def test_upholding_and_dismissing(self):
        self.client.force_login(self.mod)
        other = Report.objects.create(reporter=self.stranger, reported_user=self.pal, reason="Other")
        self.decide("uphold")
        self.decide("dismiss", other)
        self.report.refresh_from_db(); other.refresh_from_db()
        self.assertEqual((self.report.status, other.status), ("reviewed", "dismissed"))

    def test_a_report_can_only_be_decided_once(self):
        self.client.force_login(self.mod)
        self.decide("uphold")
        self.assertEqual(self.decide("dismiss").status_code, 404)
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, "reviewed")

    def test_deciding_needs_a_post(self):
        self.client.force_login(self.mod)
        self.assertEqual(self.client.get(reverse("safety:uphold", args=[self.report.id])).status_code, 405)
