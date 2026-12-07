"""Analytics flags of the site (BLD-633): otp/verify `user_id` + `is_new_user`, order `new_customer`."""
from unittest import mock

from django.test import TestCase
from rest_framework.test import APIClient

from apps.authorization.api.v1.client.views import issue_customer_tokens
from apps.authorization.models import Customer, OTP
from apps.service.models import Order
from apps.service.models.choices import PAYMENT_PENDING, PAYMENT_HOLD, PAYMENT_PAID, PAYMENT_CANCELLED

PHONE_AUTH = "/api/v1/auth/auth/phone/"
OTP_VERIFY = "/api/v1/auth/otp/verify/"
SMS = "apps.authorization.services.EskizOTP.send_otp_service"


class LoginFlagsTests(TestCase):
    def login(self, phone):
        client = APIClient()
        with mock.patch(SMS):
            otp_key = client.post(PHONE_AUTH, {"phone_number": phone}, format="json").json()["result"]["otp_key"]
        code = OTP.objects.get(otp_key=otp_key).otp_code
        response = client.post(OTP_VERIFY, {"otp_key": otp_key, "otp_code": code}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()["result"]

    def test_new_number_then_same_number(self):
        first = self.login("998901112233")
        customer = Customer.objects.get(phone_number="+998901112233")
        self.assertIs(first["is_new_user"], True)
        self.assertEqual(first["user_id"], str(customer.id))

        again = self.login("998901112233")
        self.assertIs(again["is_new_user"], False)
        self.assertEqual(again["user_id"], str(customer.id))

    def test_number_that_never_confirmed_the_code_is_still_new(self):
        with mock.patch(SMS):
            APIClient().post(PHONE_AUTH, {"phone_number": "998901112244"}, format="json")
        self.assertIs(self.login("998901112244")["is_new_user"], True)


class NewCustomerTests(TestCase):
    def setUp(self):
        self.customer = Customer.objects.create(phone_number="+998901234567", verified=True)

    def order(self, payment_status=PAYMENT_PENDING, status=Order.PENDING, customer=None):
        order = Order.objects.create(customer=customer or self.customer)
        Order.objects.filter(pk=order.pk).update(payment_status=payment_status, status=status)
        return Order.objects.get(pk=order.pk)

    def test_first_and_second_paid_order(self):
        first = self.order()
        self.assertTrue(first.new_customer)
        Order.objects.filter(pk=first.pk).update(payment_status=PAYMENT_PAID)
        first.refresh_from_db()
        # its own payment does not change it (success page reloaded)
        self.assertTrue(first.new_customer)
        self.assertFalse(self.order().new_customer)

    def test_held_order_counts_as_paid(self):
        self.order(payment_status=PAYMENT_HOLD)
        self.assertFalse(self.order().new_customer)

    def test_unpaid_and_canceled_orders_do_not_count(self):
        self.order()
        self.order(payment_status=PAYMENT_CANCELLED, status=Order.CANCELED)
        self.order(payment_status=PAYMENT_CANCELLED, status=Order.COMPLETED)
        self.assertTrue(self.order().new_customer)

    def test_completed_order_paid_on_delivery_counts(self):
        self.order(status=Order.COMPLETED)
        self.assertFalse(self.order().new_customer)

    def test_other_customers_orders_do_not_count(self):
        other = Customer.objects.create(phone_number="+998907654321", verified=True)
        self.order(payment_status=PAYMENT_PAID, customer=other)
        self.assertTrue(self.order().new_customer)

    def test_order_detail_returns_it(self):
        paid = self.order(payment_status=PAYMENT_PAID)
        second = self.order()
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {issue_customer_tokens(self.customer)[0]}")
        for order, expected in ((paid, True), (second, False)):
            response = client.get(f"/api/v1/order/{order.id}/")
            self.assertEqual(response.status_code, 200, response.content)
            self.assertIs(response.json()["result"]["new_customer"], expected)
