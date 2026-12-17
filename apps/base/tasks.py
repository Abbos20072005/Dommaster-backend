"""Celery tasks of the base app. The periodic ones are scheduled in `CELERY_BEAT_SCHEDULE`
(`config/settings.py`)."""
from celery import shared_task

from . import chat, notification_push, telegram_reply


@shared_task
def send_notification_push(notification_id):
    notification_push.send_push(notification_id)


@shared_task
def push_due_notifications():
    return notification_push.push_due_notifications()


@shared_task
def push_chat_answer(message_id):
    chat.send_answer_push(message_id)


@shared_task
def save_telegram_answer(chat_id, telegram_message_id, text, file_id):
    telegram_reply.save_answer(chat_id, telegram_message_id, text, file_id)
