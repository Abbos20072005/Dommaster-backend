"""Store review test accounts (Google Play / App Store review).

The reviewer signs in with a phone number from env `REVIEW_PHONE_NUMBERS` and the static code `REVIEW_OTP_CODE`:
no SMS goes out for these numbers (Eskiz would charge it and nobody reads it), the OTP is always that code and
lives `REVIEW_OTP_LIFETIME_SECONDS` (a reviewer is slower than the 60 s of a real code). Both settings empty or the
code not 5 digits = off, every number works as usual.
"""
import logging

from django.conf import settings
from django.core.validators import ValidationError

from .utils import normalize_uz_phone

logger = logging.getLogger(__name__)


def review_code():
    """The static code as an int, None when the feature is off or the setting is broken."""
    code = settings.REVIEW_OTP_CODE
    if not code:
        return None
    if not (code.isdigit() and len(code) == 5 and code[0] != "0"):  # OTP.otp_code is an int, 5 digits like real ones
        logger.error("REVIEW_OTP_CODE must be 5 digits not starting with 0 - review login is off")
        return None
    return int(code)


def review_phones():
    phones = set()
    for raw in settings.REVIEW_PHONE_NUMBERS:
        try:
            phones.add(normalize_uz_phone(raw))
        except ValidationError:
            logger.error("REVIEW_PHONE_NUMBERS: %r is not 998XXXXXXXXX, skipped", raw)
    return phones


def is_review_phone(phone):
    return bool(phone) and review_code() is not None and phone in review_phones()
