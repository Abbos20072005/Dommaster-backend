from django.urls import path
from .views import AuthViewSet, OTPViewSet, FCMTokenViewSet, TelegramViewSet

urlpatterns = [
    path("token/refresh/", AuthViewSet.as_view({"post": "refresh_token"}), name="token_refresh"),
    path("auth/phone/", AuthViewSet.as_view({"post": "phone_auth"}), name="phone_auth"),
    path("login/",AuthViewSet.as_view({"post": "login"}), name="login"),
    path("register/", AuthViewSet.as_view({"post": "register"}), name="register"),
    path("auth/me/", AuthViewSet.as_view({"get": "auth_me"}), name="auth_me"),
    path("change/password/", AuthViewSet.as_view({"patch": "change_password"}), name="change_password"),
    path("forgot/password/", AuthViewSet.as_view({"patch": "forgot_password"}), name="forgot_password"),
    path("reset/password/verify/", AuthViewSet.as_view({"post": "verify_reset_otp"}), name="verify_reset_otp"),
    path("reset/password/", AuthViewSet.as_view({"post": "reset_password"}), name="reset_password"),
    path("otp/verify/", OTPViewSet.as_view({"post": "otp_verify"}), name="otp_verify"),
    path("otp/resend/", OTPViewSet.as_view({"post": "otp_resend"}), name="otp_resend"),
    path("otp/telegram/", OTPViewSet.as_view({"post": "otp_telegram"}), name="otp_telegram"),
    path("telegram/link/", TelegramViewSet.as_view({"get": "link_status", "delete": "unlink"}), name="telegram_link"),
    path("telegram/webhook/", TelegramViewSet.as_view({"post": "webhook"}), name="telegram_webhook"),
    path("customer/update/", AuthViewSet.as_view({"patch": "update_customer_info"}), name="update_customer_info"),
    path("customer/role/", AuthViewSet.as_view({"post": "change_own_role"}), name="change_own_role"),
    path("professions/", AuthViewSet.as_view({"get": "profession_list"}), name="profession_list"),
    path("customer/profession/", AuthViewSet.as_view({"post": "choose_profession", "delete": "remove_profession"}), name="own_profession"),
    path("customer/profession/skip/", AuthViewSet.as_view({"post": "skip_profession"}), name="own_profession_skip"),
    path("customer/addresses/", AuthViewSet.as_view({"get": "addresses_list", "post": "address_create"}), name="addresses_list"),
    path("customer/addresses/<int:pk>/", AuthViewSet.as_view({"patch": "addresses_update", "delete": "delete_address"}), name="address_update"),
    path("fcm/token/", FCMTokenViewSet.as_view({"patch": "fcm_token", "delete": "fcmtoken_delete"}), name="fcm_token"),
    path("delete/account/", AuthViewSet.as_view({"delete": "delete_account"}), name="delete_account"),
]