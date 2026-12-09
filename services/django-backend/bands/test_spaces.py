import re
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import BandSpace, Score


class BandSpaceTests(TestCase):
    def setUp(self):
        self.owner, self.member, self.outsider = [
            get_user_model().objects.create_user(username=name)
            for name in ("owner", "member", "outsider")
        ]
        self.clients = {}
        for user in (self.owner, self.member, self.outsider):
            client = Client()
            client.force_login(user)
            self.clients[user] = client
        self.created = self.clients[self.owner].post(
            reverse("bands:space_create"), {"name": "After School", "description": "Rehearsal scores"}
        )
        self.space = BandSpace.objects.get()
        self.detail = reverse("bands:space", args=[self.space.pk])

    def generate_code(self):
        url = reverse("bands:space_invite", args=[self.space.pk])
        response = self.clients[self.owner].post(url)
        return re.search(r'readonly value="([\w-]{32})"', response.content.decode())[1]

    def test_private_by_default_and_single_use_invite(self):
        self.assertRedirects(self.created, self.detail)
        self.assertEqual(self.clients[self.outsider].get(self.detail).status_code, 404)
        self.assertNotContains(self.clients[self.outsider].get(reverse("bands:spaces")), self.space.name)
        invite_url = reverse("bands:space_invite", args=[self.space.pk])
        self.assertEqual(self.clients[self.outsider].post(invite_url).status_code, 404)
        previous = self.generate_code()
        code = self.generate_code()
        self.assertNotContains(self.clients[self.owner].get(self.detail), code)
        join_url = reverse("bands:space_join")
        self.assertEqual(self.clients[self.member].post(join_url, {"code": previous}).status_code, 400)
        self.assertRedirects(self.clients[self.member].post(join_url, {"code": code}), self.detail)
        self.assertEqual(self.clients[self.outsider].post(join_url, {"code": code}).status_code, 400)
        self.assertEqual(self.clients[self.member].post(invite_url).status_code, 404)
        code = self.generate_code()
        BandSpace.objects.filter(pk=self.space.pk).update(invite_expires=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.clients[self.outsider].post(join_url, {"code": code}).status_code, 400)

    def test_shared_score_permissions_and_idempotency(self):
        self.space.members.add(self.member)
        score = Score.objects.first()
        add = reverse("bands:space_add_score", args=[self.space.pk, score.pk])
        remove = reverse("bands:space_remove_score", args=[self.space.pk, score.pk])
        self.assertEqual(self.clients[self.outsider].post(add).status_code, 404)
        self.assertEqual(self.clients[self.member].get(add).status_code, 405)
        self.assertRedirects(self.clients[self.member].post(add), self.detail)
        self.assertRedirects(self.clients[self.member].post(add), self.detail)
        self.assertEqual(self.space.score_links.count(), 1)
        self.assertContains(self.clients[self.owner].get(self.detail), score.title)
        self.assertEqual(self.clients[self.outsider].post(remove).status_code, 404)
        self.assertRedirects(self.clients[self.owner].post(remove), self.detail)
        self.assertTrue(Score.objects.filter(pk=score.pk).exists())

    def test_login_required_and_mutations_require_csrf(self):
        self.assertRedirects(Client().get(self.detail), "/?login=1&band=1")
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        url = reverse("bands:space_invite", args=[self.space.pk])
        self.assertEqual(client.post(url).status_code, 403)
