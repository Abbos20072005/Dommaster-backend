"""WebSocket of the admin panel's support chat: `ws/admin/chats/?token=<admin access JWT>`.

Live read receipts: when the customer reads the operator's answers (or an operator the customer's messages) every
open socket gets
    {"type": "read", "chat_id", "reader": "customer" | "operator", "message_ids": [...], "read_at"}
so the panel turns ✓ into ✓✓ without reloading. One socket per panel tab, every chat on it (the panel filters by
`chat_id`). client -> {"type": "ping"} gives {"type": "pong"}; anything else is ignored.

Bad / missing / not an admin token -> close 4001; the token's expiry closes the socket too (4001) — the panel
reconnects with a fresh token. Events come from the HTTP process through the channel layer (`CHANNEL_LAYERS`,
Redis); an event missed while the socket was down is not repeated — the panel reloads the messages on reconnect.
"""
import logging
import time
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from apps.authorization.custom_jwt import AdminJwtAuthentication
from .chat import ADMIN_GROUP, LAYER

logger = logging.getLogger(__name__)

CLOSE_BAD_TOKEN = 4001


def admin_of_token(raw):
    """(admin, token expiry as a unix time) of an admin access token; (None, None) for anything else —
    a bad / expired token, a customer token, a blocked or non-staff user."""
    auth = AdminJwtAuthentication()
    try:
        token = auth.get_validated_token(raw)
        return auth.get_user(token), token.get("exp")
    except Exception:  # InvalidToken, AuthenticationFailed
        return None, None


class AdminChatConsumer(AsyncJsonWebsocketConsumer):
    channel_layer_alias = LAYER

    async def connect(self):
        params = parse_qs(self.scope.get("query_string", b"").decode())
        token = (params.get("token") or [""])[0]
        self.admin, self.expires_at = (await database_sync_to_async(admin_of_token)(token)) if token \
            else (None, None)
        await self.accept()
        if self.admin is None:
            await self.close(code=CLOSE_BAD_TOKEN)
            return
        await self.channel_layer.group_add(ADMIN_GROUP, self.channel_name)
        self.joined = True

    async def disconnect(self, code):
        if getattr(self, "joined", False):
            await self.channel_layer.group_discard(ADMIN_GROUP, self.channel_name)

    def expired(self):
        return self.expires_at is not None and time.time() >= self.expires_at

    async def receive_json(self, content, **kwargs):
        if self.expired():
            await self.close(code=CLOSE_BAD_TOKEN)
            return
        if isinstance(content, dict) and content.get("type") == "ping":
            await self.send_json({"type": "pong"})

    async def chat_event(self, message):
        """Group message of `apps.base.chat.broadcast`."""
        if self.expired():
            await self.close(code=CLOSE_BAD_TOKEN)
            return
        await self.send_json(message["event"])
