from io import BytesIO

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from PIL import Image

from .models import BandChart, BandSpace


class ReaderTests(TestCase):
    def test_private_multipage_preview_and_revision_notes(self):
        User = get_user_model()
        owner = User.objects.create_user(username="reader-owner")
        player = User.objects.create_user(username="reader-player")
        outsider = User.objects.create_user(username="reader-outsider")
        band = BandSpace.objects.create(name="Reader", owner=owner)
        band.members.add(owner, player)
        pdf = BytesIO()
        sheet = Image.new("RGB", (210, 297), "white")
        sheet.save(pdf, "PDF", save_all=True, append_images=[sheet])
        chart = BandChart.objects.create(space=band, title="Two pages", filename="chart.pdf", content=pdf.getvalue())

        a, b, c = Client(), Client(), Client()
        a.force_login(owner)
        b.force_login(player)
        c.force_login(outsider)
        read = reverse("bands:space_reader", args=[band.pk, chart.pk, 2])
        asset = reverse("bands:space_pdf_page", args=[band.pk, chart.pk, 1, 2])
        self.assertEqual(c.get(read).status_code, 404)
        self.assertEqual(c.get(asset).status_code, 404)
        self.assertEqual(Client().get(asset).status_code, 404)
        self.assertContains(a.get(read), "第 2 / 2 页")
        response = a.get(asset)
        self.assertEqual(response["Content-Type"], "image/jpeg")
        Image.open(BytesIO(response.content)).verify()
        data = {"body": "<b>Watch the cue</b>", "revision": 1, "x": 234, "y": 620}
        self.assertEqual(c.post(read, data).status_code, 404)
        self.assertEqual(a.post(read, {**data, "x": 1001}).status_code, 400)
        self.assertRedirects(a.post(read, data), read + "#annotations")
        self.assertContains(b.get(read), "&lt;b&gt;Watch the cue&lt;/b&gt;")
        self.assertContains(b.get(read), "--x:234;--y:620")
        first = reverse("bands:space_reader_start", args=[band.pk, chart.pk])
        self.assertNotContains(b.get(first), "Watch the cue")
        note = chart.notes.get()
        remove = reverse("bands:space_note_remove", args=[band.pk, chart.pk, note.pk])
        self.assertEqual(b.post(remove).status_code, 404)
        self.assertRedirects(a.post(remove), read + "#annotations")
        self.assertNotContains(b.get(read), "Watch the cue")
        self.assertRedirects(a.post(read, data), read + "#annotations")
        chart.revision = 2
        chart.save(update_fields=["revision"])
        self.assertEqual(a.post(read, data).status_code, 409)
        self.assertEqual(a.get(asset).status_code, 404)
        self.assertNotContains(b.get(read), "Watch the cue")

    def test_text_chart_supports_page_notes(self):
        user = get_user_model().objects.create_user(username="text-reader")
        band = BandSpace.objects.create(name="Text", owner=user)
        band.members.add(user)
        chart = BandChart.objects.create(space=band, title="Chord chart", notation="Cmaj7")
        url = reverse("bands:space_reader_start", args=[band.pk, chart.pk])
        client = Client()
        client.force_login(user)
        self.assertContains(client.get(url), "Cmaj7")
        self.assertEqual(client.post(url, {"body": "Play softly", "revision": 1}).status_code, 302)
        self.assertContains(client.get(url), "Play softly")
