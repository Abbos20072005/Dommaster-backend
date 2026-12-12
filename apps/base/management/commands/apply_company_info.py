from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.base.models import BaseInformation

# format B «only online + delivery», CEO 11.12.2026 (BLD-699); coordinates are not known yet - not set
VALUES = {
    "legal_name_ru": "ООО «ENERGOSNAB»",
    "legal_name_uz": "Energosnab MChJ",
    "address_ru": "ул. Арнасой, 10А, Чиланзарский район",
    "address_uz": "Arnasoy ko'chasi, 10A, Chilonzor tumani",
    "working_hours_ru": "Ежедневно 09:00–18:00",
    "working_hours_uz": "Har kuni 09:00–18:00",
    "phone_number": "+998 77 240 09 09",
    "email": "buildexuz@gmail.com",
    "free_delivery_from": Decimal("5000000.00"),
    "pickup_enabled": False,
}


class Command(BaseCommand):
    help = "Write the company contacts and checkout settings approved by the CEO on 11.12 (BLD-699). Safe to re-run."

    def add_arguments(self, parser):
        parser.add_argument("--inn", default=None, help="INN (digits); not changed when not given")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        values = dict(VALUES)
        if options["inn"] is not None:
            if not options["inn"].isdigit():
                self.stderr.write("--inn: digits only")
                return
            values["inn"] = options["inn"]

        with transaction.atomic():
            info = BaseInformation.load()
            changed = []
            for field, value in values.items():
                old = getattr(info, field)
                if old != value:
                    self.stdout.write(f"  {field}: {old!r} -> {value!r}")
                    setattr(info, field, value)
                    changed.append(field)
            if not changed:
                self.stdout.write("nothing to change")
                return
            if options["dry_run"]:
                transaction.set_rollback(True)
                self.stdout.write(f"DRY RUN: {len(changed)} field(s) would change, nothing saved")
                return
            info.save()
        self.stdout.write(self.style.SUCCESS(f"{len(changed)} field(s) saved (BaseInformation #{info.pk})"))
