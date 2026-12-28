from .models import ProductItemCategory, ProductSubCategory, ProductCategory, Product
from .models.choices import ORDER_PENDING, ORDER_CONFIRMED, ORDER_COLLECTING, ORDER_DELIVERING, ORDER_READY_FOR_PICKUP, \
    ORDER_COMPLETED, ORDER_CANCELED, ORDER_CHANNEL_SITE, ORDER_CHANNEL_IOS, ORDER_CHANNEL_ANDROID
from .attributes import DEFAULT_LANGUAGE, translated
from .merchant_feed import PRODUCT_PATH, SITE_URL, product_slug
import requests
import json
import logging
from html import escape
from io import BytesIO
from django.conf import settings
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

logger = logging.getLogger(__name__)


def _crumb(obj, level, language):
    # `slug` so the site can build the URL of every level from the breadcrumbs alone (SEO, BLD-243)
    return {"id": obj.id, "slug": translated(obj, "slug", language), "name": translated(obj, "name", language),
            "level": level}


def build_breadcrumbs(obj, language=DEFAULT_LANGUAGE):
    breadcrumbs = []

    if isinstance(obj, Product):
        breadcrumbs.insert(0, _crumb(obj, "product", language))
        obj = obj.product_item_category

    if isinstance(obj, ProductItemCategory):
        breadcrumbs.insert(0, _crumb(obj, "product_item_category", language))
        obj = obj.product_sub_category

    if isinstance(obj, ProductSubCategory):
        breadcrumbs.insert(0, _crumb(obj, "product_sub_category", language))
        obj = obj.product_category

    if isinstance(obj, ProductCategory):
        breadcrumbs.insert(0, _crumb(obj, "product_category", language))

    return breadcrumbs


TELEGRAM_CAPTION_LIMIT = 1024
COURIER_COMMENT_CAPTION_LIMIT = 200


def _format_price(value):
    return f"{float(value or 0):,.0f}".replace(",", " ")


ORDER_STATUS_RU = {
    ORDER_PENDING: "В ожидании",
    ORDER_CONFIRMED: "Подтверждён",
    ORDER_COLLECTING: "В процессе сборки",
    ORDER_DELIVERING: "В процессе доставки",
    ORDER_READY_FOR_PICKUP: "Готов к выдаче",
    ORDER_COMPLETED: "Выполнен",
    ORDER_CANCELED: "Отменен",
}
ORDER_STATUS_RU.update({str(code): name for code, name in ORDER_STATUS_RU.items()})
ORDER_STATUS_RU.update({
    "pending": "В ожидании",
    "confirmed": "Подтверждён",
    "collecting": "В процессе сборки",
    "delivering": "В процессе доставки",
    "completed": "Выполнен",
    "canceled": "Отменен",
    "cancelled": "Отменен",
})

PAYMENT_STATUS_RU = {
    0: "В ожидании",
    1: "Холд",
    2: "Оплачено",
    3: "Отменено",
    "0": "В ожидании",
    "1": "Холд",
    "2": "Оплачено",
    "3": "Отменено",
    "pending": "В ожидании",
    "hold": "Холд",
    "paid": "Оплачено",
    "cancelled": "Отменено",
    "canceled": "Отменено",
}

UNIT_RU = {
    "pcs": "шт.",
    "kg": "кг",
    "l": "л",
    "sm": "см",
    "m": "м",
    "g": "г",
    "pkg": "уп.",
    "set": "компл.",
}


# where the order was placed (`Order.channel`); null = admin panel / old app version / older order
ORDER_SOURCE_RU = {
    ORDER_CHANNEL_SITE: "Сайт",
    ORDER_CHANNEL_IOS: "Приложение (iOS)",
    ORDER_CHANNEL_ANDROID: "Приложение (Android)",
}
ORDER_SOURCE_UNKNOWN = "Не указан (админ-панель / старое приложение)"

# the shop takes only Atmos (card online) and payment on receipt; Click / Payme / Uzum are not used,
# so every other `payment_type` is the card: the app sends 0 before `hold/create/`, older versions 1
PAYMENT_ATMOS_RU = "Картой онлайн (Atmos)"
PAYMENT_ON_RECEIPT_RU = "При получении"
PAYMENT_ON_DELIVERY = 4


def payment_type_ru(order):
    if order.payment_kind == order.PAYMENT_KIND_ON_DELIVERY:
        return PAYMENT_ON_RECEIPT_RU
    return PAYMENT_ATMOS_RU


def _get_russian_order_status(status_val):
    if status_val is None:
        return "В ожидании"
    if isinstance(status_val, int) and status_val in ORDER_STATUS_RU:
        return ORDER_STATUS_RU[status_val]
    s = str(status_val).lower().strip()
    return ORDER_STATUS_RU.get(s, str(status_val))


def _get_russian_payment_status(status_val):
    if status_val is None:
        return "В ожидании"
    if isinstance(status_val, int) and status_val in PAYMENT_STATUS_RU:
        return PAYMENT_STATUS_RU[status_val]
    s = str(status_val).lower().strip()
    return PAYMENT_STATUS_RU.get(s, str(status_val))


def _get_russian_unit(unit_val):
    if not unit_val:
        return ""
    s = str(unit_val).lower().strip()
    return UNIT_RU.get(s, str(unit_val))


def build_order_caption(order_data):
    header = [
        f"<b>🛒 Новый заказ № {order_data['id']}</b>",
        f"🕒 Дата: {escape(order_data.get('created_at') or '—')}",
        f"📲 Источник: <b>{escape(order_data.get('source') or ORDER_SOURCE_UNKNOWN)}</b>",
    ]

    # Customer info
    customer_role = order_data.get("customer_role")
    role_badge = " <i>[👷 Прораб]</i>" if customer_role and str(customer_role).lower() == "prorab" else ""
    header.append(f"👤 Клиент: {escape(order_data['customer_name'] or '—')}{role_badge}")
    header.append(f"📞 Телефон: {escape(order_data['customer_phone'] or '—')}")

    # Delivery info
    if order_data.get("delivery_type") == "Самовывоз":
        branch = escape(order_data.get("pickup_branch") or "—")
        header.append(f"🏬 Самовывоз: <b>{branch}</b>")
        if order_data.get("pickup_address"):
            header.append(f"📍 {escape(order_data['pickup_address'])}")
    else:
        addr = escape(order_data.get("delivery_address") or "—")
        header.append(f"🚚 Доставка: <b>{addr}</b>")
        if order_data.get("map_url"):
            header.append(f"🗺 Локация: <a href=\"{order_data['map_url']}\">Открыть на карте</a>")
        comment = order_data.get("courier_comment")
        if comment:
            # the header is not shortened by the items loop below, keep it within the caption limit
            if len(comment) > COURIER_COMMENT_CAPTION_LIMIT:
                comment = comment[:COURIER_COMMENT_CAPTION_LIMIT].rstrip() + "…"
            header.append(f"💬 Курьеру: {escape(comment)}")

    # Payment & Order Status info
    payment_type = order_data.get("payment_type") or "—"
    payment_method = f" ({order_data['payment_method']})" if order_data.get("payment_method") else ""
    payment_status = _get_russian_payment_status(order_data.get("payment_status"))
    order_status = _get_russian_order_status(order_data.get("order_status"))
    header.append(f"💳 Оплата: {escape(payment_type)}{escape(payment_method)} — <b>{escape(payment_status)}</b>")
    header.append(f"📋 Статус: <b>{escape(order_status)}</b>")

    # Total weight (if > 0)
    total_weight = order_data.get("total_weight", 0)
    if total_weight > 0:
        header.append(f"⚖️ Общий вес: <b>{total_weight:,.2f} кг</b>".replace(",", " "))

    # Promocode & Discount
    if order_data.get("promocode"):
        effect = ("бесплатная доставка" if order_data.get("promocode_free_delivery")
                  else f"Скидка: {_format_price(order_data['saved_price'])} сум")
        header.append(f"🏷 Промокод: <code>{escape(order_data['promocode'])}</code> ({effect})")

    # Total Price
    header.append(f"💰 Итого к оплате: <b>{_format_price(order_data['total_price'])} сум</b>")
    header.append("\n📦 <b>Товары:</b>")

    caption = "\n".join(header)

    items = order_data["items"]
    for index, item in enumerate(items):
        unit_str = f" {item.get('unit')}" if item.get('unit') else ""
        line = f"\n • {escape(item['name'])} — {item['quantity']}{unit_str}"
        rest = len(items) - index - 1
        tail = f"\n… и ещё {rest} (см. Excel)" if rest else ""
        if len(caption) + len(line) + len(tail) > TELEGRAM_CAPTION_LIMIT:
            caption += f"\n… и ещё {len(items) - index} (см. Excel)"
            break
        caption += line

    return caption


def _style_range(ws, cell_range, font=None, fill=None, border=None, alignment=None):
    """Apply styles to all cells in a range or merged range."""
    for row in ws[cell_range]:
        for cell in row:
            if font is not None:
                cell.font = font
            if fill is not None:
                cell.fill = fill
            if border is not None:
                cell.border = border
            if alignment is not None:
                cell.alignment = alignment


def build_order_excel(order_data):
    wb = Workbook()
    ws = wb.active
    ws.title = f"Заказ {order_data['id']}"
    ws.views.sheetView[0].showGridLines = True

    # Color Palette (Corporate Modern)
    NAVY_PRIMARY = "1E3A8A"      # Main Brand Navy
    NAVY_DARK = "0F2766"         # Subheader Dark Navy
    CARD_HEADER_BG = "F1F5F9"    # Light Gray for Card Labels
    CARD_VALUE_BG = "FFFFFF"     # Clean White for Values
    ZEBRA_BG = "F8FAFC"          # Table Alternating Row
    TOTAL_BG = "EFF6FF"          # Soft Blue for Grand Total
    BORDER_COLOR = "CBD5E1"      # Subtle Gray Border
    TEXT_DARK = "0F172A"         # Slate 900
    TEXT_MUTED = "475569"        # Slate 600
    TEXT_BLUE = "2563EB"         # Link Blue
    SUCCESS_GREEN = "16A34A"     # Green for Discount

    # Fonts
    font_title = Font(name="Calibri", size=15, bold=True, color="FFFFFF")
    font_subtitle = Font(name="Calibri", size=10, color="E2E8F0")
    font_card_lbl = Font(name="Calibri", size=10, bold=True, color=TEXT_MUTED)
    font_card_val = Font(name="Calibri", size=10, color=TEXT_DARK)
    font_card_val_bold = Font(name="Calibri", size=10, bold=True, color=TEXT_DARK)
    font_link = Font(name="Calibri", size=10, bold=True, color=TEXT_BLUE, underline="single")
    font_th = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    font_td = Font(name="Calibri", size=10, color=TEXT_DARK)
    font_td_bold = Font(name="Calibri", size=10, bold=True, color=TEXT_DARK)
    font_total_lbl = Font(name="Calibri", size=10, bold=True, color=TEXT_MUTED)
    font_total_val = Font(name="Calibri", size=11, bold=True, color=TEXT_DARK)
    font_grand_lbl = Font(name="Calibri", size=12, bold=True, color=NAVY_PRIMARY)
    font_grand_val = Font(name="Calibri", size=13, bold=True, color=NAVY_PRIMARY)
    font_discount = Font(name="Calibri", size=10, bold=True, color=SUCCESS_GREEN)

    # Fills
    fill_primary = PatternFill("solid", fgColor=NAVY_PRIMARY)
    fill_dark = PatternFill("solid", fgColor=NAVY_DARK)
    fill_card_lbl = PatternFill("solid", fgColor=CARD_HEADER_BG)
    fill_card_val = PatternFill("solid", fgColor=CARD_VALUE_BG)
    fill_zebra = PatternFill("solid", fgColor=ZEBRA_BG)
    fill_white = PatternFill("solid", fgColor="FFFFFF")
    fill_grand = PatternFill("solid", fgColor=TOTAL_BG)

    # Borders
    border_thin = Side(style="thin", color=BORDER_COLOR)
    border_cell = Border(left=border_thin, right=border_thin, top=border_thin, bottom=border_thin)
    border_double = Side(style="double", color=NAVY_PRIMARY)
    border_grand = Border(left=border_thin, right=border_thin, top=border_thin, bottom=border_double)

    # Set Column Widths first
    column_specs = [
        ("A", 6),   # №
        ("B", 15),  # Код 1С
        ("C", 14),  # Артикул
        ("D", 17),  # Штрихкод
        ("E", 15),  # Бренд
        ("F", 46),  # Наименование
        ("G", 18),  # Ссылка на сайте
        ("H", 8),   # Ед.
        ("I", 10),  # Кол-во
        ("J", 13),  # Вес ед., кг
        ("K", 14),  # Общ. вес, кг
        ("L", 16),  # Цена, сум
        ("M", 18),  # Сумма, сум
    ]
    for col_letter, width in column_specs:
        ws.column_dimensions[col_letter].width = width

    # 1. Header Banner (Rows 1 & 2)
    ws.row_dimensions[1].height = 32
    ws.merge_cells("A1:M1")
    ws["A1"] = f"   BUILDEX  |  ЗАКАЗ № {order_data['id']}"
    _style_range(ws, "A1:M1", font=font_title, fill=fill_primary, alignment=Alignment(vertical="center", horizontal="left"))

    order_status_ru = _get_russian_order_status(order_data.get("order_status"))
    payment_status_ru = _get_russian_payment_status(order_data.get("payment_status"))
    pay_display = order_data.get("payment_type") or "—"
    if order_data.get("payment_method"):
        pay_display += f" ({order_data['payment_method']})"

    ws.row_dimensions[2].height = 20
    ws.merge_cells("A2:M2")
    source = order_data.get("source") or ORDER_SOURCE_UNKNOWN
    ws["A2"] = (f"   Дата: {order_data['created_at'] or '—'}   |   Источник: {source}   |   "
                f"Статус заказа: {order_status_ru}   |   Оплата: {pay_display} ({payment_status_ru})")
    _style_range(ws, "A2:M2", font=font_subtitle, fill=fill_dark, alignment=Alignment(vertical="center", horizontal="left"))

    ws.row_dimensions[3].height = 10

    # 2. Info Cards (Rows 4-8)
    role_str = " (Прораб)" if str(order_data.get("customer_role", "")).lower() == "prorab" else ""
    weight_str = f"{order_data.get('total_weight', 0):,.2f} кг".replace(",", " ") if order_data.get("total_weight") else "—"

    left_fields = [
        ("Клиент", f"{order_data['customer_name'] or '—'}{role_str}", True, None),
        ("Телефон", order_data["customer_phone"] or "—", False, None),
        ("Тип доставки", order_data["delivery_type"] or "—", False, None),
        ("Адрес", order_data["delivery_address"] or "—", False, None),
        ("Локация", "🗺 Открыть на карте (Google Maps)" if order_data.get("map_url") else "—", False, order_data.get("map_url")),
    ]

    right_fields = [
        ("Оплата", pay_display, False),
        ("Статус оплаты", payment_status_ru, True),
        ("Статус заказа", order_status_ru, True),
        ("Промокод", order_data["promocode"] or "—", False),
        ("Общий вес", weight_str, True),
    ]


    for idx, ((lbl_l, val_l, bold_l, link_l), (lbl_r, val_r, bold_r)) in enumerate(zip(left_fields, right_fields), start=4):
        ws.row_dimensions[idx].height = 22

        # Left Label (Merged A:B, width 21)
        range_lbl_l = f"A{idx}:B{idx}"
        ws.merge_cells(range_lbl_l)
        ws[f"A{idx}"] = lbl_l
        _style_range(ws, range_lbl_l, font=font_card_lbl, fill=fill_card_lbl, border=border_cell,
                     alignment=Alignment(vertical="center", horizontal="right"))

        # Left Value (Merged C:G)
        range_val_l = f"C{idx}:G{idx}"
        ws.merge_cells(range_val_l)
        ws[f"C{idx}"] = val_l
        if link_l:
            ws[f"C{idx}"].hyperlink = link_l
            _style_range(ws, range_val_l, font=font_link, fill=fill_card_val, border=border_cell,
                         alignment=Alignment(vertical="center", horizontal="left", indent=1))
        else:
            f_val = font_card_val_bold if bold_l else font_card_val
            _style_range(ws, range_val_l, font=f_val, fill=fill_card_val, border=border_cell,
                         alignment=Alignment(vertical="center", horizontal="left", indent=1))

        # Right Label (Merged H:I)
        range_lbl_r = f"H{idx}:I{idx}"
        ws.merge_cells(range_lbl_r)
        ws[f"H{idx}"] = lbl_r
        _style_range(ws, range_lbl_r, font=font_card_lbl, fill=fill_card_lbl, border=border_cell,
                     alignment=Alignment(vertical="center", horizontal="right"))

        # Right Value (Merged J:M)
        range_val_r = f"J{idx}:M{idx}"
        ws.merge_cells(range_val_r)
        ws[f"J{idx}"] = val_r
        f_val_r = font_card_val_bold if bold_r else font_card_val
        _style_range(ws, range_val_r, font=f_val_r, fill=fill_card_val, border=border_cell,
                     alignment=Alignment(vertical="center", horizontal="left", indent=1))

    ws.row_dimensions[9].height = 12

    # 3. Products Table Header (Row 10)
    headers = [
        "№", "Код 1С", "Артикул", "Штрихкод", "Бренд",
        "Наименование товара", "Ссылка на сайте", "Ед.", "Кол-во",
        "Вес ед. (кг)", "Общ. вес (кг)", "Цена (сум)", "Сумма (сум)"
    ]
    ws.row_dimensions[10].height = 26
    for col_idx, h_text in enumerate(headers, start=1):
        cell = ws.cell(row=10, column=col_idx)
        cell.value = h_text
        cell.font = font_th
        cell.fill = fill_primary
        cell.border = border_cell
        cell.alignment = Alignment(vertical="center", horizontal="center", wrap_text=True)

    # 4. Products Rows (Rows 11+); the product's site page goes right after its name (BLD-515)
    LINK_COLUMN = 7
    curr_row = 11
    for item_idx, item in enumerate(order_data["items"], start=1):
        ws.row_dimensions[curr_row].height = 22
        row_fill = fill_zebra if item_idx % 2 == 1 else fill_white

        row_data = [
            (item_idx, "center", None, font_td),
            (item["product_code"], "center", None, font_td),
            (item["articul_code"], "center", None, font_td),
            (item.get("barcode", "—"), "center", None, font_td),
            (item.get("brand", "—"), "center", None, font_td),
            (item["name"], "left", None, font_td),
            ("Открыть на сайте" if item.get("url") else "—", "center", None, font_link if item.get("url") else font_td),
            (item["unit"], "center", None, font_td),
            (item["quantity"], "center", None, font_td_bold),
            (item.get("unit_weight") or 0.0, "right", "#,##0.00", font_td),
            (item.get("total_weight") or 0.0, "right", "#,##0.00", font_td),
            (item["price"], "right", "#,##0", font_td),
            (item["price"] * item["quantity"], "right", "#,##0", font_td_bold),
        ]

        for col_idx, (val, align, num_fmt, f) in enumerate(row_data, start=1):
            cell = ws.cell(row=curr_row, column=col_idx)
            cell.value = val
            if col_idx == LINK_COLUMN and item.get("url"):
                cell.hyperlink = item["url"]
            cell.font = f
            cell.fill = row_fill
            cell.border = border_cell
            indent_val = 1 if align == "left" else 0
            cell.alignment = Alignment(vertical="center", horizontal=align, indent=indent_val)
            if num_fmt:
                cell.number_format = num_fmt

        curr_row += 1

    # Row space
    ws.row_dimensions[curr_row].height = 8
    curr_row += 1

    # 5. Totals Block
    totals = [
        ("Стоимость товаров:", order_data["products_total_price"], font_total_lbl, font_total_val, fill_white, False),
        ("Стоимость доставки:", order_data["delivery_price"], font_total_lbl, font_total_val, fill_white, False),
    ]

    if order_data.get("saved_price"):
        totals.append(("Скидка / Промокод:", -float(order_data["saved_price"]), font_discount, font_discount, fill_white, False))

    totals.append(("ИТОГО К ОПЛАТЕ:", order_data["total_price"], font_grand_lbl, font_grand_val, fill_grand, True))

    for label, val, f_lbl, f_val, r_fill, is_grand in totals:
        ws.row_dimensions[curr_row].height = 26 if is_grand else 21

        # Label (merged I:K)
        range_lbl = f"I{curr_row}:K{curr_row}"
        ws.merge_cells(range_lbl)
        ws[f"I{curr_row}"] = label
        b_style = border_grand if is_grand else border_cell
        _style_range(ws, range_lbl, font=f_lbl, fill=r_fill, border=b_style,
                     alignment=Alignment(vertical="center", horizontal="right"))

        # Value (merged L:M)
        range_val = f"L{curr_row}:M{curr_row}"
        ws.merge_cells(range_val)
        ws[f"L{curr_row}"] = float(val or 0)
        _style_range(ws, range_val, font=f_val, fill=r_fill, border=b_style,
                     alignment=Alignment(vertical="center", horizontal="right", indent=1))
        ws[f"L{curr_row}"].number_format = '#,##0" сум"'

        curr_row += 1

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# Order notifications (delivered from the outbox, see apps/service/outbox.py)
# ---------------------------------------------------------------------------

class TelegramSendError(Exception):
    pass


def build_order_data(order):
    """Snapshot of an order for Telegram (caption/Excel)."""
    customer = order.customer
    customer_name = order.receiver_name or (customer.full_name if customer else None)
    customer_phone = order.receiver_phone or (customer.phone_number if customer else None)
    customer_role = customer.role if customer else None

    address = order.order_location
    delivery_address = None
    map_url = None
    if address:
        # the details are the order's own copy, not the address's current ones
        details = [f"{label} {value}" for label, value in (
            ("кв./офис", order.apartment), ("подъезд", order.entrance),
            ("этаж", order.floor), ("домофон", order.intercom),
        ) if value]
        parts = [p for p in (address.name, address.location_name, *details) if p]
        delivery_address = ", ".join(parts) if parts else None
        if address.latitude and address.longitude:
            map_url = f"https://maps.google.com/?q={address.latitude},{address.longitude}"

    store = order.pickup_store_snapshot or None
    pickup_name = pickup_address = None
    if store:
        pickup_name = store.get("name_ru") or None
        pickup_address = ", ".join(part for part in (
            store.get("address_ru") or store.get("address"),
            f"ориентир: {store['landmark_ru']}" if store.get("landmark_ru") else None,
            store.get("phone"),
        ) if part) or None
        delivery_address = f"Магазин «{pickup_name}»: {pickup_address or '—'}"
        if store.get("latitude") and store.get("longitude"):
            map_url = f"https://maps.google.com/?q={store['latitude']},{store['longitude']}"
    elif order.pickup_branch:
        pickup_name = order.pickup_branch.name

    order_items = order.order_items.select_related('product', 'product__brand').all()
    items_info = []
    total_order_weight = 0.0
    for item in order_items:
        prod = item.product
        unit_weight = float(prod.weight) if prod.weight else 0.0
        line_weight = round(unit_weight * item.quantity, 3)
        total_order_weight += line_weight
        items_info.append({
            'name': prod.name,
            'quantity': item.quantity,
            'product_code': prod.product_code or "—",
            'articul_code': prod.articul_code or "—",
            'barcode': prod.barcode or "—",
            'brand': prod.brand.name if prod.brand else "—",
            'unit': _get_russian_unit(prod.unit or prod.get_unit_display()),
            'unit_weight': unit_weight,
            'total_weight': line_weight,
            'price': prod.discount_price if prod.discount_price is not None else prod.price,
            # the page link of the merchant feeds: /product/<slug_ru>, answers 200 without a redirect
            'url': SITE_URL + PRODUCT_PATH.format(slug=product_slug(prod)),
        })
    total_order_weight = round(total_order_weight, 3)

    order_data = {
        'id': order.id,
        'created_at': order.created_at.strftime("%d.%m.%Y %H:%M") if order.created_at else None,
        'source': ORDER_SOURCE_RU.get(order.channel),
        'customer_name': customer_name,
        'customer_phone': customer_phone,
        'customer_role': customer_role,
        'delivery_address': delivery_address,
        'map_url': map_url,
        'courier_comment': order.courier_comment or None,
        'delivery_type': "Самовывоз" if order.delivery_type == 1 else "Доставка",
        'pickup_branch': pickup_name,
        'pickup_address': pickup_address,
        'payment_type': payment_type_ru(order),
        'payment_method': order.get_payment_method_display()
        if order.payment_method and order.payment_type == PAYMENT_ON_DELIVERY else None,
        'payment_status': _get_russian_payment_status(order.payment_status),
        'order_status': _get_russian_order_status(order.status),
        'promocode': order.promocode.code if order.promocode else None,
        'promocode_free_delivery': bool(order.promocode and order.promocode.free_delivery),
        'products_total_price': order.products_total_price,
        'delivery_price': float(order.delivery_price or 0),
        'saved_price': order.saved_price,
        'total_price': order.total_price,
        'total_weight': total_order_weight,
        'items': items_info,
    }
    return order_data


def _status_lines(order, payload):
    order_status = payload.get("status", order.status)
    payment_status = payload.get("payment_status", order.payment_status)
    return [
        f"📋 Статус: <b>{escape(_get_russian_order_status(order_status))}</b>",
        f"💳 Оплата: <b>{escape(_get_russian_payment_status(payment_status))}</b>",
    ]


def build_canceled_text(order, payload):
    lines = [f"<b>❌ Заказ № {order.id} отменён</b>", *_status_lines(order, payload)]
    if payload.get("reason"):
        lines.append(f"📝 Причина: {escape(str(payload['reason']))}")
    return "\n".join(lines)


def build_refunded_text(order, payload):
    lines = [f"<b>↩️ Возврат средств по заказу № {order.id}</b>", *_status_lines(order, payload)]
    if payload.get("provider"):
        lines.append(f"🏦 Платёжная система: {escape(str(payload['provider']))}")
    if payload.get("transaction_id"):
        lines.append(f"🧾 Транзакция: <code>{escape(str(payload['transaction_id']))}</code>")
    lines.append(f"💰 Сумма возврата: <b>{_format_price(payload.get('amount', order.total_price))} сум</b>")
    return "\n".join(lines)


def build_sync_failed_text(order, payload):
    lines = [f"<b>⚠️ Заказ № {order.id} не передан в 1С</b>", *_status_lines(order, payload)]
    if payload.get("attempts"):
        lines.append(f"🔁 Попыток: {payload['attempts']}")
    if payload.get("error"):
        lines.append(f"🐞 Ошибка: <code>{escape(str(payload['error'])[:500])}</code>")
    return "\n".join(lines)


def build_pickup_expired_text(order, payload):
    store = order.pickup_store_snapshot or {}
    lines = [f"<b>⏰ Заказ № {order.id} не забрали вовремя</b>", *_status_lines(order, payload)]
    if store.get("name_ru"):
        lines.append(f"🏬 Магазин: <b>{escape(store['name_ru'])}</b>")
    if order.pickup_deadline:
        lines.append(f"📅 Срок хранения: до {order.pickup_deadline.strftime('%d.%m.%Y %H:%M')}")
    return "\n".join(lines)


def telegram_call(method, data, files=None):
    if not settings.TELEGRAM_BOT_TOKEN or not settings.TELEGRAM_CHANNEL_ID:
        raise TelegramSendError("TELEGRAM_BOT_TOKEN / TELEGRAM_CHANNEL_ID not configured")
    data = {**data, "chat_id": settings.TELEGRAM_CHANNEL_ID, "parse_mode": "HTML"}
    if getattr(settings, "TELEGRAM_TOPIC_ID", None):
        data["message_thread_id"] = settings.TELEGRAM_TOPIC_ID
    try:
        response = requests.post(
            f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/{method}",
            data=data, files=files, timeout=20,
        )
        body = response.json()
    except (requests.RequestException, ValueError) as e:
        raise TelegramSendError(f"{method}: {type(e).__name__}") from e
    if not body.get("ok"):
        raise TelegramSendError(
            f"{method}: status={response.status_code} error_code={body.get('error_code')} "
            f"description={body.get('description')}"
        )


def send_order_document(order_data):
    data = {"caption": build_order_caption(order_data)}
    if order_data.get("map_url"):
        data["reply_markup"] = json.dumps({
            "inline_keyboard": [
                [{"text": "🗺 Открыть на карте", "url": order_data["map_url"]}]
            ]
        })
    files = {
        "document": (
            f"order_{order_data['id']}.xlsx",
            build_order_excel(order_data),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    }
    telegram_call("sendDocument", data, files=files)


def send_order_event_to_telegram(event_type, order, payload=None):
    """Deliver one order event to the orders Telegram group. Raises TelegramSendError on failure."""
    from .models.choices import (
        ORDER_EVENT_CREATED, ORDER_EVENT_CANCELED, ORDER_EVENT_REFUNDED, ORDER_EVENT_SYNC_FAILED,
        ORDER_EVENT_PICKUP_EXPIRED,
    )

    # only a new order goes with the full caption + Excel; the rest are short status updates
    if event_type == ORDER_EVENT_CREATED:
        send_order_document(build_order_data(order))
        return

    text_builders = {
        ORDER_EVENT_CANCELED: build_canceled_text,
        ORDER_EVENT_REFUNDED: build_refunded_text,
        ORDER_EVENT_SYNC_FAILED: build_sync_failed_text,
        ORDER_EVENT_PICKUP_EXPIRED: build_pickup_expired_text,
    }
    if event_type not in text_builders:
        raise TelegramSendError(f"unknown event type: {event_type}")
    telegram_call("sendMessage", {"text": text_builders[event_type](order, payload or {})})
