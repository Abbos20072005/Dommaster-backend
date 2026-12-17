"""Mobile app update check: client base/app-version/, admin app-versions/.
Run: env/Scripts/python.exe manage.py test apps.base.tests_app_version"""
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from apps.base import app_version
from apps.base.models import AppVersion, BaseInformation

STORE = {"app_store_url": "https://apps.apple.com/app/id1", "google_play_url": "https://play.google.com/store/apps/details?id=uz"}


class ParseTests(SimpleTestCase):
    def test_parse(self):
        self.assertEqual(app_version.parse("1.4"), (1, 4, 0, 0))
        self.assertEqual(app_version.parse("v1.4.2+35"), (1, 4, 2, 0))
        self.assertEqual(app_version.parse("1.4.2-beta"), (1, 4, 2, 0))
        self.assertGreater(app_version.parse("1.10.0"), app_version.parse("1.9.3"))
        for bad in ("", None, "abc", "1.", "1..2", "1.2.3.4.5", "1" * 10):
            self.assertIsNone(app_version.parse(bad), bad)


class ClientTests(TestCase):
    url = "/api/v1/base/app-version/"

    def setUp(self):
        BaseInformation.objects.create(**STORE)

    def check(self, version, platform="ios", **headers):
        response = APIClient().get(self.url, {"platform": platform, "version": version}, **headers)
        self.assertEqual(response.status_code, 200, response.data)
        return response.data["result"]

    def test_states(self):
        AppVersion.objects.create(platform="ios", min_version="1.5.0", latest_version="1.10.0")
        self.assertEqual(self.check("1.4.9")["update"], "required")
        self.assertEqual(self.check("1.5")["update"], "optional")
        self.assertEqual(self.check("1.9.9+120")["update"], "optional")
        self.assertEqual(self.check("1.10.0")["update"], "none")
        # a build still in the store review is newer than the newest published one
        self.assertEqual(self.check("1.11.0")["update"], "none")

    def test_platforms_are_separate(self):
        AppVersion.objects.create(platform="android", min_version="2.0", latest_version="2.0")
        android = self.check("1.0", "android")
        self.assertEqual((android["update"], android["store_url"]), ("required", STORE["google_play_url"]))
        ios = self.check("1.0")
        self.assertEqual((ios["update"], ios["latest_version"], ios["store_url"]), ("none", "", STORE["app_store_url"]))

    def test_no_store_link_never_locks_the_app(self):
        AppVersion.objects.create(platform="ios", min_version="2.0", latest_version="2.0")
        BaseInformation.objects.update(app_store_url=None)
        result = self.check("1.0")
        self.assertEqual((result["update"], result["store_url"]), ("none", None))

    def test_message_language(self):
        row = AppVersion.objects.create(platform="ios", latest_version="2.0", message_ru="Новое", message_uz="Yangi")
        self.assertEqual(self.check("1.0", HTTP_ACCEPT_LANGUAGE="uz")["message"], "Yangi")
        self.assertEqual(self.check("1.0", HTTP_ACCEPT_LANGUAGE="ru")["message"], "Новое")
        AppVersion.objects.filter(pk=row.pk).update(message_uz=None)
        self.assertEqual(self.check("1.0", HTTP_ACCEPT_LANGUAGE="uz")["message"], "Новое")

    def test_bad_query(self):
        for query in ({}, {"platform": "ios"}, {"platform": "web", "version": "1.0"},
                      {"platform": "ios", "version": "abc"}):
            response = APIClient().get(self.url, query)
            self.assertEqual((response.status_code, response.data["error_code"]), (400, 5), query)


class AdminTests(TestCase):
    url = "/api/v1/admin/app-versions/"

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(get_user_model().objects.create_user("app-admin", password="x", is_staff=True))
        BaseInformation.objects.create(**STORE)

    def patch(self, platform="ios", **data):
        return self.client.patch(f"{self.url}{platform}/", data, format="json")

    def test_always_two_rows(self):
        self.assertEqual([row["platform"] for row in self.client.get(self.url).data], ["android", "ios"])
        self.assertEqual(self.client.get(f"{self.url}ios/").data["store_url"], STORE["app_store_url"])
        self.assertEqual(AppVersion.objects.count(), 2)

    def test_patch(self):
        response = self.patch(latest_version="1.10.0", min_version="1.9", message_ru="Новое", message_uz="",
                              platform_="x")
        self.assertEqual(response.status_code, 200, response.data)
        row = AppVersion.load("ios")
        self.assertEqual((row.latest_version, row.min_version, row.message_ru, row.message_uz),
                         ("1.10.0", "1.9", "Новое", None))
        self.assertEqual(self.patch(min_version="").data["min_version"], "")

    def test_bad_values(self):
        self.assertIn("latest_version", self.patch(latest_version="1.4.2-beta").data)
        self.assertIn("min_version", self.patch(min_version="1.0").data)
        self.assertIn("min_version", self.patch(latest_version="1.9", min_version="1.10").data)
        self.patch(latest_version="2.0", min_version="2.0")
        self.assertIn("min_version", self.patch(latest_version="1.0").data)

    def test_needs_store_link(self):
        BaseInformation.objects.update(app_store_url=None)
        self.assertIn("latest_version", self.patch(latest_version="1.0").data)
        self.assertEqual(self.patch("android", latest_version="1.0").status_code, 200)

    def test_methods_and_auth(self):
        self.assertEqual(self.client.post(self.url, {}, format="json").status_code, 405)
        self.assertEqual(self.client.delete(f"{self.url}ios/").status_code, 405)
        self.assertEqual(self.client.get(f"{self.url}web/").status_code, 404)
        self.assertEqual(APIClient().get(self.url).status_code, 401)
