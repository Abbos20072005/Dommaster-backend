from rest_framework.generics import RetrieveUpdateAPIView
from apps.base.models import AboutUs
from utils.admin_views import AdminViewMixin
from ..serializers import AboutUsSerializer


class AboutUsAPIView(AdminViewMixin, RetrieveUpdateAPIView):
    """The «О компании» page (/about): one record."""
    serializer_class = AboutUsSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return AboutUs.load()
