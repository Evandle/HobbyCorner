import io
from contextlib import redirect_stdout

from django.contrib.auth.models import User
from django.test import override_settings
from django.urls import reverse

from apps.hubs.models import Hub, HubMembership
from apps.hubs.queries import my_hubs_with_requester, suggested_hubs
from apps.shared.sqlpreview import readable_sql

from .base import HubTestCase


def join(user, hub):
    return HubMembership.objects.create(user=user, hub=hub)


class MyHubsJoinTests(HubTestCase):
    def test_only_my_approved_hubs_are_returned(self):
        other = self.make_hub("Pokemon Go")
        waiting = self.make_hub("Waiting Hub", status=Hub.Status.PENDING)
        join(self.member, self.hub)
        join(self.member, waiting)
        join(self.stranger, other)
        names = [hub.name for hub in my_hubs_with_requester(self.member)]
        self.assertEqual(names, ["Uma Musume"])

    def test_the_requester_arrives_in_the_same_query(self):
        join(self.member, self.hub)  # the base Hub was requested by "stranger"
        with self.assertNumQueries(1):
            hubs = list(my_hubs_with_requester(self.member))
            self.assertEqual(hubs[0].requested_by.username, "stranger")

    def test_the_generated_sql_is_a_join_with_auth_user(self):
        sql = readable_sql(my_hubs_with_requester(self.member))
        self.assertIn("INNER JOIN", sql)
        self.assertIn("auth_user", sql)

    def test_the_page_needs_a_login(self):
        response = self.client.get(reverse("hubs:mine"))
        self.assertRedirects(
            response,
            f"{reverse('login:login')}?next={reverse('hubs:mine')}",
            fetch_redirect_response=False,
        )

    def test_the_page_shows_each_hub_with_its_requester(self):
        join(self.member, self.hub)
        self.login(self.member)
        response = self.client.get(reverse("hubs:mine"))
        self.assertContains(response, "Uma Musume")
        self.assertContains(response, "stranger")

    @override_settings(DEBUG=True)
    def test_the_sql_box_is_shown_in_debug(self):
        join(self.member, self.hub)
        self.login(self.member)
        with redirect_stdout(io.StringIO()) as printed:
            response = self.client.get(reverse("hubs:mine"))
        self.assertContains(response, "View SQL")
        self.assertContains(response, "INNER JOIN")
        self.assertIn("INNER JOIN", printed.getvalue())

    def test_the_sql_box_is_hidden_when_debug_is_off(self):
        self.login(self.member)
        self.assertNotContains(self.client.get(reverse("hubs:mine")), "View SQL")


class SuggestedHubsSubqueryTests(HubTestCase):
    def setUp(self):
        super().setUp()
        self.buddy = User.objects.create_user("buddy")
        self.loner = User.objects.create_user("loner")
        self.shared = self.make_hub("Shared Hub")          # member + buddy
        self.suggested = self.make_hub("Cosplay Crafts")    # buddy only
        self.unrelated = self.make_hub("Unrelated Hub")    # loner only
        self.waiting = self.make_hub("Waiting Hub", status=Hub.Status.PENDING)  # buddy only
        join(self.member, self.shared)
        join(self.buddy, self.shared)
        join(self.buddy, self.suggested)
        join(self.loner, self.unrelated)
        join(self.buddy, self.waiting)

    def names(self, user=None):
        return [hub.name for hub in suggested_hubs(user or self.member)]

    def test_suggests_hubs_of_people_who_share_a_hub_with_me(self):
        self.assertEqual(self.names(), ["Cosplay Crafts"])

    def test_hubs_i_already_joined_are_not_suggested(self):
        join(self.member, self.suggested)
        self.assertEqual(self.names(), [])

    def test_someone_in_no_hubs_gets_no_suggestions(self):
        self.assertEqual(self.names(self.stranger), [])

    def test_it_counts_how_many_of_those_people_are_in_each_hub(self):
        second = User.objects.create_user("second")
        join(second, self.shared)
        join(second, self.suggested)
        hub = suggested_hubs(self.member).get()
        self.assertEqual(hub.shared_members, 2)

    def test_the_generated_sql_has_nested_selects(self):
        sql = readable_sql(suggested_hubs(self.member))
        self.assertGreaterEqual(sql.count("SELECT"), 4)
        self.assertIn("IN (", sql)

    def test_the_page_needs_a_login(self):
        response = self.client.get(reverse("hubs:suggested"))
        self.assertRedirects(
            response,
            f"{reverse('login:login')}?next={reverse('hubs:suggested')}",
            fetch_redirect_response=False,
        )

    def test_the_page_lists_only_the_suggestion(self):
        self.login(self.member)
        response = self.client.get(reverse("hubs:suggested"))
        self.assertContains(response, "Cosplay Crafts")
        self.assertNotContains(response, "Unrelated Hub")
        self.assertNotContains(response, "Waiting Hub")

    @override_settings(DEBUG=True)
    def test_the_sql_box_is_shown_in_debug(self):
        self.login(self.member)
        with redirect_stdout(io.StringIO()):
            response = self.client.get(reverse("hubs:suggested"))
        self.assertContains(response, "View SQL")
