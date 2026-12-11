"""Fills the empty `News.slug_uz` / `slug_ru` (`<title>-<id>`, BLD-676).

Run once after migrate base 0037 (`manage.py backfill_news_slugs`): the migration adds the columns empty, a news
saved after it gets its slugs by itself. Safe to run again: only the empty slugs are filled.
"""
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db.models import Q

from apps.base.models import News


class Command(BaseCommand):
    help = "Generates the empty News slugs from the title: <title>-<id> (run once after migrate base 0037)"

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Only report what would change")

    def handle(self, *args, **options):
        empty = Q()
        for language in settings.MODELTRANSLATION_LANGUAGES:
            empty |= Q(**{f"slug_{language}__isnull": True}) | Q(**{f"slug_{language}": ""})
        filled = 0
        for news in News.objects.filter(empty).order_by("id"):
            for language in settings.MODELTRANSLATION_LANGUAGES:
                # "" in a unique column: treat it as empty
                if getattr(news, f"slug_{language}") == "":
                    setattr(news, f"slug_{language}", None)
            fields = news.fill_slugs()
            if not fields:
                continue
            filled += 1
            slugs = ", ".join(f"{field}={getattr(news, field)}" for field in fields)
            if options["dry_run"]:
                self.stdout.write(f"#{news.pk}: {slugs}")
            else:
                news.save(update_fields=fields)
        verb = "Would fill" if options["dry_run"] else "Filled"
        self.stdout.write(self.style.SUCCESS(f"{verb} the slugs of {filled} news"))
