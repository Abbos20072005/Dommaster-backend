from rest_framework import serializers
from apps.base.app_version import parse
from apps.base.models import AppVersion


class AppVersionSerializer(serializers.ModelSerializer):
    store_url = serializers.URLField(read_only=True, allow_null=True,
                                     help_text="app_store_url / google_play_url of site-info/")

    class Meta:
        model = AppVersion
        fields = ("platform", "latest_version", "min_version", "message_uz", "message_ru", "store_url", "updated_at")
        read_only_fields = ("platform", "updated_at")

    def validate(self, attrs):
        for key in ("message_uz", "message_ru"):
            # an empty uz text is stored as NULL, so the client falls back to ru
            if key in attrs:
                attrs[key] = (attrs[key] or "").strip() or None

        latest = attrs.get("latest_version", self.instance.latest_version)
        minimum = attrs.get("min_version", self.instance.min_version)
        if minimum and (not latest or parse(minimum) > parse(latest)):
            raise serializers.ValidationError(
                {"min_version": ["Minimal versiya oxirgi versiyadan katta bo'lishi mumkin emas."]})
        if attrs.get("latest_version") and not self.instance.store_url:
            raise serializers.ValidationError(
                {"latest_version": ["Avval do'kon havolasini kiriting (site-info: app_store_url / google_play_url)."]})
        return attrs
