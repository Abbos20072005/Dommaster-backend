# Kompaniya ma'lumotlari va checkout sozlamalari — admin panel uchun

Base URL: `{{host}}/api/v1/admin/`
Token kerak: `Authorization: Bearer <admin_access_token>` (`auth/login/` dan olinadi; tokensiz → `401`).

| Endpoint | Nima uchun |
| --- | --- |
| `GET site-info/` | kompaniya ma'lumotlari + sozlamalar (bitta yozuv) |
| `PATCH site-info/` | o'zgartirish (faqat yuborilgan maydonlar) |

Swagger: `/swagger/admin/` → **site-info**.

> Bitta yozuv: ro'yxat, yaratish, o'chirish yo'q. Birinchi `GET` yozuvni o'zi yaratadi. `PUT` → `405`.
> Sayt va ilova bu ma'lumotni `GET /api/v1/base/info/` dan oladi (footer, aloqa sahifasi, Organization / Store
> schema, checkout). 1C bu yozuvga **tegmaydi**.

Panelda sahifa taklifi: «Sozlamalar → Kompaniya» — ikki blok: **Kompaniya** (yuridik nom, INN, manzil, ish
vaqti, telefon, email, ijtimoiy tarmoqlar) va **Buyurtma** (bepul yetkazish chegarasi, olib ketish).

---

## Obyekt

```json
{
  "legal_name_uz": "Energosnab MChJ",
  "legal_name_ru": "ООО «ENERGOSNAB»",
  "inn": "308542198",
  "address_uz": "Arnasoy ko'chasi, 10A, Chilonzor tumani",
  "address_ru": "ул. Арнасой, 10А, Чиланзарский район",
  "working_hours_uz": "Har kuni 09:00–18:00",
  "working_hours_ru": "Ежедневно 09:00–18:00",
  "phone_number": "+998 77 240 09 09",
  "additional_phone_number": null,
  "email": "buildexuz@gmail.com",
  "telegram": null,
  "instagram": null,
  "facebook": null,
  "youtube": null,
  "telegram_support": null,
  "google_play_url": null,
  "app_store_url": null,
  "free_delivery_from": "5000000.00",
  "pickup_enabled": false,
  "updated_at": "2026-12-12T11:20:00"
}
```

| Maydon | Izoh |
| --- | --- |
| `legal_name_uz` / `legal_name_ru` | yuridik shaxs nomi; ≤ 255 |
| `inn` | faqat raqamlar (bo'sh joylar olib tashlanadi), ≤ 20; `""` = yo'q |
| `address_uz` / `address_ru` | kompaniya manzili (≤ 500) |
| `working_hours_uz` / `working_hours_ru` | ish vaqti, erkin matn (≤ 255), masalan «Har kuni 09:00–18:00» |
| `phone_number`, `additional_phone_number` | erkin matn, ≤ 20 |
| `email` | email formati tekshiriladi |
| `telegram` … `app_store_url` | URL (`https://...`) yoki `null` |
| `free_delivery_from` | shu summadan (so'm, savatdagi belgilangan tovarlar narxi) boshlab yetkazish **bepul**; `null` = bepul yetkazish yo'q; ≥ 0 |
| `pickup_enabled` | `false` = olib ketish yo'q: mijozga do'konlar ro'yxati bo'sh, checkout olib ketishni rad etadi. Filiallar (`branches/`) o'chirilmaydi — ichki logistika va Yandex narx hisobi ulardan foydalanadi |
| `updated_at` | faqat o'qiladi |

`*_uz` bo'sh (`""`) yuborilsa `null` saqlanadi — mijozga ru matni ko'rinadi. `*_ru` asosiy til.

## PATCH

```http
PATCH /api/v1/admin/site-info/
{"free_delivery_from": "5000000", "pickup_enabled": false}
```

Javob — yuqoridagi to'liq obyekt.

## Xatolar

| Status | Qachon |
| --- | --- |
| `400` `{"inn": [...]}` | INN'da raqamdan boshqa belgi |
| `400` `{"free_delivery_from": [...]}` | manfiy yoki son emas |
| `400` `{"email": [...]}` / URL maydonlari | format noto'g'ri |
| `401` / `403` | token yo'q / admin emas |
| `405` | `PUT`, `POST`, `DELETE` |

## Hozirgi qiymatlar (CEO, 11.12.2026)

Format B — faqat onlayn + yetkazish: `pickup_enabled=false`, `free_delivery_from=5000000`, manzil ул. Арнасой, 10А,
ish vaqti har kuni 09:00–18:00, telefon +998 77 240 09 09, email buildexuz@gmail.com. Koordinata hali aniqlanmagan —
kiritilmaydi. Prodda bir marta `manage.py apply_company_info --inn <INN>` (`--dry-run` bor) yozib qo'yadi.
