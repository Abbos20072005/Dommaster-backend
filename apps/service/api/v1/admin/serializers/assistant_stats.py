from rest_framework import serializers

from apps.service.assistant import chat_stats
from .dashboard import DateRangeQuerySerializer
from .image_search_stats import ImageSearchShareSerializer


class AssistantStatsQuerySerializer(DateRangeQuerySerializer):
    """?days= (default 30, ending today) or ?date_from=&date_to=, plus the channel."""
    channel = serializers.ChoiceField(choices=chat_stats.CHANNELS, default=chat_stats.ALL,
                                      help_text="all / site / app (ios + android) / unknown (not sent)")


class AssistantOperatorShareSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    percent = serializers.FloatField(help_text="% of the requests of the row")


class AssistantStatsRowSerializer(serializers.Serializer):
    date = serializers.DateField(allow_null=True, help_text="null in `total`")
    requests = serializers.IntegerField(help_text="Every question: answers and failures")
    statuses = ImageSearchShareSerializer(many=True, help_text="products / no_products / other, zeros too")
    errors = ImageSearchShareSerializer(many=True, help_text="model_timeout / model_error / no_answer, zeros too")
    operator = AssistantOperatorShareSerializer(help_text="Answers that showed the operator button")
    p50_ms = serializers.IntegerField(allow_null=True, help_text="Median time of the answers and model failures")
    p95_ms = serializers.IntegerField(allow_null=True)
    cost_usd = serializers.FloatField(help_text="Gemini cost of the answers, USD")


class AssistantTopQuestionSerializer(serializers.Serializer):
    text = serializers.CharField(help_text="The question: personal data masked, lower case, ≤ 200 characters")
    count = serializers.IntegerField()


class AssistantStatsSerializer(serializers.Serializer):
    date_from = serializers.DateField()
    date_to = serializers.DateField()
    channel = serializers.CharField()
    total = AssistantStatsRowSerializer()
    days = AssistantStatsRowSerializer(many=True, help_text="Every day of the range, oldest first")
    top_questions = AssistantTopQuestionSerializer(many=True, help_text="The 20 most asked questions of the range")
    top_unanswered = AssistantTopQuestionSerializer(
        many=True, help_text="The 20 most asked questions answered without products or not answered")
