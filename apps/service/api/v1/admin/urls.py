from django.urls import path
from rest_framework.routers import SimpleRouter
from .views import BrandViewSet, PartnerBrandViewSet, ProductBadgeViewSet, ProductCategoryViewSet, \
    ProductSubCategoryViewSet, ProductItemCategoryViewSet, ProductAttributeViewSet, OrderViewSet, ProductViewSet, \
    CommentViewSet, QuestionViewSet, CommentReplyViewSet, QuestionReplyViewSet, DashboardAPIView, ManagerViewSet, \
    OrderCommentViewSet, ProductModelViewSet, AddsBrandsViewSet, TodayAPIView, SaleViewSet, SalesAnalyticsAPIView, OrderStagesAPIView, NewCustomersAPIView, \
    OrderStatusesAPIView, ProductStatusesAPIView, TopSalesAPIView, TopCustomersAPIView, \
    HomeBlockViewSet, HomePageAPIView, HomePagePublishAPIView, ProductModerationViewSet, \
    FilterPageViewSet, ProjectViewSet, ContentImportViewSet, ProductFunnelViewSet, ProductCodeChangeViewSet, \
    OrderRefundViewSet, ImageSearchStatsAPIView, AssistantStatsAPIView

# SimpleRouter: mounted at the admin root, DefaultRouter's API-root view would take `api/v1/admin/`
router = SimpleRouter()
router.register("orders", OrderViewSet, basename="admin_order")
router.register(r"orders/(?P<order_id>\d+)/refunds", OrderRefundViewSet, basename="admin_order_refund")
router.register("order-comments", OrderCommentViewSet, basename="admin_order_comment")
router.register("managers", ManagerViewSet, basename="admin_manager")
router.register("ikpu-changes", ProductCodeChangeViewSet, basename="admin_ikpu_change")
router.register("products", ProductViewSet, basename="admin_product")
router.register("brands", BrandViewSet, basename="admin_brand")
router.register("partner-brands", PartnerBrandViewSet, basename="admin_partner_brand")
router.register("adds-brands", AddsBrandsViewSet, basename="admin_adds_brands")
router.register("moderation", ProductModerationViewSet, basename="admin_moderation")
router.register("product-models", ProductModelViewSet, basename="admin_product_model")
router.register("product-badges",ProductBadgeViewSet, basename="admin_product_badge")
router.register("categories", ProductCategoryViewSet, basename="admin_category")
router.register("sub-categories", ProductSubCategoryViewSet, basename="admin_sub_category")
router.register("item-categories", ProductItemCategoryViewSet, basename="admin_item_category")
router.register("attributes", ProductAttributeViewSet, basename="admin_attribute")
router.register("comments", CommentViewSet, basename="admin_comment")
router.register("comment-replies", CommentReplyViewSet, basename="admin_comment_reply")
router.register("questions", QuestionViewSet, basename="admin_question")
router.register("question-replies", QuestionReplyViewSet, basename="admin_question_reply")

router.register("sales", SaleViewSet, basename="admin_sale")
router.register("home-blocks", HomeBlockViewSet, basename="admin_home_block")
router.register("filter-pages", FilterPageViewSet, basename="admin_filter_page")
router.register("pro-projects", ProjectViewSet, basename="admin_pro_project")
router.register("content-imports", ContentImportViewSet, basename="admin_content_import")
router.register("analytics/product-funnel", ProductFunnelViewSet, basename="admin_product_funnel")

urlpatterns = router.urls + [
    path("dashboard/", DashboardAPIView.as_view(), name="admin_dashboard"),
    path("dashboard/order-stages/", OrderStagesAPIView.as_view(), name="admin_dashboard_order_stages"),
    path("dashboard/order-statuses/", OrderStatusesAPIView.as_view(), name="admin_dashboard_order_statuses"),
    path("dashboard/product-statuses/", ProductStatusesAPIView.as_view(), name="admin_dashboard_product_statuses"),
    path("dashboard/top-sales/", TopSalesAPIView.as_view(), name="admin_dashboard_top_sales"),
    path("dashboard/top-customers/", TopCustomersAPIView.as_view(), name="admin_dashboard_top_customers"),
    path("dashboard/new-customers/", NewCustomersAPIView.as_view(), name="admin_dashboard_new_customers"),
    path("today/", TodayAPIView.as_view(), name="admin_today"),
    path("analytics/sales/", SalesAnalyticsAPIView.as_view(), name="admin_analytics_sales"),
    path("analytics/image-search/", ImageSearchStatsAPIView.as_view(), name="admin_analytics_image_search"),
    path("analytics/assistant/", AssistantStatsAPIView.as_view(), name="admin_analytics_assistant"),
    path("home-page/", HomePageAPIView.as_view(), name="admin_home_page"),
    path("home-page/publish/", HomePagePublishAPIView.as_view(), name="admin_home_page_publish"),
]
