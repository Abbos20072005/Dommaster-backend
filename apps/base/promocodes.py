"""Promocodes: finding a code and its conditions - one rule for `promocode/checker/` and `POST order/`.

A code belongs to one customer, or to everybody (`customer` is null). It takes a percent / a sum off the goods,
or makes the delivery free (`free_delivery`). Every refusal has an error code of its own and a text in the request
language, so a client can show `detail` as it is.
"""
from datetime import date
from decimal import Decimal

from django.db.models import Q
from django.utils.translation import get_language

from apps.authorization.models import Customer
from apps.base.audience import TASHKENT_LATITUDE, TASHKENT_LONGITUDE
from apps.base.models import Promocodes
from apps.service.models import Order
from exceptions.error_exception import CustomApiException
from exceptions.error_messages import ErrorCodes

TEXTS = {
    ErrorCodes.PROMOCODE_MIN_SUM: {
        "uz": "Promokod {sum} so'mdan boshlab ishlaydi",
        "ru": "Промокод действует при заказе от {sum} сум",
    },
    ErrorCodes.PROMOCODE_FIRST_ORDER_ONLY: {
        "uz": "Promokod faqat birinchi buyurtma uchun",
        "ru": "Промокод действует только на первый заказ",
    },
    ErrorCodes.PROMOCODE_TASHKENT_ONLY: {
        "uz": "Promokod faqat Toshkent shahri ichida yetkazib berishda ishlaydi",
        "ru": "Промокод действует только при доставке по городу Ташкенту",
    },
}


def refuse(code, **values):
    text = TEXTS[code]["uz" if get_language() == "uz" else "ru"]
    raise CustomApiException(error_code=code, message=text.format(**values))


def find(code, customer_id):
    """The customer's own code or a common one, whatever the letter case; None = no such code."""
    code = (code or "").strip()
    if not code:
        return None
    found = Promocodes.objects.filter(Q(customer_id=customer_id) | Q(customer__isnull=True), code__iexact=code)
    # codes differing only by case may exist from before: the one typed exactly wins
    return min(found, key=lambda promocode: (promocode.code != code, promocode.id), default=None)


def in_tashkent(address):
    return (TASHKENT_LATITUDE[0] <= address.latitude <= TASHKENT_LATITUDE[1]
            and TASHKENT_LONGITUDE[0] <= address.longitude <= TASHKENT_LONGITUDE[1])


def is_first_order(promocode, customer):
    """No paid order and no other order with this code; canceled orders don't count. Looked up by the phone:
    a deleted account comes back as a new customer with the same number."""
    return not Order.objects.filter(
        Order.paid_q() | Q(promocode=promocode), customer__phone_number=customer.phone_number,
    ).exclude(status=Order.CANCELED).exists()


def check(promocode, customer, goods_sum):
    """Conditions that don't depend on the address; raises the error of the first one that isn't met."""
    if promocode.expires_at < date.today():
        raise CustomApiException(error_code=ErrorCodes.PROMOCODE_EXPIRED)
    if promocode.min_order_sum and Decimal(str(goods_sum)) < promocode.min_order_sum:
        refuse(ErrorCodes.PROMOCODE_MIN_SUM, sum=f"{promocode.min_order_sum:,.0f}".replace(",", " "))
    if promocode.first_order_only and not is_first_order(promocode, customer):
        refuse(ErrorCodes.PROMOCODE_FIRST_ORDER_ONLY)


def check_address(promocode, address):
    """`address` = where the order goes, None = pickup."""
    if promocode.tashkent_only and (address is None or not in_tashkent(address)):
        refuse(ErrorCodes.PROMOCODE_TASHKENT_ONLY)


def check_order(promocode, customer, goods_sum, address):
    """At checkout, inside its transaction: the customer row is locked, so two orders sent at once can't both
    be the first one."""
    if promocode.first_order_only:
        Customer.objects.select_for_update().get(pk=customer.pk)
    check(promocode, customer, goods_sum)
    check_address(promocode, address)
