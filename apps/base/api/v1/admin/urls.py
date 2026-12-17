from django.urls import path
from rest_framework.routers import SimpleRouter
from .views import BannerViewSet, MarketBranchViewSet, ChatViewSet, MessageViewSet, NewsViewSet, ArticlesViewSet, \
    VideoViewSet, NotificationViewSet, FaqItemViewSet, SiteInfoAPIView, AppVersionViewSet, AboutUsAPIView

router = SimpleRouter()
router.register("notifications", NotificationViewSet, basename="admin_notification")
router.register("banners", BannerViewSet, basename="admin_banner")
router.register("branches", MarketBranchViewSet, basename="admin_branch")
router.register("chats", ChatViewSet, basename="admin_chat")
router.register("messages", MessageViewSet, basename="admin_message")
router.register("news", NewsViewSet, basename="admin_news")
router.register("articles", ArticlesViewSet, basename="admin_articles")
router.register("videos", VideoViewSet, basename="admin_video")
router.register("faq-items", FaqItemViewSet, basename="admin_faq_item")
router.register("app-versions", AppVersionViewSet, basename="admin_app_version")

urlpatterns = router.urls + [
    path("site-info/", SiteInfoAPIView.as_view(), name="admin_site_info"),
    path("about-us/", AboutUsAPIView.as_view(), name="admin_about_us"),
]
