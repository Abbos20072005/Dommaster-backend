from rest_framework.routers import SimpleRouter
from .views import ProfessionViewSet

# SimpleRouter: DefaultRouter's API-root view would shadow the list route at the empty prefix
router = SimpleRouter()
router.register("", ProfessionViewSet, basename="admin_profession")

urlpatterns = router.urls
