from datetime import datetime

from django.core.management.base import BaseCommand, CommandError
from django.db.migrations.recorder import MigrationRecorder

from apps.base.models import Messages

READ_STATE_MIGRATION = ("base", "0039_messages_is_read")


class Command(BaseCommand):
    help = ("Marks the chat messages written before the read state existed (migration base 0039) as read, so the "
            "old chats don't all show up unread. read_at stays empty (= read, time unknown). Safe to run again.")

    def add_arguments(self, parser):
        parser.add_argument("--before", help="'YYYY-MM-DD HH:MM:SS' (default: when migration base 0039 was applied)")
        parser.add_argument("--dry-run", action="store_true", help="Show the count, write nothing")

    def handle(self, *args, **options):
        if options["before"]:
            try:
                before = datetime.fromisoformat(options["before"])
            except ValueError:
                raise CommandError("--before: expected 'YYYY-MM-DD HH:MM:SS'")
        else:
            row = MigrationRecorder.Migration.objects.filter(
                app=READ_STATE_MIGRATION[0], name=READ_STATE_MIGRATION[1]).first()
            if row is None:
                raise CommandError("Migration base 0039 is not applied")
            before = row.applied
        messages = Messages.objects.filter(is_read=False, created_at__lt=before)
        count = messages.count()
        self.stdout.write(f"Unread messages written before {before:%Y-%m-%d %H:%M:%S}: {count}")
        if options["dry_run"] or not count:
            self.stdout.write("Dry run, nothing written" if options["dry_run"] else "Nothing to mark")
            return
        self.stdout.write(self.style.SUCCESS(f"Marked read: {messages.update(is_read=True)}"))
