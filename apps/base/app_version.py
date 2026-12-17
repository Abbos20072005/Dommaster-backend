"""App update check: is the installed iOS / Android version too old (required) or just not the newest (optional).

A version is 1-4 numbers joined by dots ("1.4.2"), compared number by number: 1.10.0 is newer than 1.9.3,
"1.4" equals "1.4.0". What the app sends may carry a build / pre-release tail ("1.4.2+35"), it is ignored.
"""
import re

from django.core.validators import RegexValidator

NONE, OPTIONAL, REQUIRED = "none", "optional", "required"

VERSION = r"\d{1,9}(?:\.\d{1,9}){0,3}"
VERSION_VALIDATOR = RegexValidator(rf"^{VERSION}\Z", "Versiya formati: 1.4.2")
INSTALLED = re.compile(rf"^\s*v?({VERSION})(?![\d.])")


def parse(version):
    """"1.4.2+35" -> (1, 4, 2, 0); None when it is not a version."""
    match = INSTALLED.match(version or "")
    if not match:
        return None
    numbers = [int(number) for number in match.group(1).split(".")]
    return tuple(numbers + [0] * (4 - len(numbers)))


def update_state(installed, min_version, latest_version, store_url):
    """`installed` is a parsed version. Without a store link nothing is asked: the customer could not update and
    a required update would lock them out of the app."""
    if not store_url:
        return NONE
    if min_version and installed < parse(min_version):
        return REQUIRED
    if latest_version and installed < parse(latest_version):
        return OPTIONAL
    return NONE
