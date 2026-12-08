"""Daily statistics of the chat assistant for the admin panel (BLD-654), read from the message log
`AssistantMessage` (one answer row per question; the same layout as `image_stats`). Questions the limits or the
switch refused never reach the log, so they are not counted."""
import re
from collections import Counter, defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal

from apps.service.models import AssistantMessage
from . import pii
from .image_stats import _shares, percentile

ALL = "all"
CHANNELS = (ALL, "site", "app", "unknown")
CHANNEL_PLATFORMS = {"site": ("site",), "app": ("ios", "android"), "unknown": ("",)}
# an answer: shown product cards / looked in the catalog and showed nothing / answered without a catalog search
PRODUCTS, NO_PRODUCTS, OTHER = "products", "no_products", "other"
STATUSES = (PRODUCTS, NO_PRODUCTS, OTHER)
# no answer: Gemini timed out / failed, or the answer row was never filled (the process stopped)
MODEL_TIMEOUT, MODEL_ERROR, NO_ANSWER = "model_timeout", "model_error", "no_answer"
ERRORS = (MODEL_TIMEOUT, MODEL_ERROR, NO_ANSWER)
UNANSWERED = {NO_PRODUCTS, *ERRORS}
TIMEOUT_WORDS = ("timeout", "timed out", "deadline", "504")
TOP = 20
TEXT_LENGTH = 200


def outcome(answer):
    """The status or error name of one answer row."""
    text, product_ids, tool_calls, error = answer
    if error:
        return MODEL_TIMEOUT if any(word in error.lower() for word in TIMEOUT_WORDS) else MODEL_ERROR
    if not text:
        return NO_ANSWER
    if product_ids:
        return PRODUCTS
    if any(call.get("name") == "search_products" for call in tool_calls or []):
        return NO_PRODUCTS
    return OTHER


def question_key(text):
    """The question as it is grouped in the top lists: personal data masked (again — rows saved before the PII
    filter), lower case, one space, no end punctuation."""
    text = pii.mask(re.sub(r"\s+", " ", (text or "").lower()))[0]
    return text.strip(" ?!.,;:")[:TEXT_LENGTH]


def _row(day, answers):
    statuses, errors = Counter(), Counter()
    latencies, cost, operator = [], Decimal(0), 0
    for name, latency_ms, cost_usd, show_operator in answers:
        (statuses if name in STATUSES else errors)[name] += 1
        if name != NO_ANSWER:
            latencies.append(latency_ms)
        cost += cost_usd
        operator += show_operator
    requests = len(answers)
    return {
        "date": day,
        "requests": requests,
        "statuses": _shares(statuses, STATUSES, requests),
        "errors": _shares(errors, ERRORS, requests),
        "operator": {"count": operator, "percent": round(operator * 100 / requests, 1) if requests else 0.0},
        "p50_ms": percentile(latencies, 0.5),
        "p95_ms": percentile(latencies, 0.95),
        "cost_usd": round(float(cost), 6),
    }


def _top(counter):
    return [{"text": text, "count": count} for text, count in counter.most_common(TOP) if text]


def report(date_from, date_to, channel=ALL):
    """Every day of the range (Tashkent date of the answer, empty days too), the total of the range and the top
    questions. An answer is paired with the customer's message before it in the same conversation. Searches by a
    picture sent from the chat are left out (`image_stats` counts them)."""
    rows = AssistantMessage.objects.filter(
        from_image=False,
        created_at__gte=datetime.combine(date_from, time.min),
        created_at__lt=datetime.combine(date_to + timedelta(days=1), time.min))
    if channel != ALL:
        rows = rows.filter(conversation__platform__in=CHANNEL_PLATFORMS[channel])
    by_day = defaultdict(list)
    asked, unanswered = Counter(), Counter()
    last_question = {}
    for values in rows.order_by("conversation_id", "id").values_list(
            "conversation_id", "role", "created_at", "text", "product_ids", "tool_calls", "error", "latency_ms",
            "cost_usd", "show_operator"):
        conversation_id, role, created_at, text, product_ids, tool_calls, error, latency_ms, cost, operator = values
        if role == AssistantMessage.USER:
            last_question[conversation_id] = text
            continue
        name = outcome((text, product_ids, tool_calls, error))
        by_day[created_at.date()].append((name, latency_ms, cost, operator))
        question = question_key(last_question.pop(conversation_id, ""))
        asked[question] += 1
        if name in UNANSWERED:
            unanswered[question] += 1
    days = [date_from + timedelta(days=offset) for offset in range((date_to - date_from).days + 1)]
    return {
        "date_from": date_from,
        "date_to": date_to,
        "channel": channel,
        "total": _row(None, [answer for day in days for answer in by_day[day]]),
        "days": [_row(day, by_day[day]) for day in days],
        "top_questions": _top(asked),
        "top_unanswered": _top(unanswered),
    }
