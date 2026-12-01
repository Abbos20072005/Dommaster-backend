"""Celery tasks of the service app. The logic stays in the modules they call; the periodic ones are
scheduled in `CELERY_BEAT_SCHEDULE` (`config/settings.py`)."""
from celery import shared_task
from django.core.management import call_command

from utils.background import exclusive
from . import badges, catalog_export, content_import, filter_pages, funnel, merchant_feed, order_push, outbox, pickup


@shared_task
def deliver_order_event(event_pk):
    outbox.dispatch_event(event_pk)


@shared_task
def retry_order_events():
    return outbox.retry_due_events()


@shared_task
def push_order_status(order_id, customer_id, status):
    order_push.send_order_status_push(order_id, customer_id, status)


@shared_task
@exclusive(30 * 60)
def recalculate_badges():
    return badges.recalculate_auto_badges()


@shared_task
@exclusive(30 * 60)
def refresh_filter_pages():
    return filter_pages.refresh_counts()


@shared_task
@exclusive(6 * 60 * 60)
def import_characteristics():
    call_command("import_characteristics")


@shared_task
def clean_feed_log():
    call_command("clean_feed_log")


@shared_task
def clean_image_search_log():
    call_command("clean_image_search_log")


@shared_task
@exclusive(60 * 60)
def build_merchant_feeds():
    return merchant_feed.build_feeds()


@shared_task
@exclusive(30 * 60)
def build_catalog_export():
    return catalog_export.build_export()


@shared_task
@exclusive(10 * 60)
def expire_pickup_orders():
    return pickup.expire_overdue_pickups()


@shared_task
def validate_content_import(import_id):
    content_import.validate_import(import_id)


@shared_task
def apply_content_import(import_id):
    content_import.apply_import(import_id)


@shared_task
def record_product_events(event_type, product_ids, platform, customer_id, session_id):
    funnel.write_events(event_type, product_ids, platform, customer_id, session_id)


@shared_task
@exclusive(60 * 60)
def build_product_funnel():
    call_command("build_product_funnel")


@shared_task
def send_assistant_budget_alert(text):
    from apps.base.telegram import send_staff_alert

    send_staff_alert(text)
