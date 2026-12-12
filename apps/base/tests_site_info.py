"""Company contacts + checkout settings (BLD-699): admin site-info/, client base/info/, pickup switch, free delivery.
Run: env/Scripts/python.exe manage.py test apps.base.tests_site_info"""
import io
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.authorization.models import CustomerAddresses
from apps.base.models import BaseInformation, MarketBranch
from apps.service.models import Cart, CartItem, Order
from apps.service.tests import ApiTestCase, make_customer, make_item_category, make_product


def make_store(**fields):
    return MarketBranch.objects.create(name_ru="Чукурсай", branch_type=1, latitude=41.28, longitude=69.22, **fields)


class SiteInfoAdminTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(get_user_model().objects.create_user("site-admin", password="x", is_staff=True))

    def test_get_creates_the_record_with_defaults(self):
        response = self.client.get("/api/v1/admin/site-info/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual((response.data["free_delivery_from"], response.data["pickup_enabled"]), ("5000000.00", False))
        self.assertEqual(BaseInformation.objects.count(), 1)

    def test_patch(self):
        response = self.client.patch("/api/v1/admin/site-info/", {
            "legal_name_ru": "ООО «ENERGOSNAB»", "legal_name_uz": "", "inn": " 308542198 ",
            "address_ru": "ул. Арнасой, 10А", "free_delivery_from": "3000000", "pickup_enabled": True,
        }, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        info = BaseInformation.load()
        # an empty uz text is stored as NULL so the client falls back to ru
        self.assertEqual((info.legal_name_ru, info.legal_name_uz, info.inn), ("ООО «ENERGOSNAB»", None, "308542198"))
        self.assertEqual((info.free_delivery_from, info.pickup_enabled), (Decimal("3000000"), True))

        response = self.client.patch("/api/v1/admin/site-info/", {"free_delivery_from": None}, format="json")
        self.assertIsNone(response.data["free_delivery_from"])

    def test_bad_values(self):
        self.assertEqual(self.client.patch("/api/v1/admin/site-info/", {"inn": "30854A198"}, format="json")
                         .status_code, 400)
        self.assertEqual(self.client.patch("/api/v1/admin/site-info/", {"free_delivery_from": "-1"}, format="json")
                         .status_code, 400)
        self.assertEqual(self.client.put("/api/v1/admin/site-info/", {}, format="json").status_code, 405)

    def test_needs_admin(self):
        self.assertEqual(APIClient().get("/api/v1/admin/site-info/").status_code, 401)


class BaseInfoClientTests(TestCase):
    def test_language_and_fallback(self):
        call_command("apply_company_info", "--inn", "308542198", stdout=io.StringIO())
        uz = APIClient().get("/api/v1/base/info/", HTTP_ACCEPT_LANGUAGE="uz").data["result"]
        ru = APIClient().get("/api/v1/base/info/", HTTP_ACCEPT_LANGUAGE="ru").data["result"]
        self.assertEqual((uz["legal_name"], uz["address"], uz["working_hours"]),
                         ("Energosnab MChJ", "Arnasoy ko'chasi, 10A, Chilonzor tumani", "Har kuni 09:00–18:00"))
        self.assertEqual((ru["legal_name"], ru["address"]), ("ООО «ENERGOSNAB»", "ул. Арнасой, 10А, Чиланзарский район"))
        self.assertEqual((ru["inn"], ru["phone_number"], ru["email"]),
                         ("308542198", "+998 77 240 09 09", "buildexuz@gmail.com"))
        self.assertEqual((ru["free_delivery_from"], ru["pickup_enabled"]), ("5000000.00", False))

    def test_no_record_yet(self):
        result = APIClient().get("/api/v1/base/info/").data["result"]
        self.assertEqual((result["free_delivery_from"], result["pickup_enabled"]), ("5000000.00", False))


class ApplyCompanyInfoTests(TestCase):
    def run_command(self, *args):
        out = io.StringIO()
        call_command("apply_company_info", *args, stdout=out)
        return out.getvalue()

    def test_dry_run_and_rerun(self):
        BaseInformation.objects.create(pickup_enabled=True, inn="111")
        self.assertIn("DRY RUN", self.run_command("--dry-run"))
        info = BaseInformation.load()
        self.assertEqual((info.pickup_enabled, info.address_ru), (True, None))

        self.run_command()
        info = BaseInformation.load()
        # the INN is only changed when given
        self.assertEqual((info.pickup_enabled, info.inn, info.phone_number), (False, "111", "+998 77 240 09 09"))
        self.assertIn("nothing to change", self.run_command())
        self.assertEqual(BaseInformation.objects.count(), 1)


class PickupSwitchTests(ApiTestCase):
    def setUp(self):
        self.store = make_store()
        self.customer = make_customer("+998900000301")
        _, item_category = make_item_category("C")
        cart = Cart.objects.create(customer=self.customer)
        CartItem.objects.create(cart=cart, product=make_product("P1", item_category, 100000), quantity=1)

    def pickup(self):
        return self.client_for(self.customer).post("/api/v1/order/", {
            "payment_type": 1, "delivery_type": 1, "branch_id": self.store.id}, format="json")

    def test_off_by_default(self):
        self.assertEqual(APIClient().get("/api/v1/base/stores/").data["result"], [])
        self.assertEqual(APIClient().get(f"/api/v1/base/stores/{self.store.id}/").status_code, 404)
        response = self.pickup()
        self.assertEqual(response.status_code, 400)
        self.assertIn("delivery_type", str(response.data["detail"]))
        self.assertFalse(Order.objects.exists())
        # the branch itself is kept (Yandex delivery picks its pickup point from the branches)
        self.assertTrue(MarketBranch.objects.get(id=self.store.id).is_active)

    def test_on(self):
        BaseInformation.objects.create(pickup_enabled=True)
        self.assertEqual([row["id"] for row in APIClient().get("/api/v1/base/stores/").data["result"]],
                         [self.store.id])
        self.assertEqual(self.pickup().status_code, 201)


class FreeDeliveryTests(ApiTestCase):
    def setUp(self):
        self.customer = make_customer("+998900000302")
        CustomerAddresses.objects.create(customer=self.customer, name="Uy", is_default=True)
        _, self.item_category = make_item_category("C")
        self.cart = Cart.objects.create(customer=self.customer)

    def checkout(self, price, quantity=1):
        CartItem.objects.create(cart=self.cart, product=make_product(f"P{price}", self.item_category, price),
                                quantity=quantity)
        response = self.client_for(self.customer).post("/api/v1/order/", {
            "payment_type": 1, "delivery_price": "45000"}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        return Order.objects.get(id=response.data["order_id"])

    def test_from_the_threshold(self):
        # 2 × 2 500 000 = 5 000 000 -> free, the sent 45 000 is ignored
        order = self.checkout(2500000, quantity=2)
        self.assertEqual((order.delivery_price, order.total_price), (0, 5000000.0))

    def test_below_the_threshold(self):
        order = self.checkout(4999900)
        self.assertEqual((order.delivery_price, order.total_price), (45000, 5044900.0))

    def test_threshold_from_the_settings(self):
        BaseInformation.objects.create(free_delivery_from=Decimal("100000"))
        self.assertEqual(self.checkout(100000).delivery_price, 0)

    def test_no_free_delivery(self):
        BaseInformation.objects.create(free_delivery_from=None)
        self.assertEqual(self.checkout(9000000).delivery_price, 45000)
