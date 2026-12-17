"""Support chat answers: a reply in the staff Telegram group becomes the operator's answer, every answer is
pushed to the customer. Telegram and FCM are mocked.
Run: env/Scripts/python.exe manage.py test apps.base.tests_chat_telegram"""
import io
import json
import tempfile
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from PIL import Image
from rest_framework.test import APIClient

from apps.base import chat as chat_state
from apps.base.models import Chat, Messages
from apps.base.telegram import INTERNAL_PREFIX, _build_chat_caption, send_chat_message_to_telegram
from apps.service.tests import ApiTestCase, make_customer

GROUP = -1001234
BOT_ID = 777
WEBHOOK = "/api/v1/auth/telegram/webhook/"


def run_now(task, *args):
    task(*args)


@override_settings(TELEGRAM_BOT_TOKEN=f"{BOT_ID}:token", TELEGRAM_CHANNEL_ID=str(GROUP),
                   TELEGRAM_CHAT_TOPIC_ID=5, TELEGRAM_OTP_WEBHOOK_SECRET="secret")
class ChatTelegramTests(ApiTestCase):
    def setUp(self):
        self.customer = make_customer("+998900000301")
        self.chat = Chat.objects.create(customer=self.customer)
        self.question = Messages.objects.create(chat=self.chat, message="Qachon keladi?")
        self.bot = self.patch("apps.base.telegram_reply.call_bot", return_value={"file_path": "photos/1.jpg"})
        self.push = self.patch("apps.base.chat.send_push_to_customer", return_value=1)
        self.patch("apps.base.telegram_reply.run_in_background", side_effect=run_now)
        self.patch("apps.base.chat.run_in_background", side_effect=run_now)
        self.admin_user = get_user_model().objects.create_user("admin", password="x", is_staff=True)
        self.message_id = 100
        cache.clear()

    def patch(self, target, **kwargs):
        patcher = mock.patch(target, **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def post_of(self, chat_id, sender=BOT_ID, key="text"):
        """The bot's post as Telegram sends it back: plain text, without the tags."""
        caption = _build_chat_caption({"chat_id": chat_id, "customer_name": "Olim", "customer_phone": None,
                                       "created_at": "17.12.2026 10:00", "text": "Qachon keladi?"})
        for tag in ("<b>", "</b>", "<i>", "</i>"):
            caption = caption.replace(tag, "")
        return {"message_id": 50, "from": {"id": sender, "is_bot": True}, key: caption}

    def send(self, secret="secret", group=GROUP, **message):
        self.message_id += 1
        update = {"update_id": 1, "message": {
            "message_id": self.message_id, "chat": {"id": group, "type": "supergroup"},
            "from": {"id": 9}, **message}}
        with self.captureOnCommitCallbacks(execute=True):
            return APIClient().post(WEBHOOK, update, format="json",
                                    HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=secret)

    def answers(self):
        return Messages.objects.filter(is_answer=True)

    def bot_methods(self):
        return [call.args[0] for call in self.bot.call_args_list]

    def test_reply_is_the_answer(self):
        self.assertEqual(self.send(text="Ertaga", reply_to_message=self.post_of(self.chat.id)).status_code, 200)
        answer = self.answers().get()
        self.assertEqual((answer.chat_id, answer.message), (self.chat.id, "Ertaga"))
        self.assertEqual((answer.author, answer.telegram_message_id), (self.admin_user, self.message_id))
        self.question.refresh_from_db()
        self.assertTrue(self.question.is_read)
        self.assertFalse(answer.is_read)
        self.assertEqual(self.bot_methods(), ["setMessageReaction"])

        customer_id, title, body = self.push.call_args.args
        self.assertEqual((customer_id, title, body), (self.customer.id, "Ответ оператора", "Ertaga"))
        self.assertEqual(self.push.call_args.kwargs["data"], {
            "type": "chat_answer", "chat_id": str(self.chat.id), "message_id": str(answer.id),
            "deeplink": "buildex://chat"})
        # the customer sees it
        messages = self.client_for(self.customer).get("/api/v1/base/chat/").data["result"]
        self.assertIn("Ertaga", [m["message"] for m in messages])

    def test_photo_answer(self):
        picture = io.BytesIO()
        Image.new("RGB", (10, 10)).save(picture, "JPEG")
        with tempfile.TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media), \
                mock.patch("apps.base.telegram_reply.requests.get") as get:
            get.return_value.content = picture.getvalue()
            self.send(photo=[{"file_id": "small"}, {"file_id": "big"}],
                      reply_to_message=self.post_of(self.chat.id, key="caption"))
            answer = self.answers().get()
            self.assertEqual(answer.image.size, len(picture.getvalue()))
        self.assertEqual(self.bot.call_args_list[0].args[1], {"file_id": "big"})
        self.assertIsNone(answer.message)
        self.assertEqual(self.push.call_args.args[2], "📷 Фото")

    def test_failed_photo_is_reported(self):
        self.bot.return_value = None
        self.send(photo=[{"file_id": "big"}], caption="Mana", reply_to_message=self.post_of(self.chat.id))
        self.assertFalse(self.answers().exists())
        self.assertEqual(self.bot_methods(), ["getFile", "sendMessage"])

    def test_not_answers(self):
        self.send(text="hammaga salom")
        self.send(text=f"{INTERNAL_PREFIX} kim javob beradi?", reply_to_message=self.post_of(self.chat.id))
        # the same text posted by a person, another post of the bot, a header further down a post
        self.send(text="x", reply_to_message=self.post_of(self.chat.id, sender=9))
        self.send(text="x", reply_to_message={"from": {"id": BOT_ID}, "text": "📝 Новый отзыв #5"})
        self.send(text="x", reply_to_message={
            "from": {"id": BOT_ID}, "text": "📝 Новый отзыв #5\n" + self.post_of(self.chat.id)["text"]})
        self.send(text="x", group=-999, reply_to_message=self.post_of(self.chat.id))
        self.assertEqual(self.send(secret="bad", text="x",
                                   reply_to_message=self.post_of(self.chat.id)).status_code, 403)
        self.assertFalse(self.answers().exists())
        self.bot.assert_not_called()
        self.push.assert_not_called()

    def test_repeated_update_is_saved_once(self):
        for _ in range(2):
            self.send(text="Ertaga", reply_to_message=self.post_of(self.chat.id))
            self.message_id -= 1
        self.assertEqual(self.answers().count(), 1)

    def test_unsupported_and_deleted_chat_are_reported(self):
        self.send(voice={"file_id": "v"}, reply_to_message=self.post_of(self.chat.id))
        self.send(text="x", reply_to_message=self.post_of(self.chat.id + 1000))
        self.assertFalse(self.answers().exists())
        self.assertEqual(self.bot_methods(), ["sendMessage", "sendMessage"])
        reply = json.loads(self.bot.call_args.args[1]["reply_parameters"])
        self.assertEqual(reply["message_id"], self.message_id)

    def test_guest_gets_the_answer_without_push(self):
        guest = Chat.objects.create(chat_token="g" * 32)
        self.send(text="Salom", reply_to_message=self.post_of(guest.id))
        self.assertTrue(self.answers().filter(chat=guest).exists())
        self.push.assert_not_called()

    def test_private_messages_still_go_to_the_otp_bot(self):
        with mock.patch("apps.authorization.api.v1.client.views.handle_telegram_update") as otp:
            self.send(text="/start abc", group=9)
            otp.assert_called_once()
            self.send(text="x")
            otp.assert_called_once()

    def test_panel_answer_is_pushed_in_the_customers_language(self):
        self.customer.language = "uz"
        self.customer.save()
        admin = APIClient()
        admin.force_authenticate(get_user_model().objects.create_user("chat-tg", password="x", is_staff=True))
        with self.captureOnCommitCallbacks(execute=True):
            response = admin.post("/api/v1/admin/messages/", {"chat": self.chat.id, "message": "a " * 300},
                                  format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["author"]["username"], "chat-tg")
        _, title, body = self.push.call_args.args
        self.assertEqual(title, "Operator javob berdi")
        self.assertEqual(len(body), chat_state.PUSH_BODY_LIMIT)

    def test_answer_read_already_is_not_pushed(self):
        answer = Messages.objects.create(chat=self.chat, message="x", is_answer=True, is_read=True)
        self.assertEqual(chat_state.send_answer_push(answer.id), 0)
        self.push.assert_not_called()

    def test_post_id_is_saved_and_finds_the_chat(self):
        with mock.patch("apps.base.telegram.call_bot", return_value={"message_id": 50}), \
                mock.patch("apps.base.telegram.connection"), \
                mock.patch("apps.base.telegram.threading.Thread") as thread:
            send_chat_message_to_telegram(self.question)
            thread.call_args.kwargs["target"](*thread.call_args.kwargs["args"])
        self.question.refresh_from_db()
        self.assertEqual(self.question.telegram_message_id, 50)
        # a post whose header is not recognized
        self.send(text="Ertaga", reply_to_message={"message_id": 50, "from": {"id": BOT_ID}, "text": "boshqa matn"})
        self.assertEqual(self.answers().get().chat_id, self.chat.id)

    def test_hint_only_with_the_webhook(self):
        self.assertIn("reply", self.post_of(1)["text"])
        with override_settings(TELEGRAM_OTP_WEBHOOK_SECRET=""):
            self.assertNotIn("reply", self.post_of(1)["text"])
