from rest_framework.generics import GenericAPIView
from rest_framework.response import Response

from apps.service.assistant import image_stats
from utils.admin_views import AdminViewMixin
from ..serializers import ImageSearchStatsQuerySerializer, ImageSearchStatsSerializer
from .dashboard import summary_range


class ImageSearchStatsAPIView(AdminViewMixin, GenericAPIView):
    """Search by a picture, by day: requests, the share of every status and error, p50 / p95 time, cost.
    ?days= window ending today (30) or ?date_from=&date_to=, ?channel=all|web|app|telegram."""
    serializer_class = ImageSearchStatsSerializer
    filter_backends = []
    pagination_class = None

    def get(self, request):
        params = ImageSearchStatsQuerySerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        filters = params.validated_data
        data = image_stats.report(*summary_range(filters), filters["channel"])
        return Response(self.get_serializer(data).data)
