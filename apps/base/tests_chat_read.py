"""Support chat read state: who reads what, read_at, client / admin endpoints, the backfill.
Run: env/Scripts/python.exe manage.py test apps.base.tests_chat_read"""
import io

from django.contrib.auth import get_user_model
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.base.models import Chat, Messages
from apps.service.tests import ApiTestCase, make_customer


class ChatReadTests(ApiTestCase):
    def setUp(self):
        self.customer = make_customer("+998900000101")
        self.chat = Chat.objects.create(customer=self.customer)
        self.question = Messages.objects.create(chat=self.chat, message="Qachon keladi?")
        self.answer = Messages.objects.create(chat=self.chat, message="Ertaga", is_answer=True)
        self.client_api = self.client_for(self.customer)
        self.admin = APIClient()
        self.admin.force_authenticate(get_user_model().objects.create_user("chat-admin", password="x", is_staff=True))

    def refresh(self):
        self.question.refresh_from_db()
        self.answer.refresh_from_db()

    def test_customer_reads_only_answers(self):
        count = self.client_api.get("/api/v1/base/chat/unread-count/").data["result"]["count"]
        self.assertEqual(count, 1)
        response = self.client_api.post("/api/v1/base/chat/read/", {}, format="json")
        self.assertEqual(response.data["result"], {"read": 1})
        self.refresh()
        self.assertTrue(self.answer.is_read)
        self.assertIsNotNone(self.answer.read_at)
        # the customer's own message stays unread: only the operator reads it
        self.assertFalse(self.question.is_read)
        self.assertIsNone(self.question.read_at)
        self.assertEqual(self.client_api.get("/api/v1/base/chat/unread-count/").data["result"]["count"], 0)
        messages = {m["id"]: m for m in self.client_api.get("/api/v1/base/chat/").data["result"]}
        self.assertTrue(messages[self.answer.id]["is_read"])
        self.assertFalse(messages[self.question.id]["is_read"])

    def test_last_id_keeps_newer_answers_unread(self):
        newer = Messages.objects.create(chat=self.chat, message="Yana", is_answer=True)
        response = self.client_api.post("/api/v1/base/chat/read/", {"last_id": self.answer.id}, format="json")
        self.assertEqual(response.data["result"], {"read": 1})
        newer.refresh_from_db()
        self.assertFalse(newer.is_read)

    def test_customer_message_marks_answers_read(self):
        self.client_api.post("/api/v1/base/chat/", {"message": "Rahmat"}, format="json")
        self.refresh()
        self.assertTrue(self.answer.is_read)
        self.assertFalse(Messages.objects.get(message="Rahmat").is_read)

    def test_guest_without_chat(self):
        guest = APIClient()
        self.assertEqual(guest.get("/api/v1/base/chat/unread-count/").data["result"]["count"], 0)
        self.assertEqual(guest.post("/api/v1/base/chat/read/", {}, format="json").data["result"], {"read": 0})
        self.assertEqual(Chat.objects.count(), 1)

    def test_guest_by_cookie(self):
        chat = Chat.objects.create(chat_token="guest-token")
        Messages.objects.create(chat=chat, message="Salom", is_answer=True)
        guest = APIClient()
        guest.cookies["chat_token"] = "guest-token"
        self.assertEqual(guest.get("/api/v1/base/chat/unread-count/").data["result"]["count"], 1)
        self.assertEqual(guest.post("/api/v1/base/chat/read/", {}, format="json").data["result"], {"read": 1})
        # the customer's chat is untouched
        self.answer.refresh_from_db()
        self.assertFalse(self.answer.is_read)

    def test_operator_reads_only_customer_messages(self):
        chat = self.admin.get(f"/api/v1/admin/chats/{self.chat.id}/").data
        self.assertEqual(chat["unread_count"], 1)
        self.assertEqual(self.admin.get("/api/v1/admin/chats/?has_unread=true").data["count"], 1)
        stats = self.admin.get("/api/v1/admin/chats/stats/").data
        self.assertEqual((stats["unread"], stats["unread_messages"]), (1, 1))

        response = self.admin.post(f"/api/v1/admin/chats/{self.chat.id}/read/", {}, format="json")
        self.assertEqual(response.data, {"read": 1})
        self.refresh()
        self.assertTrue(self.question.is_read)
        self.assertIsNotNone(self.question.read_at)
        # the operator's own answer stays unread: only the customer reads it
        self.assertFalse(self.answer.is_read)
        self.assertEqual(self.admin.get(f"/api/v1/admin/chats/{self.chat.id}/").data["unread_count"], 0)
        self.assertEqual(self.admin.get("/api/v1/admin/chats/?has_unread=true").data["count"], 0)

    def test_operator_answer_marks_customer_messages_read(self):
        response = self.admin.post("/api/v1/admin/messages/", {"chat": self.chat.id, "message": "Ha"}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertFalse(response.data["is_read"])
        self.refresh()
        self.assertTrue(self.question.is_read)

    def test_read_state_is_not_writable(self):
        response = self.admin.patch(f"/api/v1/admin/messages/{self.answer.id}/", {"is_read": True}, format="json")
        self.assertEqual(response.status_code, 200)
        self.answer.refresh_from_db()
        self.assertFalse(self.answer.is_read)

    def test_backfill_marks_old_messages(self):
        out = io.StringIO()
        call_command("mark_old_chat_messages_read", "--before", "2999-01-01 00:00:00", stdout=out)
        self.assertEqual(Messages.objects.filter(is_read=False).count(), 0)
        self.assertIsNone(Messages.objects.get(id=self.answer.id).read_at)
