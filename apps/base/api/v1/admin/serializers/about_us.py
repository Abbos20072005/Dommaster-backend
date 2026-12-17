from rest_framework import serializers
from apps.base.models import AboutUs

TRANSLATED = ("description", "meta_title", "meta_description")


class AboutUsSerializer(serializers.ModelSerializer):
    class Meta:
        model = AboutUs
        fields = ("id", "description_uz", "description_ru", "meta_title_uz", "meta_title_ru",
                  "meta_description_uz", "meta_description_ru", "updated_at")
        read_only_fields = ("id", "updated_at")
        extra_kwargs = {
            "description_uz": {"help_text": "HTML; empty = the client shows ru"},
            "description_ru": {"help_text": "HTML; required"},
        }

    def validate(self, attrs):
        for name in TRANSLATED:
            for language in ("uz", "ru"):
                key = f"{name}_{language}"
                if key in attrs:
                    attrs[key] = (attrs[key] or "").strip() or None
        if "description_ru" in attrs and not attrs["description_ru"]:
            raise serializers.ValidationError({"description_ru": "Majburiy maydon."})
        return attrs
