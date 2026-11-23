from django.urls import reverse

from apps.discovery.models import Meetup, MeetupRSVP

from .base import DiscoveryTestCase


class RsvpTestCase(DiscoveryTestCase):
    def setUp(self):
        super().setUp()
        self.target = self.meetup(hub=self.uma, by=self.friend)
        self.url = reverse("discovery:rsvp", args=[self.target.id])

    def answer(self, status, **extra):
        return self.client.post(self.url, {"status": status, **extra})

    def mine(self):
        return MeetupRSVP.objects.filter(meetup=self.target, user=self.member)


class RsvpAccessTests(RsvpTestCase):
    def test_anonymous_visitors_are_sent_to_login(self):
        self.client.logout()
        self.assertEqual(self.answer("going").status_code, 302)
        self.assertFalse(MeetupRSVP.objects.exists())

    def test_only_members_of_the_hub_can_answer(self):
        self.client.force_login(self.stranger)
        self.assertEqual(self.answer("going").status_code, 403)
        self.assertFalse(MeetupRSVP.objects.exists())

    def test_answering_needs_a_post(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_meetups_that_are_over_or_in_unapproved_hubs_cannot_be_answered(self):
        over = self.meetup(hours=-3)
        waiting = self.make_hub("Waiting Hub", members=[self.member], status="pending")
        hidden = self.meetup(hub=waiting)
        for meetup in (over, hidden):
            with self.subTest(meetup=meetup.pk):
                self.assertEqual(self.client.post(reverse("discovery:rsvp", args=[meetup.id]), {"status": "going"}).status_code, 404)
        self.assertEqual(self.client.post(reverse("discovery:rsvp", args=[999999]), {"status": "going"}).status_code, 404)
        self.assertFalse(MeetupRSVP.objects.exists())

    def test_a_meetup_that_just_started_can_still_be_answered(self):
        started = self.meetup(hours=-0.5)
        response = self.client.post(reverse("discovery:rsvp", args=[started.id]), {"status": "going"})
        self.assertEqual(response.status_code, 302)


class RsvpBehaviourTests(RsvpTestCase):
    def test_going_and_interested_are_saved(self):
        for status in ("going", "interested"):
            with self.subTest(status=status):
                self.answer(status)
                self.assertEqual(self.mine().get().status, status)

    def test_changing_your_mind_updates_the_one_row(self):
        self.answer("interested")
        self.answer("going")
        self.assertEqual(list(self.mine().values_list("status", flat=True)), ["going"])

    def test_none_takes_your_answer_back_and_is_harmless_when_there_is_none(self):
        self.answer("going")
        self.answer("none")
        self.assertFalse(self.mine().exists())
        self.assertEqual(self.answer("none").status_code, 302)

    def test_unknown_or_missing_answers_are_refused(self):
        for bad in ("maybe", "GOING", "", "going; DROP TABLE x"):
            with self.subTest(status=bad):
                self.assertEqual(self.answer(bad).status_code, 400)
        self.assertEqual(self.client.post(self.url).status_code, 400)
        self.assertFalse(MeetupRSVP.objects.exists())

    def test_you_can_only_answer_for_yourself(self):
        self.answer("going", user=self.friend.pk)
        self.assertEqual(MeetupRSVP.objects.get().user, self.member)

    def test_the_next_page_is_honoured_only_when_it_is_local(self):
        self.assertRedirects(self.answer("going", next="/discover/?hub=1"), "/discover/?hub=1", fetch_redirect_response=False)
        for bad in ("https://evil.example/", "//evil.example", "javascript:alert(1)"):
            with self.subTest(next=bad):
                self.assertRedirects(self.answer("going", next=bad), reverse("discovery:list"), fetch_redirect_response=False)


class CancelTests(DiscoveryTestCase):
    def setUp(self):
        super().setUp()
        self.mine = self.meetup(hub=self.uma, by=self.member)
        self.rsvp(self.friend, self.mine)
        self.url = reverse("discovery:cancel", args=[self.mine.id])

    def test_the_planner_can_cancel_and_the_answers_go_with_it(self):
        response = self.client.post(self.url)
        self.assertRedirects(response, reverse("discovery:list"), fetch_redirect_response=False)
        self.assertFalse(Meetup.objects.exists())
        self.assertFalse(MeetupRSVP.objects.exists())

    def test_nobody_else_can_cancel_it(self):
        self.client.force_login(self.friend)
        self.assertEqual(self.client.post(self.url).status_code, 404)
        self.client.force_login(self.stranger)
        self.assertEqual(self.client.post(self.url).status_code, 404)
        self.assertTrue(Meetup.objects.filter(pk=self.mine.pk).exists())

    def test_cancelling_needs_a_post_and_a_login(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.client.logout()
        self.assertEqual(self.client.post(self.url).status_code, 302)
        self.assertTrue(Meetup.objects.filter(pk=self.mine.pk).exists())


class CardControlsTests(DiscoveryTestCase):
    def page(self, user=None):
        if user:
            self.client.force_login(user)
        return self.client.get(reverse("discovery:list")).content.decode()

    def test_members_get_answer_buttons_and_the_current_one_is_marked(self):
        meetup = self.meetup(by=self.friend)
        self.rsvp(self.member, meetup, MeetupRSVP.Status.INTERESTED)
        html = self.page()
        self.assertIn(reverse("discovery:rsvp", args=[meetup.id]), html)
        self.assertIn('name="status" value="going"', html)
        self.assertIn('aria-pressed="true"', html)
        self.assertIn("<footer", html)

    def test_the_take_back_button_only_appears_once_you_have_answered(self):
        meetup = self.meetup(by=self.friend)
        self.assertNotIn('value="none"', self.page())
        self.rsvp(self.member, meetup)
        self.assertIn('value="none"', self.page())

    def test_non_members_are_invited_to_join_instead_of_answering(self):
        self.set_my_place(self.library)
        meetup = self.meetup(hub=self.pogo, where=self.library, by=self.friend)
        html = self.page()
        self.assertIn("Join Hub to RSVP", html)
        self.assertNotIn(reverse("discovery:rsvp", args=[meetup.id]), html)

    def test_only_the_planner_sees_cancel(self):
        meetup = self.meetup(by=self.member)
        cancel = reverse("discovery:cancel", args=[meetup.id])
        self.assertIn(cancel, self.page())
        self.assertNotIn(cancel, self.page(self.friend))

    def test_the_list_offers_planning_and_keeps_the_hub_filter(self):
        self.assertContains(self.client.get(reverse("discovery:list")), reverse("discovery:new"))
        filtered = self.client.get(reverse("discovery:list"), {"hub": self.uma.pk})
        self.assertContains(filtered, f"{reverse('discovery:new')}?hub={self.uma.pk}")
