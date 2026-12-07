"""Store review test account: static OTP, no SMS (apps/authorization/review.py)."""
from datetime import datetime, timedelta
from unittest import mock

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.authorization.models import OTP, Customer

PHONE_AUTH = "/api/v1/auth/auth/phone/"
OTP_VERIFY = "/api/v1/auth/otp/verify/"
OTP_RESEND = "/api/v1/auth/otp/resend/"
SMS = "apps.authorization.services.EskizOTP.send_otp_service"


@override_settings(REVIEW_PHONE_NUMBERS=["998900000001"], REVIEW_OTP_CODE="24680",
                   REVIEW_OTP_LIFETIME_SECONDS=600, OTP_LIFETIME_SECONDS=60)
class ReviewLoginTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def phone_auth(self, phone):
        response = self.client.post(PHONE_AUTH, {"phone_number": phone, "platform": "android"}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()["result"]["otp_key"]

    def test_review_phone_gets_static_code_and_no_sms(self):
        with mock.patch(SMS) as sms:
            otp_key = self.phone_auth("+998 90 000 00 01")
        sms.assert_not_called()
        otp = OTP.objects.get(otp_key=otp_key)
        self.assertEqual(otp.otp_code, 24680)
        self.assertGreater(otp.expire_at, datetime.now() + timedelta(minutes=9))

        response = self.client.post(OTP_VERIFY, {"otp_key": otp_key, "otp_code": 24680, "platform": "android"},
                                    format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn("access_token", response.json()["result"])
        self.assertTrue(Customer.objects.get(phone_number="+998900000001").verified)

    def test_wrong_code_is_refused(self):
        with mock.patch(SMS):
            otp_key = self.phone_auth("998900000001")
        response = self.client.post(OTP_VERIFY, {"otp_key": otp_key, "otp_code": 11111}, format="json")
        self.assertEqual(response.status_code, 400, response.content)

    def test_resend_keeps_static_code_and_no_sms(self):
        with mock.patch(SMS):
            otp_key = self.phone_auth("998900000001")
        OTP.objects.filter(otp_key=otp_key).update(created_at=datetime.now() - timedelta(minutes=11))
        with mock.patch(SMS) as sms:
            response = self.client.post(OTP_RESEND, {"otp_key": otp_key}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        sms.assert_not_called()
        self.assertEqual(OTP.objects.get(otp_key=response.json()["result"]["otp_key"]).otp_code, 24680)

    def test_other_phone_works_as_usual(self):
        with mock.patch(SMS) as sms, mock.patch("apps.authorization.services.otp_code_generator", return_value=13579):
            otp_key = self.phone_auth("998901234567")
        sms.assert_called_once()
        otp = OTP.objects.get(otp_key=otp_key)
        self.assertEqual(otp.otp_code, 13579)
        self.assertLess(otp.expire_at, datetime.now() + timedelta(minutes=2))

    @override_settings(REVIEW_OTP_CODE="")
    def test_off_without_code(self):
        with mock.patch(SMS) as sms:
            otp_key = self.phone_auth("998900000001")
        sms.assert_called_once()
        self.assertNotEqual(OTP.objects.get(otp_key=otp_key).otp_code, 24680)

    @override_settings(REVIEW_OTP_CODE="1234")
    def test_off_with_broken_code(self):
        with mock.patch(SMS) as sms:
            self.phone_auth("998900000001")
        sms.assert_called_once()
