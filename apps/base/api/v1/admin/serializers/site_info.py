from decimal import Decimal

from rest_framework import serializers
from apps.base.models import BaseInformation

# translated columns: an empty uz value is stored as NULL, so the client falls back to ru
TRANSLATED = ("address", "working_hours", "legal_name")


class SiteInfoSerializer(serializers.ModelSerializer):
    class Meta:
        model = BaseInformation
        fields = ("legal_name_uz", "legal_name_ru", "inn", "address_uz", "address_ru",
                  "working_hours_uz", "working_hours_ru", "phone_number", "additional_phone_number", "email",
                  "telegram", "instagram", "facebook", "youtube", "telegram_support", "google_play_url",
                  "app_store_url", "free_delivery_from", "pickup_enabled", "updated_at")
        read_only_fields = ("updated_at",)
        extra_kwargs = {
            "inn": {"help_text": "Digits only"},
            "free_delivery_from": {"min_value": Decimal("0"), "help_text": "Goods sum (so'm) from which delivery is free; "
                                                                 "null = no free delivery"},
            "pickup_enabled": {"help_text": "false = no pickup: client stores/ is empty, checkout refuses "
                                            "delivery_type=1"},
        }

    def validate_inn(self, value):
        value = value.strip()
        if value and not value.isdigit():
            raise serializers.ValidationError("Faqat raqamlar.")
        return value

    def validate(self, attrs):
        for name in TRANSLATED:
            for language in ("uz", "ru"):
                key = f"{name}_{language}"
                if key in attrs:
                    attrs[key] = (attrs[key] or "").strip() or None
        return attrs
