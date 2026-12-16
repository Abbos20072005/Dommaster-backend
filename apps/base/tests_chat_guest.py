"""Guest support chat: created by the first message only, never by GET; the cleanup of the old empty ones.
Run: env/Scripts/python.exe manage.py test apps.base.tests_chat_guest"""
import io
from unittest import mock

from django.core.management import call_command
from rest_framework.test import APIClient

from apps.base.models import Chat, Messages
from apps.service.tests import ApiTestCase, make_customer

TELEGRAM = "apps.base.api.v1.client.views.send_chat_message_to_telegram"


@mock.patch(TELEGRAM)
class GuestChatTests(ApiTestCase):
    def test_get_without_cookie_creates_nothing(self, _telegram):
        guest = APIClient()
        for _ in range(3):  # a page polling the chat
            response = guest.get("/api/v1/base/chat/")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data["result"], [])
            self.assertNotIn("chat_token", response.cookies)
        self.assertEqual(Chat.objects.count(), 0)

    def test_get_with_unknown_cookie_creates_nothing(self, _telegram):
        guest = APIClient()
        guest.cookies["chat_token"] = "deleted-chat"
        self.assertEqual(guest.get("/api/v1/base/chat/").data["result"], [])
        self.assertEqual(Chat.objects.count(), 0)

    def test_first_message_creates_chat_and_cookie(self, telegram):
        guest = APIClient()
        response = guest.post("/api/v1/base/chat/", {"message": "Salom"}, format="json")
        self.assertEqual(response.status_code, 200)
        chat = Chat.objects.get()
        self.assertIsNone(chat.customer)
        self.assertEqual(len(chat.chat_token), 32)
        self.assertEqual(response.cookies["chat_token"].value, chat.chat_token)
        self.assertEqual(response.data["result"]["chat"], chat.id)
        telegram.assert_called_once()

        # the cookie is kept by the client: the same chat on the next calls
        guest.post("/api/v1/base/chat/", {"message": "Yana"}, format="json")
        self.assertEqual(Chat.objects.count(), 1)
        messages = guest.get("/api/v1/base/chat/").data["result"]
        self.assertEqual([m["message"] for m in messages], ["Salom", "Yana"])

    def test_unknown_cookie_gets_a_new_server_token(self, _telegram):
        guest = APIClient()
        guest.cookies["chat_token"] = "x" * 100  # never stored: the token is always the server's
        response = guest.post("/api/v1/base/chat/", {"message": "Salom"}, format="json")
        chat = Chat.objects.get()
        self.assertNotEqual(chat.chat_token, "x" * 100)
        self.assertEqual(response.cookies["chat_token"].value, chat.chat_token)

    def test_chat_in_body_is_ignored(self, _telegram):
        other = Chat.objects.create(customer=make_customer("+998900000201"))
        guest = APIClient()
        guest.post("/api/v1/base/chat/", {"message": "Salom", "chat": other.id}, format="json")
        self.assertFalse(Messages.objects.filter(chat=other).exists())
        self.assertEqual(Chat.objects.filter(customer__isnull=True).count(), 1)

    def test_refused_message_creates_no_chat(self, telegram):
        guest = APIClient()
        response = guest.post("/api/v1/base/chat/", {"message": "Salom", "image": "not a file"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Chat.objects.count(), 0)
        telegram.assert_not_called()

    def test_customer_get_still_opens_chat(self, _telegram):
        customer = make_customer("+998900000202")
        response = self.client_for(customer).get("/api/v1/base/chat/")
        self.assertEqual(response.data["result"]["customer"], customer.id)
        self.assertTrue(Chat.objects.filter(customer=customer).exists())


class DeleteEmptyGuestChatsTests(ApiTestCase):
    def run_command(self, *args):
        out = io.StringIO()
        call_command("delete_empty_guest_chats", *args, stdout=out)
        return out.getvalue()

    def test_deletes_only_empty_guest_chats(self):
        empty = [Chat.objects.create(chat_token=f"t{i}") for i in range(3)]
        written = Chat.objects.create(chat_token="w")
        Messages.objects.create(chat=written, message="Salom")
        customer_chat = Chat.objects.create(customer=make_customer("+998900000203"))

        self.assertIn("Empty guest chats: 3", self.run_command("--dry-run"))
        self.assertEqual(Chat.objects.count(), 5)

        self.run_command()
        self.assertFalse(Chat.objects.filter(id__in=[c.id for c in empty]).exists())
        self.assertEqual(set(Chat.objects.values_list("id", flat=True)), {written.id, customer_chat.id})
        self.assertIn("Nothing to delete", self.run_command())
