from datetime import date
from decimal import Decimal

from django.core.management.base import BaseCommand

from apps.base.models import Promocodes

CODE = "BEPUL"
# the campaign sent to the customers on 28.12.2026: the first order from 500 000, Tashkent, until 31 January
VALUES = {
    "customer": None,
    "name_uz": "Birinchi yetkazib berish bepul",
    "name_ru": "Первая доставка бесплатно",
    "discount_precent": None,
    "discount_price": None,
    "free_delivery": True,
    "min_order_sum": Decimal("500000.00"),
    "first_order_only": True,
    "tashkent_only": True,
    "expires_at": date(2027, 1, 31),
}


class Command(BaseCommand):
    help = "Create (or bring back to the campaign's rules) the common free delivery code BEPUL. Safe to re-run."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        promocode = Promocodes.objects.filter(code__iexact=CODE).first() or Promocodes(code=CODE)
        changed = [field for field, value in VALUES.items() if getattr(promocode, field) != value]
        if promocode.pk and not changed:
            self.stdout.write(f"{promocode.code} #{promocode.pk}: nothing to change")
            return
        for field in changed:
            self.stdout.write(f"  {field}: {getattr(promocode, field)!r} -> {VALUES[field]!r}")
            setattr(promocode, field, VALUES[field])
        if options["dry_run"]:
            self.stdout.write("DRY RUN: nothing saved")
            return
        promocode.save()
        self.stdout.write(self.style.SUCCESS(f"{promocode.code} #{promocode.pk} saved"))
