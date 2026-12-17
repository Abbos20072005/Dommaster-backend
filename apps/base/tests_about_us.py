"""«О компании» page (BLD-731): admin about-us/ and the client base/about/.
Run: env/Scripts/python.exe manage.py test apps.base.tests_about_us"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.base.models import AboutUs

URL = "/api/v1/admin/about-us/"


class AboutUsAdminTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(get_user_model().objects.create_user("about-admin", password="x", is_staff=True))

    def test_get_creates_the_record(self):
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(AboutUs.objects.count(), 1)
        self.assertIn("description_uz", response.data)

    def test_patch_shows_on_the_client_page_in_both_languages(self):
        response = self.client.patch(URL, {
            "description_ru": "<p>О компании</p>", "description_uz": "<p>Kompaniya haqida</p>",
            "meta_title_ru": "О нас", "meta_title_uz": "Biz haqimizda",
            "meta_description_ru": "Описание", "meta_description_uz": "",
        }, format="json")
        self.assertEqual(response.status_code, 200, response.data)

        ru = APIClient().get("/api/v1/base/about/", HTTP_ACCEPT_LANGUAGE="ru").data["result"]
        uz = APIClient().get("/api/v1/base/about/", HTTP_ACCEPT_LANGUAGE="uz").data["result"]
        self.assertEqual((ru["description"], ru["meta_title"]), ("<p>О компании</p>", "О нас"))
        self.assertEqual((uz["description"], uz["meta_title"]), ("<p>Kompaniya haqida</p>", "Biz haqimizda"))
        # an empty uz value is NULL, so the client falls back to ru
        self.assertEqual((uz["meta_description"], ru["meta_description"]), ("Описание", "Описание"))

    def test_second_patch_updates_the_same_record(self):
        self.client.patch(URL, {"description_ru": "один"}, format="json")
        self.client.patch(URL, {"description_ru": "два"}, format="json")
        self.assertEqual(AboutUs.objects.count(), 1)
        self.assertEqual(AboutUs.objects.get().description_ru, "два")

    def test_russian_text_is_required(self):
        self.assertEqual(self.client.patch(URL, {"description_ru": "  "}, format="json").status_code, 400)

    def test_no_put_post_delete(self):
        for method in ("put", "post", "delete"):
            self.assertEqual(getattr(self.client, method)(URL, {}, format="json").status_code, 405)

    def test_needs_staff(self):
        self.assertEqual(APIClient().get(URL).status_code, 401)
        outsider = APIClient()
        outsider.force_authenticate(get_user_model().objects.create_user("not-staff", password="x"))
        self.assertIn(outsider.get(URL).status_code, (401, 403))
        self.assertIn(outsider.patch(URL, {"description_ru": "x"}, format="json").status_code, (401, 403))
        self.assertFalse(AboutUs.objects.exists())
