from django.conf import settings
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.viewsets import ViewSet

from apps.service import feed
from apps.service.assistant import image, image_search, service
from apps.service.assistant.gemini import AssistantError, AssistantTimeout
from apps.service.attributes import request_language
from exceptions.error_exception import CustomApiException
from exceptions.error_messages import ErrorCodes
from utils import platform as platforms
from .assistant_serializers import (AssistantChatSerializer, AssistantConversationSerializer,
                                    AssistantImageSearchResultSerializer, AssistantImageSearchSerializer,
                                    AssistantReplySerializer)

IMAGE_ERRORS = {
    image.INVALID: ErrorCodes.IMAGE_INVALID,
    image.TOO_LARGE: ErrorCodes.IMAGE_TOO_LARGE,
    image.UNSUPPORTED: ErrorCodes.IMAGE_UNSUPPORTED_TYPE,
}

TAGS = ["Assistant"]
ERRORS_NOTE = (
    " Errors: 41 switched off or the month's / day's budget is spent (503, show the operator contacts),"
    " 42 daily limit used up (429), 43 Gemini did not answer (503), 44 too many messages in a minute (429)."
    " Phone / card numbers in `message` are masked before saving: `result.question.text` is the saved text,"
    " `question.pii_masked` = something was masked (show the \"don't write card numbers\" notice)."
    " A guest is told apart by the `X-Device-Id` header (else the `cart_token` cookie, else the IP)."
)


class AssistantViewSet(ViewSet):
    """AI shopping assistant (Gemini): product search and advice. The WebSocket `ws/assistant/` streams
    the same answers."""

    @extend_schema(
        summary="Ask the assistant",
        description=(
            "One message to the AI assistant -> its answer and the recommended products (`ProductSerializer`"
            " cards, live price). Send `conversation_id` of the previous answer to continue the conversation."
            + ERRORS_NOTE
        ),
        request=AssistantChatSerializer,
        responses={200: AssistantReplySerializer},
        tags=TAGS,
    )
    def chat(self, request):
        serializer = AssistantChatSerializer(data=request.data)
        if not serializer.is_valid():
            raise CustomApiException(error_code=ErrorCodes.VALIDATION_FAILED, message=serializer.errors)
        data = serializer.validated_data
        language = request_language(request)
        try:
            conversation, question, answer = service.begin(
                feed.Viewer.of(request), service.client_ip(request.META), data["message"],
                data.get("conversation_id"), language, platforms.of_request(request, data.get("platform")))
            result = service.reply(conversation, question, answer, language, request)
        except service.AssistantDisabled:
            raise CustomApiException(error_code=ErrorCodes.ASSISTANT_DISABLED)
        except service.TooFrequent:
            raise CustomApiException(error_code=ErrorCodes.ASSISTANT_TOO_FREQUENT)
        except service.LimitExceeded:
            raise CustomApiException(error_code=ErrorCodes.ASSISTANT_LIMIT_EXCEEDED)
        except AssistantError:
            raise CustomApiException(error_code=ErrorCodes.ASSISTANT_UNAVAILABLE)
        return Response(data={"result": result, "ok": True}, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Assistant conversation",
        description="The answered messages of the caller's conversation, oldest first, with their product cards."
                    " Another customer's / device's conversation -> 404.",
        responses={200: AssistantConversationSerializer},
        tags=TAGS,
    )
    def conversation(self, request, pk):
        viewer = feed.Viewer.of(request)
        conversation = service.owned_conversation(
            pk, viewer, service.identity(viewer, service.client_ip(request.META)))
        if conversation is None:
            raise CustomApiException(error_code=ErrorCodes.NOT_FOUND)
        return Response(data={"result": service.conversation_messages(conversation, request), "ok": True},
                        status=status.HTTP_200_OK)


class AssistantImageSearchViewSet(ViewSet):
    """Search by a picture (BLD-580). The upload stays in memory and is never stored."""
    parser_classes = [MultiPartParser]

    def initialize_request(self, request, *args, **kwargs):
        self.upload_handler = image.InMemoryUploadHandler(request)
        request.upload_handlers = [self.upload_handler]
        return super().initialize_request(request, *args, **kwargs)

    @extend_schema(
        summary="Search by a picture",
        description=(
            "multipart/form-data. The picture is checked by its bytes, re-encoded without metadata (EXIF / GPS)"
            " and shrunk to 1024 px before anything else sees it; neither version is stored."
            " Errors: 48 not a picture / can't be read / the shorter side under 200 px (400),"
            " 49 over 10 MB or 40 megapixels (413), 50 another picture type (415),"
            " 51 the day's searches by a picture are used up (429, a counter of its own; counted only for a"
            " picture that reaches the model), 52 the model did not answer in time (504),"
            " 41 switched off or the budget is spent (503), 43 the model did not answer (503)."
            " `status`: ok = cards in `products` (each with `match` exact / similar), no_match = nothing in the"
            " catalog (`handoff` true), not_product / low_quality = no search, `recognized` null, ask for another"
            " photo."
        ),
        request={"multipart/form-data": AssistantImageSearchSerializer},
        responses={200: AssistantImageSearchResultSerializer},
        tags=TAGS,
    )
    def image_search(self, request):
        trace = image_search.Trace()
        viewer = feed.Viewer.of(request)
        ip = service.client_ip(request.META)
        who = service.identity(viewer, ip)
        try:
            result = self._search(request, trace, viewer, who, ip)
        except CustomApiException as error:
            image_search.save_log(trace, viewer, who, error_code=error.detail["error_code"])
            raise
        image_search.save_log(trace, viewer, who, data=result)
        return Response(data={"result": result, "ok": True}, status=status.HTTP_200_OK)

    def _search(self, request, trace, viewer, who, ip):
        try:
            if not settings.ASSISTANT_IMAGE_SEARCH_ENABLED:
                raise service.AssistantDisabled()
            service.check_enabled()
        except service.AssistantDisabled:
            raise CustomApiException(error_code=ErrorCodes.ASSISTANT_DISABLED)
        if int(request.META.get("CONTENT_LENGTH") or 0) > image.MAX_BYTES + image.FORM_OVERHEAD:
            raise CustomApiException(error_code=ErrorCodes.IMAGE_TOO_LARGE)
        serializer = AssistantImageSearchSerializer(data=request.data)
        if self.upload_handler.too_large:
            raise CustomApiException(error_code=ErrorCodes.IMAGE_TOO_LARGE)
        if not serializer.is_valid():
            raise CustomApiException(error_code=ErrorCodes.VALIDATION_FAILED, message=serializer.errors)
        data = serializer.validated_data
        trace.channel, trace.ui_language = data["channel"], data["ui_language"]
        try:
            trace.picture = image.clean(data.pop("image").read())
        except image.ImageError as error:
            raise CustomApiException(error_code=IMAGE_ERRORS[error.code])
        try:
            image_search.take_limit(who, bool(viewer.customer_id), ip)
        except service.LimitExceeded:
            raise CustomApiException(error_code=ErrorCodes.IMAGE_LIMIT_EXCEEDED)
        try:
            result = image_search.search(trace.picture, data, request, trace)
        except AssistantTimeout:
            raise CustomApiException(error_code=ErrorCodes.ASSISTANT_TIMEOUT)
        except AssistantError:
            raise CustomApiException(error_code=ErrorCodes.ASSISTANT_UNAVAILABLE)
        result["conversation_id"] = result["message_id"] = None
        if data["source"] == "chat":
            conversation, answer = image_search.add_to_conversation(
                data.get("conversation_id"), viewer, who, data, result, trace)
            result["conversation_id"], result["message_id"] = conversation.pk, answer.pk
        return result
