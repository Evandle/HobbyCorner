from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from django.contrib.auth.models import User

from apps.chat.models import Message
from apps.discovery.models import Meetup
from apps.discovery.queries import upcoming_meetups
from apps.hubs.models import HubMembership
from apps.locations.models import Location
from apps.safety.models import Block

from .base import SafetyTestCase


class BlockActionTests(SafetyTestCase):
    def url(self, name, user=None):
        return reverse(f"safety:{name}", args=[(user or self.pal).username])

    def test_blocking_creates_one_block_even_if_repeated(self):
        self.client.post(self.url("block"))
        self.client.post(self.url("block"))
        self.assertEqual(Block.objects.filter(blocker=self.me, blocked=self.pal).count(), 1)

    def test_you_cannot_block_yourself(self):
        self.assertEqual(self.client.post(self.url("block", self.me)).status_code, 400)
        self.assertFalse(Block.objects.exists())

    def test_you_cannot_block_someone_you_cannot_see(self):
        self.assertEqual(self.client.post(self.url("block", self.stranger)).status_code, 404)
        self.assertFalse(Block.objects.exists())

    def test_unblocking_removes_only_your_block(self):
        self.block(self.me, self.pal)
        self.block(self.stranger, self.pal)
        self.client.post(self.url("unblock"))
        self.assertFalse(Block.objects.filter(blocker=self.me).exists())
        self.assertTrue(Block.objects.filter(blocker=self.stranger).exists())

    def test_actions_need_a_login_and_a_post(self):
        self.assertEqual(self.client.get(self.url("block")).status_code, 405)
        self.assertEqual(self.client.get(self.url("unblock")).status_code, 405)
        self.client.logout()
        self.assertEqual(self.client.post(self.url("block")).status_code, 302)
        self.assertFalse(Block.objects.exists())

    def test_blocking_is_one_way(self):
        self.client.post(self.url("block"))
        self.assertFalse(Block.objects.filter(blocker=self.pal, blocked=self.me).exists())


class BlockEffectTests(SafetyTestCase):
    def setUp(self):
        super().setUp()
        self.chatty = User.objects.create_user("chatty")
        HubMembership.objects.create(user=self.chatty, hub=self.hub)
        Message.objects.create(hub=self.hub, sender=self.pal, content="from pal")
        Message.objects.create(hub=self.hub, sender=self.chatty, content="from chatty")
        self.block(self.me, self.pal)

    def test_a_blocked_persons_messages_vanish_from_your_chat_page(self):
        page = self.client.get(reverse("chat:room", args=[self.hub.id]))
        self.assertEqual([m.content for m in page.context["chat_messages"]], ["from chatty"])

    def test_and_from_live_updates(self):
        data = self.client.get(reverse("chat:poll", args=[self.hub.id]), {"after": 0}).json()
        self.assertEqual(data["count"], 1)
        self.assertNotIn("from pal", data["html"])

    def test_they_still_see_their_own_messages_and_yours(self):
        Message.objects.create(hub=self.hub, sender=self.me, content="from me")
        self.client.force_login(self.pal)
        shown = [m.content for m in self.client.get(reverse("chat:room", args=[self.hub.id])).context["chat_messages"]]
        self.assertEqual(shown, ["from pal", "from chatty", "from me"])

    def test_a_blocked_persons_meetups_vanish_from_discovery(self):
        library = Location.objects.get(name="Library")
        when = timezone.now() + timedelta(hours=2)
        theirs = Meetup.objects.create(hub=self.hub, created_by=self.pal, location=library, scheduled_time=when)
        others = Meetup.objects.create(hub=self.hub, created_by=self.chatty, location=library, scheduled_time=when)
        self.assertEqual([m.pk for m in upcoming_meetups(self.me)], [others.pk])
        self.assertIn(theirs.pk, [m.pk for m in upcoming_meetups(self.chatty)])
