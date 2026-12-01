from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.service.models import AssistantImageSearch


class Command(BaseCommand):
    help = ("Deletes the search-by-a-picture log rows (AssistantImageSearch) older than ASSISTANT_IMAGE_LOG_DAYS "
            "(180, PM 01.12). Celery beat runs it every night (apps.service.tasks.clean_image_search_log).")

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=settings.ASSISTANT_IMAGE_LOG_DAYS,
                            help="Keep the rows of the last N days (default %(default)s)")
        parser.add_argument("--dry-run", action="store_true", help="Only count the rows")

    def handle(self, *args, **options):
        old = AssistantImageSearch.objects.filter(created_at__lt=timezone.now() - timedelta(days=options["days"]))
        if options["dry_run"]:
            self.stdout.write(f"Would delete {old.count()} image search log rows")
            return
        deleted, _ = old.delete()
        self.stdout.write(f"Deleted {deleted} image search log rows")
