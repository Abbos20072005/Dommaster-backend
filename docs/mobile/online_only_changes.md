# «Faqat onlayn» format — o'zgarishlar (sayt / mobile uchun)

BLD-699, CEO qarori 11.12.2026: format B — **faqat onlayn + yetkazish**, ombor mijoz qabul qilmaydi, olib ketish
nuqtalari yo'q; **5 000 000 so'mdan bepul yetkazish**. Ikkala qiymat admin panelda o'zgartiriladi (sozlama).

| Endpoint | Oldin | Hozir | Eski front buziladimi |
| --- | --- | --- | --- |
| `GET base/info/` | kontaktlar (prodda hammasi bo'sh edi) | + `legal_name`, `inn`, `free_delivery_from`, `pickup_enabled`; `address` / `working_hours` so'rov tilida | yo'q (yangi maydonlar) |
| `GET base/stores/` | Chukursay va ombor | **`[]`** (olib ketish o'chiq) | yo'q, ro'yxat bo'sh |
| `GET base/stores/<id>/` | do'kon | **404** | — |
| `POST order/` `delivery_type=1` | olib ketish buyurtmasi | **400** (`error_code: 5`, `detail.delivery_type`) | ha, agar front hali olib ketishni taklif qilsa |
| `POST order/` yetkazish | `delivery_price` frontdan qanday kelsa shunday | savatdagi belgilangan tovarlar ≥ `free_delivery_from` bo'lsa **`delivery_price` = 0** (yuborilgani e'tiborsiz) | yo'q |

## `GET /api/v1/base/info/`

```json
{
  "result": {
    "id": 1,
    "legal_name": "ООО «ENERGOSNAB»",
    "inn": "308542198",
    "phone_number": "+998 77 240 09 09",
    "additional_phone_number": null,
    "email": "buildexuz@gmail.com",
    "address": "ул. Арнасой, 10А, Чиланзарский район",
    "working_hours": "Ежедневно 09:00–18:00",
    "free_delivery_from": "5000000.00",
    "pickup_enabled": false,
    "telegram": null,
    "instagram": null,
    "facebook": null,
    "youtube": null,
    "telegram_support": null,
    "google_play_url": null,
    "app_store_url": null
  },
  "ok": true
}
```

| Maydon | Izoh |
| --- | --- |
| `legal_name`, `address`, `working_hours` | `Accept-Language` tilida (`uz` / `ru`), uz bo'sh bo'lsa ru |
| `inn` | raqamlar, `""` = kiritilmagan |
| `free_delivery_from` | so'm, string (`"5000000.00"`); savatdagi belgilangan tovarlar narxi shundan **kam bo'lmasa** yetkazish bepul; `null` = bepul yetkazish yo'q |
| `pickup_enabled` | `false` = olib ketishni ko'rsatmang |

Koordinata hali yo'q (aniqlanmagan) — `Organization` / `Store` schema'ga to'qib qo'ymang.

## Bepul yetkazish

- Chegara = savatdagi **belgilangan** (`is_checked`) tovarlarning to'lanadigan narxi (`discount_price` bo'lsa
  shu), promokoddan **oldin** — savat javobidagi `total_price` bilan bir xil.
- `total_price ≥ free_delivery_from` → server `delivery_price` ni **0** qilib saqlaydi, front nima yuborsa ham.
  Front ham shu qoidada «Bepul» ko'rsatsin va `yandex/check-price/` ni chaqirmasin (yoki natijasini
  ko'rsatmasin).
- Kichik savatda — hozirgidek: front `yandex/check-price/` narxini `delivery_price` da yuboradi.
- Hozircha faqat transport bepul (yuk ko'tarish / qavat — CEO javobini kutyapti).

## Frontda qilinadigan ishlar

1. Footer / aloqa sahifasi / schema: kompaniya nomi, INN, manzil, ish vaqti, telefon, email — `base/info/` dan
   (kodga yozilgan matn o'rniga).
2. `pickup_enabled=false` → checkout'da «Olib ketish» varianti, do'konlar ro'yxati, xaritasi ko'rsatilmaydi;
   `delivery_type` doim `0`. `/stores` sahifasi — ro'yxat bo'sh; sahifani yashirish yoki kompaniya manzilini
   ko'rsatish — PM bilan.
3. Checkout va savatda: `total_price ≥ free_delivery_from` → yetkazish «Bepul» (0). Kichik savatda «yana X so'm —
   bepul yetkazish» yozuvi qo'yish mumkin: `X = free_delivery_from − total_price`.
4. **Ilova (mobile)**: shu qoidalar ilovaga ham tegishli — ilova `base/stores/` va olib ketishni ishlatsa, shu
   o'zgarishlar unda ham kerak. Eski ilova versiyasi olib ketish bilan buyurtma bersa 400 oladi.
