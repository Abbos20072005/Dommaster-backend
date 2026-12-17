"""Answering the support chat from the staff Telegram group.

An employee replies to the bot's "new chat message" post -> the reply is saved as the operator's answer.
Telegram allows a bot one webhook and the staff bot is the OTP bot by default, so the updates come through
the OTP webhook (`auth/telegram/webhook/`), which hands the group's ones over to `handle_group_update`.
The chat is read from the header of the post replied to (`telegram.CHAT_HEADER`), else
by the stored id of the post (`Messages.telegram_message_id`). The answer's author = the user `AUTHOR_USERNAME`.
"""
import json
import logging
import re

import requests
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.db import transaction

from apps.base import chat as chat_state
from apps.base.models import Chat, Messages
from apps.base.telegram import CHAT_HEADER, INTERNAL_PREFIX, call_bot
from utils.background import run_in_background

logger = logging.getLogger(__name__)

HEADER_PATTERN = re.compile(re.escape(CHAT_HEADER) + r"(\d+)(?:\n|$)")
# Telegram delivers an update again when the webhook answered too late
REPEAT_SECONDS = 86400
# every answer from the group is written in the name of this dashboard user, whoever replied
AUTHOR_USERNAME = "admin"

MSG_UNSUPPORTED = "⚠️ Клиенту не отправлено: поддерживаются только текст и фото."
MSG_NO_CHAT = "⚠️ Клиенту не отправлено: чат удалён."
MSG_FAILED = "⚠️ Клиенту не отправлено из-за ошибки. Ответьте ещё раз или через админ-панель."


def handle_group_update(update):
    """True = the update belongs to the staff group (whether it was an answer or not)."""
    message = update.get("message") or {}
    group = str(settings.TELEGRAM_CHANNEL_ID or "")
    if not group or str(message.get("chat", {}).get("id")) != group:
        return False

    chat_id = _replied_chat_id(message.get("reply_to_message") or {})
    text = (message.get("text") or message.get("caption") or "").strip()
    if chat_id is None or text.startswith(INTERNAL_PREFIX):
        return True
    if not cache.add(f"telegram:chat-answer:{message['message_id']}", 1, REPEAT_SECONDS):
        return True

    photos = message.get("photo") or []  # sizes of one photo, the largest is the last
    from . import tasks
    run_in_background(tasks.save_telegram_answer, chat_id, message["message_id"], text,
                      photos[-1]["file_id"] if photos else None)
    return True


def _replied_chat_id(post):
    """Chat id of the bot's own post; anybody else's message with the same text doesn't count."""
    bot_id = settings.TELEGRAM_BOT_TOKEN.split(":")[0]
    if not bot_id or str((post.get("from") or {}).get("id")) != bot_id:
        return None
    match = HEADER_PATTERN.match(post.get("text") or post.get("caption") or "")
    if match:
        return int(match.group(1))
    if not post.get("message_id"):  # filter(...=None) would match every message without a post
        return None
    return Messages.objects.filter(telegram_message_id=post.get("message_id"), is_answer=False) \
        .values_list("chat_id", flat=True).first()


def save_answer(chat_id, telegram_message_id, text, file_id):
    if not text and not file_id:
        return _tell_operator(telegram_message_id, MSG_UNSUPPORTED)
    if not Chat.objects.filter(pk=chat_id).exists():
        return _tell_operator(telegram_message_id, MSG_NO_CHAT)
    try:
        image = _download_photo(file_id) if file_id else None
        with transaction.atomic():
            message = Messages.objects.create(
                chat_id=chat_id, message=text or None, image=image, is_answer=True,
                author=get_user_model().objects.filter(username=AUTHOR_USERNAME).first(),
                telegram_message_id=telegram_message_id)
            chat_state.on_answer(message)
    except Exception as e:
        # the type only: a requests error carries the file url with the bot token
        logger.error("Telegram chat answer not saved: chat_id=%s error=%s", chat_id, type(e).__name__)
        return _tell_operator(telegram_message_id, MSG_FAILED)
    _call("setMessageReaction", telegram_message_id,
          reaction=json.dumps([{"type": "emoji", "emoji": "👌"}]))


def _download_photo(file_id):
    file = call_bot("getFile", {"file_id": file_id}, "chat answer photo")
    if not file:
        raise ValueError("getFile failed")
    response = requests.get(
        f"https://api.telegram.org/file/bot{settings.TELEGRAM_BOT_TOKEN}/{file['file_path']}", timeout=20)
    response.raise_for_status()
    return ContentFile(response.content, name="answer.jpg")  # Telegram photos are always JPEG


def _tell_operator(telegram_message_id, text):
    _call("sendMessage", None, text=text,
          reply_parameters=json.dumps({"message_id": telegram_message_id, "allow_sending_without_reply": True}),
          **({"message_thread_id": settings.TELEGRAM_CHAT_TOPIC_ID} if settings.TELEGRAM_CHAT_TOPIC_ID else {}))


def _call(method, telegram_message_id, **payload):
    """A call whose failure changes nothing: the answer is saved (or refused) already."""
    payload["chat_id"] = settings.TELEGRAM_CHANNEL_ID
    if telegram_message_id:
        payload["message_id"] = telegram_message_id
    try:
        call_bot(method, payload, "chat answer")
    except (requests.RequestException, ValueError) as e:
        logger.warning("Telegram %s failed: %s", method, type(e).__name__)
