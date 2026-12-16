from django.urls import path

from apps.base.consumers import AdminChatConsumer

websocket_urlpatterns = [
    path("ws/admin/chats/", AdminChatConsumer.as_asgi()),
]
