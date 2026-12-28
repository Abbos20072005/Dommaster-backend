"""Project estimates (BLD-788). Run: manage.py test apps.service.tests_estimates
Expected numbers are worked out by hand from the task's example (plan 60 × 10 000, 40 bought, price now 11 000)."""
from decimal import Decimal
from uuid import uuid4

from django.core.cache import cache
from rest_framework.test import APIClient

from apps.authorization.models import CustomerAddresses
from apps.payment.models import AtmosRefund, AtmosTransaction
from apps.service.models import Cart, CartItem, Estimate, EstimateItem, EstimateUsage, Order, OrderItem, \
    OrderItemProjectChange, Product, Project
from apps.service.pro import PAID
from apps.service.tests import ApiTestCase, make_customer, make_item_category, make_order, make_product

PRO = "/api/v1/pro/"
D = Decimal


class EstimateTestCase(ApiTestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.customer = make_customer("+998900000201")
        self.api = self.client_for(self.customer)
        _, self.category = make_item_category("Cement")
        self.cement = make_product("cement", self.category, 10000)
        self.sand = make_product("sand", self.category, 5000)
        self.project = Project.objects.create(customer=self.customer, name="Uy")
        self.estimate = Estimate.objects.create(project=self.project, name="Birinchi qavat", position=1)

    def ok(self, response, code=200):
        self.assertEqual(response.status_code, code, response.content)
        return response.json()["result"]

    def error(self, response, http, code):
        self.assertEqual((response.status_code, response.json().get("error_code")), (http, code), response.content)
        return response.json()["detail"]

    def add(self, *rows, estimate=None, **extra):
        body = {"items": [{"product_id": product.pk, "quantity": quantity} for product, quantity in rows], **extra}
        return self.api.post(f"{PRO}estimates/{(estimate or self.estimate).pk}/items/", body, format="json")

    def buy(self, *lines, estimate="default", project=None, **fields):
        order, items = make_order(self.customer, lines, payment_status=PAID, **fields)
        OrderItem.objects.filter(order=order).update(
            project=project or self.project, estimate=self.estimate if estimate == "default" else estimate)
        return order, items

    def detail(self, estimate=None):
        return self.ok(self.api.get(f"{PRO}estimates/{(estimate or self.estimate).pk}/"))

    def row(self, product=None, estimate=None):
        product = product or self.cement
        return next(row for row in self.detail(estimate)["items"] if row["product"]["id"] == product.pk)

    def use(self, mode, quantity=None, product=None, request_id=None):
        body = {"mode": mode, "request_id": request_id or str(uuid4())}
        if quantity is not None:
            body["quantity"] = quantity
        return self.api.post(f"{PRO}estimates/{self.estimate.pk}/items/{(product or self.cement).pk}/usages/", body,
                             format="json", HTTP_X_PLATFORM="android")

    def assertRow(self, row, **expected):
        sums = {name: float(value) for name, value in row["sums"].items()}
        for name, value in expected.items():
            actual = sums[name[:-4]] if name.endswith("_sum") else row[name]
            self.assertEqual(actual, value, name)


class ExampleTests(EstimateTestCase):
    def setUp(self):
        super().setUp()
        self.ok(self.add((self.cement, 60)))
        self.order, _ = self.buy((self.cement, 40))
        Product.objects.filter(pk=self.cement.pk).update(price=11000)

    def test_example_of_the_task(self):
        self.assertRow(self.row(), plan=60, bought=40, used=0, on_site=40, need=20, plan_sum=600000,
                       purchased_sum=400000, need_sum=220000, expected_sum=620000, diff_sum=20000,
                       price_changed=True, plan_price="10000.00", current_price="11000.00")
        result = self.ok(self.use("partial", 25))
        self.assertRow(result["item"], used=25, on_site=15, need=20, used_sum=250000, leftover_sum=150000)
        self.assertEqual((result["usage"]["platform"], result["usage"]["quantity"]), ("android", 25))
        totals = self.detail()["totals"]
        self.assertEqual((totals["plan"], totals["expected"], totals["diff"], totals["leftover"]),
                         ("600000.00", "620000.00", "20000.00", "150000.00"))
        self.assertEqual(totals["purchased_percent"], 64.5)  # 400 000 / 620 000

    def test_finished(self):
        self.use("partial", 25)
        result = self.ok(self.use("finished"))
        self.assertEqual((result["usage"]["mode"], result["usage"]["quantity"]), ("finished", 15))
        self.assertRow(result["item"], used=40, on_site=0, need=20, used_sum=400000, leftover_sum=0)
        # nothing is left: no second mark
        self.assertIsNone(self.ok(self.use("finished"))["usage"])
        self.assertEqual(EstimateUsage.objects.count(), 2)

    def test_canceled_order(self):
        self.use("partial", 25)
        self.order.status = Order.CANCELED
        self.order.save()
        self.assertRow(self.row(), bought=0, used=25, on_site=0, need=35, purchased_sum=0, used_sum=0)

    def test_unpaid_order_is_not_bought(self):
        Order.objects.filter(pk=self.order.pk).update(payment_status=0)
        self.assertRow(self.row(), bought=0, need=60)

    def test_marks_are_repeat_safe_and_canceled(self):
        self.ok(self.use("partial", 10, request_id="tap-1"))
        self.assertRow(self.ok(self.use("partial", 10, request_id="tap-1"))["item"], used=10)
        usage = EstimateUsage.objects.get()
        url = f"{PRO}estimates/usages/{usage.pk}/"
        for _ in range(2):
            self.assertRow(self.ok(self.api.delete(url))["item"], used=0, on_site=40)
        history = self.ok(self.api.get(f"{PRO}estimates/{self.estimate.pk}/usages/",
                                       {"product_id": self.cement.pk}))["content"]
        self.assertEqual(len(history), 1)
        self.assertIsNotNone(history[0]["canceled_at"])

    def test_refund(self):
        """10 of the 40 pieces and the delivery are refunded: 30 are left for 300 000."""
        order, item = self.order, self.order.order_items.get()
        Order.objects.filter(pk=order.pk).update(delivery_price=50000)
        charge = AtmosTransaction.objects.create(
            order=order, prepay_time=0, confirm_time=0, trans_id=1, success_trans_id=1, account="1",
            amount=45000000, confirmed=True, status_code="0")
        totals = self.ok(self.api.get(f"{PRO}projects/{self.project.pk}/estimates/"))["totals"]
        self.assertEqual((totals["delivery"], totals["total_purchased"]), ("50000.00", "450000.00"))
        lines = [{"item_id": item.pk, "quantity": 10, "amount": 10000000},
                 {"item_id": None, "quantity": 1, "amount": 5000000}]
        refund = AtmosRefund.objects.create(order=order, transaction=charge, amount=15000000, lines=lines,
                                            status=AtmosRefund.FAILED)
        self.assertRow(self.row(), bought=40)
        AtmosRefund.objects.filter(pk=refund.pk).update(status=AtmosRefund.CONFIRMED)
        self.assertRow(self.row(), bought=30, need=30, purchased_sum=300000)
        totals = self.ok(self.api.get(f"{PRO}projects/{self.project.pk}/estimates/"))["totals"]
        self.assertEqual((totals["delivery"], totals["total_purchased"]), ("0.00", "300000.00"))

    def test_promocode_discount_is_in_the_purchase(self):
        Order.objects.filter(pk=self.order.pk).update(promocode_discount=D("40000"))
        self.assertRow(self.row(), purchased_sum=360000, expected_sum=580000, diff_sum=-20000)
        self.assertRow(self.ok(self.use("partial", 10))["item"], used_sum=90000)


class RowTests(EstimateTestCase):
    def test_used_without_a_purchase(self):
        self.add((self.cement, 60))
        self.assertIn("quantity", self.error(self.use("finished"), 400, 5))
        self.assertRow(self.ok(self.use("finished", 10))["item"], bought=0, used=10, on_site=0, need=50, used_sum=0)

    def test_same_product_in_two_estimates(self):
        other = Estimate.objects.create(project=self.project, name="Ikkinchi qavat", position=2)
        self.add((self.cement, 10))
        self.add((self.cement, 10), estimate=other)
        self.buy((self.cement, 4))
        self.assertRow(self.row(), bought=4, need=6)
        self.assertRow(self.row(estimate=other), bought=0, need=10)

    def test_project_totals(self):
        other = Estimate.objects.create(project=self.project, name="Tom", position=2, status=Estimate.ARCHIVED)
        self.add((self.cement, 5))
        # 30 000 + 10 000 delivery, 20 000, 15 000 without an estimate
        self.buy((self.cement, 3), delivery_price=10000)
        self.buy((self.cement, 2), estimate=other)
        self.buy((self.sand, 3), estimate=None)
        foreign = Project.objects.create(customer=self.customer, name="Dacha")
        self.buy((self.sand, 9), estimate=None, project=foreign)
        data = self.ok(self.api.get(f"{PRO}projects/{self.project.pk}/estimates/", {"status": "active"}))
        totals = data["totals"]
        self.assertEqual([e["name"] for e in data["estimates"]], ["Birinchi qavat"])
        self.assertEqual((totals["purchased"], totals["without_estimate"], totals["delivery"],
                          totals["total_purchased"], totals["without_estimate_count"]),
                         ("50000.00", "15000.00", "10000.00", "75000.00", 1))
        summary = self.ok(self.api.get(f"{PRO}projects/{self.project.pk}/summary/"))["totals"]
        self.assertEqual(summary["total"], "75000.00")
        items = self.ok(self.api.get(f"{PRO}projects/{self.project.pk}/items/", {"estimate": "none"}))["content"]
        self.assertEqual([(i["product"]["id"], i["estimate"]) for i in items], [(self.sand.pk, None)])
        items = self.ok(self.api.get(f"{PRO}projects/{self.project.pk}/items/", {"estimate": other.pk}))["content"]
        self.assertEqual([i["estimate"]["name"] for i in items], ["Tom"])

    def test_bought_without_a_plan(self):
        self.buy((self.sand, 3))
        self.assertRow(self.row(self.sand), plan=0, bought=3, need=0, in_plan=False, plan_price=None,
                       purchased_sum=15000, diff_sum=15000)

    def test_unavailable_products(self):
        self.add((self.cement, 5), (self.sand, 2))
        Product.objects.filter(pk=self.cement.pk).update(quantity=0)
        self.assertRow(self.row(), need=5, need_sum=0, available=False, unavailable_reason="out_of_stock")
        totals = self.detail()["totals"]
        self.assertEqual((totals["need"], totals["unavailable_count"]), ("10000.00", 1))

    def test_add_again_remove_and_restore(self):
        self.add((self.cement, 5))
        Product.objects.filter(pk=self.cement.pk).update(price=20000)
        self.ok(self.add((self.cement, 2)))
        self.assertRow(self.row(), plan=7, plan_sum=70000)
        url = f"{PRO}estimates/{self.estimate.pk}/items/{self.cement.pk}/"
        result = self.ok(self.api.patch(url, {"quantity": 3, "comment": "M400"}, format="json"))
        self.assertRow(result["item"], plan=3, comment="M400")
        self.assertIsNone(self.ok(self.api.delete(url))["item"])
        self.assertEqual(self.api.delete(url).status_code, 404)
        self.assertRow(self.ok(self.api.post(url + "restore/"))["item"], plan=3, comment="M400")
        # taken out and added anew: a fresh row with today's price
        self.api.delete(url)
        self.add((self.cement, 4))
        self.assertRow(self.row(), plan=4, plan_sum=80000, comment="")
        self.assertEqual(EstimateItem.objects.count(), 1)

    def test_same_add_request_twice(self):
        for _ in range(2):
            self.ok(self.add((self.cement, 5), request_id="r1"))
        self.assertRow(self.row(), plan=5)
        self.ok(self.add((self.cement, 5), request_id="r2"))
        self.assertRow(self.row(), plan=10)
        # a refused request can be sent again
        self.error(self.add((self.cement, 0.5), request_id="r3"), 400, 5)
        self.ok(self.add((self.cement, 1), request_id="r3"))
        self.assertRow(self.row(), plan=11)

    def test_fractions(self):
        self.error(self.add((self.cement, 1.5)), 400, 5)
        self.error(self.add((self.cement, 0)), 400, 5)
        Product.objects.filter(pk=self.cement.pk).update(unit="kg")
        self.ok(self.add((self.cement, 1.5)))
        self.assertRow(self.ok(self.use("partial", 0.25))["item"], plan=1.5, used=0.25, need=1.25)
        self.error(self.use("partial", -1), 400, 5)


class EstimateCrudTests(EstimateTestCase):
    def test_crud(self):
        url = f"{PRO}projects/{self.project.pk}/estimates/"
        self.error(self.api.post(url, {"name": "  "}, format="json"), 400, 5)
        created = self.ok(self.api.post(url, {"name": " Tom  ishlari "}, format="json"), 201)
        self.assertEqual((created["name"], created["position"], created["status"]), ("Tom ishlari", 2, "active"))
        one = f"{PRO}estimates/{created['id']}/"
        self.assertIsNotNone(self.ok(self.api.patch(one, {"status": "completed"}, format="json"))["completed_at"])
        self.ok(self.add((self.sand, 1), estimate=Estimate.objects.get(pk=created["id"])))  # only a label
        self.ok(self.api.patch(one, {"status": "archived"}, format="json"))
        self.error(self.add((self.sand, 1), estimate=Estimate.objects.get(pk=created["id"])), 400, 57)
        self.assertIsNone(self.ok(self.api.patch(one, {"status": "active"}, format="json"))["archived_at"])
        self.assertEqual(self.api.delete(one).status_code, 204)

        self.buy((self.cement, 1))
        self.error(self.api.delete(f"{PRO}estimates/{self.estimate.pk}/"), 409, 58)

    def test_archived_project(self):
        self.add((self.cement, 1))
        self.api.post(f"{PRO}projects/{self.project.pk}/archive/")
        self.error(self.add((self.cement, 1)), 400, 38)
        self.error(self.use("partial", 1), 400, 38)
        self.error(self.api.post(f"{PRO}projects/{self.project.pk}/estimates/", {"name": "x"}, format="json"), 400, 38)
        self.error(self.api.post(f"{PRO}estimates/{self.estimate.pk}/to-cart/", {}, format="json"), 400, 38)
        self.assertRow(self.row(), plan=1)

    def test_someone_else(self):
        self.add((self.cement, 1))
        self.use("partial", 1)
        usage = EstimateUsage.objects.get()
        stranger = self.client_for(make_customer("+998900000202"))
        one, item = f"{PRO}estimates/{self.estimate.pk}/", f"{PRO}estimates/{self.estimate.pk}/items/{self.cement.pk}/"
        calls = [("get", f"{PRO}projects/{self.project.pk}/estimates/", None), ("get", one, None),
                 ("post", f"{PRO}projects/{self.project.pk}/estimates/", {"name": "x"}),
                 ("post", f"{PRO}projects/{self.project.pk}/estimate-items/", {"from_cart": True}),
                 ("patch", one, {"name": "x"}), ("delete", one, None), ("post", one + "items/", {"from_cart": True}),
                 ("patch", item, {"quantity": 2}), ("delete", item, None), ("post", item + "restore/", None),
                 ("post", item + "usages/", {"mode": "partial", "quantity": 1, "request_id": "x"}),
                 ("get", one + "usages/", None), ("post", one + "to-cart/", {}),
                 ("delete", f"{PRO}estimates/usages/{usage.pk}/", None)]
        for method, url, body in calls:
            self.assertEqual(getattr(stranger, method)(url, body, format="json").status_code, 404, (method, url))
            self.assertEqual(getattr(APIClient(), method)(url, body, format="json").status_code, 401, (method, url))
        self.assertRow(self.row(), plan=1, used=1)


class CartTests(EstimateTestCase):
    def setUp(self):
        super().setUp()
        self.cart = Cart.objects.create(customer=self.customer)

    def in_cart(self):
        return dict(CartItem.objects.filter(cart=self.cart).values_list("product_id", "quantity"))

    def to_cart(self, **body):
        return self.ok(self.api.post(f"{PRO}estimates/{self.estimate.pk}/to-cart/", body, format="json"))

    def test_project_without_estimates_from_cart(self):
        self.estimate.delete()
        CartItem.objects.create(cart=self.cart, product=self.cement, quantity=3)
        CartItem.objects.create(cart=self.cart, product=self.sand, quantity=2)
        Product.objects.filter(pk=self.sand.pk).update(is_active=False)
        url = f"{PRO}projects/{self.project.pk}/estimate-items/"
        result = self.ok(self.api.post(url, {"from_cart": True}, format="json", HTTP_ACCEPT_LANGUAGE="uz"))
        self.assertEqual(result["estimate"]["name"], "Asosiy smeta")
        self.assertEqual([(r["product"]["id"], r["plan"]) for r in result["estimate"]["items"]], [(self.cement.pk, 3)])
        self.assertEqual([(r["product_id"], r["reason"]) for r in result["skipped"]], [(self.sand.pk, "inactive")])
        # the only estimate is used again
        body = {"items": [{"product_id": self.cement.pk, "quantity": 1}]}
        self.assertEqual(self.ok(self.api.post(url, body, format="json"))["estimate"]["items"][0]["plan"], 4)
        self.assertEqual(self.project.estimates.count(), 1)
        Estimate.objects.create(project=self.project, name="2")
        self.assertIn("estimate_id", self.error(self.api.post(url, body, format="json"), 400, 5))

    def test_to_cart(self):
        done = make_product("done", self.category, 100)
        gone = make_product("gone", self.category, 100)
        few = make_product("few", self.category, 100)
        self.add((self.cement, 60), (done, 1), (gone, 1), (few, 9), (self.sand, 2))
        self.buy((self.cement, 40), (done, 1))
        Product.objects.filter(pk=gone.pk).update(is_active=False)
        Product.objects.filter(pk=few.pk).update(quantity=4)
        CartItem.objects.create(cart=self.cart, product=self.cement, quantity=5)
        CartItem.objects.create(cart=self.cart, product=self.sand, quantity=7, is_checked=False)
        for _ in range(2):  # a repeated request changes nothing
            result = self.to_cart()
            self.assertEqual({r["product_id"]: (r["quantity"], r["needed"], r["partial"]) for r in result["added"]},
                             {self.cement.pk: (20, 20, False), few.pk: (4, 9, True), self.sand.pk: (7, 2, False)})
            self.assertEqual({r["product_id"]: r["reason"] for r in result["skipped"]},
                             {done.pk: "not_needed", gone.pk: "inactive"})
            self.assertEqual(self.in_cart(), {self.cement.pk: 20, few.pk: 4, self.sand.pk: 7})
        self.cart.refresh_from_db()
        self.assertEqual(self.cart.total_price, 20 * 10000 + 4 * 100 + 7 * 5000)

    def test_selected_products_and_whole_units(self):
        Product.objects.filter(pk=self.cement.pk).update(unit="kg")
        self.add((self.cement, 2.5), (self.sand, 2))
        result = self.to_cart(product_ids=[self.cement.pk, 999999])
        self.assertEqual(self.in_cart(), {self.cement.pk: 3})
        self.assertEqual(result["skipped"], [{"product_id": 999999, "name": None, "reason": "not_in_estimate"}])


class OrderTests(EstimateTestCase):
    def setUp(self):
        super().setUp()
        self.cart = Cart.objects.create(customer=self.customer)
        CustomerAddresses.objects.create(customer=self.customer, name="uy", is_default=True)

    def order(self, **body):
        CartItem.objects.get_or_create(cart=self.cart, product=self.cement, defaults={"quantity": 2})
        return self.api.post("/api/v1/order/", {"payment_type": 0, **body}, format="json")

    def test_checkout_with_estimate(self):
        response = self.order(estimate_id=self.estimate.pk)
        self.assertEqual(response.status_code, 201, response.content)
        item = OrderItem.objects.get(order_id=response.json()["order_id"])
        self.assertEqual((item.project_id, item.estimate_id), (self.project.pk, self.estimate.pk))
        shown = self.ok(self.api.get(f"/api/v1/order/{item.order_id}/"))["order_items"][0]["estimate"]
        self.assertEqual(shown, {"id": self.estimate.pk, "name": "Birinchi qavat"})

    def test_checkout_refuses_a_wrong_estimate(self):
        other = Project.objects.create(customer=self.customer, name="Dacha")
        stranger = Project.objects.create(customer=make_customer("+998900000203"), name="X")
        foreign = Estimate.objects.create(project=stranger, name="x")
        archived = Estimate.objects.create(project=self.project, name="old", status=Estimate.ARCHIVED)
        for body in ({"estimate_id": foreign.pk}, {"estimate_id": archived.pk},
                     {"estimate_id": self.estimate.pk, "project_id": other.pk}):
            self.assertIn("estimate_id", self.error(self.order(**body), 400, 5))
        self.assertFalse(Order.objects.exists())
        self.assertEqual(self.order(project_id=self.project.pk).status_code, 201)
        self.assertIsNone(OrderItem.objects.get().estimate_id)

    def test_move_an_old_purchase(self):
        order, _ = self.buy((self.cement, 2), estimate=None)
        other = Estimate.objects.create(project=self.project, name="2")
        url = f"{PRO}orders/{order.pk}/link/"
        link = lambda **body: self.api.post(url, {"project_id": self.project.pk, **body}, format="json")
        moved = self.ok(link(estimate_id=self.estimate.pk))["order_items"][0]
        self.assertEqual(moved["estimate"]["id"], self.estimate.pk)
        self.assertRow(self.row(), bought=2)
        self.ok(link())  # not sent: stays
        self.assertRow(self.row(), bought=2)
        self.ok(link(estimate_id=other.pk))
        self.assertEqual(self.detail()["items"], [])
        self.assertEqual(self.ok(link(estimate_id=None))["order_items"][0]["estimate"], None)
        history = OrderItemProjectChange.objects.order_by("id").values_list("old_estimate", "new_estimate")
        self.assertEqual(list(history), [(None, self.estimate.pk), (self.estimate.pk, other.pk), (other.pk, None)])
        foreign = Estimate.objects.create(project=Project.objects.create(customer=self.customer, name="Dacha"), name="x")
        self.assertEqual(link(estimate_id=foreign.pk).status_code, 404)
        self.ok(link(estimate_id=self.estimate.pk))
        self.assertIsNone(self.ok(self.api.post(f"{PRO}orders/{order.pk}/unlink/", {}, format="json"))
                          ["order_items"][0]["estimate"])
        self.assertIsNone(OrderItem.objects.get(order=order).estimate_id)
