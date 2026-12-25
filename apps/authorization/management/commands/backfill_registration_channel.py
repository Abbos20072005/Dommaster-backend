"""Fills an empty `Customer.registration_channel` from what the client sent later.

`auth/phone/` / `otp/verify/` read only the body `platform` until 25.12 and the app sends only the `X-Platform`
header, so app customers were left without a channel. Source, first found wins:
  1. the first daily visit with a known platform (`CustomerVisit.platform` = the X-Platform header);
  2. the platform of the customer's push token (`FcmToken.platform`, sent by the app with the token; newest).
Neither = stays empty. Only empty channels are touched, so it is safe to run again."""
from django.core.management.base import BaseCommand

from apps.authorization.models import Customer, CustomerVisit, FcmToken
from utils import platform as platforms


class Command(BaseCommand):
    help = "Fill an empty Customer.registration_channel from the first visit's platform, else the push token's."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Only count, write nothing.")

    def handle(self, *args, dry_run=False, **options):
        empty = list(Customer.objects.filter(registration_channel__isnull=True).values_list("id", flat=True))
        found = {}
        for customer_id, platform in CustomerVisit.objects.filter(
                customer_id__in=empty, platform__in=platforms.PLATFORMS) \
                .order_by("customer_id", "day", "id").values_list("customer_id", "platform"):
            found.setdefault(customer_id, platform)
        by_visit = len(found)
        for customer_id, platform in FcmToken.objects.filter(
                customer_id__in=set(empty) - set(found), platform__in=(FcmToken.IOS, FcmToken.ANDROID)) \
                .order_by("customer_id", "-id").values_list("customer_id", "platform"):
            found.setdefault(customer_id, platform)

        counts = {}
        for platform in found.values():
            counts[platform] = counts.get(platform, 0) + 1
        self.stdout.write(f"empty: {len(empty)}, found: {len(found)} (visit {by_visit}, push token "
                          f"{len(found) - by_visit}), by platform: {counts or '-'}")
        if dry_run:
            self.stdout.write("dry run, nothing written")
            return
        updated = 0
        for platform in platforms.PLATFORMS:
            ids = [customer_id for customer_id, value in found.items() if value == platform]
            if ids:
                # registration_channel__isnull guards a channel set meanwhile by otp/verify
                updated += Customer.objects.filter(id__in=ids, registration_channel__isnull=True) \
                    .update(registration_channel=platform)
        self.stdout.write(self.style.SUCCESS(f"updated: {updated}"))
