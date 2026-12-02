from django.contrib.auth.models import User
from django.urls import reverse

from apps.hubs.models import Hub, HubMembership
from apps.profile.models import Interest, Profile
from apps.ratings.models import Rating

from .base import SafetyTestCase


class PersonPageAccessTests(SafetyTestCase):
    def test_anonymous_visitors_are_sent_to_login(self):
        self.client.logout()
        url = self.person_url(self.pal)
        self.assertRedirects(self.client.get(url), f"{reverse('login:login')}?next={url}")

    def test_you_can_see_yourself_and_people_you_share_an_approved_hub_with(self):
        self.assertEqual(self.client.get(self.person_url(self.me)).status_code, 200)
        self.assertEqual(self.client.get(self.person_url(self.pal)).status_code, 200)

    def test_people_you_share_no_hub_with_do_not_exist_as_far_as_you_can_tell(self):
        self.assertEqual(self.client.get(self.person_url(self.stranger)).status_code, 404)
        self.assertEqual(self.client.get(reverse("safety:person", args=["nobody"])).status_code, 404)

    def test_a_hub_that_is_not_approved_does_not_count_as_shared(self):
        waiting = Hub.objects.create(name="Waiting Hub", requested_by=self.me, status=Hub.Status.PENDING)
        for user in (self.me, self.stranger):
            HubMembership.objects.create(user=user, hub=waiting)
        self.assertEqual(self.client.get(self.person_url(self.stranger)).status_code, 404)

    def test_someone_who_blocked_you_disappears_for_you(self):
        self.block(self.pal, self.me)
        self.assertEqual(self.client.get(self.person_url(self.pal)).status_code, 404)

    def test_inactive_accounts_are_not_shown(self):
        self.pal.is_active = False
        self.pal.save()
        self.assertEqual(self.client.get(self.person_url(self.pal)).status_code, 404)


class PersonPageContentTests(SafetyTestCase):
    def test_it_shows_name_interests_shared_hubs_and_the_trust_rating(self):
        profile = Profile.objects.create(user=self.pal, university_email="pal@example.com", bio="Raid nights")
        profile.interests.add(Interest.objects.create(name="Cosplay"))
        Rating.objects.create(rater=self.me, rated_user=self.pal, score=4)
        page = self.client.get(self.person_url(self.pal))
        for text in ("Pat", "Cosplay", "Uma Musume", "80%", "Raid nights"):
            self.assertContains(page, text)

    def test_a_member_who_never_made_a_profile_still_has_a_page(self):
        self.assertContains(self.client.get(self.person_url(self.pal)), "100%")

    def test_private_details_are_not_shown(self):
        Profile.objects.create(user=self.pal, university_email="pal.secret@example.com")
        page = self.client.get(self.person_url(self.pal))
        self.assertNotContains(page, "pal.secret@example.com")

    def test_your_own_page_offers_no_rate_report_or_block(self):
        page = self.client.get(self.person_url(self.me)).content.decode()
        for url_name in ("ratings:rate", "safety:report", "safety:block"):
            self.assertNotIn(reverse(url_name, args=[self.me.username]), page)

    def test_someone_elses_page_offers_all_three(self):
        page = self.client.get(self.person_url(self.pal)).content.decode()
        for url_name in ("ratings:rate", "safety:report", "safety:block"):
            self.assertIn(reverse(url_name, args=[self.pal.username]), page)

    def test_a_person_you_blocked_shows_unblock_instead_of_block(self):
        self.block(self.me, self.pal)
        page = self.client.get(self.person_url(self.pal)).content.decode()
        self.assertIn(reverse("safety:unblock", args=[self.pal.username]), page)
        self.assertNotIn(reverse("safety:block", args=[self.pal.username]), page)

    def test_the_rating_you_already_gave_is_preselected(self):
        Rating.objects.create(rater=self.me, rated_user=self.pal, score=3)
        self.assertIn('value="3" checked', self.client.get(self.person_url(self.pal)).content.decode())


class LinksToPeopleTests(SafetyTestCase):
    def test_hub_members_see_links_to_each_other_but_outsiders_do_not(self):
        detail = reverse("hubs:detail", args=[self.hub.id])
        self.assertContains(self.client.get(detail), self.person_url(self.pal))
        self.client.force_login(self.stranger)
        self.assertNotContains(self.client.get(detail), self.person_url(self.pal))

    def test_other_peoples_chat_messages_link_to_their_page(self):
        from apps.chat.models import Message

        Message.objects.create(hub=self.hub, sender=self.pal, content="hello")
        Message.objects.create(hub=self.hub, sender=self.me, content="hi")
        page = self.client.get(reverse("chat:room", args=[self.hub.id]))
        self.assertContains(page, self.person_url(self.pal))
        self.assertNotContains(page, self.person_url(self.me))

    def test_only_staff_see_the_reports_link_in_the_navbar(self):
        review = reverse("safety:review")
        self.assertNotContains(self.client.get(reverse("hubs:list")), review)
        self.client.force_login(self.mod)
        self.assertContains(self.client.get(reverse("hubs:list")), review)
