from django.core.management.base import BaseCommand
from django.db.models import Exists, OuterRef

from apps.base.models import Chat, Messages


def empty_guest_chats():
    """Guest chats (no customer) without a single message — the ones `GET base/chat/` used to create for
    every call without the `chat_token` cookie. A guest chat is now created by its first message only."""
    return Chat.objects.filter(customer__isnull=True).filter(~Exists(Messages.objects.filter(chat=OuterRef("pk"))))


class Command(BaseCommand):
    help = ("Deletes the empty guest chats (no customer, no messages) that the old GET base/chat/ created for "
            "every call without the chat_token cookie. Customers' chats and guest chats with messages stay. "
            "A guest who still holds the cookie of a deleted chat gets [] and opens a new chat with the next "
            "message. Safe to run again.")

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Show the count, delete nothing")

    def handle(self, *args, **options):
        count = empty_guest_chats().count()
        self.stdout.write(f"Empty guest chats: {count}")
        if options["dry_run"] or not count:
            self.stdout.write("Dry run, nothing deleted" if options["dry_run"] else "Nothing to delete")
            return
        # the same query in the delete: a chat that got a message meanwhile is left alone
        deleted, _ = empty_guest_chats().delete()
        self.stdout.write(self.style.SUCCESS(f"Deleted: {deleted}"))
