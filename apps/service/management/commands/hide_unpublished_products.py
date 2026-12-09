from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.service.models import Product
from apps.service.models.choices import PUBLISH_STATUS_PUBLISHED
from apps.service.product_filters import clear_category_filter_cache


class Command(BaseCommand):
    help = ("Switch off (is_active=False) the products that are active but not published - the rows written before "
            "Product.save() kept a not published product inactive (BLD-663: shown = published and active). "
            "Published products are not touched. Safe to run again.")

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Only list the products, save nothing.")

    def handle(self, *args, **options):
        products = Product.objects.filter(is_active=True).exclude(publish_status=PUBLISH_STATUS_PUBLISHED)
        rows = list(products.order_by("id").values_list("id", "publish_status", "product_code", "name_ru",
                                                        "product_item_category_id"))
        for pk, publish_status, product_code, name, _ in rows:
            self.stdout.write(f"  {pk} [{publish_status}] {product_code or '-'} {name!r}")

        if not options["dry_run"] and rows:
            with transaction.atomic():
                # update() skips save() and auto_now: updated_at is set by hand (the site's Last-Modified)
                Product.objects.filter(id__in=[row[0] for row in rows]).update(is_active=False,
                                                                               updated_at=timezone.now())
                clear_category_filter_cache(*{row[4] for row in rows if row[4]})

        self.stdout.write("")
        self.stdout.write(f"  products switched off: {len(rows)}")
        self.stdout.write(self.style.SUCCESS("DRY RUN finished, nothing saved" if options["dry_run"] else "Done"))
