from rest_framework.generics import RetrieveUpdateAPIView
from apps.base.models import BaseInformation
from utils.admin_views import AdminViewMixin
from ..serializers import SiteInfoSerializer


class SiteInfoAPIView(AdminViewMixin, RetrieveUpdateAPIView):
    """Company contacts (the site's NAP) + checkout settings: one record."""
    serializer_class = SiteInfoSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return BaseInformation.load()
