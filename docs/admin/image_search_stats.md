# Rasm orqali qidiruv — statistika (admin)

BLD-589 / BLD-595. Admin panelda «Rasm orqali qidiruv» sahifasi uchun kunlik statistika. Rasm serverda
saqlanmaydi, shuning uchun xatolar shu statistika va so'rovlar logi orqali kuzatiladi.

## Endpoint

`GET /api/v1/admin/analytics/image-search/` — admin token bilan (boshqa admin endpointlari kabi).

| Parametr | Qiymat | Default | Izoh |
|---|---|---|---|
| `days` | 1–365 | 30 | bugun bilan tugaydigan oxirgi N kun |
| `date_from` + `date_to` | `YYYY-MM-DD` | — | `days` o'rniga, ikkalasi birga yuboriladi (`date_to` ham kiradi) |
| `channel` | `all` / `web` / `app` / `telegram` | `all` | so'rov qaysi kanaldan kelgan |

Pagination yo'q: diapazondagi har bir kun keladi, so'rov bo'lmagan kunlar ham (nollar bilan).

## Javob

```json
{
  "date_from": "2026-11-28",
  "date_to": "2026-11-30",
  "channel": "all",
  "total": {
    "date": null,
    "requests": 7,
    "statuses": [
      {"key": "ok", "count": 4, "percent": 57.1},
      {"key": "no_match", "count": 1, "percent": 14.3},
      {"key": "not_product", "count": 0, "percent": 0.0},
      {"key": "low_quality", "count": 0, "percent": 0.0}
    ],
    "errors": [
      {"key": "validation_failed", "count": 0, "percent": 0.0},
      {"key": "assistant_disabled", "count": 0, "percent": 0.0},
      {"key": "model_error", "count": 0, "percent": 0.0},
      {"key": "invalid_image", "count": 1, "percent": 14.3},
      {"key": "image_too_large", "count": 0, "percent": 0.0},
      {"key": "unsupported_type", "count": 0, "percent": 0.0},
      {"key": "rate_limited", "count": 0, "percent": 0.0},
      {"key": "model_timeout", "count": 1, "percent": 14.3},
      {"key": "vision_invalid_json", "count": 0, "percent": 0.0}
    ],
    "p50_ms": 2500,
    "p95_ms": 30000,
    "cost_usd": 0.00045
  },
  "days": [
    {"date": "2026-11-28", "requests": 6, "statuses": ["..."], "errors": ["..."], "p50_ms": 3000, "p95_ms": 30000, "cost_usd": 0.00035},
    {"date": "2026-11-29", "requests": 0, "statuses": ["..."], "errors": ["..."], "p50_ms": null, "p95_ms": null, "cost_usd": 0.0},
    {"date": "2026-11-30", "requests": 1, "statuses": ["..."], "errors": ["..."], "p50_ms": 2500, "p95_ms": 2500, "cost_usd": 0.0001}
  ]
}
```

- `days` — eskisidan yangisiga. `total` — butun diapazon (`date: null`).
- `requests` — barcha so'rovlar: javob berilganlari ham, xato bilan tugaganlari ham. Har bir so'rov yo
  `statuses` dan biriga, yo `errors` dan biriga tushadi, shuning uchun ikkala ro'yxat `count` lari yig'indisi
  `requests` ga teng. `percent` — shu qatordagi `requests` ga nisbatan, 1 xona aniqlikda.
- `statuses` va `errors` ro'yxati har doim bir xil tartibda va to'liq keladi (nollar bilan) — ustunlarni shu
  `key` lardan yasang.
- `p50_ms` / `p95_ms` — javob vaqti (median va 95-persentil, nearest rank), faqat AI'gacha yetgan so'rovlar
  bo'yicha: javob berilganlar va `model_error` / `model_timeout` / `vision_invalid_json`. Fayl yoki limit
  sababli darhol rad etilganlar hisobga kirmaydi. So'rov bo'lmasa `null`.
- `cost_usd` — Gemini xarajati, USD (6 xona). Bu xarajat AI yordamchining umumiy oylik byudjetiga kiradi.

## Statuslar va xatolar

| `key` | Ma'nosi |
|---|---|
| `ok` | tovar aniqlandi, katalogdan kartochkalar ko'rsatildi |
| `no_match` | tovar aniqlandi, katalogda topilmadi |
| `not_product` | rasmda tovar yo'q |
| `low_quality` | rasm xira / qorong'i |
| `validation_failed` | so'rov maydonlari noto'g'ri |
| `assistant_disabled` | yordamchi o'chiq yoki byudjet tugagan |
| `invalid_image` | fayl rasm emas, buzilgan yoki juda kichik |
| `image_too_large` | 10 MB / 40 MP dan katta |
| `unsupported_type` | JPEG / PNG / WEBP / HEIC emas |
| `rate_limited` | kunlik limit tugagan |
| `model_timeout` | AI 30 soniyada javob bermadi |
| `model_error` | AI xato qaytardi |
| `vision_invalid_json` | AI ikki marta buzuq javob qaytardi |

## Log va saqlash muddati

Har so'rov `AssistantImageSearch` jadvaliga bitta qator bo'lib yoziladi (django admin → «Поиски по фото», faqat
o'qish uchun). Qatorlar **180 kun** saqlanadi: Celery beat har kecha 04:40 da `clean_image_search_log`
komandasini ishga tushiradi va eskilarini o'chiradi. Muddat env `ASSISTANT_IMAGE_LOG_DAYS` bilan o'zgartiriladi.
Qo'lda: `manage.py clean_image_search_log [--days N] [--dry-run]`. O'chirilgan kunlar statistikada nol bo'lib
chiqadi.
