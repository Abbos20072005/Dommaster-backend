"""Shown on the site = published and active (BLD-663): Product.save(), the admin product API, moderation, 1C-style
saves and `hide_unpublished_products`. Run: env/Scripts/python.exe manage.py test apps.service.tests_product_visibility"""
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.service import moderation
from apps.service.models import Product, ProductModeration
from apps.service.tests import ApiTestCase, make_item_category, make_product

DRAFT, REVIEW, PUBLISHED = "draft", "review", "published"
PRODUCTS = "/api/v1/products/"
ADMIN_PRODUCTS = "/api/v1/admin/products/"


def stored(product):
    return Product.objects.values_list("publish_status", "is_active").get(pk=product.pk)


class ModelRuleTests(ApiTestCase):
    def setUp(self):
        _, self.item_category = make_item_category("Asboblar")

    def test_new_draft_is_inactive(self):
        # 1C creates a product without publish_status: draft, its is_active=True is not kept
        product = Product.objects.create(name="1C", description="", product_code="C1", is_active=True)
        self.assertEqual(stored(product), (DRAFT, False))

    def test_1c_resend_does_not_activate_a_draft(self):
        product = Product.objects.create(name="1C", description="", product_code="C1")
        Product.objects.update_or_create(product_code="C1", defaults={"is_active": True, "barcode": "1"})
        self.assertEqual(stored(product), (DRAFT, False))

    def test_publishing_activates(self):
        product = Product.objects.create(name="p", description="")
        product.publish_status = PUBLISHED
        product.save()
        self.assertEqual(stored(product), (PUBLISHED, True))

    def test_publishing_with_update_fields_saves_is_active(self):
        product = Product.objects.create(name="p", description="")
        product = Product.objects.get(pk=product.pk)
        product.publish_status = PUBLISHED
        product.save(update_fields=["publish_status", "updated_at"])
        self.assertEqual(stored(product), (PUBLISHED, True))

    def test_published_product_can_be_switched_off_and_stays_off(self):
        product = make_product("P1", self.item_category, 1000)
        self.assertEqual(stored(product), (PUBLISHED, True))
        product.is_active = False
        product.save()
        product = Product.objects.get(pk=product.pk)
        product.price = 2000
        product.save()
        # 1C re-sending the card of a published product keeps its own is_active (as before)
        Product.objects.update_or_create(product_code="P1", defaults={"is_active": False})
        self.assertEqual(stored(product), (PUBLISHED, False))

    def test_unpublishing_switches_off(self):
        product = make_product("P1", self.item_category, 1000)
        product.publish_status = DRAFT
        product.save()
        self.assertEqual(stored(product), (DRAFT, False))

    def test_other_update_fields_leave_the_flags(self):
        product = make_product("P1", self.item_category, 1000)
        Product.objects.filter(pk=product.pk).update(publish_status=DRAFT)  # a row written before the rule
        product = Product.objects.get(pk=product.pk)
        product.update_questions()
        self.assertEqual(stored(product), (DRAFT, True))

    def test_client_list_shows_only_published_active(self):
        shown = make_product("P1", self.item_category, 1000)
        make_product("P2", self.item_category, 1000).delete()
        Product.objects.create(name="draft", description="", product_item_category=self.item_category, price=1000)
        hidden = make_product("P3", self.item_category, 1000)
        hidden.is_active = False
        hidden.save()
        result = APIClient().get(PRODUCTS).data["result"]
        self.assertEqual([p["id"] for p in result["content"]], [shown.id])


class ModerationTests(ApiTestCase):
    def test_approve_activates_reject_hides(self):
        user = get_user_model().objects.create_user("mod", password="x", is_staff=True)
        product = Product.objects.create(name="p", description="")
        row = ProductModeration.objects.create(product=product)
        # approve() refuses a product that is not ready: publish the same way it does
        moderation._set_publish_status(Product.objects.get(pk=product.pk), PUBLISHED)
        self.assertEqual(stored(product), (PUBLISHED, True))
        Product.objects.filter(pk=product.pk).update(publish_status=REVIEW)
        moderation.reject(row.pk, user, "no photo")
        self.assertEqual(stored(product), (DRAFT, False))


class AdminApiTests(ApiTestCase):
    def setUp(self):
        _, self.item_category = make_item_category("Asboblar")
        admin = get_user_model().objects.create_user("admin", password="x", is_staff=True)
        self.client_ = APIClient()
        self.client_.force_authenticate(admin)
        self.draft = Product.objects.create(name="d", name_ru="d", description="", description_ru="d")

    def patch(self, product, **data):
        return self.client_.patch(f"{ADMIN_PRODUCTS}{product.pk}/", data, format="json")

    def test_activating_a_draft_is_refused(self):
        response = self.patch(self.draft, is_active=True)
        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn("is_active", response.json())
        self.assertEqual(self.patch(self.draft, is_active=True, publish_status=REVIEW).status_code, 400)
        self.assertEqual(stored(self.draft), (DRAFT, False))

    def test_publishing_activates_even_when_the_form_sends_is_active_false(self):
        response = self.patch(self.draft, publish_status=PUBLISHED, is_active=False)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["is_active"], True)
        self.assertEqual(stored(self.draft), (PUBLISHED, True))

    def test_unpublishing_with_the_old_is_active_echoed(self):
        product = make_product("P1", self.item_category, 1000)
        response = self.patch(product, publish_status=DRAFT, is_active=True)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(stored(product), (DRAFT, False))

    def test_create(self):
        body = {"name_ru": "n", "description_ru": "d"}
        self.assertEqual(self.client_.post(ADMIN_PRODUCTS, {**body, "is_active": True}, format="json").status_code, 400)
        response = self.client_.post(ADMIN_PRODUCTS, {**body, "publish_status": PUBLISHED}, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(stored(Product.objects.get(pk=response.json()["id"])), (PUBLISHED, True))


class HideUnpublishedCommandTests(ApiTestCase):
    def test_switches_off_only_unpublished_active(self):
        _, item_category = make_item_category("Asboblar")
        draft, review, published, off = (make_product(code, item_category, 1000) for code in ("D", "R", "P", "O"))
        Product.objects.filter(pk=draft.pk).update(publish_status=DRAFT)
        Product.objects.filter(pk=review.pk).update(publish_status=REVIEW)
        Product.objects.filter(pk=off.pk).update(is_active=False)

        call_command("hide_unpublished_products", "--dry-run", stdout=StringIO())
        self.assertEqual(stored(draft), (DRAFT, True))

        out = StringIO()
        call_command("hide_unpublished_products", stdout=out)
        self.assertIn("products switched off: 2", out.getvalue())
        self.assertEqual([stored(p) for p in (draft, review, published, off)],
                         [(DRAFT, False), (REVIEW, False), (PUBLISHED, True), (PUBLISHED, False)])
        call_command("hide_unpublished_products", stdout=out)
        self.assertIn("products switched off: 0", out.getvalue())
