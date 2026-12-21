from django.core.cache import cache
from django.test import RequestFactory, TestCase, override_settings
from rest_framework.test import APIClient

from apps.authorization.api.v1.client.views import issue_customer_tokens
from apps.authorization.models import Customer, CustomerVisit
from apps.base.models import Messages
from apps.service import feed
from apps.service.models import Comment, InterestEvent, Product, Questions

LOCMEM = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "platform-tests"}}


@override_settings(CACHES=LOCMEM)
class PlatformTests(TestCase):
    """The platform is stored only as the client says it: the `X-Platform` header (a `platform` body field wins
    where an endpoint has one), nothing sent / an unknown value = "". Kept for later statistics."""

    def setUp(self):
        cache.clear()  # the once-a-day visit guard
        self.customer = Customer.objects.create(phone_number="998901110001", verified=True)
        self.product = Product.objects.create(name="Sement", name_ru="Цемент", name_uz="Sement",
                                              publish_status="published")

    def client_of(self, **headers):
        client = APIClient(**headers)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {issue_customer_tokens(self.customer)[0]}")
        return client

    def test_visit_per_platform(self):
        self.client_of(HTTP_X_PLATFORM="android").get("/api/v1/base/notifications/unread-count/")
        self.client_of(HTTP_X_PLATFORM="android").get("/api/v1/base/notifications/unread-count/")  # same day
        self.client_of(HTTP_X_PLATFORM="Site").get("/api/v1/base/notifications/unread-count/")
        self.client_of(HTTP_X_PLATFORM="web").get("/api/v1/base/notifications/unread-count/")  # unknown value
        self.assertEqual(sorted(CustomerVisit.objects.filter(customer=self.customer)
                                .values_list("platform", flat=True)), ["", "android", "site"])

    def test_comment_and_question(self):
        client = self.client_of(HTTP_X_PLATFORM="ios")
        response = client.post(f"/api/v1/comments/?product_id={self.product.pk}",
                               {"product_rating": 5, "comment": "Yaxshi"}, format="multipart")
        self.assertEqual(response.status_code, 201, response.content)
        response = client.post(f"/api/v1/questions/?product_id={self.product.pk}", {"question": "Bormi?"},
                               format="json")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(Comment.objects.get().platform, "ios")
        self.assertEqual(Questions.objects.get().platform, "ios")

    def test_search_and_view(self):
        request = RequestFactory().get("/", HTTP_X_DEVICE_ID="device-1", HTTP_X_PLATFORM="android")
        request.user = Customer()  # anonymous-like: no id
        feed.record_view(request, self.product.pk)
        feed.record_search(request, "sement", [], 3)
        self.assertEqual(set(InterestEvent.objects.values_list("platform", flat=True)), {"android"})

    def test_chat_body_wins_header_fallback(self):
        def post(client, **data):
            response = client.post("/api/v1/base/chat/", {"message": "salom", **data}, format="json")
            self.assertEqual(response.status_code, 200, response.content)
            return Messages.objects.get(pk=response.json()["result"]["id"]).platform

        self.assertEqual(post(APIClient(HTTP_X_PLATFORM="site"), platform="ios"), "ios")
        self.assertEqual(post(APIClient(HTTP_X_PLATFORM="android")), "android")
        browser = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"
        self.assertEqual(post(APIClient(HTTP_USER_AGENT=browser)), "")  # the User-Agent is never read
        # an unknown body value never refuses the message: the header, else unknown
        self.assertEqual(post(APIClient(HTTP_X_PLATFORM="ios"), platform="web"), "ios")
        self.assertEqual(post(APIClient(), platform="web"), "")
        self.assertEqual(post(APIClient(), platform=" Android "), "android")
