from rest_framework import serializers

from apps.service.assistant import image_stats
from .dashboard import DateRangeQuerySerializer


class ImageSearchStatsQuerySerializer(DateRangeQuerySerializer):
    """?days= (default 30, ending today) or ?date_from=&date_to=, plus the channel."""
    channel = serializers.ChoiceField(choices=image_stats.CHANNELS, default=image_stats.ALL,
                                      help_text="all / web / app / telegram")


class ImageSearchShareSerializer(serializers.Serializer):
    key = serializers.CharField(help_text="A status (ok / no_match / not_product / low_quality) or an error name")
    count = serializers.IntegerField()
    percent = serializers.FloatField(help_text="% of the requests of the row")


class ImageSearchStatsRowSerializer(serializers.Serializer):
    date = serializers.DateField(allow_null=True, help_text="null in `total`")
    requests = serializers.IntegerField(help_text="Every request: answers and errors")
    statuses = ImageSearchShareSerializer(many=True, help_text="The 4 statuses of an answer, zeros too")
    errors = ImageSearchShareSerializer(many=True, help_text="Every error name, zeros too")
    p50_ms = serializers.IntegerField(allow_null=True, help_text="Median time of the answers and model failures")
    p95_ms = serializers.IntegerField(allow_null=True)
    cost_usd = serializers.FloatField(help_text="Gemini cost of the requests, USD")


class ImageSearchStatsSerializer(serializers.Serializer):
    date_from = serializers.DateField()
    date_to = serializers.DateField()
    channel = serializers.CharField()
    total = ImageSearchStatsRowSerializer()
    days = ImageSearchStatsRowSerializer(many=True, help_text="Every day of the range, oldest first")
