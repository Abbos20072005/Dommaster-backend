"""Fills `Sale.name_ru` from the sale's old single `name` column.

Run once after migrate service 0136 (`manage.py backfill_sale_names`): registering the name for translation added
the empty `name_uz` / `name_ru` columns, and modeltranslation reads only those - until `name_ru` is filled, every
sale comes out without a name. `name_uz` stays empty on purpose: an empty uz name falls back to ru, the content
team writes the real uz ones.

Safe to run again: only the ru names that are still empty are touched.
"""
from django.core.management.base import BaseCommand
from django.db.models import F, Q

from apps.service.models import Sale


class Command(BaseCommand):
    help = "Copies the old Sale.name into name_ru (run once after migrate service 0136)"

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Only report what would change")

    def handle(self, *args, **options):
        # rewrite(False): otherwise modeltranslation turns `name` into `name_ru` in the query itself
        pending = Sale.objects.rewrite(False).filter(Q(name_ru__isnull=True) | Q(name_ru="")).exclude(name="")
        if options["dry_run"]:
            ids = list(pending.values_list("id", flat=True))
            self.stdout.write(f"Would fill name_ru of {len(ids)} sale(s): {ids[:50]}")
            return
        filled = pending.update(name_ru=F("name"))
        self.stdout.write(self.style.SUCCESS(f"name_ru filled for {filled} sale(s)"))
