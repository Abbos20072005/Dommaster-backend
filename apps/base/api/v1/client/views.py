from rest_framework.viewsets import ViewSet
from rest_framework.response import Response
from rest_framework import status
import logging
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiResponse
from exceptions.error_exception import CustomApiException
from exceptions.error_messages import ErrorCodes
from apps.service.api.v1.client.serializers import PaginationSerializer
from apps.base.paginations.get_news import get_news_paginator
from apps.base.paginations.get_articles import get_articles_paginator
from apps.base.paginations.get_reviews import get_reviews_paginator
from apps.base.paginations.get_branches import get_branches_paginator
from .serializers import BannerSerializer, MessageSerializer, MessageCreateSerializer, AboutUsSerializer, \
    ChatCreateSerializer, PromocodeRequestSerializer, NewsSerializer, NewsDetailSerializer, ArticlesSerializer, \
    ArticlesDetailSerializer, ReviewsSerializer, ReviewsDetailSerializer, VideoSerializer, PromocodeSerializer, \
    DeleteButtonSerializer, BaseInformationSerializer, MarketBranchSerializer, NotificationSerializer, \
    NotificationListParamsSerializer, NotificationUnreadCountSerializer, StoreSerializer, \
    FaqCategorySerializer, FaqQuerySerializer, ChatReadRequestSerializer, ChatReadResultSerializer, ChatUnreadCountSerializer, \
    AppVersionQuerySerializer, AppVersionSerializer, PromocodeCheckResponseSerializer
from apps.base import chat as chat_state
from apps.authorization.professions import for_profession, profession_of
from apps.base.models import Banner, Chat, AboutUs, Messages, Promocodes, News, Articles, Reviews, Video, DeleteButton, \
    BaseInformation, MarketBranch, Notification, NotificationRead, FaqItem, AppVersion
from apps.base import faq, promocodes
from apps.authorization.models import CustomerAddresses
from apps.base.stores import pickup_stores
from apps.service.attributes import request_language
from apps.base.paginations.get_notifications import get_notifications_paginator
from django.db import transaction
from django.db.models import Exists, OuterRef
from apps.service import seo_redirects
from apps.service.models import Cart
from apps.base.telegram import send_chat_message_to_telegram
from drf_spectacular.types import OpenApiTypes
import secrets
from django.core.cache import cache

logger = logging.getLogger(__name__)


class VideoViewSet(ViewSet):
    @extend_schema(
        summary="Video list",
        description="Video list",
        responses={200: VideoSerializer(many=True)},
        tags=["Video"]
    )
    def video_list(self, request):
        video = Video.objects.order_by("-created_at", "-id")
        serializer = VideoSerializer(video, many=True, context={"request": request})
        return Response(data={"result": serializer.data, "ok": True}, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Video detail",
        description="Video detail",
        responses={200: VideoSerializer()},
        tags=["Video"]
    )
    def video_detail(self, request, pk):
        video = Video.objects.filter(id=pk).first()
        if not video:
            raise CustomApiException(error_code=ErrorCodes.NOT_FOUND)

        serializer = VideoSerializer(video, context={"request": request})
        return Response(data={"result": serializer.data, "ok": True}, status=status.HTTP_200_OK)


class ReviewsViewSet(ViewSet):
    @extend_schema(
        summary="Reviews list",
        description="Reviews list",
        parameters=[
            OpenApiParameter(
                name='page', location=OpenApiParameter.QUERY, description='Page', type=OpenApiTypes.INT),
            OpenApiParameter(
                name='page_size', location=OpenApiParameter.QUERY, description='Page size', type=OpenApiTypes.INT),
        ],
        responses={200: ReviewsSerializer(many=True)},
        tags=["Reviews"]
    )
    def reviews_list(self, request):
        params = request.query_params
        param_serializer = PaginationSerializer(data=params, context={"request": request})
        if not param_serializer.is_valid():
            raise CustomApiException(error_code=ErrorCodes.VALIDATION_FAILED, message=param_serializer.errors)

        reviews = Reviews.objects.all()
        return Response(data={
            "result": get_reviews_paginator(response_data=reviews, page=param_serializer.validated_data.get("page"),
                                            page_size=param_serializer.validated_data.get("page_size"),
                                            context={"request": request}), "ok": True}, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Reviews detail",
        description="Reviews detail",
        responses={200: ReviewsDetailSerializer()},
        tags=["Reviews"]
    )
    def reviews_detail(self, request, pk):
        reviews = Reviews.objects.filter(id=pk).first()
        if not reviews:
            raise CustomApiException(error_code=ErrorCodes.NOT_FOUND)

        serializer = ReviewsDetailSerializer(reviews, context={"request": request})
        return Response(data={"result": serializer.data, "ok": True}, status=status.HTTP_200_OK)


class ArticlesViewSet(ViewSet):
    @extend_schema(
        summary="Articles list",
        description="Articles list",
        parameters=[
            OpenApiParameter(
                name='page', location=OpenApiParameter.QUERY, description='Page', type=OpenApiTypes.INT),
            OpenApiParameter(
                name='page_size', location=OpenApiParameter.QUERY, description='Page size', type=OpenApiTypes.INT),
        ],
        responses={200: ArticlesSerializer(many=True)},
        tags=["Articles"]
    )
    def articles_list(self, request):
        params = request.query_params
        param_serializer = PaginationSerializer(data=params, context={"request": request})
        if not param_serializer.is_valid():
            raise CustomApiException(error_code=ErrorCodes.VALIDATION_FAILED, message=param_serializer.errors)

        articles = Articles.objects.all()
        return Response(data={
            "result": get_articles_paginator(response_data=articles, page=param_serializer.validated_data.get("page"),
                                             page_size=param_serializer.validated_data.get("page_size"),
                                             context={"request": request}), "ok": True}, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Articles detail",
        description="Articles detail",
        responses={200: ArticlesDetailSerializer()},
        tags=["Articles"]
    )
    def articles_detail(self, request, pk):
        articles = Articles.objects.filter(id=pk).first()
        if not articles:
            raise CustomApiException(error_code=ErrorCodes.NOT_FOUND)

        serializer = ArticlesDetailSerializer(articles, context={"request": request})
        return Response(data={"result": serializer.data, "ok": True}, status=status.HTTP_200_OK)


class NewsViewSet(ViewSet):
    @extend_schema(
        summary="News list",
        description="News list",
        parameters=[
            OpenApiParameter(
                name='page', location=OpenApiParameter.QUERY, description='Page', type=OpenApiTypes.INT),
            OpenApiParameter(
                name='page_size', location=OpenApiParameter.QUERY, description='Page size', type=OpenApiTypes.INT),
        ],
        responses={200: NewsSerializer(many=True)},
        tags=["News"]
    )
    def news_list(self, request):
        params = request.query_params
        param_serializer = PaginationSerializer(data=params, context={"request": request})
        if not param_serializer.is_valid():
            raise CustomApiException(error_code=ErrorCodes.VALIDATION_FAILED, message=param_serializer.errors)

        news = News.objects.order_by("-created_at", "-id")
        return Response(data={
            "result": get_news_paginator(response_data=news, page=param_serializer.validated_data.get("page"),
                                         page_size=param_serializer.validated_data.get("page_size"),
                                         context={"request": request}), "ok": True}, status=status.HTTP_200_OK)

    @extend_schema(
        summary="News detail",
        description="News detail. A deleted news answers 410 (error_code 40), an id that never existed 404.",
        responses={200: NewsDetailSerializer(), 404: OpenApiResponse(description="Not found"),
                   410: OpenApiResponse(description="Deleted")},
        tags=["News"]
    )
    def news_detail(self, request, pk):
        news = News.objects.filter(id=pk).first()
        if not news:
            deleted = seo_redirects.deleted_row(News, pk)
            raise CustomApiException(error_code=ErrorCodes.GONE if deleted else ErrorCodes.NOT_FOUND)

        serializer = NewsDetailSerializer(news, context={"request": request})
        return Response(data={"result": serializer.data, "ok": True}, status=status.HTTP_200_OK)


class PromocodeViewSet(ViewSet):
    @extend_schema(
        summary="Promocodes list",
        description="Promocodes list",
        responses={200: PromocodeSerializer(many=True)},
        tags=["Order"]
    )
    def promocode_list(self, request):
        promocode = Promocodes.objects.filter(customer_id=request.user.id)
        serializer = PromocodeSerializer(promocode, many=True, context={"request": request})
        return Response(data={"result": serializer.data, "ok": True}, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Promocode checker",
        description="The customer's own code or a common one, the letter case doesn't matter. The conditions are the "
                    "ones of `POST order/`: 400 with `error_code` 19 expired, 54 below the minimum sum, 55 not the "
                    "first order, 56 the address is not in Tashkent (`detail` = a text in the request language); "
                    "404 = no such code. Without any address 56 is not checked here.",
        request=PromocodeRequestSerializer(),
        responses={200: PromocodeCheckResponseSerializer()},
        tags=["Order"]
    )
    def promocode_checker(self, request):
        cart = Cart.objects.filter(customer_id=request.user.id).first()
        if not cart:
            raise CustomApiException(error_code=ErrorCodes.NOT_FOUND, message="Cart not found")

        data = request.data
        serializer = PromocodeRequestSerializer(data=data, context={"request": request})
        if not serializer.is_valid():
            raise CustomApiException(error_code=ErrorCodes.VALIDATION_FAILED, message=serializer.errors)

        promocode = promocodes.find(serializer.validated_data.get("promocode"), request.user.id)
        if not promocode:
            raise CustomApiException(error_code=ErrorCodes.NOT_FOUND, message="Promocode does not found")

        promocodes.check(promocode, request.user, cart.total_price)
        addresses = CustomerAddresses.objects.filter(customer_id=request.user.id)
        address_id = serializer.validated_data.get("address_id")
        address = addresses.filter(id=address_id).first() if address_id else addresses.filter(is_default=True).first()
        if address:
            promocodes.check_address(promocode, address)

        total_price = promocode.goods_after(cart.total_price)
        return Response(
            data={"result": {"total_price": total_price,
                             "saved_price": cart.total_price - total_price,
                             "discount_precent": promocode.discount_precent or (0 if promocode.free_delivery else None),
                             "free_delivery": promocode.free_delivery,
                             "promocode": serializer.validated_data.get("promocode")},
                  "ok": True}, status=status.HTTP_200_OK)


# `?platform=` -> channel flag of the banner
BANNER_PLATFORMS = {"site": "show_on_site", "ios": "show_on_ios", "android": "show_on_android"}


class BannerViewSet(ViewSet):
    @extend_schema(
        summary="Banner",
        description="Banners shown right now (visible, started, not expired), ordered by position. "
                    "`placement`: `home_top` = slider at the top of the home page (default; the old names "
                    "`site_home` / `app_home` mean the same), `home_bottom` = bottom of the home page, "
                    "`catalog` = category page. A banner made for some professions comes only to signed-in "
                    "customers of them, before the common ones.",
        parameters=[
            OpenApiParameter(name="placement", location=OpenApiParameter.QUERY, type=OpenApiTypes.STR,
                             enum=[value for value, _ in Banner.PLACEMENT_CHOICES]),
            OpenApiParameter(name="platform", location=OpenApiParameter.QUERY, type=OpenApiTypes.STR,
                             enum=list(BANNER_PLATFORMS)),
        ],
        responses={200: BannerSerializer(many=True)},
        tags=["Base"]
    )
    def banner_list(self, request):
        # cache_key = f"banner:list"
        # cached_data = cache.get(cache_key)
        # if cached_data:
        #     return Response(data={"result": cached_data, "ok": True}, status=status.HTTP_200_OK)

        # a client that knows no placements shows what it gets in the slider at the top of the home page
        placement = request.query_params.get("placement") or Banner.HOME_TOP
        banner = Banner.objects.filter(Banner.status_q(Banner.ACTIVE),
                                       placement=Banner.PLACEMENT_ALIASES.get(placement, placement))
        platform = BANNER_PLATFORMS.get(request.query_params.get("platform"))
        if platform:
            banner = banner.filter(**{platform: True})
        banner = for_profession(banner, profession_of(request), "position", "id")
        serializer = BannerSerializer(banner, many=True, context={"request": request}).data
        # cache.set(cache_key, serializer, timeout=1000)
        return Response(data={"result": serializer, "ok": True}, status=status.HTTP_200_OK)


def set_chat_cookie(response, chat):
    """The guest's chat cookie (read by chat_state.client_chat)."""
    response.set_cookie("chat_token", chat.chat_token, httponly=False, secure=True, samesite="None")


class ChatViewSet(ViewSet):
    @extend_schema(
        summary="Chat messages list",
        description="Messages of the caller's chat (customer by token, guest by the `chat_token` cookie). "
                    "A guest without a chat (no cookie / unknown cookie) gets `[]` — nothing is created, the "
                    "guest's chat is opened by the first `POST chat/`. A customer without a chat still gets the "
                    "new chat object on the first call (old behaviour, kept for the app).",
        responses={200: MessageSerializer(many=True)},
        tags=["Chat"]
    )
    def message_list(self, request):
        customer = request.user.id
        if not customer:
            # a guest's chat is created by the first message (message_create), never here: a page / poll
            # without the cookie made an empty chat on every call (prod 16.12: 60 in one hour)
            chat = chat_state.client_chat(request)
            if not chat:
                return Response(data={"result": [], "ok": True}, status=status.HTTP_200_OK)

            messages = Messages.objects.filter(chat=chat.id)
            serializer = MessageSerializer(messages, many=True, context={"request": request})
            resp = Response(data={"result": serializer.data, "ok": True}, status=status.HTTP_200_OK)
            set_chat_cookie(resp, chat)
            return resp

        chat = Chat.objects.filter(customer_id=customer).first()
        if not chat:
            create_serializer = ChatCreateSerializer(data={"customer": customer},
                                                     context={"request": request})
            if not create_serializer.is_valid():
                raise CustomApiException(error_code=ErrorCodes.VALIDATION_FAILED, message=create_serializer.errors)

            create_serializer.save()
            return Response(data={"result": create_serializer.data, "ok": True}, status=status.HTTP_200_OK)

        messages = Messages.objects.filter(chat=chat.id)
        serializer = MessageSerializer(messages, many=True, context={"request": request})
        return Response(data={"result": serializer.data, "ok": True}, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Chat message create",
        description="A message of the caller (`chat` is set by the server). A guest without a chat: the first "
                    "message creates the chat and the response sets the `chat_token` cookie — send it back "
                    "(`credentials: include`), otherwise the next message opens another chat.",
        request=MessageCreateSerializer(),
        responses={201: MessageSerializer()},
        tags=["Chat"]
    )
    def message_create(self, request):
        customer = request.user.id
        data = request.data.copy()

        if not customer:
            chat = chat_state.client_chat(request)
            # the guest's first message opens the chat; validated first, so a refused message creates nothing.
            # The token is always the server's: an unknown cookie (a deleted chat) is replaced, never reused.
            data.pop("chat", None)  # set by the server only
            if chat:
                data["chat"] = chat.id
            serializer = MessageCreateSerializer(data=data, context={"request": request})
            if chat is None:
                serializer.fields["chat"].required = False
            if not serializer.is_valid():
                raise CustomApiException(error_code=ErrorCodes.VALIDATION_FAILED, message=serializer.errors)

            with transaction.atomic():
                if chat is None:
                    chat = Chat.objects.create(chat_token=secrets.token_hex(16))
                message = serializer.save(chat=chat)
                # writing in the chat = the answers above it were seen
                chat_state.mark_read(chat.id, chat_state.CUSTOMER, last_id=message.id)
            send_chat_message_to_telegram(message)
            resp = Response(data={"result": serializer.data, "ok": True}, status=status.HTTP_200_OK)
            set_chat_cookie(resp, chat)
            return resp

        chat = Chat.objects.filter(customer_id=request.user.id).first()
        if not chat:
            raise CustomApiException(error_code=ErrorCodes.NOT_FOUND)

        data["chat"] = chat.id
        serializer = MessageCreateSerializer(data=data,
                                             context={"request": request})
        if not serializer.is_valid():
            raise CustomApiException(error_code=ErrorCodes.VALIDATION_FAILED, message=serializer.errors)

        message = serializer.save()
        chat_state.mark_read(chat.id, chat_state.CUSTOMER, last_id=message.id)
        send_chat_message_to_telegram(message)
        return Response(data={"result": serializer.data, "ok": True}, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Chat: mark the operator's answers read",
        description="Marks the operator's unread answers of the caller's chat (customer by token, guest by the "
                    "`chat_token` cookie) read and stores the read time. Only answers — the caller's own messages "
                    "are read by the operator. `last_id` = only answers up to that message id (the last one on "
                    "the screen); not sent = all. No chat yet → `read: 0`.",
        request=ChatReadRequestSerializer,
        responses={200: ChatReadResultSerializer},
        tags=["Chat"]
    )
    def chat_read(self, request):
        serializer = ChatReadRequestSerializer(data=request.data)
        if not serializer.is_valid():
            raise CustomApiException(error_code=ErrorCodes.VALIDATION_FAILED, message=serializer.errors)
        chat = chat_state.client_chat(request)
        read = chat_state.mark_read(chat.id, chat_state.CUSTOMER, serializer.validated_data.get("last_id")) \
            if chat else 0
        return Response(data={"result": {"read": read}, "ok": True}, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Chat: unread answers count",
        description="Operator answers of the caller's chat not read yet (badge). No chat → 0; creates nothing.",
        responses={200: ChatUnreadCountSerializer},
        tags=["Chat"]
    )
    def chat_unread_count(self, request):
        chat = chat_state.client_chat(request)
        count = chat_state.unread(chat.id, chat_state.CUSTOMER).count() if chat else 0
        return Response(data={"result": {"count": count}, "ok": True}, status=status.HTTP_200_OK)


class AboutUsViewSet(ViewSet):
    @extend_schema(
        summary="About Us",
        description="About Us",
        responses={200: AboutUsSerializer()},
        tags=["Base"]
    )
    def about_us(self, request):
        about_us = AboutUs.objects.last()
        serializer = AboutUsSerializer(about_us, context={"request": request})
        return Response(data={"result": serializer.data, "ok": True}, status=status.HTTP_200_OK)
    
class DeleteButtonViewSet(ViewSet):
    @extend_schema(
        summary="Delete Button",
        description="Delete Button",
        responses={200: DeleteButtonSerializer()},
        tags=["Delete Button"]
    )
    def delete_button(self, request):
        delete_button = DeleteButton.objects.last()
        return Response(data={"result": DeleteButtonSerializer(delete_button).data, "ok": True}, status=status.HTTP_200_OK)


class NotificationViewSet(ViewSet):
    @staticmethod
    def get_queryset(request):
        # common list + the customer's own read state
        is_read = NotificationRead.objects.filter(notification=OuterRef("pk"), customer_id=request.user.id)
        return Notification.visible_to(request.user).annotate(is_read=Exists(is_read)) \
            .prefetch_related("content_object")

    @extend_schema(
        summary="Notifications list",
        description="Published notifications (newest first), the same for every customer; `is_read` is the "
                    "current customer's read state. `?is_read=false` - only unread.",
        parameters=[
            OpenApiParameter(
                name='page', location=OpenApiParameter.QUERY, description='Page', type=OpenApiTypes.INT),
            OpenApiParameter(
                name='page_size', location=OpenApiParameter.QUERY, description='Page size', type=OpenApiTypes.INT),
            OpenApiParameter(
                name='is_read', location=OpenApiParameter.QUERY, description='Read state', type=OpenApiTypes.BOOL),
        ],
        responses={200: NotificationSerializer(many=True)},
        tags=["Notification"]
    )
    def notification_list(self, request):
        params = request.query_params
        param_serializer = NotificationListParamsSerializer(data=params, context={"request": request})
        if not param_serializer.is_valid():
            raise CustomApiException(error_code=ErrorCodes.VALIDATION_FAILED, message=param_serializer.errors)

        notifications = self.get_queryset(request)
        is_read = param_serializer.validated_data.get("is_read")
        if is_read is not None:
            notifications = notifications.filter(is_read=is_read)
        return Response(data={
            "result": get_notifications_paginator(response_data=notifications,
                                                  page=param_serializer.validated_data.get("page"),
                                                  page_size=param_serializer.validated_data.get("page_size"),
                                                  context={"request": request}), "ok": True},
            status=status.HTTP_200_OK)

    @extend_schema(
        summary="Notification detail",
        description="Returns the notification and marks it as read for the current customer.",
        responses={200: NotificationSerializer()},
        tags=["Notification"]
    )
    def notification_detail(self, request, pk):
        notification = self.get_queryset(request).filter(id=pk).first()
        if not notification:
            raise CustomApiException(error_code=ErrorCodes.NOT_FOUND)

        if not notification.is_read:
            NotificationRead.objects.get_or_create(notification=notification, customer_id=request.user.id)
            notification.is_read = True
        serializer = NotificationSerializer(notification, context={"request": request})
        return Response(data={"result": serializer.data, "ok": True}, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Unread notifications count",
        description="How many notifications the current customer has not read yet (badge).",
        responses={200: NotificationUnreadCountSerializer()},
        tags=["Notification"]
    )
    def notification_unread_count(self, request):
        unread_count = self.get_queryset(request).filter(is_read=False).count()
        return Response(data={"result": {"unread_count": unread_count}, "ok": True}, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Read all notifications",
        description="Marks every unread notification of the current customer as read.",
        request=None,
        responses={200: NotificationUnreadCountSerializer()},
        tags=["Notification"]
    )
    def notification_read_all(self, request):
        unread = self.get_queryset(request).filter(is_read=False).values_list("id", flat=True)
        NotificationRead.objects.bulk_create(
            [NotificationRead(notification_id=pk, customer_id=request.user.id) for pk in unread],
            # a parallel request (detail / second read-all) may have marked some already
            ignore_conflicts=True,
        )
        return Response(data={"result": {"unread_count": 0}, "ok": True}, status=status.HTTP_200_OK)


class BaseInformationViewSet(ViewSet):
    @extend_schema(
        summary="Base Information",
        description="Base Information",
        responses={200: BaseInformationSerializer()},
        tags=["Base"]
    )
    def base_info(self, request):
        base_info = BaseInformation.load()
        serializer = BaseInformationSerializer(base_info, context={"request": request})
        return Response(data={"result": serializer.data, "ok": True}, status=status.HTTP_200_OK)


class AppVersionViewSet(ViewSet):
    @extend_schema(
        summary="App update check",
        description="Called by the mobile app on start. `update`: `required` - the installed version is older than "
                    "`min_version`, the app must not be used until updated; `optional` - a newer version is out, offer "
                    "it; `none` - nothing to do. `message` in the Accept-Language language (null = the app's own text).",
        parameters=[AppVersionQuerySerializer],
        responses={200: AppVersionSerializer()},
        tags=["Base"]
    )
    def check_version(self, request):
        query = AppVersionQuerySerializer(data=request.query_params)
        if not query.is_valid():
            raise CustomApiException(error_code=ErrorCodes.VALIDATION_FAILED, message=query.errors)
        serializer = AppVersionSerializer(AppVersion.load(query.validated_data["platform"]),
                                          context={"installed_version": query.validated_data["version"]})
        return Response(data={"result": serializer.data, "ok": True}, status=status.HTTP_200_OK)


class StoreViewSet(ViewSet):
    @extend_schema(
        summary="Stores list",
        description="Active stores (pickup points) in `sort_order`, not paginated. Texts in the "
                    "Accept-Language language; `is_open_now` / `closes_at` / `next_open` by the schedule in "
                    "Tashkent time.",
        responses={200: StoreSerializer(many=True)},
        tags=["Stores"]
    )
    def store_list(self, request):
        stores = pickup_stores().order_by("position", "id")
        serializer = StoreSerializer(stores, many=True, context={"request": request})
        return Response(data={"result": serializer.data, "ok": True}, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Store detail",
        description="One active store; an inactive or unknown one = 404.",
        responses={200: StoreSerializer()},
        tags=["Stores"]
    )
    def store_detail(self, request, pk):
        store = pickup_stores().filter(id=pk).first()
        if not store:
            raise CustomApiException(error_code=ErrorCodes.NOT_FOUND)
        serializer = StoreSerializer(store, context={"request": request})
        return Response(data={"result": serializer.data, "ok": True}, status=status.HTTP_200_OK)


class BranchViewSet(ViewSet):
    @extend_schema(
        summary="Market branches list",
        description="Market branches list",
        parameters=[
            OpenApiParameter(
                name='page', location=OpenApiParameter.QUERY, description='Page', type=OpenApiTypes.INT),
            OpenApiParameter(
                name='page_size', location=OpenApiParameter.QUERY, description='Page size', type=OpenApiTypes.INT),
        ],
        responses={200: MarketBranchSerializer(many=True)},
        tags=["Base"]
    )
    def branch_list(self, request):
        params = request.query_params
        param_serializer = PaginationSerializer(data=params, context={"request": request})
        if not param_serializer.is_valid():
            logger.error("Branch list validation failed: %s", param_serializer.errors)
            raise CustomApiException(error_code=ErrorCodes.VALIDATION_FAILED, message=param_serializer.errors)

        branches = MarketBranch.objects.filter(is_active=True).order_by("position", "id")
        logger.info("Branch list fetched, total branches: %s", branches.count())
        return Response(data={
            "result": get_branches_paginator(response_data=branches,
                                             page=param_serializer.validated_data.get("page"),
                                             page_size=param_serializer.validated_data.get("page_size"),
                                             context={"request": request}), "ok": True}, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Market branch detail",
        description="Market branch detail",
        responses={200: MarketBranchSerializer()},
        tags=["Base"]
    )
    def branch_detail(self, request, pk):
        branch = MarketBranch.objects.filter(id=pk, is_active=True).first()
        if not branch:
            logger.warning("Market branch %s not found or inactive", pk)
            raise CustomApiException(error_code=ErrorCodes.NOT_FOUND)

        serializer = MarketBranchSerializer(branch, context={"request": request})
        logger.info("Market branch %s fetched", pk)
        return Response(data={"result": serializer.data, "ok": True}, status=status.HTTP_200_OK)


class FaqViewSet(ViewSet):
    @extend_schema(
        summary="FAQ",
        description="The fixed categories (general, technical, payment, orders, delivery - the tabs of the "
                    "page) that have an active question, in that order, each with its active questions in position "
                    "order, texts in the Accept-Language language. `?page=<key>` = only the questions shown on "
                    "that page (categories without one are left out). `answer` is limited HTML (links, bold, lists, paragraphs). Cached 15 min, an "
                    "admin change drops the cache.",
        parameters=[OpenApiParameter(name="page", location=OpenApiParameter.QUERY, type=OpenApiTypes.STR,
                                     enum=list(FaqItem.PAGE_KEYS), required=False)],
        responses={200: FaqCategorySerializer(many=True)},
        tags=["FAQ"]
    )
    def faq_list(self, request):
        params = FaqQuerySerializer(data=request.query_params)
        if not params.is_valid():
            raise CustomApiException(error_code=ErrorCodes.VALIDATION_FAILED, message=params.errors)
        page = params.validated_data.get("page")
        key = faq.cache_key(request_language(), page)
        data = cache.get(key)
        if data is None:
            data = FaqCategorySerializer(faq.active_categories(page, request_language()), many=True,
                                       context={"request": request}).data
            cache.set(key, data, faq.CACHE_TTL)
        return Response(data={"result": data, "ok": True}, status=status.HTTP_200_OK)
