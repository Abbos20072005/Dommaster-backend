"""Read state of the support chat messages.

A message is read by the other side only: the customer reads the operator's answers (`is_answer=True`),
the operator reads the customer's messages (`is_answer=False`) — nobody marks their own messages.
"""
import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction
from django.utils import timezone
from rest_framework.fields import DateTimeField

from apps.base.models import Chat, Messages

logger = logging.getLogger(__name__)

# every admin chat socket (apps/base/consumers.AdminChatConsumer) listens to this group of this layer
LAYER = "admin_chat"
ADMIN_GROUP = "admin_chats"

# who reads -> which messages they read
CUSTOMER = "customer"
OPERATOR = "operator"
READS_ANSWERS = {CUSTOMER: True, OPERATOR: False}


def unread(chat_id, reader):
    """Messages of the chat the reader has not read yet."""
    return Messages.objects.filter(chat_id=chat_id, is_answer=READS_ANSWERS[reader], is_read=False)


def mark_read(chat_id, reader, last_id=None):
    """Marks the other side's unread messages of the chat read (up to `last_id` when given — a message
    that arrived after the reader's screen was drawn stays unread). Returns how many were marked.
    queryset.update: `updated_at` stays the time the message was written / edited."""
    messages = unread(chat_id, reader)
    if last_id is not None:
        messages = messages.filter(id__lte=last_id)
    ids = list(messages.values_list("id", flat=True))
    if not ids:
        return 0
    read_at = timezone.now()
    # by id: a message that came between the select and the update is not marked without being sent
    count = Messages.objects.filter(id__in=ids, is_read=False).update(is_read=True, read_at=read_at)
    transaction.on_commit(lambda: broadcast({
        "type": "read",
        "chat_id": chat_id,
        "reader": reader,
        "message_ids": ids,
        "read_at": DateTimeField().to_representation(read_at),
    }))
    return count


def broadcast(event):
    """Sends an event to every open admin chat socket. Never raises: without the channel layer (Redis down)
    only the live update is lost — the state is in the db and the panel reads it on the next load."""
    try:
        layer = get_channel_layer(LAYER)
        if layer is not None:
            async_to_sync(layer.group_send)(ADMIN_GROUP, {"type": "chat.event", "event": event})
    except Exception:
        logger.warning("admin chat event %s not sent", event.get("type"), exc_info=True)


def client_chat(request):
    """The caller's chat without creating one: the customer's, else the guest's by the `chat_token` cookie."""
    if request.user.id:
        return Chat.objects.filter(customer_id=request.user.id).first()
    token = request.COOKIES.get("chat_token")
    return Chat.objects.filter(chat_token=token).first() if token else None
