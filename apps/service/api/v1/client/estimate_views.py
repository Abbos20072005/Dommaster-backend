from django.db import transaction
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiResponse
from rest_framework import status
from rest_framework.viewsets import ViewSet

from apps.service import estimates, funnel, pro
from apps.service.attributes import request_language
from apps.service.models import Estimate, ProductEvent
from apps.service.paginations.get_pro import get_pro_paginator
from utils import platform as platforms
from .estimate_serializers import (
    AddItemsResultSerializer, AddItemsSerializer, EstimateCreateSerializer, EstimateDetailSerializer,
    EstimateListQuerySerializer, EstimateSerializer, EstimateWriteSerializer, ProjectAddItemsSerializer,
    ProjectEstimatesSerializer, RowResultSerializer, ToCartResultSerializer, ToCartSerializer, UpdateItemSerializer,
    UsageCreateSerializer, UsageListQuerySerializer, UsageResultSerializer, UsageSerializer,
)
from .pro_views import PAGE_PARAMETERS, ok, validated

TAGS = ["Estimates"]
ARCHIVED = "Archived project → 400 (`error_code` 38), archived estimate → 400 (57)."


class EstimateViewSet(ViewSet):
    """Estimates of the customer's projects (apps/service/estimates.py), for every role; someone else's id → 404."""

    @staticmethod
    def _detail(request, estimate, serializer_class=EstimateDetailSerializer):
        return serializer_class(estimate, context={"request": request,
                                                   "numbers": estimates.numbers_of(estimate)}).data

    @staticmethod
    def _row(request, estimate, product_id, serializer_class=RowResultSerializer, **extra):
        numbers = estimates.numbers_of(estimate)
        data = {"item": numbers.row(estimate, product_id), "totals": numbers.estimate_totals(estimate), **extra}
        return ok(serializer_class(data, context={"request": request}).data)

    @extend_schema(
        summary="Project estimates",
        description="`totals` = the whole project: every estimate (archived ones too, whatever `status` is asked) + "
                    "purchases without an estimate + delivery = `total_purchased`. `estimates` by `position`.",
        parameters=[OpenApiParameter(name="status", location=OpenApiParameter.QUERY, type=OpenApiTypes.STR,
                                     enum=[value for value, _ in Estimate.STATUS_CHOICES])],
        responses={200: ProjectEstimatesSerializer},
        tags=TAGS,
    )
    def estimate_list(self, request, pk):
        customer = pro.project_customer(request)
        project = pro.get_project(customer, pk)
        params = validated(EstimateListQuerySerializer, request.query_params)
        numbers = estimates.ProjectNumbers(customer, project)
        rows = [estimate for estimate in numbers.estimates if params.get("status") in (None, estimate.status)]
        return ok(ProjectEstimatesSerializer({"totals": numbers.project_totals(), "estimates": rows},
                                             context={"request": request, "numbers": numbers}).data)

    @extend_schema(
        summary="Create estimate",
        description="`name` up to 100 characters; the new one goes to the end. " + ARCHIVED,
        request=EstimateCreateSerializer,
        responses={201: EstimateSerializer},
        tags=TAGS,
    )
    def estimate_create(self, request, pk):
        project = pro.get_project(pro.project_customer(request), pk)
        data = validated(EstimateCreateSerializer, request.data)
        estimate = estimates.create_estimate(project, data["name"])
        return ok(self._detail(request, estimate, EstimateSerializer), status.HTTP_201_CREATED)

    @extend_schema(
        summary="Add products to a project",
        description="The product page / cart → project: `items` or `from_cart: true`. Without `estimate_id` they go to "
                    "the only open estimate, a project without estimates gets «Asosiy smeta»; several estimates → 400 "
                    "(`detail.estimate_id`), let the customer choose. A product that is there already gets more "
                    "quantity. " + ARCHIVED,
        request=ProjectAddItemsSerializer,
        responses={200: AddItemsResultSerializer},
        tags=TAGS,
    )
    def project_add_items(self, request, pk):
        customer = pro.project_customer(request)
        data = validated(ProjectAddItemsSerializer, request.data)
        with transaction.atomic():
            if data.get("estimate_id"):
                project = pro.get_project(customer, pk)
                estimate = estimates.open_estimate(customer, data["estimate_id"])
                if estimate.project_id != project.pk:
                    raise estimates.invalid("estimate_id", "The estimate is of another project.")
            else:
                estimate = estimates.default_estimate(customer, pk, request_language(request))
            skipped = self._add(customer, estimate, data)
        return self._added(request, estimate, skipped)

    @extend_schema(
        summary="Add products to an estimate",
        description="`items` or `from_cart: true`; a product that is there already gets more quantity (its plan price "
                    "stays). " + ARCHIVED,
        request=AddItemsSerializer,
        responses={200: AddItemsResultSerializer},
        tags=TAGS,
    )
    def add_items(self, request, pk):
        customer = pro.project_customer(request)
        data = validated(AddItemsSerializer, request.data)
        with transaction.atomic():
            estimate = estimates.open_estimate(customer, pk)
            skipped = self._add(customer, estimate, data)
        return self._added(request, estimate, skipped)

    @staticmethod
    def _add(customer, estimate, data):
        rows, skipped = (estimates.cart_rows(customer) if data["from_cart"] else (data["rows"], []))
        estimates.add_items(estimate, rows, data.get("request_id"))
        return [{"product_id": row["product"].pk, "name": row["product"].name, "reason": row["reason"]}
                for row in skipped]

    def _added(self, request, estimate, skipped):
        return ok(AddItemsResultSerializer(
            {"estimate": estimate, "skipped": skipped},
            context={"request": request, "numbers": estimates.numbers_of(estimate)}).data)

    @extend_schema(
        summary="Estimate detail",
        description="Totals and every product: the planned ones in their order, then bought / used without a plan.",
        responses={200: EstimateDetailSerializer},
        tags=TAGS,
    )
    def estimate_detail(self, request, pk):
        return ok(self._detail(request, estimates.get_estimate(pro.project_customer(request), pk)))

    @extend_schema(
        summary="Update estimate",
        description="Partial: `name`, `position`, `status` (completed = only a label; archived = closed for changes, "
                    "`active` opens it again). Archived project → 400 (`error_code` 38).",
        request=EstimateWriteSerializer,
        responses={200: EstimateSerializer},
        tags=TAGS,
    )
    def estimate_update(self, request, pk):
        customer = pro.project_customer(request)
        serializer = EstimateWriteSerializer(data=request.data, partial=True)
        if not serializer.is_valid():
            raise estimates.CustomApiException(error_code=estimates.ErrorCodes.VALIDATION_FAILED,
                                               message=serializer.errors)
        with transaction.atomic():
            estimate = estimates.update_estimate(estimates.get_estimate(customer, pk, lock=True),
                                                 **serializer.validated_data)
        return ok(self._detail(request, estimate, EstimateSerializer))

    @extend_schema(
        summary="Delete estimate",
        description="Only without linked purchases (→ 409, `error_code` 58: archive it instead); its plan and marks go "
                    "with it.",
        responses={204: OpenApiResponse(description="Estimate deleted")},
        tags=TAGS,
    )
    def estimate_delete(self, request, pk):
        customer = pro.project_customer(request)
        with transaction.atomic():
            estimates.delete_estimate(estimates.get_estimate(customer, pk, lock=True))
        return ok("Estimate deleted", status.HTTP_204_NO_CONTENT)

    @extend_schema(
        summary="Change a planned product",
        description="`quantity` (replaces the plan) and / or `comment`. " + ARCHIVED,
        request=UpdateItemSerializer,
        responses={200: RowResultSerializer},
        tags=TAGS,
    )
    def item_update(self, request, pk, product_id):
        customer = pro.project_customer(request)
        data = validated(UpdateItemSerializer, request.data)
        with transaction.atomic():
            estimate = estimates.open_estimate(customer, pk)
            estimates.update_item(estimate, product_id, **data)
        return self._row(request, estimate, product_id)

    @extend_schema(
        summary="Take a product out of the plan",
        description="Can be undone with `restore/`. A product that was bought or used stays in the list with `plan` 0. "
                    + ARCHIVED,
        responses={200: RowResultSerializer},
        tags=TAGS,
    )
    def item_delete(self, request, pk, product_id):
        customer = pro.project_customer(request)
        with transaction.atomic():
            estimate = estimates.open_estimate(customer, pk)
            estimates.remove_item(estimate, product_id)
        return self._row(request, estimate, product_id)

    @extend_schema(
        summary="Undo taking a product out of the plan",
        description="The row comes back as it was. " + ARCHIVED,
        request=None,
        responses={200: RowResultSerializer},
        tags=TAGS,
    )
    def item_restore(self, request, pk, product_id):
        customer = pro.project_customer(request)
        with transaction.atomic():
            estimate = estimates.open_estimate(customer, pk)
            estimates.restore_item(estimate, product_id)
        return self._row(request, estimate, product_id)

    @extend_schema(
        summary="Mark a product as used",
        description="`partial` + `quantity`, or `finished` («Tugadi») = everything on the site; for a product with "
                    "`bought` 0 `finished` needs `quantity` too (→ 400 `detail.quantity`). `request_id` again = the "
                    "same mark. " + ARCHIVED,
        request=UsageCreateSerializer,
        responses={200: UsageResultSerializer},
        tags=TAGS,
    )
    def usage_create(self, request, pk, product_id):
        customer = pro.project_customer(request)
        data = validated(UsageCreateSerializer, request.data)
        with transaction.atomic():
            estimate = estimates.open_estimate(customer, pk)
            usage = estimates.add_usage(estimate, product_id, data["mode"], data["request_id"], data.get("quantity"),
                                        platforms.of_request(request, data.get("platform")))
        return self._row(request, estimate, product_id, UsageResultSerializer, usage=usage)

    @extend_schema(
        summary="Used marks",
        description="History, newest first, canceled ones too (`canceled_at`); `?product_id=` = of one product.",
        parameters=[OpenApiParameter(name="product_id", location=OpenApiParameter.QUERY, type=OpenApiTypes.INT),
                    *PAGE_PARAMETERS],
        responses={200: UsageSerializer(many=True)},
        tags=TAGS,
    )
    def usage_list(self, request, pk):
        estimate = estimates.get_estimate(pro.project_customer(request), pk)
        params = validated(UsageListQuerySerializer, request.query_params)
        usages = estimate.usages.select_related("product").prefetch_related("product__product_image")
        if params.get("product_id"):
            usages = usages.filter(product_id=params["product_id"])
        return ok(get_pro_paginator(usages, params["page"], params["page_size"], UsageSerializer,
                                    {"request": request}))

    @extend_schema(
        summary="Cancel a used mark",
        description="The mark stays in the history with `canceled_at` and counts nothing. " + ARCHIVED,
        responses={200: UsageResultSerializer},
        tags=TAGS,
    )
    def usage_cancel(self, request, pk):
        customer = pro.project_customer(request)
        with transaction.atomic():
            usage = estimates.cancel_usage(customer, pk)
        return self._row(request, usage.estimate, usage.product_id, UsageResultSerializer, usage=usage)

    @extend_schema(
        summary="Estimate → cart",
        description="Puts what is still needed (`need`, rounded up to whole units) into the cart: every row or "
                    "`product_ids`. A product that is in the cart is raised to the needed quantity, not added on top. "
                    "`skipped` = what was not put and why; `partial` = the stock is smaller. " + ARCHIVED,
        request=ToCartSerializer,
        responses={200: ToCartResultSerializer},
        tags=TAGS,
    )
    def to_cart(self, request, pk):
        customer = pro.project_customer(request)
        data = validated(ToCartSerializer, request.data)
        with transaction.atomic():
            estimate = estimates.open_estimate(customer, pk)
            result = estimates.to_cart(customer, estimate, data.get("product_ids"))
            funnel.record(request, ProductEvent.ADD_TO_CART, [row["product_id"] for row in result["added"]],
                          platforms.of_request(request))
        return ok(ToCartResultSerializer(result).data)
