from rest_framework import mixins
from rest_framework.viewsets import GenericViewSet
from apps.base.models import AppVersion
from utils.admin_views import AdminViewMixin
from ..serializers import AppVersionSerializer


class AppVersionViewSet(AdminViewMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin,
                        GenericViewSet):
    """Update rules of the mobile app: always two rows, `ios` and `android` (the platform is the id)."""
    queryset = AppVersion.objects.all()
    serializer_class = AppVersionSerializer
    pagination_class = None
    filter_backends = []
    lookup_field = "platform"
    lookup_value_regex = "ios|android"
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        for platform, _ in AppVersion.PLATFORM_CHOICES:
            AppVersion.load(platform)
        return super().get_queryset()
