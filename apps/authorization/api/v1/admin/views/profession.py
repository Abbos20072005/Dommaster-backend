from django.db.models import Count, ProtectedError, Q
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from apps.authorization.models import Profession
from apps.service.api.v1.admin.serializers import CategoryReorderSerializer
from utils.admin_views import AdminModelViewSet
from ..serializers import ProfessionSerializer

# what a profession may be attached to: deleting it would show "electricians only" content to everybody
CONTENT_RELATIONS = ("banners", "adds_brands", "home_blocks")


class ProfessionViewSet(AdminModelViewSet):
    """Answers of "Siz kimsiz?" in the app / on the site; a new one needs no code change."""
    queryset = Profession.objects.annotate(
        customers_count=Count("customers", filter=Q(customers__is_deleted=False))
    ).prefetch_related("category_links__category")
    serializer_class = ProfessionSerializer
    filterset_fields = ("is_active",)
    search_fields = ("code", "name_ru", "name_uz")
    ordering_fields = ("id", "position", "customers_count", "created_at")
    ordering = ("position", "id")

    def perform_destroy(self, instance):
        if instance.code == Profession.PRORAB:
            raise ValidationError({"detail": "prorab = PRO, it can only be deactivated."})
        try:
            if any(getattr(instance, relation).exists() for relation in CONTENT_RELATIONS):
                raise ProtectedError("", set())
            icon = instance.icon
            instance.delete()
        except ProtectedError:
            raise ValidationError({"detail": "The profession is in use, deactivate it instead."})
        if icon:
            icon.storage.delete(icon.name)

    @action(detail=False, methods=["post"], serializer_class=CategoryReorderSerializer)
    def reorder(self, request):
        """Drag & drop: `ids` in the new order, list index becomes `position`."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
