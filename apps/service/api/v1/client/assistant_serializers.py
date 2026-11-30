from rest_framework import serializers

from apps.service.assistant.service import MESSAGE_MAX_LENGTH
from apps.service.models import AssistantMessage, ORDER_CHANNEL
from .serializers import ProductSerializer


class AssistantChatSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=MESSAGE_MAX_LENGTH, trim_whitespace=True)
    # the conversation to continue; missing / not the caller's -> a new conversation
    conversation_id = serializers.IntegerField(required=False, allow_null=True)
    platform = serializers.ChoiceField(choices=ORDER_CHANNEL, required=False, allow_blank=True, default="")


class AssistantImageSearchSerializer(serializers.Serializer):
    image = serializers.FileField(help_text="JPEG, PNG, WEBP, HEIC or HEIF; <= 10 MB, the shorter side >= 200 px")
    ui_language = serializers.ChoiceField(choices=["uz-latn", "uz-cyrl", "ru"],
                                          help_text="The language of the answer text")
    channel = serializers.ChoiceField(choices=["web", "app", "telegram"])
    # chat = a picture attached in the chat: the result is written into the conversation `conversation_id`
    # (the one of `assistant/chat/`; missing / not the caller's -> a new conversation); search = the camera button
    source = serializers.ChoiceField(choices=["search", "chat"], required=False, default="search")
    conversation_id = serializers.IntegerField(required=False, allow_null=True)
    note = serializers.CharField(max_length=200, required=False, allow_blank=True, default="",
                                 help_text="The customer's words to the picture")
    limit = serializers.IntegerField(min_value=1, max_value=12, required=False, default=5,
                                     help_text="Products to return: 5 in the chat, up to 12 on the search page")


class AssistantProductSerializer(ProductSerializer):
    # in_stock / low / check (the stock number is not reliable: ask to check) / out_of_stock
    stock_status = serializers.ChoiceField(choices=["in_stock", "low", "check", "out_of_stock"], read_only=True)

    class Meta(ProductSerializer.Meta):
        fields = (*ProductSerializer.Meta.fields, "stock_status")


class AssistantImageProductSerializer(AssistantProductSerializer):
    match = serializers.ChoiceField(choices=["exact", "similar"], read_only=True,
                                    help_text="exact = the articul, or the brand and the model of the picture")

    class Meta(AssistantProductSerializer.Meta):
        fields = (*AssistantProductSerializer.Meta.fields, "match")


class RecognizedProductSerializer(serializers.Serializer):
    title = serializers.CharField()
    product_type = serializers.CharField()
    brand = serializers.CharField(allow_null=True)
    article_or_model = serializers.CharField(allow_null=True)
    visible_text = serializers.ListField(child=serializers.CharField())
    attributes = serializers.DictField(child=serializers.CharField())
    confidence = serializers.ChoiceField(choices=["high", "medium", "low"],
                                         help_text="low: show «not sure, check it» over the result")


class AssistantImageSearchResultSerializer(serializers.Serializer):
    request_id = serializers.CharField()
    status = serializers.ChoiceField(choices=["ok", "no_match", "not_product", "low_quality"])
    recognized = RecognizedProductSerializer(allow_null=True, help_text="null for not_product / low_quality")
    products = AssistantImageProductSerializer(many=True)
    reply = serializers.CharField()
    suggestions = serializers.ListField(child=serializers.CharField())
    handoff = serializers.BooleanField(help_text="Show the \"contact the operator\" button")
    conversation_id = serializers.IntegerField(allow_null=True, help_text="source=chat: the conversation to continue")
    message_id = serializers.IntegerField(allow_null=True, help_text="source=chat: the answer's message")


class AssistantQuestionSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    text = serializers.CharField(help_text="The message as saved: phone / card numbers masked")
    pii_masked = serializers.BooleanField()


class AssistantReplySerializer(serializers.Serializer):
    conversation_id = serializers.IntegerField()
    message_id = serializers.IntegerField()
    question = AssistantQuestionSerializer()
    text = serializers.CharField()
    operator = serializers.BooleanField(help_text="Show the \"contact the operator\" button under the answer")
    products = AssistantProductSerializer(many=True)


class AssistantHistoryMessageSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    role = serializers.ChoiceField(choices=AssistantMessage.ROLE_CHOICES)
    text = serializers.CharField()
    pii_masked = serializers.BooleanField()
    operator = serializers.BooleanField()
    from_image = serializers.BooleanField(help_text="A search by a picture sent in the chat: show a photo mark")
    created_at = serializers.DateTimeField()
    products = AssistantProductSerializer(many=True)


class AssistantConversationSerializer(serializers.Serializer):
    conversation_id = serializers.IntegerField()
    messages = AssistantHistoryMessageSerializer(many=True)
