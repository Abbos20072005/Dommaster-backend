"""Read state of the support chat messages.

A message is read by the other side only: the customer reads the operator's answers (`is_answer=True`),
the operator reads the customer's messages (`is_answer=False`) — nobody marks their own messages.
"""
from django.utils import timezone

from apps.base.models import Chat, Messages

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
    return messages.update(is_read=True, read_at=timezone.now())


def client_chat(request):
    """The caller's chat without creating one: the customer's, else the guest's by the `chat_token` cookie."""
    if request.user.id:
        return Chat.objects.filter(customer_id=request.user.id).first()
    token = request.COOKIES.get("chat_token")
    return Chat.objects.filter(chat_token=token).first() if token else None
