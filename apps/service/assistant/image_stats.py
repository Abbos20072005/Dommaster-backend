"""Daily statistics of the search by a picture for the admin panel (PM 01.12, BLD-589 / BLD-595), read from the
log `AssistantImageSearch` (one row per request, answers and errors; the picture itself is never stored, so this
is how the failures are looked into)."""
import math
from collections import defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal

from apps.service.models import AssistantImageSearch
from .image_search import ERROR_NAMES, LOW_QUALITY, NO_MATCH, NOT_PRODUCT, OK

ALL = "all"
CHANNELS = (ALL, "web", "app", "telegram")
STATUSES = (OK, NO_MATCH, NOT_PRODUCT, LOW_QUALITY)
ERRORS = (*dict.fromkeys(ERROR_NAMES.values()), "vision_invalid_json")
# requests the time is measured on: an answer, or a failure of the model (not the requests refused before it)
MODEL_ERRORS = {"model_error", "model_timeout", "vision_invalid_json"}


def percentile(values, share):
    """Nearest rank: the smallest value with at least `share` of the values at or below it; None when empty."""
    if not values:
        return None
    values = sorted(values)
    return values[max(math.ceil(share * len(values)), 1) - 1]


def _shares(counter, keys, total):
    return [{"key": key, "count": counter.get(key, 0),
             "percent": round(counter.get(key, 0) * 100 / total, 1) if total else 0.0} for key in keys]


def _row(day, rows):
    statuses, errors = defaultdict(int), defaultdict(int)
    latencies, cost = [], Decimal(0)
    for status, error, latency_ms, cost_usd in rows:
        if status:
            statuses[status] += 1
        else:
            errors[error or "model_error"] += 1
        if status or error in MODEL_ERRORS:
            latencies.append(latency_ms)
        cost += cost_usd
    requests = len(rows)
    return {
        "date": day,
        "requests": requests,
        "statuses": _shares(statuses, STATUSES, requests),
        "errors": _shares(errors, ERRORS, requests),
        "p50_ms": percentile(latencies, 0.5),
        "p95_ms": percentile(latencies, 0.95),
        "cost_usd": round(float(cost), 6),
    }


def report(date_from, date_to, channel=ALL):
    """Every day of the range (Tashkent date of the request, empty days too) + the total of the range."""
    rows = AssistantImageSearch.objects.filter(
        created_at__gte=datetime.combine(date_from, time.min),
        created_at__lt=datetime.combine(date_to + timedelta(days=1), time.min))
    if channel != ALL:
        rows = rows.filter(channel=channel)
    by_day = defaultdict(list)
    for created_at, *values in rows.values_list("created_at", "status", "error", "latency_ms", "cost_usd"):
        by_day[created_at.date()].append(values)
    days = [date_from + timedelta(days=offset) for offset in range((date_to - date_from).days + 1)]
    return {
        "date_from": date_from,
        "date_to": date_to,
        "channel": channel,
        "total": _row(None, [values for day in days for values in by_day[day]]),
        "days": [_row(day, by_day[day]) for day in days],
    }
