from rest_framework import serializers
from apps.base.models import Banner, Chat, LoyaltyCard, AboutUs, Messages, Promocodes, News, Articles, Reviews, Video, DeleteButton, \
    BaseInformation, MarketBranch, Notification, BRANCH_TYPE_CHOICES, FaqItem, AppVersion
from apps.base.api.v1.admin.serializers.branch import ScheduleDaySerializer
from apps.base import app_version
from apps.base.stores import localized_snapshot, open_state
from apps.service.attributes import request_language
from utils import platform as platforms


class DeleteButtonSerializer(serializers.Serializer):
    is_deleted = serializers.BooleanField()


class NewsAuthorSerializer(serializers.Serializer):
    name = serializers.CharField()
    position = serializers.CharField(help_text='"" when not set')


class NewsSerializer(serializers.ModelSerializer):
    class Meta:
        model = News
        fields = (
            "id",
            "title",
            "slug",
            "image",
            "created_at",
            "updated_at",
        )

class NewsDetailSerializer(serializers.ModelSerializer):
    author = serializers.SerializerMethodField(help_text="null when the news has no author")

    class Meta:
        model = News
        fields = (
            "id",
            "title",
            "slug",
            "description",
            "image",
            "author",
            "created_at",
            "updated_at",
        )

    def get_author(self, obj) -> NewsAuthorSerializer(allow_null=True):
        if not obj.author_name:
            return None
        return {"name": obj.author_name, "position": obj.author_position or ""}

class ArticlesSerializer(serializers.ModelSerializer):
    class Meta:
        model = Articles
        fields = (
            "id",
            "title",
            "short_description",
            "created_at"
        )

class ArticlesDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Articles
        fields = (
            "id",
            "title",
            "description",
            "created_at"
        )

class ReviewsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reviews
        fields = (
            "id",
            "title",
            "short_description",
            "created_at"
        )

class ReviewsDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reviews
        fields = (
            "id",
            "title",
            "description",
            "created_at"
        )

class VideoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Video
        fields = (
            "id",
            "name",
            "url",
            "created_at"
        )

class PromocodeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Promocodes
        fields = (
            "id",
            "customer",
            "name",
            "code",
            "discount_precent",
            "free_delivery",
            "expires_at"
        )


class NotificationSerializer(serializers.ModelSerializer):
    # annotated by the view
    is_read = serializers.BooleanField(read_only=True)
    content_type_info = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = (
            "id",
            "title",
            "description",
            "image",
            "deeplink",
            "link_type",
            "page",
            "content_type_info",
            "is_read",
            "publish_at"
        )

    def get_content_type_info(self, obj):
        # the same shape as in the banners
        if obj.content_object:
            return {
                "model": obj.content_type.model,
                "id": obj.object_id
            }
        return None


class NotificationListParamsSerializer(serializers.Serializer):
    page = serializers.IntegerField(required=False, default=1, min_value=1)
    page_size = serializers.IntegerField(required=False, default=10, min_value=1)
    is_read = serializers.BooleanField(required=False, allow_null=True, default=None)


class NotificationUnreadCountSerializer(serializers.Serializer):
    unread_count = serializers.IntegerField()


class PromocodeRequestSerializer(serializers.Serializer):
    promocode = serializers.CharField(max_length=15, required=False)
    address_id = serializers.IntegerField(required=False, allow_null=True, help_text=(
        "Delivery address of the order; without it the customer's default one"))


class PromocodeCheckSerializer(serializers.Serializer):
    total_price = serializers.FloatField(help_text="Checked cart goods after the code, without the delivery")
    saved_price = serializers.FloatField(help_text="What the code takes off the goods, 0 for a free delivery code")
    discount_precent = serializers.IntegerField(allow_null=True, help_text="null = a fixed sum, 0 = free delivery")
    free_delivery = serializers.BooleanField(help_text="true = the order's delivery costs 0")
    promocode = serializers.CharField()


class PromocodeCheckResponseSerializer(serializers.Serializer):
    result = PromocodeCheckSerializer()
    ok = serializers.BooleanField()


class BannerSerializer(serializers.ModelSerializer):
    content_type_info = serializers.SerializerMethodField()

    class Meta:
        model = Banner
        fields = (
            "id",
            "title",
            "desktop_image",
            "mobile_image",
            "placement",
            "link_type",
            "link",
            "page",
            "content_type_info"
        )

    def get_content_type_info(self, obj):
        if obj.content_object:
            return {
                "model": obj.content_type.model,
                "id": obj.object_id
            }
        return None


class ChatCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Chat
        fields = (
            "id",
            "customer"
        )


class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Messages
        fields = (
            "id",
            "chat",
            "image",
            "message",
            "is_answer",
            "is_read",
            "read_at",
            "created_at"
        )


class ChatReadRequestSerializer(serializers.Serializer):
    """Client chat/read/ body (component name differs from the admin ChatReadSerializer)."""
    last_id = serializers.IntegerField(required=False, min_value=1,
                                       help_text="Mark answers up to this message id; not sent = all")


class ChatReadResultSerializer(serializers.Serializer):
    read = serializers.IntegerField(help_text="How many answers were marked read now")


class ChatUnreadCountSerializer(serializers.Serializer):
    count = serializers.IntegerField(help_text="Operator answers the customer has not read")


class MessageCreateSerializer(serializers.ModelSerializer):
    # any string: statistics only, so an unknown value never refuses the message (it is stored as "")
    platform = serializers.CharField(
        required=False, allow_blank=True, default="",
        help_text="Where the message is written: site / ios / android (case ignored); not sent or another value = "
                  "the `X-Platform` header, else unknown (stored for statistics only)")

    class Meta:
        model = Messages
        fields = (
            "id",
            "chat",
            "message",
            "image",
            "platform"
        )

    def validate(self, attrs):
        attrs["platform"] = platforms.of_request(self.context["request"], attrs.get("platform"))
        return attrs


class LoyaltyCardSerializer(serializers.ModelSerializer):
    class Meta:
        model = LoyaltyCard
        fields = (
            "id",
            "customer",
            "full_name",
            "card_number",
            "is_active"
        )


class AboutUsSerializer(serializers.ModelSerializer):
    class Meta:
        model = AboutUs
        fields = (
            "id",
            "description",
            "meta_title",
            "meta_description",
        )


class BaseInformationSerializer(serializers.ModelSerializer):
    class Meta:
        model = BaseInformation
        fields = (
            "id",
            "legal_name",
            "inn",
            "phone_number",
            "additional_phone_number",
            "email",
            "address",
            "working_hours",
            "free_delivery_from",
            "pickup_enabled",
            "telegram",
            "instagram",
            "facebook",
            "youtube",
            "telegram_support",
            "google_play_url",
            "app_store_url",
        )


class AppVersionQuerySerializer(serializers.Serializer):
    platform = serializers.ChoiceField(choices=AppVersion.PLATFORM_CHOICES)
    version = serializers.CharField(max_length=60, help_text="Installed version, e.g. 1.4.2 (a +build tail is ignored)")

    def validate_version(self, value):
        parsed = app_version.parse(value)
        if parsed is None:
            raise serializers.ValidationError("Versiya formati: 1.4.2")
        return parsed


class AppVersionSerializer(serializers.ModelSerializer):
    """`installed_version` (parsed) comes in the context."""
    update = serializers.SerializerMethodField()
    store_url = serializers.URLField(read_only=True, allow_null=True)

    class Meta:
        model = AppVersion
        fields = ("update", "latest_version", "min_version", "store_url", "message")

    def get_update(self, obj) -> str:
        return app_version.update_state(self.context["installed_version"], obj.min_version, obj.latest_version,
                                        obj.store_url)


class MarketBranchSerializer(serializers.ModelSerializer):
    class Meta:
        model = MarketBranch
        fields = (
            "id",
            "name",
            "location_name",
            "address",
            "branch_type",
            "latitude",
            "longitude",
            "working_hours",
            "description",
            "phone_number",
            "image",
            "position",
        )

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["branch_type"] = {
            "id": instance.branch_type,
            "name": dict(BRANCH_TYPE_CHOICES).get(instance.branch_type)
        }
        return data


class StoreNextOpenSerializer(serializers.Serializer):
    day = serializers.IntegerField(help_text="0 = Monday .. 6 = Sunday")
    time = serializers.CharField(help_text="HH:MM")
    date = serializers.DateField()


class StoreSerializer(serializers.ModelSerializer):
    """A store (`MarketBranch` of a pickup type) in the request language (an empty uz text falls back to ru);
    open state in Tashkent time."""
    name = serializers.CharField()
    address = serializers.SerializerMethodField(help_text='"" when the store has no address')
    landmark = serializers.SerializerMethodField(help_text='"" when there is no landmark')
    phone = serializers.CharField(source="phone_number", allow_null=True)
    photo = serializers.ImageField(source="image", allow_null=True)
    sort_order = serializers.IntegerField(source="position")
    schedule = ScheduleDaySerializer(many=True, read_only=True, help_text="7 days, 0 = Monday .. 6 = Sunday")
    is_open_now = serializers.SerializerMethodField()
    closes_at = serializers.SerializerMethodField(help_text="HH:MM today while open, else null")
    next_open = serializers.SerializerMethodField(help_text="When it opens next while closed, else null")

    class Meta:
        model = MarketBranch
        fields = ("id", "name", "address", "landmark", "phone", "email", "photo", "latitude", "longitude",
                  "schedule", "is_open_now", "closes_at", "next_open", "sort_order")

    def get_address(self, obj) -> str:
        # nullable column, but the JSON has always carried a string
        return obj.address or ""

    def get_landmark(self, obj) -> str:
        return obj.landmark or ""

    def _open_state(self, obj):
        if getattr(obj, "_open_state", None) is None:
            obj._open_state = open_state(obj.schedule)
        return obj._open_state

    def get_is_open_now(self, obj) -> bool:
        return self._open_state(obj)["is_open_now"]

    def get_closes_at(self, obj) -> str | None:
        return self._open_state(obj)["closes_at"]

    def get_next_open(self, obj) -> StoreNextOpenSerializer(allow_null=True):
        return self._open_state(obj)["next_open"]


class OrderPickupStoreSerializer(serializers.Serializer):
    """The order's pickup store as it was when the order was placed (`Order.pickup_store_snapshot`)."""
    id = serializers.IntegerField()
    name = serializers.CharField()
    address = serializers.CharField()
    landmark = serializers.CharField()
    phone = serializers.CharField()
    latitude = serializers.FloatField()
    longitude = serializers.FloatField()

    def to_representation(self, instance):
        return localized_snapshot(instance, request_language())


class FaqQuestionSerializer(serializers.ModelSerializer):
    answer = serializers.CharField(help_text="Limited HTML: <a href>, <b> / <strong>, <ul> / <ol> / <li>, <p>, <br>.")

    class Meta:
        model = FaqItem
        fields = ("id", "question", "answer", "page_keys", "updated_at")


class FaqCategorySerializer(serializers.Serializer):
    slug = serializers.CharField(help_text="general / technical / payment / orders / delivery")
    name = serializers.CharField(help_text="Category name in the request language.")
    questions = FaqQuestionSerializer(many=True)


class FaqQuerySerializer(serializers.Serializer):
    page = serializers.ChoiceField(choices=FaqItem.PAGE_KEYS, required=False)
