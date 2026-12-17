import json

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.base.telegram import call_bot
from apps.integration.telegram_otp import TelegramOTPBot, TelegramBotError


class Command(BaseCommand):
    help = "Register the OTP bot webhook: set_telegram_otp_webhook https://api.example.uz"

    def add_arguments(self, parser):
        parser.add_argument("base_url", help="Public backend URL, e.g. https://api.dommaster.uz")
        parser.add_argument("--delete", action="store_true", help="Remove the webhook instead")
        parser.add_argument("--staff-bot", action="store_true",
                            help="Register TELEGRAM_BOT_TOKEN instead (support chat answers from the staff group); "
                                 "needed only when the OTP bot is a separate bot")

    def handle(self, *args, **options):
        if not settings.TELEGRAM_OTP_BOT_TOKEN:
            raise CommandError("TELEGRAM_OTP_BOT_TOKEN is not set")
        try:
            if options["delete"]:
                TelegramOTPBot.call("deleteWebhook", {})
                self.stdout.write(self.style.SUCCESS("Webhook deleted"))
                return
            if not settings.TELEGRAM_OTP_WEBHOOK_SECRET:
                raise CommandError("TELEGRAM_OTP_WEBHOOK_SECRET is not set")
            url = options["base_url"].rstrip("/") + "/api/v1/auth/telegram/webhook/"
            if options["staff_bot"]:
                if settings.TELEGRAM_BOT_TOKEN == settings.TELEGRAM_OTP_BOT_TOKEN:
                    raise CommandError("The staff bot is the OTP bot: run without --staff-bot, one webhook serves both")
                if call_bot("setWebhook", {
                    "url": url,
                    "secret_token": settings.TELEGRAM_OTP_WEBHOOK_SECRET,
                    "allowed_updates": json.dumps(["message"]),
                }, "staff bot webhook") is None:
                    raise CommandError("Telegram refused the webhook, see the log")
                self.stdout.write(self.style.SUCCESS(f"Staff bot webhook set: {url}"))
                return
            TelegramOTPBot.call("setWebhook", {
                "url": url,
                "secret_token": settings.TELEGRAM_OTP_WEBHOOK_SECRET,
                "allowed_updates": ["message", "my_chat_member"],
                "drop_pending_updates": True,
            })
        except TelegramBotError as e:
            raise CommandError(f"Telegram error: {e}")
        self.stdout.write(self.style.SUCCESS(f"Webhook set: {url}"))
