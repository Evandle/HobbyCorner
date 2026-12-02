from django.contrib.auth.models import User

from apps.profile.models import Profile
from apps.ratings.models import Rating
from apps.safety.models import Report

from .base import SafetyTestCase


class TrustRatingPenaltyTests(SafetyTestCase):
    def setUp(self):
        super().setUp()
        self.profile = Profile.objects.create(user=self.pal, university_email="pal@example.com")

    def report(self, status):
        reporter = User.objects.create_user(f"reporter{Report.objects.count()}")
        return Report.objects.create(reporter=reporter, reported_user=self.pal, reason="x", status=status)

    def test_each_upheld_report_costs_ten_points(self):
        self.report("reviewed"); self.report("reviewed")
        self.assertEqual(self.profile.trust_rating, 80)

    def test_pending_and_dismissed_reports_cost_nothing(self):
        self.report("pending"); self.report("dismissed")
        self.assertEqual(self.profile.trust_rating, 100)

    def test_it_combines_with_ratings_and_never_goes_below_zero(self):
        Rating.objects.create(rater=self.me, rated_user=self.pal, score=4)   # 80
        self.report("reviewed")
        self.assertEqual(self.profile.trust_rating, 70)
        for _ in range(10):
            self.report("reviewed")
        self.assertEqual(self.profile.trust_rating, 0)
