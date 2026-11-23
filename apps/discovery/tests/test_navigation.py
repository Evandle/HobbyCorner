from django.urls import reverse

from .base import DiscoveryTestCase


class NavigationTests(DiscoveryTestCase):
    def test_logged_in_people_get_a_discover_link_in_the_navbar(self):
        self.assertContains(self.client.get(reverse("hubs:list")), f'href="{reverse("discovery:list")}"')

    def test_visitors_who_are_not_logged_in_do_not(self):
        self.client.logout()
        self.assertNotContains(self.client.get(reverse("login:login")), reverse("discovery:list"))
