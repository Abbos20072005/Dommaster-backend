from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Max
from rest_framework import serializers
from rest_framework.fields import empty
from apps.authorization.models import CustomerProfessionChange, CustomerRoleChange, Profession, ProfessionCategory
from apps.service.models import ProductCategory
from utils.admin_serializers import RelationListSerializer, RelationSerializer

REQUIRED = {"required": True, "allow_null": False, "allow_blank": False}


class ProfessionShortSerializer(RelationSerializer):
    class Meta:
        model = Profession
        list_serializer_class = RelationListSerializer
        fields = ("id", "code", "name")


class ProfessionTargetMixin(serializers.Serializer):
    """Writable `professions` of a banner / ad block / home block: the sent list replaces all, [] = everybody."""
    professions = ProfessionShortSerializer(many=True, required=False,
                                            help_text="Only customers of these professions; [] = everybody")

    @transaction.atomic
    def create(self, validated_data):
        professions = validated_data.pop("professions", None)
        instance = super().create(validated_data)
        if professions:
            instance.professions.set(professions)
        return instance

    @transaction.atomic
    def update(self, instance, validated_data):
        professions = validated_data.pop("professions", None)
        instance = super().update(instance, validated_data)
        if professions is not None:
            instance.professions.set(professions)
            # the list view prefetches them
            getattr(instance, "_prefetched_objects_cache", {}).pop("professions", None)
        return instance


class ProfessionCategorySerializer(RelationSerializer):
    class Meta:
        model = ProductCategory
        list_serializer_class = RelationListSerializer
        fields = ("id", "name", "is_active")


class ProfessionSerializer(serializers.ModelSerializer):
    """`categories` = 1st-level categories shown first, list order = their order; the sent list replaces all."""
    categories = ProfessionCategorySerializer(many=True, required=False)
    customers_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Profession
        fields = ("id", "code", "name", "name_uz", "name_ru", "icon", "position", "is_active", "categories",
                  "customers_count", "created_at", "updated_at")
        read_only_fields = ("name", "created_at", "updated_at")
        extra_kwargs = {"name_uz": REQUIRED, "name_ru": REQUIRED,
                        "code": {"help_text": "Latin letters, digits, `-`, `_`; set once, on create"}}

    def get_fields(self):
        fields = super().get_fields()
        # multipart/form-data: a missing checkbox means "not sent" (model default), not False
        fields["is_active"].default_empty_html = empty
        return fields

    def validate(self, attrs):
        if self.instance:
            attrs.pop("code", None)
        return attrs

    def to_representation(self, instance):
        data = super().to_representation(instance)
        links = instance.category_links.all()
        data["categories"] = ProfessionCategorySerializer([link.category for link in links], many=True).data
        return data

    @staticmethod
    def set_categories(profession, categories):
        ProfessionCategory.objects.filter(profession=profession).delete()
        ProfessionCategory.objects.bulk_create([
            ProfessionCategory(profession=profession, category=category, position=position)
            for position, category in enumerate(categories, start=1)])
        getattr(profession, "_prefetched_objects_cache", {}).pop("category_links", None)

    @transaction.atomic
    def create(self, validated_data):
        categories = validated_data.pop("categories", [])
        if "position" not in validated_data:
            validated_data["position"] = (Profession.objects.aggregate(last=Max("position"))["last"] or 0) + 1
        profession = super().create(validated_data)
        self.set_categories(profession, categories)
        return profession

    @transaction.atomic
    def update(self, instance, validated_data):
        categories = validated_data.pop("categories", None)
        old_icon = instance.icon if "icon" in validated_data else None
        # always saved, also when only the categories change: the home page cache depends on `updated_at`
        instance = super().update(instance, validated_data)
        if categories is not None:
            self.set_categories(instance, categories)
        if old_icon and old_icon.name != (instance.icon.name if instance.icon else None):
            old_icon.storage.delete(old_icon.name)
        return instance


class ProfessionChangeAuthorSerializer(serializers.ModelSerializer):
    class Meta:
        model = get_user_model()
        fields = ("id", "username")


class ProfessionHistorySerializer(serializers.ModelSerializer):
    old_profession = ProfessionShortSerializer(read_only=True, allow_null=True)
    new_profession = ProfessionShortSerializer(read_only=True, allow_null=True)
    by_customer = serializers.SerializerMethodField(help_text="True = the customer chose it, `channel` = platform")
    changed_by = ProfessionChangeAuthorSerializer(read_only=True, allow_null=True)

    class Meta:
        model = CustomerProfessionChange
        fields = ("id", "old_profession", "new_profession", "source", "by_customer", "channel", "changed_by",
                  "created_at")

    def get_by_customer(self, obj) -> bool:
        return obj.source is not None and obj.channel != CustomerRoleChange.ADMIN
