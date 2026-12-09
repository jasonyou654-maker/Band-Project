import re
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from .models import BandChart, BandSpace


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

    def test_private_chart_upload_and_edit_conflict(self):
        self.space.members.add(self.member)
        new = reverse("bands:space_chart_new", args=[self.space.pk])
        data = {"title": "First chart", "notation": "| Cmaj7 | Dm7 G7 |", "revision": 1}
        self.assertEqual(self.clients[self.outsider].post(new, data).status_code, 404)
        data["file"] = SimpleUploadedFile("chart.pdf", b"%PDF-1.7")
        self.assertEqual(self.clients[self.member].post(new, data).status_code, 302)
        item = BandChart.objects.get()
        args = [self.space.pk, item.pk]
        edit = reverse("bands:space_chart", args=args)
        download = reverse("bands:space_chart_download", args=args)
        preview = reverse("bands:space_chart_preview", args=args)
        self.assertEqual(self.clients[self.outsider].get(download).status_code, 404)
        self.assertEqual(self.clients[self.outsider].get(preview).status_code, 404)
        self.assertEqual(self.clients[self.owner].get(preview)["Content-Type"], "application/pdf")
        self.assertEqual(b"".join(self.clients[self.owner].get(download).streaming_content), b"%PDF-1.7")
        data = {"title": "First chart", "notation": "| Fmaj7 |", "revision": 1}
        self.assertRedirects(self.clients[self.owner].post(edit, data), edit)
        self.assertEqual(self.clients[self.member].post(edit, data).status_code, 409)
        item.refresh_from_db()
        self.assertEqual((item.revision, item.notation), (2, "| Fmaj7 |"))
        self.assertContains(self.clients[self.member].get(edit), "| Fmaj7 |")
        self.assertContains(self.clients[self.member].get(self.detail), "First chart")

    def test_member_instrument_and_chat_stay_inside_space(self):
        self.space.members.add(self.member)
        instrument = reverse("bands:space_instrument", args=[self.space.pk])
        chat = reverse("bands:space_chat", args=[self.space.pk])
        history = reverse("bands:space_chat_history", args=[self.space.pk])
        self.assertRedirects(self.clients[self.member].post(instrument, {"instrument": "Keys / Vocals"}), self.detail)
        self.assertContains(self.clients[self.owner].get(self.detail), "Keys / Vocals")
        self.assertEqual(self.clients[self.outsider].post(chat, {"body": "Outside"}).status_code, 404)
        self.assertEqual(self.clients[self.outsider].get(history).status_code, 404)
        self.assertRedirects(self.clients[self.member].post(chat, {"body": "<b>Friday</b>"}), self.detail + "#chat")
        self.assertContains(self.clients[self.owner].get(history), "&lt;b&gt;Friday&lt;/b&gt;")
        self.assertNotContains(self.clients[self.owner].get(self.detail), 'href="/library/')
        self.assertNotContains(self.clients[self.owner].get(reverse("bands:index")), 'href="/bands/')
        self.assertContains(Client().get(reverse("bands:home")), 'href="/bands/')
        self.assertContains(Client().get(reverse("bands:home")), 'href="/library/')

    def test_login_required_and_mutations_require_csrf(self):
        self.assertRedirects(Client().get(self.detail), reverse("bands:band_login"))
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        url = reverse("bands:space_invite", args=[self.space.pk])
        self.assertEqual(client.post(url).status_code, 403)
