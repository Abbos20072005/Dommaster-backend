from rest_framework.generics import GenericAPIView
from rest_framework.response import Response

from apps.service.assistant import chat_stats
from utils.admin_views import AdminViewMixin
from ..serializers import AssistantStatsQuerySerializer, AssistantStatsSerializer
from .dashboard import summary_range


class AssistantStatsAPIView(AdminViewMixin, GenericAPIView):
    """Chat assistant, by day: questions, the share of every answer status and failure, operator button,
    p50 / p95 time, cost; the top asked / unanswered questions of the range.
    ?days= window ending today (30) or ?date_from=&date_to=, ?channel=all|site|app|unknown."""
    serializer_class = AssistantStatsSerializer
    filter_backends = []
    pagination_class = None

    def get(self, request):
        params = AssistantStatsQuerySerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        filters = params.validated_data
        data = chat_stats.report(*summary_range(filters), filters["channel"])
        return Response(self.get_serializer(data).data)
