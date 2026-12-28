from django.contrib import admin, messages
from django.db.models import Count
from django.shortcuts import render
from .models import Product, ProductCategory, ProductSubCategory, ProductItemCategory, Comment, Order, \
    OrderItem, Tag, Brand, Sale, SaleProduct, AddsBrands, PartnerBrand, ProductModel, ProductBadge, ProductImage, Favourites, Cart, CartItem, Questions, \
    ProductCharacteristics, RecentlyViewedProducts, Service, CommentImages, CommentReply, QuestionsReply, \
    ProductVariantGroup, ProductVariantItem, \
    Announcements, ProductItemCategoryFilterSchema, ProductFilterNumericValue, ProductUnit, ProductRemaining, \
    ProductAttribute, ProductAttributeOption, ProductItemCategoryAttribute, ProductAttributeValue, Manager, \
    OrderComment, RelatedProduct, AlternativeProduct, CrossSellProduct, ProductModeration
from .models import Estimate, EstimateItem, EstimateUsage, Project, OrderItemProjectChange, ProductCodeChange
from .models.choices import PUBLISH_STATUS_PUBLISHED
from .models import AssistantConversation, AssistantImageSearch, AssistantMessage
from .signals import clear_category_filter_cache
from unfold.admin import ModelAdmin, TabularInline
from apps.base.admin_actions import make_visible, make_hidden, activate, deactivate, get_model_fields, \
    mark_as_main, mark_as_not_main, status_collecting, status_delivering, status_completed, status_canceled


@admin.register(QuestionsReply)
class QuestionsReplyAdmin(ModelAdmin):
    list_display = get_model_fields(QuestionsReply)
    list_display_links = ("id", "customer")
    search_fields = ("customer__full_name", "customer__phone_number", "answer")
    list_filter = ("is_admin", "is_visible", "created_at")
    autocomplete_fields = ("customer", "question")
    date_hierarchy = "created_at"
    actions = [make_visible, make_hidden]


@admin.register(CommentReply)
class CommentReplyAdmin(ModelAdmin):
    list_display = get_model_fields(CommentReply)
    list_display_links = ("id", "customer")
    search_fields = ("customer__full_name", "customer__phone_number", "reply_comment")
    list_filter = ("is_admin", "is_visible", "created_at")
    autocomplete_fields = ("customer", "comment")
    date_hierarchy = "created_at"
    actions = [make_visible, make_hidden]

    def save_model(self, request, obj, form, change):
        obj.is_admin = True
        obj.save()


@admin.register(CommentImages)
class CommentImagesAdmin(ModelAdmin):
    list_display = get_model_fields(CommentImages)
    list_display_links = ("id", "customer")
    search_fields = ("customer__full_name", "customer__phone_number")
    autocomplete_fields = ("customer", "comment")
    date_hierarchy = "created_at"


@admin.register(Service)
class ServiceAdmin(ModelAdmin):
    list_display = get_model_fields(Service)
    list_display_links = ("id", "name")
    search_fields = ("name",)
    list_filter = ("created_at",)
    date_hierarchy = "created_at"


@admin.register(RecentlyViewedProducts)
class RecentlyViewedProductsAdmin(ModelAdmin):
    list_display = get_model_fields(RecentlyViewedProducts)
    list_display_links = ("id", "customer")
    search_fields = ("customer__full_name", "customer__phone_number", "product__name")
    list_filter = ("created_at",)
    autocomplete_fields = ("customer", "product")
    date_hierarchy = "created_at"


@admin.register(ProductCharacteristics)
class ProductCharacteristicsAdmin(ModelAdmin):
    list_display = get_model_fields(ProductCharacteristics)
    list_display_links = ("id", "product")
    search_fields = ("name", "value", "product__name")
    list_filter = ("unit",)
    autocomplete_fields = ("product",)


@admin.register(Questions)
class QuestionsAdmin(ModelAdmin):
    list_display = get_model_fields(Questions)
    list_display_links = ("id", "customer")
    search_fields = ("customer__full_name", "customer__phone_number", "question", "product__name")
    list_filter = ("is_visible", "created_at")
    autocomplete_fields = ("customer", "product")
    date_hierarchy = "created_at"
    actions = [make_visible, make_hidden]


@admin.register(Cart)
class CartAdmin(ModelAdmin):
    list_display = get_model_fields(Cart)
    list_display_links = ("id", "customer")
    search_fields = ("customer__full_name", "customer__phone_number", "cart_token")
    list_filter = ("created_at",)
    autocomplete_fields = ("customer",)
    date_hierarchy = "created_at"


@admin.register(CartItem)
class CartItemAdmin(ModelAdmin):
    list_display = get_model_fields(CartItem)
    list_display_links = ("id", "cart")
    search_fields = ("cart__customer__full_name", "product__name", "cart__cart_token")
    list_filter = ("is_checked",)
    autocomplete_fields = ("cart", "product")


@admin.register(Favourites)
class FavouriteAdmin(ModelAdmin):
    list_display = get_model_fields(Favourites)
    list_display_links = ("id", "customer")
    search_fields = ("customer__full_name", "customer__phone_number", "product__name")
    list_filter = ("created_at",)
    autocomplete_fields = ("customer", "product")
    date_hierarchy = "created_at"


class BrandProductImageFilter(admin.SimpleListFilter):
    title = "Бренд"
    parameter_name = "brand"

    def lookups(self, request, model_admin):
        return Brand.objects.filter(product_brand__isnull=False).distinct().values_list("id", "name")

    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(product__brand_id=self.value())
        return queryset


@admin.register(ProductImage)
class ProductImageAdmin(ModelAdmin):
    list_display = ("id", "product", "get_brand", "created_at")
    list_display_links = ("id", "product")
    search_fields = ("product__name",)
    list_filter = (BrandProductImageFilter, "created_at")
    autocomplete_fields = ("product",)
    date_hierarchy = "created_at"

    @admin.display(description="Бренд")
    def get_brand(self, obj):
        return obj.product.brand.name if obj.product and obj.product.brand else "-"

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("product__brand")


@admin.register(AddsBrands)
class AddsBrandsAdmin(ModelAdmin):
    list_display = get_model_fields(AddsBrands)
    list_display_links = ("id", "name")
    search_fields = ("name", "brand__name", "title")
    list_filter = ("is_visible", "created_at")
    autocomplete_fields = ("products", "brand")
    date_hierarchy = "created_at"
    actions = [make_visible, make_hidden]


@admin.register(PartnerBrand)
class PartnerBrandAdmin(ModelAdmin):
    list_display = get_model_fields(PartnerBrand)
    list_display_links = ("id", "name")
    search_fields = ("name",)
    list_filter = ("is_active", "created_at")
    actions = [activate, deactivate]


@admin.register(ProductModel)
class ProductModelAdmin(ModelAdmin):
    list_display = get_model_fields(ProductModel)
    list_display_links = ("id", "name")
    search_fields = ("name",)
    list_filter = ("is_active", "created_at")
    autocomplete_fields = ("brand",)
    actions = [activate, deactivate]


@admin.register(ProductBadge)
class ProductBadgeAdmin(ModelAdmin):
    list_display = get_model_fields(ProductBadge)
    list_display_links = ("id", "name")
    search_fields = ("name",)
    list_filter = ("is_active", "created_at")
    actions = [activate, deactivate]


class SaleProductInline(TabularInline):
    model = SaleProduct
    extra = 0
    autocomplete_fields = ("product",)


@admin.register(Sale)
class SaleAdmin(ModelAdmin):
    list_display = get_model_fields(Sale)
    list_display_links = ("id", "name")
    search_fields = ("name_uz", "name_ru")
    list_filter = ("is_main", "is_visible", "discount_from", "discount_to")
    inlines = (SaleProductInline,)
    date_hierarchy = "created_at"
    actions = [make_visible, make_hidden, mark_as_main, mark_as_not_main]


@admin.register(Brand)
class BrandAdmin(ModelAdmin):
    list_display = get_model_fields(Brand) + ["product_images_count"]
    list_display_links = ("id", "name")
    search_fields = ("name",)
    list_filter = ("is_visible", "created_at")
    date_hierarchy = "created_at"
    actions = [make_visible, make_hidden]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _product_images_count=Count("product_brand__product_image", distinct=True)
        )

    @admin.display(description="Изображений", ordering="_product_images_count")
    def product_images_count(self, obj):
        return obj._product_images_count


@admin.register(Tag)
class TagAdmin(ModelAdmin):
    list_display = get_model_fields(Tag)
    list_display_links = ("id", "name")
    search_fields = ("name",)
    list_filter = ("is_active", "created_at")
    date_hierarchy = "created_at"
    actions = [activate, deactivate]


class ProductImageInline(TabularInline):
    model = ProductImage
    extra = 1


class ProductAttributeValueInline(TabularInline):
    model = ProductAttributeValue
    extra = 0
    autocomplete_fields = ("attribute",)


class RelatedProductInline(TabularInline):
    model = RelatedProduct
    fk_name = "product"
    extra = 0
    autocomplete_fields = ("linked_product",)


class AlternativeProductInline(RelatedProductInline):
    model = AlternativeProduct


class CrossSellProductInline(RelatedProductInline):
    model = CrossSellProduct


@admin.register(Product)
class ProductAdmin(ModelAdmin):
    list_display = get_model_fields(Product, exclude=(
        "short_description", "short_description_uz", "short_description_ru",
        "description", "description_uz", "description_ru",
        "filter_data",
    ))
    list_display_links = ("id", "name")
    search_fields = ("name", "brand__name", "product_item_category__name")
    list_filter = ("brand", "badges", "product_item_category", "is_active", "erp_active", "publish_status",
                   "purchasable", "on_order", "unit", "created_at")
    # IKPU / package code: only the admin API changes them (logged in ProductCodeChange)
    readonly_fields = ("discount_price", "ikpu_code", "package_code")
    autocomplete_fields = ("brand", "badges", "product_item_category")
    inlines = (ProductImageInline, ProductAttributeValueInline, RelatedProductInline, AlternativeProductInline,
               CrossSellProductInline)
    fieldsets = (
        (None, {
            "fields": ("name_uz", "name_ru", "short_description_uz", "short_description_ru",
                       "description_uz", "description_ru", "price", "discount",
                       "discount_price", "quantity", "comments_quantity", "questions_quantity",
                       "rating", "is_active", "erp_active", "publish_status", "purchasable", "on_order", "brand", "badges", "product_item_category", "unit")
        }),
        ("Данные из 1С", {
            "classes": ("collapse",),
            "fields": ("telegram_id", "articul_code", "barcode", "product_code"),
        }),
        ("Чек", {
            "classes": ("collapse",),
            "fields": ("ikpu_code", "package_code"),
        }),
        ("Доставка", {
            "classes": ("collapse",),
            "fields": ("weight", "length", "width", "height"),
            "description": "Вес в кг, размеры в метрах. Используются для расчёта доставки Яндекс."
        }),
    )
    date_hierarchy = "created_at"
    list_per_page = 25
    actions = ["activate_published", deactivate]

    @admin.action(description="Set selected as active")
    def activate_published(self, request, queryset):
        # update() skips Product.save(): only a published product may be active
        updated = queryset.filter(publish_status=PUBLISH_STATUS_PUBLISHED).update(is_active=True)
        skipped = queryset.exclude(publish_status=PUBLISH_STATUS_PUBLISHED).count()
        messages.success(request, f"{updated} objects updated.")
        if skipped:
            messages.warning(request, f"{skipped} not published products skipped: publish them first.")

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        # ru is the default (fallback) language
        form.base_fields["name_ru"].required = True
        form.base_fields["description_ru"].required = True
        return form

    def save_model(self, request, obj, form, change):
        if obj.discount:
            obj.discount_price = obj.price * (1 - (obj.discount / 100))
        else:
            obj.discount_price = None
        obj.save()


@admin.register(ProductCategory)
class ProductCategoryAdmin(ModelAdmin):
    list_display = get_model_fields(ProductCategory)
    list_display_links = ("id", "name")
    search_fields = ("name",)
    list_filter = ("is_active", "created_at")
    date_hierarchy = "created_at"
    actions = [activate, deactivate]


@admin.register(ProductSubCategory)
class ProductSubCategoryAdmin(ModelAdmin):
    list_display = get_model_fields(ProductSubCategory)
    list_display_links = ("id", "name")
    search_fields = ("name", "product_category__name")
    list_filter = ("is_active", "product_category", "created_at")
    autocomplete_fields = ("product_category",)
    date_hierarchy = "created_at"
    actions = [activate, deactivate]


@admin.register(ProductItemCategory)
class ProductItemCategoryAdmin(ModelAdmin):
    list_display = get_model_fields(ProductItemCategory)
    list_display_links = ("id", "name")
    search_fields = ("name", "product_sub_category__name")
    list_filter = ("is_active", "product_sub_category", "created_at")
    autocomplete_fields = ("product_sub_category",)
    date_hierarchy = "created_at"
    actions = [activate, deactivate]


@admin.register(Comment)
class CommentAdmin(ModelAdmin):
    list_display = get_model_fields(Comment)
    list_display_links = ("id", "customer")
    search_fields = ("customer__full_name", "customer__phone_number", "comment", "product__name")
    list_filter = ("product_rating", "is_visible", "created_at")
    autocomplete_fields = ("customer", "product")
    date_hierarchy = "created_at"
    actions = [make_visible, make_hidden]


@admin.register(Order)
class OrderAdmin(ModelAdmin):
    list_display = ("id", "customer", "status", "channel", "payment_status", "payment_type", "payment_method", "delivery_type", "pickup_branch", "total_price", "delivery_price", "created_at")
    list_display_links = ("id", "customer")
    search_fields = ("customer__full_name", "customer__phone_number", "id")
    list_filter = ("status", "channel", "payment_status", "payment_type", "payment_method", "delivery_type", "created_at")
    autocomplete_fields = ("customer", "manager", "promocode", "order_location", "pickup_branch")
    readonly_fields = ("delivery_price", "yandex_claim_id", "yandex_claim_status")
    date_hierarchy = "created_at"
    list_per_page = 25
    actions = [status_collecting, status_delivering, status_completed, status_canceled]


@admin.register(Manager)
class ManagerAdmin(ModelAdmin):
    list_display = get_model_fields(Manager)
    list_display_links = ("id", "full_name")
    search_fields = ("full_name",)
    list_filter = ("is_active",)
    actions = [activate, deactivate]


@admin.register(OrderComment)
class OrderCommentAdmin(ModelAdmin):
    list_display = ("id", "order", "author", "text", "is_system", "created_at")
    list_display_links = ("id", "order")
    search_fields = ("order__id", "text")
    list_filter = ("is_system", "created_at")
    autocomplete_fields = ("order", "author")
    date_hierarchy = "created_at"


@admin.register(ProductModeration)
class ProductModerationAdmin(ModelAdmin):
    list_display = ("id", "product", "status", "submitted_by", "submitted_at", "reviewed_by", "reviewed_at")
    list_display_links = ("id", "product")
    search_fields = ("product__name", "product__product_code", "product__articul_code", "reason")
    list_filter = ("status", "submitted_at", "reviewed_at")
    autocomplete_fields = ("product", "submitted_by", "reviewed_by")
    date_hierarchy = "submitted_at"


@admin.register(OrderItem)
class OrderItemAdmin(ModelAdmin):
    list_display = get_model_fields(OrderItem)
    list_display_links = ("id", "order")
    search_fields = ("order__id", "order__customer__full_name", "product__name")
    list_filter = ("created_at",)
    autocomplete_fields = ("order", "product")
    readonly_fields = ("ikpu_code",)
    date_hierarchy = "created_at"


class ProductVariantItemInline(TabularInline):
    model = ProductVariantItem
    extra = 1
    autocomplete_fields = ("product",)


@admin.register(ProductVariantGroup)
class ProductVariantGroupAdmin(ModelAdmin):
    list_display = get_model_fields(ProductVariantGroup)
    list_display_links = ("id", "name")
    search_fields = ("name",)
    list_filter = ("display_type", "created_at")
    inlines = [ProductVariantItemInline]
    date_hierarchy = "created_at"


@admin.register(ProductVariantItem)
class ProductVariantItemAdmin(ModelAdmin):
    list_display = get_model_fields(ProductVariantItem)
    list_display_links = ("id", "display_value")
    search_fields = ("display_value", "group__name", "product__name")
    list_filter = ("group", "created_at")
    autocomplete_fields = ("group", "product")
    date_hierarchy = "created_at"
    list_per_page = 25


class ProductFilterNumericValueInline(TabularInline):
    model = ProductFilterNumericValue
    extra = 0
    autocomplete_fields = ("product",)


@admin.action(description="Lock type for selected filters")
def lock_filter_type(modeladmin, request, queryset):
    updated = queryset.update(type_locked=True)
    messages.success(request, f"{updated} filter schemas locked.")


@admin.action(description="Unlock type for selected filters")
def unlock_filter_type(modeladmin, request, queryset):
    updated = queryset.update(type_locked=False)
    messages.success(request, f"{updated} filter schemas unlocked.")


class ItemCategoryFilter(admin.SimpleListFilter):
    title = "item category"
    parameter_name = "item_category_search"
    template = "admin/input_filter.html"

    def lookups(self, request, model_admin):
        return ()

    def queryset(self, request, queryset):
        value = self.value()
        if value:
            return queryset.filter(item_category__name__icontains=value)
        return queryset


@admin.action(description="Change type for selected filters")
def change_filter_type(modeladmin, request, queryset):
    if "apply" in request.POST:
        new_type = request.POST.get("new_type")
        if new_type not in dict(ProductItemCategoryFilterSchema._meta.get_field("type").choices):
            messages.error(request, "Invalid type selected.")
            return

        category_ids = set(queryset.values_list("item_category_id", flat=True))
        updated = queryset.update(type=new_type)
        for cat_id in category_ids:
            clear_category_filter_cache(cat_id)
        messages.success(request, f"{updated} filter schemas updated to {dict(ProductItemCategoryFilterSchema._meta.get_field('type').choices)[new_type]}.")
        return

    context = {
        **modeladmin.admin_site.each_context(request),
        "queryset": queryset,
        "opts": modeladmin.model._meta,
        "filter_types": ProductItemCategoryFilterSchema._meta.get_field("type").choices,
        "objects_name": "filter schemas",
    }
    return render(request, "admin/change_filter_type.html", context)


@admin.register(ProductItemCategoryFilterSchema)
class ProductItemCategoryFilterSchemaAdmin(ModelAdmin):
    actions = [change_filter_type, lock_filter_type, unlock_filter_type]
    list_display = get_model_fields(ProductItemCategoryFilterSchema)
    list_display_links = ("id", "key")
    search_fields = ("key", "label_ru", "item_category__name")
    list_filter = ("type", "is_filterable", "type_locked", ItemCategoryFilter)
    autocomplete_fields = ("item_category",)
    inlines = [ProductFilterNumericValueInline]


@admin.register(ProductFilterNumericValue)
class ProductFilterNumericValueAdmin(ModelAdmin):
    list_display = get_model_fields(ProductFilterNumericValue)
    list_display_links = ("id", "product")
    search_fields = ("product__name", "schema__key")
    list_filter = ("schema__item_category",)
    autocomplete_fields = ("product", "schema")


@admin.register(Announcements)
class AnnouncementsAdmin(ModelAdmin):
    list_display = get_model_fields(Announcements)
    list_display_links = ("id", "title")
    search_fields = ("title", "description")
    list_filter = ("created_at",)
    date_hierarchy = "created_at"


@admin.register(ProductUnit)
class ProductUnitAdmin(ModelAdmin):
    list_display = get_model_fields(ProductUnit)
    list_display_links = ("id", "name")
    search_fields = ("name",)
    list_filter = ("is_active",)
    actions = [activate, deactivate]


class ProductAttributeOptionInline(TabularInline):
    model = ProductAttributeOption
    extra = 1


class ProductItemCategoryAttributeInline(TabularInline):
    model = ProductItemCategoryAttribute
    extra = 0
    autocomplete_fields = ("item_category",)


@admin.register(ProductAttribute)
class ProductAttributeAdmin(ModelAdmin):
    list_display = get_model_fields(ProductAttribute)
    list_display_links = ("id", "name")
    search_fields = ("name", "item_categories__name")
    list_filter = ("value_type", "is_filterable", "is_active", "created_at")
    inlines = (ProductAttributeOptionInline, ProductItemCategoryAttributeInline)
    actions = [activate, deactivate]


@admin.register(ProductRemaining)
class ProductRemainingAdmin(ModelAdmin):
    list_display = get_model_fields(ProductRemaining)
    list_display_links = ("id", "product")
    search_fields = ("branch__name", "branch__code", "product__name", "product__product_code")
    list_filter = ("branch", "created_at")
    autocomplete_fields = ("branch", "product")
    date_hierarchy = "created_at"
    list_per_page = 25


class ReadOnlyAdmin(ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Project)
class ProjectAdmin(ReadOnlyAdmin):
    list_display = get_model_fields(Project)
    list_display_links = ("id", "name")
    search_fields = ("name", "customer__full_name", "customer__phone_number")
    list_filter = ("status", "created_at")


@admin.register(Estimate)
class EstimateAdmin(ReadOnlyAdmin):
    list_display = get_model_fields(Estimate)
    list_display_links = ("id", "name")
    search_fields = ("name", "project__name", "project__customer__phone_number")
    list_filter = ("status", "created_at")


@admin.register(EstimateItem)
class EstimateItemAdmin(ReadOnlyAdmin):
    list_display = get_model_fields(EstimateItem)
    search_fields = ("estimate__name", "product__name")


@admin.register(EstimateUsage)
class EstimateUsageAdmin(ReadOnlyAdmin):
    list_display = get_model_fields(EstimateUsage)
    search_fields = ("estimate__name", "product__name")
    list_filter = ("mode", "platform", "created_at")


@admin.register(ProductCodeChange)
class ProductCodeChangeAdmin(ReadOnlyAdmin):
    list_display = get_model_fields(ProductCodeChange)
    list_display_links = ("id", "product")
    search_fields = ("product__name", "order__id", "old_value", "new_value")
    list_filter = ("field", "source", "created_at")


@admin.register(OrderItemProjectChange)
class OrderItemProjectChangeAdmin(ReadOnlyAdmin):
    list_display = get_model_fields(OrderItemProjectChange)
    list_display_links = ("id", "order_item")
    search_fields = ("order__id", "customer__phone_number")
    list_filter = ("action", "created_at")


class AssistantMessageInline(TabularInline):
    model = AssistantMessage
    fields = ("role", "text", "product_ids", "tool_calls", "input_tokens", "output_tokens", "latency_ms", "error",
              "created_at")
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(AssistantConversation)
class AssistantConversationAdmin(ReadOnlyAdmin):
    list_display = get_model_fields(AssistantConversation)
    list_display_links = ("id",)
    search_fields = ("customer__phone_number", "session_id", "messages__text")
    list_filter = ("language", "platform", "created_at")
    inlines = (AssistantMessageInline,)


@admin.register(AssistantImageSearch)
class AssistantImageSearchAdmin(ReadOnlyAdmin):
    list_display = ("id", "request_id", "created_at", "channel", "status", "error", "confidence", "brand",
                    "product_type", "latency_ms", "cost_usd", "prompt_version", "customer")
    list_display_links = ("id", "request_id")
    search_fields = ("request_id", "image_sha256", "customer__phone_number", "session_id", "brand", "product_type")
    list_filter = ("status", "error", "channel", "confidence", "prompt_version", "created_at")
