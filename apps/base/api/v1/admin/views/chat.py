from django.db.models import Count, Exists, F, Max, OuterRef, Prefetch, Q, Subquery, Window
from django.db.models.functions import Coalesce, RowNumber
from rest_framework.decorators import action
from rest_framework.response import Response
from apps.base import chat as chat_state
from apps.base.models import Chat, Messages
from utils.admin_views import AdminModelViewSet
from ..filters import ChatFilter, MessageFilter
from ..serializers import ChatReadSerializer, ChatSerializer, ChatStatsSerializer, MessageSerializer


class ChatViewSet(AdminModelViewSet):
    # a chat has nothing to edit: messages go through MessageViewSet
    http_method_names = ["get", "post", "delete", "head", "options"]
    filterset_class = ChatFilter
    search_fields = ("customer__full_name", "customer__phone_number")
    ordering_fields = ("id", "created_at", "last_activity_at", "messages_count", "unread_count")
    ordering = ("-last_activity_at", "-id")

    def get_queryset(self):
        last_message = Messages.objects.filter(chat=OuterRef("pk")).order_by("-created_at", "-id")
        unread = Messages.objects.filter(chat=OuterRef("pk"), is_answer=False, is_read=False)
        qs = Chat.objects.annotate(
            messages_count=Count("chat_messages"),
            unread_count=Count("chat_messages", filter=Q(chat_messages__is_answer=False,
                                                         chat_messages__is_read=False)),
            last_activity_at=Coalesce(Max("chat_messages__created_at"), "created_at"),
            last_is_answer=Subquery(last_message.values("is_answer")[:1]),
            has_unread=Exists(unread),
        )
        if self.action in ("stats", "read"):
            return qs
        # one query for the last message of every chat on the page
        last_messages = Messages.objects.annotate(_row=Window(
            RowNumber(), partition_by=F("chat_id"), order_by=[F("created_at").desc(), F("id").desc()],
        )).filter(_row=1)
        return qs.select_related("customer").prefetch_related(
            Prefetch("chat_messages", queryset=last_messages, to_attr="last_messages"))

    def get_serializer_class(self):
        if self.action == "stats":
            return ChatStatsSerializer
        if self.action == "read":
            return ChatReadSerializer
        return ChatSerializer

    @action(detail=False, methods=["get"], pagination_class=None)
    def stats(self, request):
        """Counts over the same filters as the list."""
        data = self.filter_queryset(self.get_queryset()).aggregate(
            total=Count("id", distinct=True),
            unanswered=Count("id", filter=Q(last_is_answer=False), distinct=True),
            guests=Count("id", filter=Q(customer__isnull=True), distinct=True),
            unread=Count("id", filter=Q(has_unread=True), distinct=True),
        )
        chats = self.filter_queryset(self.get_queryset()).values("id")
        data["unread_messages"] = Messages.objects.filter(
            chat__in=chats, is_answer=False, is_read=False).count()
        return Response(self.get_serializer(data).data)

    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        """The operator read the chat: the customer's unread messages (up to `last_id`) -> read + read_at.
        The operator's own answers are never touched (the customer reads those)."""
        chat = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        read = chat_state.mark_read(chat.id, chat_state.OPERATOR, serializer.validated_data.get("last_id"))
        return Response({"read": read})


class MessageViewSet(AdminModelViewSet):
    queryset = Messages.objects.select_related("chat", "author__staff_profile")
    serializer_class = MessageSerializer
    filterset_class = MessageFilter
    search_fields = ("message",)
    ordering_fields = ("id", "created_at")
    ordering = ("-created_at", "-id")

    def perform_destroy(self, instance):
        if instance.image:
            instance.image.delete(save=False)
        instance.delete()
