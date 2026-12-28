"""Promocodes: common codes, free delivery, conditions - the same in the checker and at checkout (BEPUL campaign).
Run: env/Scripts/python.exe manage.py test apps.service.tests_promocodes"""
import io
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.authorization.models import CustomerAddresses
from apps.base.models import Promocodes
from apps.service.models import Cart, CartItem, Order
from apps.service.tests import ApiTestCase, make_customer, make_item_category, make_product
from apps.service.utils import build_order_caption, build_order_data

TASHKENT = {"latitude": 41.31, "longitude": 69.24}
SAMARKAND = {"latitude": 39.65, "longitude": 66.96}


class PromocodeCase(ApiTestCase):
    def setUp(self):
        self.customer = make_customer("+998900000401")
        self.address = CustomerAddresses.objects.create(customer=self.customer, name="Uy", is_default=True, **TASHKENT)
        _, item_category = make_item_category("C")
        self.product = make_product("P1", item_category, 250000)
        self.cart = Cart.objects.create(customer=self.customer)
        self.fill()
        self.client = self.client_for(self.customer)

    def fill(self, quantity=2):
        CartItem.objects.filter(cart=self.cart).delete()
        CartItem.objects.create(cart=self.cart, product=self.product, quantity=quantity)

    def check(self, code="BEPUL", language="uz", **data):
        return self.client.post("/api/v1/base/promocode/checker/", {"promocode": code, **data}, format="json",
                                HTTP_ACCEPT_LANGUAGE=language)

    def checkout(self, code="BEPUL", **data):
        return self.client.post("/api/v1/order/", {"payment_type": 1, "delivery_price": "45000", "promocode": code,
                                                   **data}, format="json")

    def assertRefused(self, error_code):
        """Both endpoints refuse with the same error, nothing is ordered."""
        orders = Order.objects.count()
        for response in (self.check(), self.checkout()):
            self.assertEqual((response.status_code, response.data["error_code"]), (400, error_code), response.data)
        self.assertEqual(Order.objects.count(), orders)
        self.assertTrue(CartItem.objects.exists())


class BepulTests(PromocodeCase):
    def setUp(self):
        super().setUp()
        call_command("create_bepul_promocode", stdout=io.StringIO())
        self.promocode = Promocodes.objects.get()
        # the campaign has a last day - the tests must not depend on it
        Promocodes.objects.update(expires_at=date.today())

    def test_command(self):
        self.assertEqual((self.promocode.code, self.promocode.customer, self.promocode.min_order_sum,
                          self.promocode.expires_at), ("BEPUL", None, Decimal("500000"), date(2027, 1, 31)))
        self.assertIn("nothing saved", self.run_command("--dry-run"))
        self.assertEqual(Promocodes.objects.get().expires_at, date.today())
        self.run_command()
        self.assertIn("nothing to change", self.run_command())
        self.assertEqual(Promocodes.objects.get().expires_at, date(2027, 1, 31))

    def run_command(self, *args):
        out = io.StringIO()
        call_command("create_bepul_promocode", *args, stdout=out)
        return out.getvalue()

    def test_free_delivery_in_any_letter_case(self):
        # exactly 500 000, on the last day
        for code in ("BEPUL", "bepul", "Bepul"):
            response = self.check(code)
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual(response.data["result"], {"total_price": 500000, "saved_price": 0, "discount_precent": 0,
                                                       "free_delivery": True, "promocode": code})
        response = self.checkout("bepul")
        self.assertEqual(response.status_code, 201, response.data)
        order = Order.objects.get()
        self.assertEqual((order.promocode, order.total_price, order.delivery_price, order.promocode_discount),
                         (self.promocode, 500000, 0, 0))
        detail = self.client.get(f"/api/v1/order/{order.id}/").data["result"]
        self.assertTrue(detail["promocode"]["free_delivery"])

    def test_without_the_code_delivery_is_paid(self):
        self.assertEqual(self.checkout(code="NOSUCH").status_code, 201)
        self.assertEqual(Order.objects.get().total_price, 545000)

    def test_minimum_sum(self):
        self.fill(quantity=1)
        self.assertRefused(54)
        self.assertEqual(self.check().data["detail"], "Promokod 500 000 so'mdan boshlab ishlaydi")
        self.assertEqual(self.check(language="ru").data["detail"], "Промокод действует при заказе от 500 000 сум")

    def test_expired(self):
        Promocodes.objects.update(expires_at=date.today() - timedelta(days=1))
        self.assertRefused(19)

    def test_second_order(self):
        self.assertEqual(self.checkout().status_code, 201)
        self.fill()
        # not paid yet, but the code is taken
        self.assertRefused(55)
        # a canceled one gives it back
        Order.objects.update(status=Order.CANCELED)
        self.assertEqual(self.check().status_code, 200)
        self.assertEqual(self.checkout().status_code, 201)

    def test_paid_order_before(self):
        order = Order.objects.create(customer=self.customer, payment_type=1)
        self.assertEqual(self.check().status_code, 200)  # never paid: not an order yet
        order.payment_status = 2
        order.save()
        self.assertRefused(55)

    def test_deleted_account_with_the_same_phone(self):
        old = make_customer("+998900000402")
        Order.objects.create(customer=old, payment_type=1, payment_status=2)
        old.soft_delete()
        type(old).objects.filter(pk=self.customer.pk).update(phone_number="+998900000402")
        self.assertRefused(55)

    def test_another_customer(self):
        Order.objects.create(customer=make_customer("+998900000403"), promocode=self.promocode, payment_status=2)
        self.assertEqual(self.checkout().status_code, 201)

    def test_outside_tashkent(self):
        far = CustomerAddresses.objects.create(customer=self.customer, name="Samarqand", **SAMARKAND)
        self.assertEqual(self.check().status_code, 200)
        for response in (self.check(address_id=far.id), self.checkout(address_id=far.id)):
            self.assertEqual((response.status_code, response.data["error_code"]), (400, 56))
        CustomerAddresses.objects.exclude(id=far.id).delete()
        CustomerAddresses.objects.update(is_default=True)
        self.assertRefused(56)

    def test_checker_without_an_address(self):
        CustomerAddresses.objects.all().delete()
        self.assertEqual(self.check().status_code, 200)

    def test_admin_order(self):
        self.checkout()
        order = Order.objects.get()
        # the panel sends the form back after the campaign is over
        Promocodes.objects.update(expires_at=date.today() - timedelta(days=1))
        admin = APIClient()
        admin.force_authenticate(get_user_model().objects.create_user("promo-admin", password="x", is_staff=True))
        response = admin.patch(f"/api/v1/admin/orders/{order.id}/", {
            "promocode": {"id": self.promocode.id}, "delivery_price": "45000", "receiver_name": "Ali"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["promocode"]["free_delivery"])
        order.refresh_from_db()
        self.assertEqual((order.total_price, order.delivery_price), (500000, 0))
        # a new order can't take the expired code
        other = Order.objects.create(customer=self.customer, order_location=self.address)
        response = admin.patch(f"/api/v1/admin/orders/{other.id}/", {"promocode": self.promocode.id}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_telegram_caption(self):
        self.checkout()
        self.assertIn("бесплатная доставка", build_order_caption(build_order_data(Order.objects.get())))


class DiscountCodeTests(PromocodeCase):
    def make(self, code, customer=None, **fields):
        return Promocodes.objects.create(code=code, name=code, customer=customer, expires_at="2099-01-01", **fields)

    def test_percent_and_sum(self):
        self.make("sale10", self.customer, discount_precent=10)
        self.make("MINUS", self.customer, discount_price=20000)
        for code, goods, percent in (("SALE10", 450000, 10), ("minus", 480000, None)):
            result = self.check(code).data["result"]
            self.assertEqual((result["total_price"], result["saved_price"], result["discount_precent"],
                              result["free_delivery"]), (goods, 500000 - goods, percent, False))
            self.assertEqual(self.checkout(code).status_code, 201)
            order = Order.objects.order_by("-id").first()
            self.assertEqual((order.total_price, order.promocode_discount), (goods + 45000, 500000 - goods))
            self.fill()

    def test_code_of_another_customer(self):
        self.make("MINE", make_customer("+998900000404"), discount_precent=50)
        self.assertEqual(self.check("MINE").status_code, 404)
        self.assertEqual(self.checkout("MINE").status_code, 201)
        order = Order.objects.get()
        self.assertEqual((order.promocode, order.total_price), (None, 545000))

    def test_code_without_an_effect_never_makes_the_goods_free(self):
        self.make("EMPTY")
        self.make("BOTH", discount_precent=10, discount_price=1000)
        for code in ("EMPTY", "BOTH"):
            self.assertEqual(self.check(code).data["result"]["total_price"], 500000)
            self.checkout(code)
            self.assertEqual(Order.objects.order_by("-id").first().total_price, 545000)
            self.fill()
            with self.assertRaises(ValidationError):
                Promocodes.objects.get(code=code).clean()

    def test_no_code_sent(self):
        self.assertEqual(self.client.post("/api/v1/base/promocode/checker/", {}, format="json").status_code, 404)
