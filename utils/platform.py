"""Client platforms: site / ios / android (= `choices.ORDER_CHANNEL`, kept here so `apps.base` / `apps.authorization`
needn't import the service models), "" = unknown.

The client says it: the `X-Platform` header on every request (or a `platform` body field where an endpoint has one).
Nothing is guessed — no header = unknown."""
SITE, IOS, ANDROID = "site", "ios", "android"
PLATFORMS = (SITE, IOS, ANDROID)
CHOICES = ((SITE, "Сайт"), (IOS, "iOS"), (ANDROID, "Android"))


def known(value):
    """A known platform (case and outer spaces ignored), anything else -> ""."""
    value = value.strip().lower() if isinstance(value, str) else ""
    return value if value in PLATFORMS else ""


def of_request(request, sent=""):
    """`sent` (a body field) when it is a known platform, else the `X-Platform` header, else ""."""
    return known(sent) or known(request.META.get("HTTP_X_PLATFORM"))
