import django_filters
from django.db.models import Q
from apps.base.models import MarketBranch, Banner, Chat, Messages, Notification, FaqItem


class MarketBranchFilter(django_filters.FilterSet):
    has_orders = django_filters.BooleanFilter(field_name="orders_count", method="filter_has_orders")

    class Meta:
        model = MarketBranch
        fields = ("branch_type", "is_active")

    def filter_has_orders(self, queryset, name, value):
        return queryset.filter(orders_count__gt=0) if value else queryset.filter(orders_count=0)


class BannerFilter(django_filters.FilterSet):
    # target model name: product, productcategory, ...
    target_model = django_filters.CharFilter(field_name="content_type__model")
    has_target = django_filters.BooleanFilter(field_name="object_id", lookup_expr="isnull", exclude=True)
    # active / scheduled / expired / archived
    status = django_filters.ChoiceFilter(choices=Banner.STATUS_CHOICES, method="filter_status")

    class Meta:
        model = Banner
        fields = ("is_visible", "placement", "link_type", "show_on_site", "show_on_ios", "show_on_android")

    def filter_status(self, queryset, name, value):
        return queryset.filter(Banner.status_q(value))


class ChatFilter(django_filters.FilterSet):
    # last message is the customer's (same rule as the dashboard); uses the view's `last_is_answer` annotation
    unanswered = django_filters.BooleanFilter(method="filter_unanswered")
    is_guest = django_filters.BooleanFilter(field_name="customer", lookup_expr="isnull")
    # a customer message the operator has not read; uses the view's `has_unread` annotation
    has_unread = django_filters.BooleanFilter(field_name="has_unread")
    from_activity = django_filters.DateFilter(field_name="last_activity_at", lookup_expr="date__gte")
    to_activity = django_filters.DateFilter(field_name="last_activity_at", lookup_expr="date__lte")

    class Meta:
        model = Chat
        fields = ("customer",)

    def filter_unanswered(self, queryset, name, value):
        answered = Q(last_is_answer=True) | Q(last_is_answer__isnull=True)
        return queryset.exclude(answered) if value else queryset.filter(answered)


class MessageFilter(django_filters.FilterSet):
    from_created = django_filters.DateFilter(field_name="created_at", lookup_expr="date__gte")
    to_created = django_filters.DateFilter(field_name="created_at", lookup_expr="date__lte")

    class Meta:
        model = Messages
        fields = ("chat", "is_answer", "is_read")


class NotificationFilter(django_filters.FilterSet):
    # published / scheduled / draft
    status = django_filters.ChoiceFilter(choices=Notification.STATUS_CHOICES, method="filter_status")
    from_publish = django_filters.DateFilter(field_name="publish_at", lookup_expr="date__gte")
    to_publish = django_filters.DateFilter(field_name="publish_at", lookup_expr="date__lte")

    class Meta:
        model = Notification
        fields = ("is_active", "segment", "profession", "platform", "link_type")

    def filter_status(self, queryset, name, value):
        return queryset.filter(Notification.status_q(value))


class CreatedRangeFilter(django_filters.FilterSet):
    """News / articles / videos: only the creation date range."""
    from_created = django_filters.DateFilter(field_name="created_at", lookup_expr="date__gte")
    to_created = django_filters.DateFilter(field_name="created_at", lookup_expr="date__lte")


class FaqItemFilter(django_filters.FilterSet):
    # questions shown on this page (`page_keys` contains it); not `page` - that one is the pagination
    page_key = django_filters.ChoiceFilter(choices=[(key, key) for key in FaqItem.PAGE_KEYS], method="filter_page")

    class Meta:
        model = FaqItem
        fields = ("category", "is_active")

    def filter_page(self, queryset, name, value):
        return queryset.filter(page_keys__contains=[value])
