from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from decimal import Decimal, InvalidOperation
import re
from apps.authorization.api.v1.client.serializers import CustomerSerializer, CustomerAddressesSerializer
from apps.authorization.models import CustomerAddresses
from apps.service.models import Product, ProductCategory, ProductItemCategory, ProductSubCategory, ProductImage, Comment, \
    Order, OrderItem, Brand, Sale, AddsBrands, Favourites, Cart, CartItem, ProductCharacteristics, Questions, \
    RecentlyViewedProducts, Service, CommentReply, CommentImages, QuestionsReply, \
    ProductVariantGroup, ProductVariantItem, ProductItemCategoryFilterSchema, HomeBlock, FilterPage, ORDER_CHANNEL, \
    Project, Estimate
from apps.service.models.choices import PAYMENT_ON_DELIVERY
from apps.service import catalog_export, feed, merchant_feed, product_links
from apps.service.attributes import display_value, product_attribute_values, request_language
from exceptions.error_exception import CustomApiException
from exceptions.error_messages import ErrorCodes
from apps.base.api.v1.client.serializers import PromocodeSerializer, MarketBranchSerializer, BannerSerializer, \
    OrderPickupStoreSerializer
from apps.base.models import BaseInformation
from apps.base.stores import pickup_stores


def normalize_delivery_price(raw):
    if raw is None:
        return None
    if isinstance(raw, bool):
        return Decimal("1") if raw else Decimal("0")
    if isinstance(raw, (int, float, Decimal)):
        return Decimal(str(raw))

    value = re.sub(r"[^\d.,-]", "", str(raw))
    if "," in value and "." in value:
        value = value.replace(",", "")
    elif "," in value:
        value = value.replace(",", ".")

    try:
        return Decimal(value)
    except InvalidOperation:
        return None


class TranslatedSerializerMixin:
    """The request language, for the data modeltranslation does not resolve on its own.

    A translated model field (`name`, `slug`, `description`, `alt`, ...) needs nothing: `LocaleMiddleware`
    activates the language of the request and modeltranslation reads that column, an empty uz falling back
    to ru. This is for the rest - breadcrumbs, JSON snapshots, the value labels of attributes.
    """
    def get_language(self):
        return request_language()


class ProductAnnotationMixin:
    """
    Mixin for product serializers that reads annotation-based fields
    (_is_in_cart, _is_favourite, _cart_quantity) set at the queryset level
    in views, eliminating N+1 queries. Falls back to per-object DB queries
    if annotations are not present (e.g. single-object detail views).
    """
    def get_in_cart(self, obj):
        if hasattr(obj, '_is_in_cart'):
            return obj._is_in_cart
        # Fallback for non-annotated querysets
        request = self.context.get("request")
        if not request:
            return False
        customer = getattr(request.user, 'id', None)
        token = request.COOKIES.get("cart_token")
        if customer:
            return CartItem.objects.filter(cart__customer_id=customer, product=obj).exists()
        elif token:
            return CartItem.objects.filter(cart__cart_token=token, product=obj).exists()
        return False

    def get_is_favourite(self, obj):
        if hasattr(obj, '_is_favourite'):
            return obj._is_favourite
        request = self.context.get("request")
        if not request:
            return False
        customer = getattr(request.user, 'id', None)
        fav_token = request.COOKIES.get("favourite_token")
        if customer:
            return Favourites.objects.filter(customer_id=customer, product=obj).exists()
        elif fav_token:
            return Favourites.objects.filter(favourite_token=fav_token, product=obj).exists()
        return False

    def get_in_cart_quantity(self, obj):
        if hasattr(obj, '_cart_quantity'):
            return obj._cart_quantity or 0
        request = self.context.get("request")
        if not request:
            return 0
        customer = getattr(request.user, 'id', None)
        token = request.COOKIES.get("cart_token")
        if customer:
            cart_item = CartItem.objects.filter(cart__customer_id=customer, product_id=obj.id).first()
            return cart_item.quantity if cart_item else 0
        elif token:
            cart_item = CartItem.objects.filter(cart__cart_token=token, product_id=obj.id).first()
            return cart_item.quantity if cart_item else 0
        return 0

def refuse_payment_on_delivery(value):
    if value == PAYMENT_ON_DELIVERY:
        raise serializers.ValidationError("Оплата при получении недоступна, оплатите заказ картой онлайн")
    return value


class OrderCreateSerializer(serializers.Serializer):
    promocode = serializers.CharField(max_length=15, required=False)
    # PAYMENT_TYPE 1-3; 0 = not chosen yet (the app sends it, the order is paid later with `order/pay/`)
    payment_type = serializers.IntegerField(required=True, min_value=0, max_value=4,
                                            validators=[refuse_payment_on_delivery],
                                            help_text="4 (on delivery) is refused")
    payment_method = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    is_web = serializers.BooleanField(required=False)
    channel = serializers.ChoiceField(choices=ORDER_CHANNEL, required=False,
                                      help_text="Where the order is placed; without it `is_web` = site")
    address_id = serializers.IntegerField(required=False)
    delivery_type = serializers.IntegerField(required=False, default=0, min_value=0, max_value=1)
    delivery_price = serializers.CharField(required=False, allow_blank=True)
    receiver_name = serializers.CharField(max_length=255, required=False, allow_null=True, allow_blank=True)
    receiver_phone = serializers.CharField(max_length=14, required=False, allow_null=True, allow_blank=True)
    branch_id = serializers.IntegerField(required=False, help_text="Pickup store (`base/stores/`), "
                                                                   "required for delivery_type=1")
    project_id = serializers.IntegerField(required=False, allow_null=True,
                                          help_text="Customer's active project (`pro/projects/?status=active`): "
                                                    "every item of the order is linked to it")

    estimate_id = serializers.IntegerField(required=False, allow_null=True,
                                           help_text="Estimate of that project the order is bought for; `project_id` "
                                                     "may be left out then")

    def validate_estimate_id(self, value):
        if value is None:
            return None
        estimate = Estimate.objects.filter(id=value, project__customer_id=self.context["request"].user.id,
                                           project__status=Project.ACTIVE).exclude(status=Estimate.ARCHIVED).first()
        if not estimate:
            raise serializers.ValidationError("Estimate not found or archived")
        self.context["estimate"] = estimate
        return estimate.id

    def validate_project_id(self, value):
        if value is None:
            return None
        project = Project.objects.filter(id=value, customer_id=self.context["request"].user.id,
                                         status=Project.ACTIVE).first()
        if not project:
            raise serializers.ValidationError("Project not found or archived")
        return project.id

    def validate_delivery_price(self, value):
        normalized = normalize_delivery_price(value)
        if normalized is None or not normalized.is_finite() or normalized < 0:
            raise serializers.ValidationError("Некорректная цена доставки")
        return normalized

    def validate(self, attrs):
        if attrs.get("estimate_id"):
            project_id = self.context["estimate"].project_id
            if attrs.get("project_id") not in (None, project_id):
                raise serializers.ValidationError({"estimate_id": "The estimate is of another project"})
            attrs["project_id"] = project_id
        # a store is a MarketBranch of a pickup type, so pickup has one parameter: branch_id
        if attrs.get("delivery_type", 0) != 1:
            return attrs
        if not BaseInformation.load().pickup_enabled:
            raise serializers.ValidationError({"delivery_type": "Pickup is not available"})
        branch_id = attrs.get("branch_id")
        if not branch_id:
            raise serializers.ValidationError({"branch_id": "branch_id is required for pickup delivery"})
        store = pickup_stores().filter(id=branch_id).first()
        if not store:
            raise serializers.ValidationError({"branch_id": "Store not found or inactive"})
        attrs["store"] = store
        return attrs

class OrderCancelSerializer(serializers.Serializer):
    order_id = serializers.IntegerField(required=True)

class OrderPaySerializer(serializers.Serializer):
    payment_type = serializers.IntegerField(required=True, validators=[refuse_payment_on_delivery],
                                            help_text="4 (on delivery) is refused")
    payment_method = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    is_web = serializers.BooleanField(required=False)
    order_id = serializers.IntegerField(required=True)

class QuestionsReplySerializer(serializers.ModelSerializer):
    customer = CustomerSerializer(read_only=True)

    class Meta:
        model = QuestionsReply
        fields = (
            "id",
            "customer",
            "created_at",
            "answer",
            "is_admin"
        )

class QuestionsReplyCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuestionsReply
        fields = (
            "id",
            "customer",
            "question",
            "answer"
        )

class QuestionsReplyUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuestionsReply
        fields = (
            "id",
            "answer"
        )

class CommentImagesSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommentImages
        fields = (
            "id",
            "image"
        )

class CommentImagesCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommentImages
        fields = (
            "id",
            "customer",
            "comment",
            "image"
        )

class CommentReplySerializer(serializers.ModelSerializer):
    customer = CustomerSerializer(read_only=True)

    class Meta:
        model = CommentReply
        fields = (
            "id",
            "customer",
            "is_admin",
            "reply_comment",
            "created_at"
        )


class CommentReplyCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommentReply
        fields = (
            "id",
            "customer",
            "comment",
            "reply_comment"
        )

class CommentReplyUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommentReply
        fields = (
            "id",
            "reply_comment"
        )

class ServiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Service
        fields = (
            "id",
            "name",
            "icon"
        )

class ServiceDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Service
        fields = (
            "id",
            "name",
            "icon",
            "description"
        )

class CartItemCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CartItem
        fields = (
            "id",
            "cart",
            "product",
            "quantity",
            "is_checked"
        )
        # a negative quantity made a negative order sum (and gave the stock back on Collecting)
        extra_kwargs = {"quantity": {"min_value": 1}}

    def validate(self, attrs):
        product = Product.objects.filter(id=attrs.get("product").id, is_active=True).first()
        if not product:
            raise CustomApiException(error_code=ErrorCodes.INVALID_INPUT, message="Product is not available")
        if product.quantity == 0:
            raise CustomApiException(error_code=ErrorCodes.INVALID_INPUT, message="Product is not exist in warehouse")
        elif product and attrs.get("quantity") and product.quantity < attrs.get("quantity"):
            raise CustomApiException(error_code=ErrorCodes.INVALID_INPUT,
                                     message="We don't have enough product in warehouse")
        return attrs


class CartItemUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CartItem
        fields = (
            "id",
            "product",
            "quantity",
            "is_checked"
        )
        extra_kwargs = {"quantity": {"min_value": 0}}  # 0 = remove the item from the cart

    def validate(self, attrs):
        product = Product.objects.filter(id=attrs.get("product").id, is_active=True).first()
        if not product:
            raise CustomApiException(error_code=ErrorCodes.INVALID_INPUT, message="Product is not available")
        if product and product.quantity == 0:
            raise CustomApiException(error_code=ErrorCodes.INVALID_INPUT, message="Product is not exist in warehouse")
        elif product and attrs.get("quantity") and product.quantity < attrs.get("quantity"):
            raise CustomApiException(error_code=ErrorCodes.INVALID_INPUT,
                                     message="We don't have enough product in warehouse")
        return attrs


class CartItemBulkUpdateSerializer(serializers.Serializer):
    is_checked = serializers.BooleanField(required=False)
    is_delete = serializers.BooleanField(required=False)


class FavouriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Favourites
        fields = (
            "id",
            "customer",
            "favourite_token",
            "product",
        )


class FavouriteCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Favourites
        fields = (
            "id",
            "product"
        )
        
    def validate(self, attrs):
        product = attrs.get("product")
        if not product or not product.is_active:
            raise CustomApiException(error_code=ErrorCodes.INVALID_INPUT, message="Product is not available")
        return attrs


class SearchByNameSerializer(serializers.Serializer):
    name = serializers.CharField(required=False)


class AddsBrandsDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = AddsBrands
        fields = (
            "id",
            "title",
            "description"
        )


class PaginationSerializer(serializers.Serializer):
    page = serializers.IntegerField(
        required=False,
        default=1
    )
    page_size = serializers.IntegerField(
        required=False,
        default=10
    )

    def validate(self, attrs):
        page = attrs.get('page')
        page_size = attrs.get('page_size')
        if page < 0 or page_size < 0:
            raise CustomApiException(ErrorCodes.INVALID_INPUT, message="page or page_size is invalid")
        return super().validate(attrs)


class ProductListParamSerializer(PaginationSerializer):
    seed = serializers.IntegerField(
        required=False,
        min_value=0,
        max_value=2147483647
    )
    random = serializers.BooleanField(required=False, default=False)


class RecommendedParamSerializer(ProductListParamSerializer):
    page = serializers.IntegerField(required=False, default=1, min_value=1)
    page_size = serializers.IntegerField(required=False, default=10, min_value=1, max_value=100)


class CommentParamSerializer(serializers.Serializer):
    page = serializers.IntegerField(
        required=False,
        default=1
    )
    page_size = serializers.IntegerField(
        required=False,
        default=10
    )
    product_id = serializers.IntegerField(
        required=True
    )

    def validate(self, attrs):
        page = attrs.get('page')
        page_size = attrs.get('page_size')
        if page < 0 or page_size < 0:
            raise CustomApiException(ErrorCodes.INVALID_INPUT, message="page or page_size is invalid")
        return super().validate(attrs)


class FilterSerializer(PaginationSerializer):
    q = serializers.CharField(required=False)
    sort_by = serializers.CharField(required=False)
    price_from = serializers.FloatField(required=False)
    price_to = serializers.FloatField(required=False)
    brand = serializers.IntegerField(required=False)
    category = serializers.IntegerField(required=False)
    sub_category = serializers.IntegerField(required=False)
    item_category = serializers.IntegerField(required=False)
    sale_id = serializers.IntegerField(required=False)
    filters = serializers.JSONField(required=False, default=dict)

    def validate(self, attrs):
        price_from = attrs.get("price_from")
        price_to = attrs.get("price_to")
        if price_from and price_to and price_from > price_to:
            raise CustomApiException(error_code=ErrorCodes.INVALID_INPUT,
                                     message="Price_from could not be more than price_to")
        return attrs


class FilterValueSerializer(serializers.Serializer):
    value = serializers.CharField(help_text="Sent back in `filters`")
    label = serializers.CharField(help_text="Shown to the customer, in the requested language")
    count = serializers.IntegerField()


class AvailableFilterSerializer(serializers.Serializer):
    key = serializers.CharField()
    label = serializers.CharField()
    type = serializers.CharField()
    unit = serializers.CharField(required=False, default="")
    min = serializers.FloatField(required=False)
    max = serializers.FloatField(required=False)
    values = FilterValueSerializer(many=True, required=False)


class QuickFilterSerializer(serializers.Serializer):
    key = serializers.CharField()
    label = serializers.CharField()
    value = serializers.CharField()
    count = serializers.IntegerField()


class BrandSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    slug = serializers.CharField()
    image = serializers.ImageField()
    image_alt = serializers.CharField()
    updated_at = serializers.DateTimeField(read_only=True)

class BrandByItemCategoriesSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    updated_at = serializers.DateTimeField(read_only=True)

class CommentSerializer(serializers.ModelSerializer):
    customer = CustomerSerializer(read_only=True)
    images = CommentImagesSerializer(source="comment_image", many=True, read_only=True)
    reply_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Comment
        fields = (
            "id",
            "customer",
            "product",
            "product_rating",
            "comment",
            "created_at",
            "reply_count",
            "images"
        )


class CommentCreateSerializer(serializers.ModelSerializer):
    images = serializers.ListField(child=serializers.ImageField(), write_only=True, required=False)

    class Meta:
        model = Comment
        fields = (
            "id",
            "customer",
            "product",
            "product_rating",
            "comment",
            "created_at",
            "images"
        )


class CommentUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Comment
        fields = (
            "id",
            "product_rating",
            "comment"
        )


class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ("id", "product", "image", "alt")

class ProductVariantItemSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    product_id = serializers.IntegerField(source="product.id")
    display_value = serializers.CharField()
    image = serializers.SerializerMethodField()
    is_current = serializers.SerializerMethodField()

    def get_image(self, obj):
        if obj.group.display_type == 'image':
            request = self.context.get("request")
            first_image = obj.product.product_image.first()
            if first_image and request:
                return request.build_absolute_uri(first_image.image.url)
        return None

    def get_is_current(self, obj):
        return obj.product_id == self.context.get("current_product_id")


class ProductVariantGroupSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    display_type = serializers.CharField()
    items = serializers.SerializerMethodField()

    def get_items(self, obj):
        items = obj.items.filter(product__is_active=True).prefetch_related('product__product_image')
        return ProductVariantItemSerializer(
            items, many=True, context=self.context
        ).data

class ProductDetailAttributeSerializer(TranslatedSerializerMixin, serializers.Serializer):
    """A product's attribute value (ProductAttributeValue), ready to display."""
    id = serializers.IntegerField(source="attribute_id")
    name = serializers.CharField(source="attribute.name")
    value_type = serializers.CharField(source="attribute.value_type")
    unit = serializers.CharField(source="attribute.unit")
    value = serializers.SerializerMethodField()

    def get_value(self, obj) -> str:
        # a boolean is stored as "true" / "false" and read as Ha / Да
        return display_value(obj.attribute.value_type, obj.value, self.get_language())


class ProductCharacteristicsSerializer(ProductDetailAttributeSerializer):
    """`characteristics` of the old app: the same attribute values in the shape it knows (id, name, unit, value)."""
    value_type = None


class ProductAttributesMixin:
    """`attributes` and the legacy `characteristics` of a product, both read from its attribute values."""

    @extend_schema_field(ProductCharacteristicsSerializer(many=True))
    def get_characteristics(self, obj):
        return ProductCharacteristicsSerializer(product_attribute_values(obj), many=True, context=self.context).data

    @extend_schema_field(ProductDetailAttributeSerializer(many=True))
    def get_attributes(self, obj):
        return ProductDetailAttributeSerializer(product_attribute_values(obj), many=True, context=self.context).data


class ProductDetailSerializer(ProductAnnotationMixin, ProductAttributesMixin, TranslatedSerializerMixin,
                              serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    name_ru = serializers.SerializerMethodField(help_text="Russian name whatever the request language: "
                                                          "item_name of the analytics events")
    slug = serializers.CharField()
    meta_title = serializers.CharField()
    meta_description = serializers.CharField()
    short_description = serializers.CharField(allow_null=True)
    description = serializers.CharField()
    is_favourite = serializers.SerializerMethodField()
    rating = serializers.FloatField()
    price = serializers.FloatField()
    unit = serializers.CharField()
    quantity = serializers.IntegerField()
    in_cart = serializers.SerializerMethodField()
    in_cart_quantity = serializers.SerializerMethodField()
    discount = serializers.IntegerField()
    discount_price = serializers.FloatField()
    breadcrumbs = serializers.SerializerMethodField()
    comments_quantity = serializers.IntegerField()
    questions_quantity = serializers.IntegerField()
    characteristics = serializers.SerializerMethodField()
    attributes = serializers.SerializerMethodField()
    images = ProductImageSerializer(source="product_image", many=True, read_only=True)
    brand = BrandSerializer(read_only=True)
    variant_groups = serializers.SerializerMethodField()
    weight = serializers.DecimalField(max_digits=10, decimal_places=3)
    length = serializers.DecimalField(max_digits=10, decimal_places=3)
    width = serializers.DecimalField(max_digits=10, decimal_places=3)
    height = serializers.DecimalField(max_digits=10, decimal_places=3)
    gtin = serializers.SerializerMethodField(
        help_text="The 1C barcode when it is a real GTIN (8 / 12 / 13 / 14 digits, check digit), else null")
    mpn = serializers.SerializerMethodField(help_text="Manufacturer's articul from 1C, null when empty")
    updated_at = serializers.DateTimeField(read_only=True)

    def get_name_ru(self, obj) -> str:
        return catalog_export.ru_name(obj)

    def get_gtin(self, obj) -> str | None:
        return merchant_feed.valid_gtin(obj.barcode)

    def get_mpn(self, obj) -> str | None:
        return (obj.articul_code or "").strip() or None

    def get_breadcrumbs(self, obj):
        return obj.get_breadcrumbs(self.get_language())

    def get_variant_groups(self, obj):
        group_ids = obj.variant_items.values_list('group_id', flat=True)
        if not group_ids:
            return []
        groups = ProductVariantGroup.objects.filter(id__in=group_ids).prefetch_related(
            'items__product__product_image',
            'items__group'
        ).distinct()
        return ProductVariantGroupSerializer(
            groups, many=True, context={**self.context, "current_product_id": obj.id}
        ).data


class ProductSerializer(ProductAnnotationMixin, ProductAttributesMixin, TranslatedSerializerMixin,
                        serializers.ModelSerializer):
    images = ProductImageSerializer(source="product_image", many=True, read_only=True)
    in_cart = serializers.SerializerMethodField()
    is_favourite = serializers.SerializerMethodField()
    in_cart_quantity = serializers.SerializerMethodField()
    breadcrumbs = serializers.SerializerMethodField()
    characteristics = serializers.SerializerMethodField()
    brand = BrandSerializer(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)
    name_ru = serializers.SerializerMethodField(help_text="Russian name whatever the request language: "
                                                          "item_name of the analytics events")

    class Meta:
        model = Product
        fields = (
            "id",
            "product_item_category",
            "brand",
            "name",
            "name_ru",
            "slug",
            "meta_title",
            "meta_description",
            "is_favourite",
            "in_cart",
            "in_cart_quantity",
            "short_description",
            "description",
            "price",
            "unit",
            "quantity",
            "rating",
            "discount",
            "discount_price",
            "comments_quantity",
            "questions_quantity",
            "characteristics",
            "breadcrumbs",
            "images",
            "weight",
            "length",
            "width",
            "height",
            "updated_at",
        )

    def get_name_ru(self, obj) -> str:
        return catalog_export.ru_name(obj)

    def get_breadcrumbs(self, obj):
        return obj.get_breadcrumbs(self.get_language())


class RecommendedProductSerializer(ProductSerializer):
    """A product of `products/recommended/`: the view puts the source on the object; without it (the random
    feed returned instead of the personal one) it is "fallback"."""
    rec_source = serializers.CharField(
        source="_rec_source", default=feed.FALLBACK,
        help_text="Where the product comes from: personal / cross_sell / popular / fallback. New values may appear.")

    class Meta(ProductSerializer.Meta):
        fields = (*ProductSerializer.Meta.fields, "rec_source")


class ProductLinksSerializer(serializers.Serializer):
    """`products/<id>/links/`: blocks of the product page."""
    related = ProductSerializer(many=True, help_text="Bought together with the product (picked in the admin panel)")
    alternatives = ProductSerializer(many=True, help_text="Can be bought instead of the product")
    alternatives_source = serializers.ChoiceField(
        choices=(product_links.ALTERNATIVES_MANUAL, product_links.ALTERNATIVES_CATEGORY), allow_null=True,
        help_text="manual = picked in the admin panel, category = popular products of the same item category "
                  "(none picked), null = no alternatives")


class ProductShortSerializer(ProductAnnotationMixin, serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    is_favourite = serializers.SerializerMethodField()
    rating = serializers.FloatField()
    price = serializers.FloatField()
    unit = serializers.CharField()
    quantity = serializers.IntegerField()
    in_cart = serializers.SerializerMethodField()
    in_cart_quantity = serializers.SerializerMethodField()
    discount = serializers.IntegerField()
    discount_price = serializers.FloatField()
    comments_quantity = serializers.IntegerField()
    brand = BrandSerializer(read_only=True)
    images = ProductImageSerializer(source="product_image", many=True, read_only=True)

class RecentlyViewedProductsSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)

    class Meta:
        model = RecentlyViewedProducts
        fields = (
            "id",
            # "customer",
            "product",
            "created_at"
        )


class FavouriteResponseSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)

    class Meta:
        model = Favourites
        fields = (
            "id",
            "customer",
            "favourite_token",
            "product",
        )


class CartItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)

    class Meta:
        model = CartItem
        fields = (
            "id",
            "cart",
            "product",
            "quantity",
            "is_checked"
        )

    def validate(self, attrs):
        product = Product.objects.filter(id=attrs.get("product").id, is_active=True).first()
        if not product:
            raise CustomApiException(error_code=ErrorCodes.INVALID_INPUT, message="Product is not available")
        if product.quantity == 0:
            raise CustomApiException(error_code=ErrorCodes.INVALID_INPUT, message="Product is not exist in warehouse")
        elif product and attrs.get("quantity") and product.quantity < attrs.get("quantity"):
            raise CustomApiException(error_code=ErrorCodes.INVALID_INPUT,
                                     message="We don't have enough product in warehouse")
        return attrs


class CartSerializer(serializers.ModelSerializer):
    cart_items = CartItemSerializer(source="cart_item", many=True, read_only=True)

    class Meta:
        model = Cart
        fields = (
            "id",
            "customer",
            "cart_token",
            "total_price",
            "saved_price",
            "products_total_price",
            "cart_items"
        )


class FavouriteListSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)

    class Meta:
        model = Favourites
        fields = (
            "id",
            "customer",
            "product",
        )


class AddsBrandsSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    brand = serializers.SerializerMethodField()
    products = serializers.SerializerMethodField()

    def get_brand(self, obj):
        return obj.brand.id if obj.brand else None

    def get_products(self, obj):
        qs = obj.products.filter(is_active=True)
        return ProductShortSerializer(qs, many=True, context=self.context).data


class SaleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sale
        fields = (
            "id",
            "name",
            "discount_from",
            "discount_to",
            "image"
        )

class SaleMainSerializer(serializers.ModelSerializer):
    products = serializers.SerializerMethodField()

    def get_products(self, obj):
        qs = obj.ordered_products.filter(is_active=True)
        return ProductSerializer(qs, many=True, context=self.context).data

    class Meta:
        model = Sale
        fields = (
            "id",
            "name",
            "discount_from",
            "discount_to",
            "bg_image",
            "products"
        )


class CategoryDescriptionMixin(serializers.Serializer):
    """`description` = the page text of a category (under the product list) or a brand, in the request language.

    No ru fallback: a uz page shows no block rather than a ru text. Only on the requested object -
    nested children and lists leave the key out."""
    description = serializers.SerializerMethodField(
        help_text="'' = no text (hide the block). Only on the requested category / brand")

    def get_description(self, obj) -> str:
        return getattr(obj, f"description_{request_language()}", None) or ""

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if self.parent is not None:
            data.pop("description", None)
        return data


class BrandDetailSerializer(CategoryDescriptionMixin, serializers.ModelSerializer):
    products_count = serializers.IntegerField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)

    class Meta:
        model = Brand
        fields = (
            "id",
            "name",
            "slug",
            "description",
            "meta_title",
            "meta_description",
            "image",
            "image_alt",
            "products_count",
            "updated_at"
        )


class ProductItemCategoryFilterSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    slug = serializers.CharField()
    image = serializers.ImageField()

class ProductSubCategoryFilterSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    slug = serializers.CharField()
    product_item_categories = serializers.SerializerMethodField()

    def get_product_item_categories(self, obj):
        qs = obj.product_sub_category.filter(is_active=True, product_item_category__id__isnull=False).distinct()
        return ProductItemCategoryFilterSerializer(qs, many=True, context=self.context).data

class ProductCategoryFilterSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    slug = serializers.CharField()
    position = serializers.IntegerField()
    sub_categories = serializers.SerializerMethodField()

    def get_sub_categories(self, obj):
        qs = obj.product_category.filter(
            is_active=True, product_sub_category__is_active=True,
            product_sub_category__product_item_category__id__isnull=False,
        ).distinct()
        return ProductSubCategoryFilterSerializer(qs, many=True, context=self.context).data

class ProductItemCategorySerializer(TranslatedSerializerMixin, CategoryDescriptionMixin, serializers.ModelSerializer):
    breadcrumbs = serializers.SerializerMethodField()
    product_amount = serializers.SerializerMethodField()
    updated_at = serializers.DateTimeField(read_only=True)

    class Meta:
        model = ProductItemCategory
        fields = (
            "id",
            "name",
            "slug",
            "meta_title",
            "meta_description",
            "image",
            "image_alt",
            "description",
            "product_amount",
            "breadcrumbs",
            "updated_at"
        )

    def get_product_amount(self, obj):
        return obj.product_item_category.count()

    def get_breadcrumbs(self, obj):
        return obj.get_breadcrumbs(self.get_language())


class ProductSubCategorySerializer(TranslatedSerializerMixin, CategoryDescriptionMixin, serializers.ModelSerializer):
    product_item_categories = ProductItemCategorySerializer(source="product_sub_category", many=True, read_only=True)
    breadcrumbs = serializers.SerializerMethodField()
    updated_at = serializers.DateTimeField(read_only=True)

    class Meta:
        model = ProductSubCategory
        fields = (
            "id",
            "name",
            "slug",
            "meta_title",
            "meta_description",
            "image",
            "image_alt",
            "description",
            "breadcrumbs",
            "product_item_categories",
            "updated_at"
        )

    def get_breadcrumbs(self, obj):
        return obj.get_breadcrumbs(self.get_language())

class ProductCategorySearchSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductCategory
        fields = (
            "id",
            "name",
            "slug",
            "image",
            "position"
        )

class ProductCategorySerializer(TranslatedSerializerMixin, CategoryDescriptionMixin, serializers.ModelSerializer):
    sub_categories = ProductSubCategorySerializer(source="product_category", many=True, read_only=True)
    breadcrumbs = serializers.SerializerMethodField()
    updated_at = serializers.DateTimeField(read_only=True)

    class Meta:
        model = ProductCategory
        fields = (
            "id",
            "name",
            "slug",
            "meta_title",
            "meta_description",
            "image",
            "image_alt",
            "description",
            "icon",
            "position",
            "breadcrumbs",
            "sub_categories",
            "updated_at"
        )

    def get_breadcrumbs(self, obj):
        return obj.get_breadcrumbs(self.get_language())
    
class ProductItemCategoryTreeSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    slug = serializers.CharField()

class ProductSubCategoryTreeSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    slug = serializers.CharField()
    image = serializers.ImageField()
    product_item_categories = serializers.SerializerMethodField()

    def get_product_item_categories(self, obj):
        qs = obj.product_sub_category.all()
        return ProductItemCategoryFilterSerializer(qs, many=True, context=self.context).data


class ProducgtCategoryTreeSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    slug = serializers.CharField()
    image = serializers.ImageField()
    icon = serializers.ImageField()
    position = serializers.IntegerField()
    updated_at = serializers.DateTimeField(read_only=True)
    sub_categories = serializers.SerializerMethodField()

    def get_sub_categories(self, obj):
        qs = obj.product_category.all()
        return ProductSubCategoryTreeSerializer(qs, many=True, context=self.context).data



class ProductCategoryListSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    slug = serializers.CharField()
    icon = serializers.ImageField()
    image = serializers.ImageField()
    position = serializers.IntegerField()
    updated_at = serializers.DateTimeField(read_only=True)

class OrderItemImageSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = (
            "id",
            "image",
        )

    def get_image(self, obj):
        request = self.context.get("request")
        first_image = obj.product.product_image.first()
        if first_image:
            return request.build_absolute_uri(first_image.image.url)
        return None

class OrderSerializer(serializers.ModelSerializer):
    order_items = OrderItemImageSerializer(many=True, read_only=True)
    order_location = CustomerAddressesSerializer(read_only=True)
    pickup_branch = MarketBranchSerializer(read_only=True)
    pickup_store = OrderPickupStoreSerializer(source="pickup_store_snapshot", read_only=True, allow_null=True,
                                        help_text="Pickup store as it was when the order was placed")
    pickup_expired = serializers.BooleanField(read_only=True, help_text="Ready for pickup and the deadline passed")

    class Meta:
        model = Order
        fields = (
            "id",
            "customer",
            "status",
            "total_price",
            "delivery_type",
            "payment_type",
            "payment_method",
            "order_location",
            *CustomerAddresses.DETAIL_FIELDS,
            "pickup_branch",
            "pickup_store",
            "ready_for_pickup_at",
            "pickup_deadline",
            "pickup_expired",
            "receiver_name",
            "receiver_phone",
            "saved_price",
            "products_total_price",
            "delivery_price",
            "created_at",
            "order_items"
        )


class OrderItemProjectSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()


class OrderItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    project = serializers.SerializerMethodField(help_text="PRO project the item is linked to; null = not linked "
                                                          "or the customer is not PRO")
    estimate = serializers.SerializerMethodField(help_text="Estimate of the project; null = without an estimate")

    class Meta:
        model = OrderItem
        fields = (
            "id",
            "quantity",
            "product",
            "project",
            "estimate",
        )

    def get_estimate(self, obj) -> OrderItemProjectSerializer(allow_null=True):
        return {"id": obj.estimate.id, "name": obj.estimate.name} if obj.estimate else None

    def get_project(self, obj) -> OrderItemProjectSerializer(allow_null=True):
        if obj.project is None:
            return None
        return {"id": obj.project.id, "name": obj.project.name}


class OrderDetailSerializer(serializers.ModelSerializer):
    order_items = OrderItemSerializer(many=True, read_only=True)
    order_location = CustomerAddressesSerializer(read_only=True)
    promocode = PromocodeSerializer(read_only=True)
    pickup_branch = MarketBranchSerializer(read_only=True)
    pickup_store = OrderPickupStoreSerializer(source="pickup_store_snapshot", read_only=True, allow_null=True,
                                        help_text="Pickup store as it was when the order was placed")
    pickup_expired = serializers.BooleanField(read_only=True, help_text="Ready for pickup and the deadline passed")
    new_customer = serializers.BooleanField(read_only=True,
                                            help_text="No earlier order of the customer is paid (GA4 purchase)")

    class Meta:
        model = Order
        fields = (
            "id",
            "status",
            "new_customer",
            "promocode",
            "total_price",
            "delivery_type",
            "payment_type",
            "payment_method",
            "order_location",
            *CustomerAddresses.DETAIL_FIELDS,
            "pickup_branch",
            "pickup_store",
            "ready_for_pickup_at",
            "pickup_deadline",
            "pickup_expired",
            "ofd_url",
            "receiver_name",
            "receiver_phone",
            "saved_price",
            "products_total_price",
            "delivery_price",
            "created_at",
            "order_items"
        )


class QuestionsSerializer(serializers.ModelSerializer):
    customer = CustomerSerializer(read_only=True)
    reply_count = serializers.IntegerField(read_only=True)


    class Meta:
        model = Questions
        fields = (
            "id",
            "customer",
            "product",
            "question",
            "reply_count",
            "created_at"
        )


class QuestionsCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Questions
        fields = (
            "id",
            "customer",
            "product",
            "question"
        )


class QuestionsUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Questions
        fields = (
            "id",
            "question"
        )


class HomeLayoutNameSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()


class HomeLayoutCategorySerializer(HomeLayoutNameSerializer):
    icon = serializers.ImageField()
    image = serializers.ImageField()


class HomeLayoutBrandSerializer(HomeLayoutNameSerializer):
    image = serializers.ImageField()


class HomeLayoutBadgeSerializer(HomeLayoutNameSerializer):
    color = serializers.CharField()


class HomeLayoutPageSerializer(serializers.Serializer):
    title = serializers.CharField()
    path = serializers.CharField()


class HomeLayoutBlockSerializer(TranslatedSerializerMixin, serializers.Serializer):
    """A published home page block. `block.content` comes from apps.service.home.block_content();
    the keys the block type does not use are null."""
    id = serializers.IntegerField()
    type = serializers.ChoiceField(choices=HomeBlock.TYPE_CHOICES)
    title = serializers.CharField()
    banners = serializers.SerializerMethodField(help_text="slider")
    banner = serializers.SerializerMethodField(help_text="banner")
    categories = serializers.SerializerMethodField(help_text="categories")
    brands = serializers.SerializerMethodField(help_text="brands")
    pages = serializers.SerializerMethodField(help_text="pages")
    badge = serializers.SerializerMethodField(help_text="badge_products")
    sale = serializers.SerializerMethodField(help_text="sale_products")
    days = serializers.IntegerField(allow_null=True, help_text="new_products: added within the last N days")
    products_count = serializers.SerializerMethodField(
        help_text="Product blocks: number of products in home/blocks/<id>/products/")

    def _nested(self, block, key, serializer, many=False):
        value = block.content.get(key)
        if value is None:
            return None
        return serializer(value, many=many, context=self.context).data

    @extend_schema_field(BannerSerializer(many=True, allow_null=True))
    def get_banners(self, block):
        return self._nested(block, "banners", BannerSerializer, many=True)

    @extend_schema_field(BannerSerializer(allow_null=True))
    def get_banner(self, block):
        return self._nested(block, "banner", BannerSerializer)

    @extend_schema_field(HomeLayoutCategorySerializer(many=True, allow_null=True))
    def get_categories(self, block):
        return self._nested(block, "categories", HomeLayoutCategorySerializer, many=True)

    @extend_schema_field(HomeLayoutBrandSerializer(many=True, allow_null=True))
    def get_brands(self, block):
        return self._nested(block, "brands", HomeLayoutBrandSerializer, many=True)

    @extend_schema_field(HomeLayoutPageSerializer(many=True, allow_null=True))
    def get_pages(self, block):
        if "pages" not in block.content:
            return None
        language = self.get_language()
        return [{"title": page.get(f"title_{language}") or page["title_ru"], "path": page["path"]}
                for page in block.content["pages"]]

    @extend_schema_field(HomeLayoutBadgeSerializer(allow_null=True))
    def get_badge(self, block):
        return self._nested(block, "badge", HomeLayoutBadgeSerializer)

    @extend_schema_field(SaleSerializer(allow_null=True))
    def get_sale(self, block):
        return self._nested(block, "sale", SaleSerializer)

    @extend_schema_field(serializers.IntegerField(allow_null=True))
    def get_products_count(self, block):
        return block.content.get("products_count")


LEVEL_FIELD = serializers.ChoiceField(
    choices=FilterPage.LEVELS,
    help_text="Catalog level of the page: item_category = brand / filters inside an item category, "
              "category / sub_category = brand x category")


class FilterPageCategoryLinkSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    slug = serializers.CharField()


class FilterPageNamedSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()


class FilterPageItemCategorySerializer(FilterPageNamedSerializer):
    slug = serializers.CharField()


class FilterPageBreadcrumbSerializer(FilterPageItemCategorySerializer):
    level = serializers.ChoiceField(choices=("product_category", "product_sub_category", "product_item_category"))


class FilterPageListItemSerializer(serializers.Serializer):
    """`filter-pages/`: an open filter landing page (sitemap, links on the category pages)."""
    slug = serializers.CharField()
    title = serializers.CharField(help_text="H1, in the request language")
    level = LEVEL_FIELD
    item_category = FilterPageCategoryLinkSerializer(allow_null=True, help_text="null on a category / sub category page")
    breadcrumbs = FilterPageBreadcrumbSerializer(many=True, help_text="category -> ... -> the page's level")
    brand = serializers.IntegerField(allow_null=True, help_text="Brand id or null")
    products_count = serializers.IntegerField()
    updated_at = serializers.DateTimeField(help_text="lastmod of the sitemap")


class FilterPageProductFilterSerializer(serializers.Serializer):
    category = serializers.IntegerField(required=False, help_text="Only on a category page")
    sub_category = serializers.IntegerField(required=False, help_text="Only on a sub category page")
    item_category = serializers.IntegerField(required=False, help_text="Only on an item category page")
    brand = serializers.IntegerField(required=False, help_text="Only when the page has a brand")
    filters = serializers.JSONField(help_text="Same shape as `product/filter/` `filters`; {} above an item category")


class FilterPageDetailSerializer(serializers.Serializer):
    """`filter-pages/<slug>/`: texts of the page; its products come from `POST product/filter/` + `product_filter`."""
    id = serializers.IntegerField()
    slug = serializers.CharField()
    title = serializers.CharField(help_text="H1")
    meta_title = serializers.CharField(help_text="Empty in the admin panel -> the H1")
    meta_description = serializers.CharField(help_text="Empty in the admin panel -> start of `text`")
    text = serializers.CharField(help_text="300-500 characters of plain text, may be empty")
    level = LEVEL_FIELD
    item_category = FilterPageItemCategorySerializer(allow_null=True,
                                                     help_text="null on a category / sub category page")
    brand = FilterPageNamedSerializer(allow_null=True)
    breadcrumbs = FilterPageBreadcrumbSerializer(many=True, help_text="category -> ... -> the page's level")
    product_filter = FilterPageProductFilterSerializer(help_text="Body of `POST product/filter/` (+ page, sort_by)")
    products_count = serializers.IntegerField()
    updated_at = serializers.DateTimeField()


class FilterPageResolveSerializer(serializers.Serializer):
    category = serializers.IntegerField(required=False, allow_null=True)
    sub_category = serializers.IntegerField(required=False, allow_null=True)
    item_category = serializers.IntegerField(required=False, allow_null=True)
    brand = serializers.IntegerField(required=False, allow_null=True)
    filters = serializers.JSONField(required=False, default=dict)

    def validate(self, attrs):
        # the most specific level sent is the listing's level (a listing may carry its parents too)
        level = next((level for level in ("item_category", "sub_category", "category") if attrs.get(level)), None)
        if level is None:
            raise serializers.ValidationError({"item_category": "One of category, sub_category, item_category."})
        attrs["level"], attrs["node_id"] = level, attrs[level]
        return attrs


class FilterPageResolveResultSerializer(serializers.Serializer):
    slug = serializers.CharField(allow_null=True, help_text="Open page of exactly this combination, else null")


class ProductEventCreateSerializer(serializers.Serializer):
    type = serializers.ChoiceField(choices=("product_view", "checkout_start"))
    product_id = serializers.IntegerField(required=False, min_value=1,
                                          help_text="product_view only: the product whose card was opened")
    platform = serializers.ChoiceField(choices=ORDER_CHANNEL)

    def validate(self, attrs):
        if attrs["type"] == "product_view" and not attrs.get("product_id"):
            raise serializers.ValidationError({"product_id": "required for product_view"})
        return attrs
