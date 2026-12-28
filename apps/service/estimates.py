"""Estimates of a project (BLD-788): plan -> purchases -> what is used at the site.

A row = a product of an estimate, planned or not (bought / used without a plan: plan 0). Its quantities:
  plan     `EstimateItem.quantity`
  bought   order items linked to the estimate: paid, not canceled orders, less the refunded pieces
  used     marks of the customer (`EstimateUsage`) that are not canceled
  on_site  max(bought - used, 0)
  need     max(plan - max(bought, used), 0)
Its sums:
  plan       plan × the price when the product was added
  purchased  what was really paid for the goods (`pro.ItemExpense.goods`: after the discounts) less the refunds
  need       need × the current price; 0 for a product that can't be bought now (counted in `unavailable_count`)
  expected   purchased + need,  diff = expected - plan
  used       used × the average purchase price, only for what was bought at the shop;  leftover = purchased - used
Delivery is never split between the estimates, it is one sum of the project."""
import math
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from django.core.cache import cache
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.service.models import Cart, CartItem, Estimate, EstimateItem, EstimateUsage, OrderItem, Product, Project
from apps.service.pro import ZERO, get_project, linked_expenses, money
from exceptions.error_exception import CustomApiException
from exceptions.error_messages import ErrorCodes

# units sold / used in parts (there is no m² in Product.PRODUCT_UNIT_CHOICES), the rest only in whole pieces
FRACTIONAL_UNITS = {"m", "kg"}
DEFAULT_NAMES = {"uz": "Asosiy smeta", "ru": "Основная смета"}
NONE = Decimal(0)
REPEAT_TIMEOUT = 24 * 3600

INACTIVE, NO_PRICE, OUT_OF_STOCK, NOT_NEEDED, NOT_IN_ESTIMATE = \
    "inactive", "no_price", "out_of_stock", "not_needed", "not_in_estimate"

SUMS = ("plan", "purchased", "need", "expected", "diff", "used", "leftover")


def invalid(field, message):
    return CustomApiException(error_code=ErrorCodes.VALIDATION_FAILED, message={field: [message]})


# --- access ---------------------------------------------------------------------------------------------------------

def get_estimate(customer, estimate_id, lock=False):
    estimates = Estimate.objects.select_related("project")
    if lock:
        estimates = estimates.select_for_update(of=("self",))
    estimate = estimates.filter(id=estimate_id, project__customer=customer).first()
    if not estimate:
        raise CustomApiException(error_code=ErrorCodes.NOT_FOUND, message="Estimate not found")
    return estimate


def check_open(estimate):
    if estimate.project.status != Project.ACTIVE:
        raise CustomApiException(error_code=ErrorCodes.PROJECT_ARCHIVED)
    if estimate.status == Estimate.ARCHIVED:
        raise CustomApiException(error_code=ErrorCodes.ESTIMATE_ARCHIVED)


def open_estimate(customer, estimate_id):
    """The customer's estimate locked for a change; an archived one (or of an archived project) can't be changed."""
    estimate = get_estimate(customer, estimate_id, lock=True)
    check_open(estimate)
    return estimate


# --- estimates ------------------------------------------------------------------------------------------------------

def create_estimate(project, name):
    if project.status != Project.ACTIVE:
        raise CustomApiException(error_code=ErrorCodes.PROJECT_ARCHIVED)
    last = project.estimates.aggregate(last=Max("position"))["last"] or 0
    return Estimate.objects.create(project=project, name=name, position=last + 1)


def update_estimate(estimate, **fields):
    """`name` / `position` / `status`: completed is only a label, archived closes the estimate for changes."""
    if estimate.project.status != Project.ACTIVE:
        raise CustomApiException(error_code=ErrorCodes.PROJECT_ARCHIVED)
    status = fields.pop("status", estimate.status)
    if status != estimate.status:
        estimate.status = status
        estimate.completed_at = timezone.now() if status == Estimate.COMPLETED else (
            estimate.completed_at if status == Estimate.ARCHIVED else None)
        estimate.archived_at = timezone.now() if status == Estimate.ARCHIVED else None
    for field, value in fields.items():
        setattr(estimate, field, value)
    estimate.save()
    return estimate


def delete_estimate(estimate):
    if estimate.order_items.exists():
        raise CustomApiException(error_code=ErrorCodes.ESTIMATE_HAS_PURCHASES)
    estimate.delete()


def default_estimate(customer, project_id, language):
    """Where a product goes when the client names no estimate: the only open one, a new "Asosiy smeta" when the
    project has none."""
    project = Project.objects.select_for_update().filter(pk=get_project(customer, project_id).pk).get()
    if project.status != Project.ACTIVE:
        raise CustomApiException(error_code=ErrorCodes.PROJECT_ARCHIVED)
    estimates = list(project.estimates.exclude(status=Estimate.ARCHIVED)[:2])
    if len(estimates) > 1:
        raise invalid("estimate_id", "The project has several estimates, choose one.")
    if estimates:
        return open_estimate(customer, estimates[0].pk)
    return create_estimate(project, DEFAULT_NAMES.get(language, DEFAULT_NAMES["ru"]))


# --- plan -----------------------------------------------------------------------------------------------------------

def check_quantity(product, quantity):
    if quantity <= 0:
        raise invalid("quantity", "Must be greater than 0.")
    if product.unit not in FRACTIONAL_UNITS and quantity != quantity.to_integral_value():
        raise invalid("quantity", f"A whole number is required for the unit {product.unit}.")


@transaction.atomic
def add_items(estimate, rows, request_id=""):
    """`rows` = [{"product": Product, "quantity": Decimal, "comment": str}]; a product that is in the estimate gets
    more quantity and keeps its first price. The same `request_id` again adds nothing."""
    key = f"estimate:add:{estimate.project.customer_id}:{request_id}" if request_id else None
    if key and not cache.add(key, 1, REPEAT_TIMEOUT):
        return
    try:
        existing = {item.product_id: item for item in estimate.items.select_for_update()}
        position = max((item.position for item in existing.values()), default=0)
        for row in rows:
            product, quantity, comment = row["product"], row["quantity"], row.get("comment")
            check_quantity(product, quantity)
            item = existing.get(product.pk)
            if item is None or item.removed_at:
                position += 1
                item = item or EstimateItem(estimate=estimate, product=product)
                item.quantity, item.price, item.position = quantity, OrderItem.unit_price_of(product), position
                item.comment, item.removed_at = comment or "", None
                existing[product.pk] = item
            else:
                item.quantity += quantity
                item.comment = comment or item.comment
            item.save()
    except Exception:
        if key:
            cache.delete(key)
        raise


def cart_rows(customer):
    """(rows of the customer's cart for `add_items`, products that can't be added)."""
    rows, skipped = [], []
    items = CartItem.objects.filter(cart__customer=customer, product__isnull=False, quantity__gt=0)
    for item in items.select_related("product").order_by("id"):
        if item.product.is_active:
            rows.append({"product": item.product, "quantity": Decimal(item.quantity)})
        else:
            skipped.append({"product": item.product, "reason": INACTIVE})
    return rows, skipped


def get_item(estimate, product_id, removed=False):
    item = estimate.items.select_related("product").filter(product_id=product_id,
                                                           removed_at__isnull=not removed).first()
    if not item:
        raise CustomApiException(error_code=ErrorCodes.NOT_FOUND, message="Product is not in the estimate")
    return item


def update_item(estimate, product_id, **fields):
    item = get_item(estimate, product_id)
    if "quantity" in fields:
        check_quantity(item.product, fields["quantity"])
    for field, value in fields.items():
        setattr(item, field, value)
    item.save()


def remove_item(estimate, product_id):
    item = get_item(estimate, product_id)
    item.removed_at = timezone.now()
    item.save(update_fields=["removed_at", "updated_at"])


def restore_item(estimate, product_id):
    item = get_item(estimate, product_id, removed=True)
    item.removed_at = None
    item.save(update_fields=["removed_at", "updated_at"])


# --- numbers --------------------------------------------------------------------------------------------------------

@dataclass
class Purchase:
    """A linked order item after the refunds."""
    item: OrderItem
    quantity: Decimal
    goods: Decimal
    delivery: Decimal


def purchases(customer, project):
    from apps.payment.models import AtmosRefund  # apps.payment imports the service models

    expenses = linked_expenses(customer, project_id=project.pk)
    pieces, sums = defaultdict(int), defaultdict(int)  # item id -> pieces / tiyin
    delivery_back = defaultdict(int)  # order id -> tiyin
    refunds = AtmosRefund.objects.filter(order_id__in={expense.order.pk for expense in expenses}) \
        .exclude(status=AtmosRefund.FAILED)
    for refund in refunds:
        for line in refund.lines:
            if line["item_id"] is None:
                delivery_back[refund.order_id] += line["amount"]
            else:
                pieces[line["item_id"]] += line["quantity"]
                sums[line["item_id"]] += line["amount"]

    result = []
    for expense in expenses:
        item = expense.item
        quantity = max(item.quantity - pieces[item.pk], 0)
        goods = max(expense.goods - money(Decimal(sums[item.pk]) / 100), ZERO) if quantity else ZERO
        delivery = expense.delivery
        back = Decimal(delivery_back[expense.order.pk]) / 100
        if back and delivery:
            delivery = money(delivery * max(1 - back / money(expense.order.delivery_price), NONE))
        result.append(Purchase(item, Decimal(quantity), goods, delivery))
    return result


def unavailable_reason(product):
    """Why the product can't be bought now, None when it can."""
    if not product.is_active:
        return INACTIVE
    if OrderItem.unit_price_of(product) <= 0:
        return NO_PRICE
    return OUT_OF_STOCK if product.quantity <= 0 else None


class Row:
    """One product of an estimate with its quantities and sums (see the module docstring)."""

    def __init__(self, product, item=None, bought=NONE, purchased=ZERO, used=NONE):
        self.product, self.item = product, item
        self.plan = item.quantity if item else NONE
        self.bought, self.used = bought, used
        self.on_site = max(bought - used, NONE)
        self.need = max(self.plan - max(bought, used), NONE)
        self.current_price = OrderItem.unit_price_of(product)
        self.plan_price = item.price if item else None
        self.price_changed = bool(item) and item.price != self.current_price
        self.unavailable_reason = unavailable_reason(product)
        self.available = self.unavailable_reason is None

        plan_sum = money(self.plan * item.price) if item else ZERO
        need_sum = money(self.need * self.current_price) if self.available else ZERO
        used_sum = money(min(used, bought) * purchased / bought) if bought else ZERO
        self.sums = {"plan": plan_sum, "purchased": purchased, "need": need_sum, "expected": purchased + need_sum,
                     "diff": purchased + need_sum - plan_sum, "used": used_sum, "leftover": purchased - used_sum}


def totals(rows):
    sums = {name: sum((row.sums[name] for row in rows), ZERO) for name in SUMS}
    return {
        **sums,
        "purchased_percent": round(float(sums["purchased"] / sums["expected"] * 100), 1) if sums["expected"] else 0.0,
        "items_count": len(rows),
        "unavailable_count": sum(1 for row in rows if row.need and not row.available),
    }


class ProjectNumbers:
    """Every estimate of a project counted at once: `rows[estimate_id]`, the purchases without an estimate and the
    delivery; together they are everything paid for the project."""

    def __init__(self, customer, project):
        self.project = project
        self.estimates = list(project.estimates.all())
        planned, bought, used = defaultdict(dict), defaultdict(dict), defaultdict(dict)
        products = {}
        for item in EstimateItem.objects.filter(estimate__project=project, removed_at__isnull=True) \
                .select_related("product").prefetch_related("product__product_image"):
            planned[item.estimate_id][item.product_id] = item
            products[item.product_id] = item.product
        self.delivery, self.without_estimate, self.without_estimate_count = ZERO, ZERO, 0
        for purchase in purchases(customer, project):
            item = purchase.item
            self.delivery += purchase.delivery
            if not purchase.quantity:
                continue
            if item.estimate_id is None:
                self.without_estimate += purchase.goods
                self.without_estimate_count += 1
                continue
            quantity, goods = bought[item.estimate_id].get(item.product_id, (NONE, ZERO))
            bought[item.estimate_id][item.product_id] = (quantity + purchase.quantity, goods + purchase.goods)
            products.setdefault(item.product_id, item.product)
        for usage in EstimateUsage.objects.filter(estimate__project=project, canceled_at__isnull=True) \
                .select_related("product").prefetch_related("product__product_image"):
            marks = used[usage.estimate_id]
            marks[usage.product_id] = marks.get(usage.product_id, NONE) + usage.quantity
            products.setdefault(usage.product_id, usage.product)

        self.rows = {}
        for estimate in self.estimates:
            plan, buys, marks = planned[estimate.pk], bought[estimate.pk], used[estimate.pk]
            extra = sorted((buys.keys() | marks.keys()) - plan.keys())
            self.rows[estimate.pk] = [
                Row(products[pk], plan.get(pk), *buys.get(pk, (NONE, ZERO)), marks.get(pk, NONE))
                for pk in (*plan, *extra)]

    def row(self, estimate, product_id):
        return next((row for row in self.rows[estimate.pk] if row.product.pk == product_id), None)

    def estimate_totals(self, estimate):
        return totals(self.rows[estimate.pk])

    def project_totals(self):
        rows = [row for estimate_rows in self.rows.values() for row in estimate_rows]
        data = totals(rows)
        return {**data, "without_estimate": self.without_estimate,
                "without_estimate_count": self.without_estimate_count, "delivery": self.delivery,
                "total_purchased": data["purchased"] + self.without_estimate + self.delivery}


def numbers_of(estimate):
    return ProjectNumbers(estimate.project.customer, estimate.project)


# --- used at the site -----------------------------------------------------------------------------------------------

def add_usage(estimate, product_id, mode, request_id, quantity=None, platform=""):
    """A "used" mark (`estimate` is locked). "finished" = everything that is on the site; for a product that was not
    bought here the customer says how much it was. Returns None when there is nothing left to finish."""
    repeated = estimate.usages.filter(request_id=request_id).first()
    if repeated:
        return repeated
    row = numbers_of(estimate).row(estimate, product_id)
    if row is None:
        raise CustomApiException(error_code=ErrorCodes.NOT_FOUND, message="Product is not in the estimate")
    if mode == EstimateUsage.FINISHED and row.bought:
        quantity = row.on_site
        if not quantity:
            return None
    else:
        if quantity is None:
            raise invalid("quantity", "This field is required.")
        check_quantity(row.product, quantity)
    return EstimateUsage.objects.create(estimate=estimate, product=row.product, mode=mode, quantity=quantity,
                                        platform=platform, request_id=request_id)


def cancel_usage(customer, usage_id):
    usage = EstimateUsage.objects.filter(pk=usage_id, estimate__project__customer=customer).first()
    if not usage:
        raise CustomApiException(error_code=ErrorCodes.NOT_FOUND, message="Mark not found")
    open_estimate(customer, usage.estimate_id)
    if not usage.canceled_at:
        usage.canceled_at = timezone.now()
        usage.save(update_fields=["canceled_at", "updated_at"])
    return usage


# --- to the cart ----------------------------------------------------------------------------------------------------

@transaction.atomic
def to_cart(customer, estimate, product_ids=None):
    """Puts what is still needed into the customer's cart: all rows or `product_ids`. A product that is in the cart is
    raised to the needed quantity, never added on top, so a repeated request changes nothing."""
    rows = {row.product.pk: row for row in numbers_of(estimate).rows[estimate.pk]}
    added, skipped = [], [{"product_id": pk, "name": None, "reason": NOT_IN_ESTIMATE}
                          for pk in dict.fromkeys(product_ids or ()) if pk not in rows]
    wanted = [row for pk, row in rows.items() if not product_ids or pk in product_ids]
    cart = Cart.objects.filter(customer=customer).first() or Cart.objects.create(customer=customer)
    for row in wanted:
        reason = NOT_NEEDED if not row.need else row.unavailable_reason
        if reason:
            skipped.append({"product_id": row.product.pk, "name": row.product.name, "reason": reason})
            continue
        needed = math.ceil(row.need)  # the cart holds whole units only
        item, _ = CartItem.objects.select_for_update().get_or_create(
            cart=cart, product=row.product, defaults={"quantity": min(needed, row.product.quantity)})
        quantity = max(item.quantity, min(needed, row.product.quantity))
        if quantity != item.quantity or not item.is_checked:
            item.quantity, item.is_checked = quantity, True
            item.save()
        added.append({"product_id": row.product.pk, "name": row.product.name, "quantity": quantity,
                      "needed": row.need, "partial": quantity < needed})
    return {"added": added, "skipped": skipped}
