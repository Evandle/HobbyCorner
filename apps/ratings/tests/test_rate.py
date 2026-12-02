from django.contrib.auth.models import User
from django.urls import reverse

from apps.ratings.models import Rating
from apps.safety.tests.base import SafetyTestCase


class RateTests(SafetyTestCase):
    def url(self, user=None):
        return reverse("ratings:rate", args=[(user or self.pal).username])

    def rate(self, score=5, comment="", **kwargs):
        return self.client.post(self.url(**kwargs), {"score": score, "comment": comment})

    def test_a_rating_is_saved_and_you_land_back_on_their_page(self):
        response = self.rate(4, "Fun to play with")
        self.assertRedirects(response, self.person_url(self.pal), fetch_redirect_response=False)
        rating = Rating.objects.get()
        self.assertEqual((rating.rater, rating.rated_user, rating.score, rating.comment), (self.me, self.pal, 4, "Fun to play with"))

    def test_rating_again_updates_the_one_rating(self):
        self.rate(2)
        self.rate(5, "Changed my mind")
        self.assertEqual(Rating.objects.count(), 1)
        self.assertEqual(Rating.objects.get().score, 5)

    def test_only_scores_1_to_5_are_accepted(self):
        for bad in ("0", "6", "-1", "x", "", "4.5", "5; DROP TABLE ratings"):
            with self.subTest(score=bad):
                self.assertEqual(self.rate(bad).status_code, 302)
        self.assertFalse(Rating.objects.exists())

    def test_comments_are_limited_to_300_characters(self):
        self.rate(3, "x" * 301)
        self.assertFalse(Rating.objects.exists())
        self.rate(3, "x" * 300)
        self.assertEqual(Rating.objects.count(), 1)

    def test_you_cannot_rate_yourself_or_people_you_share_no_hub_with(self):
        self.assertEqual(self.rate(user=self.me).status_code, 404)
        self.assertEqual(self.rate(user=self.stranger).status_code, 404)
        self.assertFalse(Rating.objects.exists())

    def test_you_cannot_rate_someone_who_blocked_you(self):
        self.block(self.pal, self.me)
        self.assertEqual(self.rate().status_code, 404)
        self.assertFalse(Rating.objects.exists())

    def test_rating_needs_a_login_and_a_post(self):
        self.assertEqual(self.client.get(self.url()).status_code, 405)
        self.client.logout()
        self.assertEqual(self.rate().status_code, 302)
        self.assertFalse(Rating.objects.exists())

    def test_the_rater_cannot_be_forged(self):
        self.client.post(self.url(), {"score": 5, "rater": self.mod.pk, "rated_user": self.stranger.pk})
        rating = Rating.objects.get()
        self.assertEqual((rating.rater, rating.rated_user), (self.me, self.pal))

    def test_ratings_move_the_trust_rating(self):
        from apps.profile.models import Profile

        profile = Profile.objects.create(user=self.pal, university_email="pal@example.com")
        self.rate(4)
        self.assertEqual(profile.trust_rating, 80)
