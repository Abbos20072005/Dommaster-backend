# AI yordamchi (chat) — statistika (admin)

BLD-654. Admin panelda «Tahlil → AI yordamchi» sahifasi uchun kunlik statistika: nechta savol berildi, nechtasiga
tovar ko'rsatildi, qaysilari javobsiz qoldi, javob vaqti. Format «Rasm orqali qidiruv» statistikasi
(`analytics/image-search/`, `docs/admin/image_search_stats.md`) bilan bir xil, ikkita top ro'yxati qo'shilgan.

## Endpoint

`GET /api/v1/admin/analytics/assistant/` — admin token bilan (boshqa admin endpointlari kabi).

| Parametr | Qiymat | Default | Izoh |
|---|---|---|---|
| `days` | 1–365 | 30 | bugun bilan tugaydigan oxirgi N kun (7 / 30 tugmalari) |
| `date_from` + `date_to` | `YYYY-MM-DD` | — | `days` o'rniga, ikkalasi birga yuboriladi (`date_to` ham kiradi) |
| `channel` | `all` / `site` / `app` / `unknown` | `all` | `site` = sayt, `app` = Buildex Go (iOS + Android), `unknown` = kanal yuborilmagan |

Pagination yo'q: diapazondagi har bir kun keladi, savol bo'lmagan kunlar ham (nollar bilan).

## Javob

```json
{
  "date_from": "2026-12-01",
  "date_to": "2026-12-03",
  "channel": "all",
  "total": {
    "date": null,
    "requests": 6,
    "statuses": [
      {"key": "products", "count": 2, "percent": 33.3},
      {"key": "no_products", "count": 1, "percent": 16.7},
      {"key": "other", "count": 1, "percent": 16.7}
    ],
    "errors": [
      {"key": "model_timeout", "count": 1, "percent": 16.7},
      {"key": "model_error", "count": 0, "percent": 0.0},
      {"key": "no_answer", "count": 1, "percent": 16.7}
    ],
    "operator": {"count": 1, "percent": 16.7},
    "p50_ms": 3000,
    "p95_ms": 30000,
    "cost_usd": 0.0001
  },
  "days": [
    {"date": "2026-12-01", "requests": 5, "statuses": ["..."], "errors": ["..."], "operator": {"count": 1, "percent": 20.0}, "p50_ms": 2000, "p95_ms": 30000, "cost_usd": 0.0001},
    {"date": "2026-12-02", "requests": 0, "statuses": ["..."], "errors": ["..."], "operator": {"count": 0, "percent": 0.0}, "p50_ms": null, "p95_ms": null, "cost_usd": 0.0},
    {"date": "2026-12-03", "requests": 1, "statuses": ["..."], "errors": ["..."], "operator": {"count": 0, "percent": 0.0}, "p50_ms": 4000, "p95_ms": 4000, "cost_usd": 0.0}
  ],
  "top_questions": [
    {"text": "sement narxi", "count": 3},
    {"text": "yetkazish qancha", "count": 1},
    {"text": "telefonim [TELEFON], sement narxi", "count": 1},
    {"text": "kafel", "count": 1}
  ],
  "top_unanswered": [
    {"text": "sement narxi", "count": 1},
    {"text": "telefonim [TELEFON], sement narxi", "count": 1},
    {"text": "kafel", "count": 1}
  ]
}
```

- `days` — eskisidan yangisiga. `total` — butun diapazon (`date: null`).
- `requests` — mijozning barcha savollari (har savolga bitta javob qatori): javob berilganlari ham, xato bilan
  tugaganlari ham. Har bir savol yo `statuses` dan biriga, yo `errors` dan biriga tushadi, shuning uchun ikkala
  ro'yxat `count` lari yig'indisi `requests` ga teng. `percent` — shu qatordagi `requests` ga nisbatan, 1 xona
  aniqlikda.
- `statuses` va `errors` ro'yxati har doim bir xil tartibda va to'liq keladi (nollar bilan) — ustunlarni shu
  `key` lardan yasang.
- `operator` — javob ostida «Operator bilan bog'lanish» tugmasi chiqqanlari (yordamchi o'zi hal qila olmadi:
  aniq buyurtma, to'lov muammosi, shikoyat, shaxsiy ma'lumot yuborilgan …). Statuslardan alohida: bunday javob
  ham `products` / `no_products` / `other` dan biriga tushadi.
- `p50_ms` / `p95_ms` — javob vaqti (median va 95-persentil, nearest rank): javob berilganlar va
  `model_timeout` / `model_error`. `no_answer` kirmaydi (vaqti yozilmagan). Savol bo'lmasa `null`.
- `cost_usd` — Gemini xarajati, USD (6 xona). Hozircha faqat ko'rsatish uchun; xarajat hisoboti alohida
  kelishiladi.
- `top_questions` — diapazondagi eng ko'p berilgan 20 ta savol, `top_unanswered` — shulardan `no_products` yoki
  xato bilan tugaganlari (20 ta). Faqat `total` uchun, kunlik emas. Bir xil savollar birlashtiriladi: kichik
  harf, bitta probel, oxiridagi `?!.,;:` olib tashlanadi, 200 belgigacha. **Shaxsiy ma'lumot yo'q**: telefon,
  karta, email, pasport / JShShIR, SMS kod `[TELEFON]` / `[KARTA]` / `[EMAIL]` / `[HUJJAT]` / `[KOD]` bilan
  almashtirilgan (savol saqlanishidan oldin ham, statistikada yana bir marta).

## Statuslar va xatolar

| `key` | Ma'nosi |
|---|---|
| `products` | javobda katalogdan tovar kartochkalari ko'rsatildi |
| `no_products` | yordamchi katalogdan qidirdi, lekin hech qanday tovar ko'rsatmadi (topilmadi) |
| `other` | katalog qidiruvisiz javob: yetkazish / to'lov / qaytarish shartlari, umumiy maslahat, salomlashish |
| `model_timeout` | AI 30 soniyada javob bermadi |
| `model_error` | AI xato qaytardi |
| `no_answer` | javob yozilmay qoldi (jarayon uzildi yoki hali yozilyapti — bugungi kunda bo'lishi mumkin) |

## Nima hisobga kirmaydi

- **Limit va o'chirilgan yordamchi.** Kunlik / daqiqalik limitga urilgan yoki yordamchi o'chiq / byudjet
  tugagan paytdagi savollar logga yozilmaydi (rad javobi modelgacha beriladi), shuning uchun ular statistikada
  yo'q.
- **Rasm orqali qidiruv.** Chatdan yuborilgan rasm natijasi chatga yozilsa ham, bu yerda sanalmaydi — uning
  statistikasi `analytics/image-search/` da.
- **Telegram kanali.** Telegram web app mehmon sifatida ishlaydi va kanalni alohida yubormaydi; uning savollari
  u yuborgan `platform` bo'yicha yoki `unknown` ga tushadi.

## Log

Har savol va javob `AssistantMessage` jadvalida (django admin → «Сообщения AI ассистента», faqat o'qish uchun),
kanal suhbatda (`AssistantConversation.platform`). Log tozalanmaydi — eski kunlar ham statistikada chiqadi.
