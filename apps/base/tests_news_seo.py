"""Blog (News) slug + author, store email (BLD-676).

Run: env/Scripts/python.exe manage.py test apps.base.tests_news_seo
"""
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.base.api.v1.admin.serializers import MarketBranchSerializer, NewsSerializer
from apps.base.models import BaseInformation, MarketBranch, News


def make_news(**fields):
    data = {"title_ru": "Как выбрать цемент", "title_uz": "Sement qanday tanlanadi", "description_ru": "Текст",
            "image": "news/x.png", **fields}
    return News.objects.create(**data)


def resolve(slug, language="ru"):
    response = APIClient().get("/api/v1/seo/resolve/", {"type": "news", "slug": slug},
                               HTTP_ACCEPT_LANGUAGE=language)
    return response.data["result"]


class NewsSlugTests(TestCase):
    def test_new_news_gets_slugs_with_id(self):
        news = make_news()
        self.assertEqual(news.slug_ru, f"kak-vybrat-tsement-{news.pk}")
        self.assertEqual(news.slug_uz, f"sement-qanday-tanlanadi-{news.pk}")
        news.refresh_from_db()
        self.assertEqual(news.slug_ru, f"kak-vybrat-tsement-{news.pk}")

    def test_empty_uz_title_takes_ru(self):
        news = make_news(title_uz=None)
        self.assertEqual(news.slug_uz, f"kak-vybrat-tsement-{news.pk}")

    def test_slug_is_stable_after_rename(self):
        news = make_news()
        news.title_ru = "Другое"
        news.save()
        self.assertEqual(news.slug_ru, f"kak-vybrat-tsement-{news.pk}")

    def test_admin_slug_by_hand_and_empty_regenerates(self):
        news = make_news()
        serializer = NewsSerializer(news, data={"slug_ru": "tsement-gid", "slug_uz": ""}, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        news.refresh_from_db()
        self.assertEqual(news.slug_ru, "tsement-gid")
        self.assertEqual(news.slug_uz, f"sement-qanday-tanlanadi-{news.pk}")

    def test_admin_slug_must_be_unique(self):
        first = make_news()
        second = make_news(title_ru="Другая")
        serializer = NewsSerializer(second, data={"slug_ru": first.slug_ru}, partial=True)
        self.assertFalse(serializer.is_valid())
        self.assertIn("slug_ru", serializer.errors)

    def test_backfill(self):
        news = make_news()
        News.objects.filter(pk=news.pk).update(slug_ru=None, slug_uz="")
        call_command("backfill_news_slugs", "--dry-run", stdout=StringIO())
        news.refresh_from_db()
        self.assertIsNone(news.slug_ru)
        call_command("backfill_news_slugs", stdout=StringIO())
        news.refresh_from_db()
        self.assertEqual(news.slug_ru, f"kak-vybrat-tsement-{news.pk}")
        self.assertEqual(news.slug_uz, f"sement-qanday-tanlanadi-{news.pk}")


class NewsResolveTests(TestCase):
    def setUp(self):
        self.news = make_news()

    def test_current_slug(self):
        result = resolve(self.news.slug_ru)
        self.assertEqual((result["status"], result["id"]), ("current", self.news.pk))

    def test_old_numeric_url_is_moved_to_the_language_slug(self):
        result = resolve(str(self.news.pk))
        self.assertEqual((result["status"], result["slug"]), ("moved", self.news.slug_ru))
        result = resolve(str(self.news.pk), language="uz")
        self.assertEqual((result["status"], result["slug"]), ("moved", self.news.slug_uz))

    def test_hand_changed_slug_keeps_the_old_one(self):
        old = self.news.slug_ru
        self.news.slug_ru = "tsement-gid"
        self.news.save()
        self.assertEqual(resolve(old), {"status": "moved", "type": "news", "id": self.news.pk,
                                        "slug": "tsement-gid", "redirect": None})

    def test_deleted_news_is_gone(self):
        pk = self.news.pk
        self.news.delete()
        result = resolve(str(pk))
        self.assertEqual((result["status"], result["redirect"]), ("gone", None))

    def test_unknown(self):
        self.assertEqual(resolve("yoq-maqola")["status"], "not_found")


class NewsClientTests(TestCase):
    def test_detail_has_slug_image_author(self):
        news = make_news(author_name_ru="Бекзод Каримов", author_name_uz="Bekzod Karimov",
                         author_position_ru="Инженер")
        response = APIClient().get(f"/api/v1/base/news/{news.pk}/", HTTP_ACCEPT_LANGUAGE="uz")
        result = response.data["result"]
        self.assertEqual(result["slug"], news.slug_uz)
        self.assertTrue(result["image"])
        # an empty uz position falls back to ru
        self.assertEqual(result["author"], {"name": "Bekzod Karimov", "position": "Инженер"})

    def test_no_author_is_null(self):
        news = make_news()
        response = APIClient().get(f"/api/v1/base/news/{news.pk}/")
        self.assertIsNone(response.data["result"]["author"])

    def test_list_has_slug(self):
        news = make_news()
        response = APIClient().get("/api/v1/base/news/")
        self.assertEqual(response.data["result"]["content"][0]["slug"], news.slug_ru)


class StoreEmailTests(TestCase):
    def setUp(self):
        BaseInformation.objects.create(pickup_enabled=True)

    def test_admin_writes_client_reads(self):
        store = MarketBranch.objects.create(name_ru="Чуқурсой", branch_type=1)
        serializer = MarketBranchSerializer(store, data={"email": "chuqursoy@buildex.uz"}, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        response = APIClient().get("/api/v1/base/stores/")
        self.assertEqual(response.data["result"][0]["email"], "chuqursoy@buildex.uz")

    def test_bad_email_refused(self):
        store = MarketBranch.objects.create(name_ru="Чуқурсой", branch_type=1)
        serializer = MarketBranchSerializer(store, data={"email": "not-an-email"}, partial=True)
        self.assertFalse(serializer.is_valid())
