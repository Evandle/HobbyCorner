from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.notifications.models import Notification

from .base import NotifyTestCase

Type = Notification.Type
LIST = reverse("notifications:list")


def add(user, text, kind=Type.DISCOVERY_MATCH, read=False):
    return Notification.objects.create(user=user, notif_type=kind, message=text, is_read=read)


class ListTests(NotifyTestCase):
    def test_anonymous_visitors_are_sent_to_login(self):
        self.client.logout()
        self.assertRedirects(self.client.get(LIST), f"{reverse('login:login')}?next={LIST}")

    def test_you_see_only_your_own_newest_first(self):
        add(self.me, "older"); add(self.me, "newer"); add(self.pal, "someone else's")
        shown = [n.message for n in self.client.get(LIST).context["notifications"]]
        self.assertEqual(shown, ["newer", "older"])

    def test_at_most_50_are_shown(self):
        Notification.objects.bulk_create([Notification(user=self.me, notif_type=Type.DISCOVERY_MATCH, message=f"n{i}") for i in range(55)])
        self.assertEqual(len(self.client.get(LIST).context["notifications"]), 50)

    def test_an_empty_list_says_so(self):
        self.assertContains(self.client.get(LIST), "No notifications yet")

    def test_unread_ones_are_marked(self):
        add(self.me, "fresh"); add(self.me, "old", read=True)
        html = self.client.get(LIST).content.decode()
        self.assertEqual(html.count("notification-unread"), 1)

    def test_each_kind_links_somewhere_useful(self):
        add(self.me, "meetup", Type.DISCOVERY_MATCH); add(self.me, "rated", Type.RATING_UPDATE); add(self.me, "report", Type.REPORT_UPDATE)
        html = self.client.get(LIST).content.decode()
        self.assertIn(reverse("discovery:list"), html)
        self.assertIn(reverse("safety:person", args=[self.me.username]), html)

    def test_query_count_does_not_grow_with_the_number_of_notifications(self):
        def queries():
            with CaptureQueriesContext(connection) as captured:
                self.client.get(LIST)
            return len(captured)

        add(self.me, "one", Type.RATING_UPDATE)
        baseline = queries()
        for i in range(10):
            add(self.me, f"more {i}", Type.RATING_UPDATE)
        self.assertEqual(queries(), baseline)


class MarkReadTests(NotifyTestCase):
    def test_marking_all_read_changes_only_your_own(self):
        mine, theirs = add(self.me, "mine"), add(self.pal, "theirs")
        response = self.client.post(reverse("notifications:read_all"))
        self.assertRedirects(response, LIST, fetch_redirect_response=False)
        mine.refresh_from_db(); theirs.refresh_from_db()
        self.assertEqual((mine.is_read, theirs.is_read), (True, False))

    def test_it_needs_a_post_and_a_login(self):
        self.assertEqual(self.client.get(reverse("notifications:read_all")).status_code, 405)
        self.client.logout()
        self.assertEqual(self.client.post(reverse("notifications:read_all")).status_code, 302)


class NavbarAndDashboardTests(NotifyTestCase):
    def page(self):
        return self.client.get(reverse("hubs:list")).content.decode()

    def test_the_navbar_shows_how_many_are_unread(self):
        add(self.me, "a"); add(self.me, "b"); add(self.me, "read", read=True); add(self.pal, "not mine")
        html = self.page()
        self.assertIn(LIST, html)
        self.assertIn("Notifications, 2 unread", html)

    def test_with_nothing_unread_there_is_no_count(self):
        add(self.me, "read", read=True)
        html = self.page()
        self.assertIn(LIST, html)
        self.assertNotIn("unread", html)

    def test_visitors_who_are_not_logged_in_see_no_notifications_link(self):
        self.client.logout()
        self.assertNotIn(LIST, self.client.get(reverse("login:login")).content.decode())

    def test_the_dashboard_shows_the_latest_three(self):
        for text in ("one", "two", "three", "four"):
            add(self.me, text)
        page = self.client.get(reverse("home:home"))
        self.assertEqual([n.message for n in page.context["recent_notifications"]], ["four", "three", "two"])
        self.assertContains(page, "four")

    def test_with_none_the_dashboard_says_so(self):
        self.assertContains(self.client.get(reverse("home:home")), "No notifications yet")
