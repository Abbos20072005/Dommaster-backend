from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.service import estimates
from apps.service.models import Estimate, EstimateUsage, Product
from apps.service.pro import clean_name
from .pro_serializers import MONEY

MAX_ROWS = 200


@extend_schema_field(OpenApiTypes.NUMBER)
class QuantityField(serializers.DecimalField):
    """Up to 3 decimals; goes out as a plain number (60, 2.5)."""

    def __init__(self, **kwargs):
        super().__init__(max_digits=14, decimal_places=3, **kwargs)

    def to_representation(self, value):
        return int(value) if value == value.to_integral_value() else float(value)


class EstimateWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Estimate
        fields = ("name", "position", "status")
        extra_kwargs = {"status": {"help_text": "completed = only a label, archived = closed for changes"}}

    def validate_name(self, value):
        value = clean_name(value)
        if not value:
            raise serializers.ValidationError("This field may not be blank.")
        return value


class EstimateCreateSerializer(EstimateWriteSerializer):
    class Meta(EstimateWriteSerializer.Meta):
        fields = ("name",)


class EstimateTotalsSerializer(serializers.Serializer):
    plan = serializers.DecimalField(**MONEY, help_text="Plan × price when the product was added")
    purchased = serializers.DecimalField(**MONEY, help_text="Paid for the goods after the discounts and refunds")
    need = serializers.DecimalField(**MONEY, help_text="Still to buy × current price; without unavailable products")
    expected = serializers.DecimalField(**MONEY, help_text="purchased + need")
    diff = serializers.DecimalField(**MONEY, help_text="expected - plan (> 0 = more expensive than planned)")
    used = serializers.DecimalField(**MONEY, help_text="Used × average purchase price, only bought products")
    leftover = serializers.DecimalField(**MONEY, help_text="purchased - used")
    purchased_percent = serializers.FloatField(help_text="purchased / expected × 100")
    items_count = serializers.IntegerField()
    unavailable_count = serializers.IntegerField(help_text="Needed products that can't be bought now")


class ProjectTotalsSerializer(EstimateTotalsSerializer):
    without_estimate = serializers.DecimalField(**MONEY, help_text="Goods linked to the project without an estimate")
    without_estimate_count = serializers.IntegerField(help_text="Their order items: `projects/<id>/items/"
                                                                "?estimate=none`")
    delivery = serializers.DecimalField(**MONEY, help_text="Delivery of every purchase of the project")
    total_purchased = serializers.DecimalField(**MONEY, help_text="purchased + without_estimate + delivery")


class EstimateSerializer(serializers.ModelSerializer):
    """`context["numbers"]` = `estimates.ProjectNumbers` of the project."""
    totals = serializers.SerializerMethodField()

    class Meta:
        model = Estimate
        fields = ("id", "project_id", "name", "position", "status", "completed_at", "archived_at", "created_at",
                  "updated_at", "totals")

    def get_totals(self, estimate) -> EstimateTotalsSerializer:
        return EstimateTotalsSerializer(self.context["numbers"].estimate_totals(estimate)).data


class EstimateListQuerySerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Estimate.STATUS_CHOICES, required=False)


class ProjectEstimatesSerializer(serializers.Serializer):
    totals = ProjectTotalsSerializer()
    estimates = EstimateSerializer(many=True)


class EstimateProductSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = ("id", "name", "slug", "image", "unit")

    def get_image(self, product) -> serializers.CharField(allow_null=True):
        images = product.product_image.all()
        request = self.context.get("request")
        return request.build_absolute_uri(images[0].image.url) if images and request else None


class RowSumsSerializer(serializers.Serializer):
    plan = serializers.DecimalField(**MONEY)
    purchased = serializers.DecimalField(**MONEY)
    need = serializers.DecimalField(**MONEY)
    expected = serializers.DecimalField(**MONEY)
    diff = serializers.DecimalField(**MONEY)
    used = serializers.DecimalField(**MONEY)
    leftover = serializers.DecimalField(**MONEY)


class EstimateRowSerializer(serializers.Serializer):
    """`estimates.Row`."""
    product = EstimateProductSerializer()
    in_plan = serializers.SerializerMethodField(help_text="false = bought / used without a plan (`plan` 0)")
    comment = serializers.SerializerMethodField()
    plan = QuantityField()
    bought = QuantityField()
    used = QuantityField()
    on_site = QuantityField()
    need = QuantityField()
    plan_price = serializers.DecimalField(**MONEY, allow_null=True, help_text="When it was added; null = not in plan")
    current_price = serializers.DecimalField(**MONEY)
    price_changed = serializers.BooleanField()
    available = serializers.BooleanField(help_text="Can be bought now")
    unavailable_reason = serializers.ChoiceField(
        choices=[estimates.INACTIVE, estimates.NO_PRICE, estimates.OUT_OF_STOCK], allow_null=True)
    sums = RowSumsSerializer()

    def get_in_plan(self, row) -> bool:
        return row.item is not None

    def get_comment(self, row) -> str:
        return row.item.comment if row.item else ""


class EstimateDetailSerializer(EstimateSerializer):
    items = serializers.SerializerMethodField()

    class Meta(EstimateSerializer.Meta):
        fields = (*EstimateSerializer.Meta.fields, "items")

    def get_items(self, estimate) -> EstimateRowSerializer(many=True):
        return EstimateRowSerializer(self.context["numbers"].rows[estimate.pk], many=True, context=self.context).data


class PlanRowSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity = QuantityField(help_text="Whole, up to 3 decimals for m / kg")
    comment = serializers.CharField(max_length=255, required=False, allow_blank=True)


class AddItemsSerializer(serializers.Serializer):
    items = PlanRowSerializer(many=True, required=False, max_length=MAX_ROWS)
    from_cart = serializers.BooleanField(default=False, help_text="Every product of the customer's cart")
    request_id = serializers.CharField(max_length=64, required=False, allow_blank=True,
                                       help_text="Client-made id of the tap: the same one again adds nothing")

    def validate(self, attrs):
        if bool(attrs.get("items")) == attrs["from_cart"]:
            raise serializers.ValidationError({"items": "Send either `items` or `from_cart: true`."})
        rows = attrs.get("items") or []
        found = Product.objects.filter(is_active=True).in_bulk({row["product_id"] for row in rows})
        missing = sorted({row["product_id"] for row in rows} - found.keys())
        if missing:
            raise serializers.ValidationError({"items": f"Products not found: {missing}"})
        attrs["rows"] = [{"product": found[row["product_id"]], "quantity": row["quantity"],
                          "comment": row.get("comment")} for row in rows]
        return attrs


class ProjectAddItemsSerializer(AddItemsSerializer):
    estimate_id = serializers.IntegerField(required=False, allow_null=True,
                                           help_text="Not sent: the only open estimate, or a new «Asosiy smeta» when "
                                                     "the project has none; several → 400")


class SkippedProductSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    name = serializers.CharField(allow_null=True)
    reason = serializers.ChoiceField(choices=[estimates.NOT_NEEDED, estimates.INACTIVE, estimates.NO_PRICE,
                                              estimates.OUT_OF_STOCK, estimates.NOT_IN_ESTIMATE])


class AddItemsResultSerializer(serializers.Serializer):
    estimate = EstimateDetailSerializer()
    skipped = SkippedProductSerializer(many=True, help_text="from_cart: products no longer sold")


class UpdateItemSerializer(serializers.Serializer):
    quantity = QuantityField(required=False)
    comment = serializers.CharField(max_length=255, required=False, allow_blank=True)


class RowResultSerializer(serializers.Serializer):
    """The changed row (null = no longer in the estimate) and the new totals of the estimate."""
    item = EstimateRowSerializer(allow_null=True)
    totals = EstimateTotalsSerializer()


class UsageCreateSerializer(serializers.Serializer):
    mode = serializers.ChoiceField(choices=EstimateUsage.MODE_CHOICES)
    quantity = QuantityField(required=False, allow_null=True,
                             help_text="partial: required; finished: only for a product with `bought` 0")
    request_id = serializers.CharField(max_length=64, help_text="Client-made id of the tap (UUID): the same one again "
                                                                "is the same mark")
    platform = serializers.CharField(required=False, allow_blank=True,
                                     help_text="site / ios / android; without it the `X-Platform` header")


class UsageSerializer(serializers.ModelSerializer):
    product = EstimateProductSerializer()
    quantity = QuantityField()

    class Meta:
        model = EstimateUsage
        fields = ("id", "product", "mode", "quantity", "platform", "created_at", "canceled_at")


class UsageResultSerializer(RowResultSerializer):
    usage = UsageSerializer(allow_null=True, help_text="null = nothing was left to finish, no mark made")


class UsageListQuerySerializer(serializers.Serializer):
    product_id = serializers.IntegerField(required=False)
    page = serializers.IntegerField(required=False, default=1, min_value=1)
    page_size = serializers.IntegerField(required=False, default=20, min_value=1, max_value=100)


class ToCartSerializer(serializers.Serializer):
    product_ids = serializers.ListField(child=serializers.IntegerField(), required=False, allow_empty=False,
                                        help_text="Not sent = every row")


class AddedToCartSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    name = serializers.CharField()
    quantity = serializers.IntegerField(help_text="In the cart now")
    needed = QuantityField()
    partial = serializers.BooleanField(help_text="The stock is smaller than what is needed")


class ToCartResultSerializer(serializers.Serializer):
    added = AddedToCartSerializer(many=True)
    skipped = SkippedProductSerializer(many=True)
