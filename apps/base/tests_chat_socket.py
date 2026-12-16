"""Admin chat WebSocket: live read receipts (✓✓) without reloading the panel.
Run: env/Scripts/python.exe manage.py test apps.base.tests_chat_socket"""
from unittest import mock

from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework.test import APIClient

from apps.authorization.api.v1.admin.serializers.auth import generate_admin_tokens
from apps.authorization.api.v1.client.views import issue_customer_tokens
from apps.base import chat as chat_state
from apps.base.models import Chat, Messages
from apps.base.routing import websocket_urlpatterns
from apps.service.tests import ApiTestCase, make_customer

IN_MEMORY = {"admin_chat": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}


@override_settings(CHANNEL_LAYERS=IN_MEMORY)
class AdminChatSocketTests(ApiTestCase):
    def setUp(self):
        self.customer = make_customer("+998900000201")
        self.chat = Chat.objects.create(customer=self.customer)
        self.question = Messages.objects.create(chat=self.chat, message="Qachon keladi?")
        self.answer = Messages.objects.create(chat=self.chat, message="Ertaga", is_answer=True)
        self.client_api = self.client_for(self.customer)
        self.staff = get_user_model().objects.create_user("chat-socket-admin", password="x", is_staff=True)
        self.token = generate_admin_tokens(self.staff)["access"]
        self.admin = APIClient()
        self.admin.force_authenticate(self.staff)
        # the socket's db lookups run in the test's thread and must keep the test transaction
        patcher = mock.patch("channels.db.close_old_connections")
        patcher.start()
        self.addCleanup(patcher.stop)

    def post(self, client, url, data=None):
        with self.captureOnCommitCallbacks(execute=True):
            return client.post(url, data or {}, format="json")

    def session(self, token, action=None):
        """Connects with `token`, runs `action` (sync, may write), returns (connected, close code, events)."""
        async def run():
            communicator = WebsocketCommunicator(URLRouter(websocket_urlpatterns), f"/ws/admin/chats/?token={token}")
            connected, _ = await communicator.connect()
            closed = None
            first = await communicator.receive_output(timeout=1) if not await communicator.receive_nothing(0.2) \
                else None
            if first and first["type"] == "websocket.close":
                closed = first["code"]
            events = []
            if closed is None and action:
                await database_sync_to_async(action)()
                while not await communicator.receive_nothing(0.3):
                    events.append(await communicator.receive_json_from())
            await communicator.disconnect()
            return connected, closed, events
        return async_to_sync(run)()

    def test_customer_read_reaches_the_panel(self):
        connected, closed, events = self.session(
            self.token, lambda: self.post(self.client_api, "/api/v1/base/chat/read/"))
        self.assertTrue(connected)
        self.assertIsNone(closed)
        self.answer.refresh_from_db()
        self.assertEqual(events, [{
            "type": "read", "chat_id": self.chat.id, "reader": "customer",
            "message_ids": [self.answer.id], "read_at": events[0]["read_at"],
        }])
        self.assertTrue(self.answer.is_read)

    def test_operator_read_and_answer_reach_the_panel(self):
        _, _, events = self.session(
            self.token, lambda: self.post(self.admin, f"/api/v1/admin/chats/{self.chat.id}/read/"))
        self.assertEqual([(e["reader"], e["message_ids"]) for e in events], [("operator", [self.question.id])])

    def test_customer_message_marks_answers_read_live(self):
        _, _, events = self.session(
            self.token, lambda: self.post(self.client_api, "/api/v1/base/chat/", {"message": "Rahmat"}))
        self.assertEqual([(e["reader"], e["message_ids"]) for e in events], [("customer", [self.answer.id])])

    def test_nothing_to_read_sends_nothing(self):
        self.answer.is_read = True
        self.answer.save()
        _, _, events = self.session(
            self.token, lambda: self.post(self.client_api, "/api/v1/base/chat/read/"))
        self.assertEqual(events, [])

    def test_bad_tokens_are_closed(self):
        customer_token, _ = issue_customer_tokens(self.customer)
        blocked = get_user_model().objects.create_user("chat-socket-blocked", password="x", is_staff=True,
                                                       is_active=False)
        for token in ("", "garbage", customer_token, generate_admin_tokens(blocked)["access"]):
            with self.subTest(token=token[:10]):
                _, closed, _ = self.session(token)
                self.assertEqual(closed, 4001)

    def test_ping(self):
        async def run():
            communicator = WebsocketCommunicator(URLRouter(websocket_urlpatterns),
                                                 f"/ws/admin/chats/?token={self.token}")
            await communicator.connect()
            await communicator.send_json_to({"type": "ping"})
            event = await communicator.receive_json_from(timeout=2)
            await communicator.disconnect()
            return event
        self.assertEqual(async_to_sync(run)(), {"type": "pong"})

    def test_broadcast_never_raises(self):
        with mock.patch.object(chat_state, "get_channel_layer", side_effect=ConnectionError("redis down")):
            chat_state.broadcast({"type": "read"})  # only logged
        response = self.post(self.client_api, "/api/v1/base/chat/read/")
        self.assertEqual(response.status_code, 200)
