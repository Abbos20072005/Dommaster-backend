from datetime import datetime
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.service.models import AssistantConversation, AssistantMessage

URL = "/api/v1/admin/analytics/assistant/"


class AssistantStatsTests(TestCase):
    """Admin `analytics/assistant/` (BLD-654): numbers counted by hand from the rows below."""

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(get_user_model().objects.create_user("chat-admin", password="x", is_staff=True))
        self.site = AssistantConversation.objects.create(platform="site")
        self.app = AssistantConversation.objects.create(platform="ios")

    @staticmethod
    def exchange(conversation, created_at, question, text="", product_ids=(), tools=(), error="", latency_ms=0,
                 cost="0", operator=False, from_image=False):
        rows = [
            AssistantMessage.objects.create(conversation=conversation, role=AssistantMessage.USER, text=question,
                                            from_image=from_image),
            AssistantMessage.objects.create(
                conversation=conversation, role=AssistantMessage.ASSISTANT, text=text, product_ids=list(product_ids),
                tool_calls=[{"name": name, "args": {}, "count": 0} for name in tools], error=error,
                latency_ms=latency_ms, cost_usd=Decimal(cost), show_operator=operator, from_image=from_image),
        ]
        AssistantMessage.objects.filter(pk__in=[row.pk for row in rows]).update(created_at=created_at)

    def fill(self):
        day1, day3 = datetime(2026, 12, 1, 10), datetime(2026, 12, 3, 23, 59)
        self.exchange(self.site, day1, "Sement narxi?", "Bor", [1], ["search_products"], latency_ms=1000,
                      cost="0.0001")
        self.exchange(self.site, day1, "sement  narxi", "Topilmadi", tools=["search_products"], latency_ms=2000)
        self.exchange(self.site, day1, "Yetkazish qancha?", "Shartlar", tools=["get_policy"], latency_ms=3000,
                      operator=True)
        self.exchange(self.app, day1, "Telefonim +998 90 123 45 67, sement narxi", error="Read timed out",
                      latency_ms=30000)
        self.exchange(self.app, day1, "kafel")  # the answer row was never filled
        self.exchange(self.app, day3, "SEMENT NARXI", "Bor", [2], ["search_products"], latency_ms=4000)
        self.exchange(self.app, day1, "Rasm: sement", "Bor", [3], latency_ms=9, from_image=True)  # image_stats
        self.exchange(self.app, datetime(2026, 12, 4), "sement narxi", "Bor", [1], latency_ms=1)  # outside

    def get(self, **params):
        result = self.client.get(URL, {"date_from": "2026-12-01", "date_to": "2026-12-03", **params})
        self.assertEqual(result.status_code, 200, result.content)
        return result.json()

    def test_daily_rows(self):
        self.fill()
        data = self.get()
        self.assertEqual([row["date"] for row in data["days"]], ["2026-12-01", "2026-12-02", "2026-12-03"])
        first = data["days"][0]
        self.assertEqual(first["requests"], 5)
        shares = {item["key"]: (item["count"], item["percent"]) for item in first["statuses"] + first["errors"]}
        self.assertEqual(shares, {"products": (1, 20.0), "no_products": (1, 20.0), "other": (1, 20.0),
                                  "model_timeout": (1, 20.0), "model_error": (0, 0.0), "no_answer": (1, 20.0)})
        self.assertEqual(first["operator"], {"count": 1, "percent": 20.0})
        # 1000 / 2000 / 3000 / 30000 ms (the unfilled answer has no time): nearest rank p50 = 2nd, p95 = 4th
        self.assertEqual((first["p50_ms"], first["p95_ms"]), (2000, 30000))
        self.assertEqual(first["cost_usd"], 0.0001)
        self.assertEqual((data["days"][1]["requests"], data["days"][1]["p50_ms"]), (0, None))
        self.assertEqual((data["total"]["date"], data["total"]["requests"]), (None, 6))

    def test_top_questions(self):
        self.fill()
        data = self.get()
        self.assertEqual(data["top_questions"][0], {"text": "sement narxi", "count": 3})
        self.assertEqual({row["text"]: row["count"] for row in data["top_unanswered"]},
                         {"sement narxi": 1, "telefonim [TELEFON], sement narxi": 1, "kafel": 1})
        self.assertNotIn("123", str(data))

    def test_channel(self):
        self.fill()
        self.assertEqual(self.get(channel="app")["total"]["requests"], 3)
        self.assertEqual(self.get(channel="site")["total"]["requests"], 3)
        self.assertEqual(self.get(channel="unknown")["total"]["requests"], 0)

    def test_admin_only(self):
        self.assertEqual(APIClient().get(URL).status_code, 401)
