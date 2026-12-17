# «О компании» sahifasi kontenti — admin panel uchun (BLD-731)

Base URL: `{{host}}/api/v1/admin/`
Token kerak: `Authorization: Bearer <admin_access_token>` (`auth/login/` dan olinadi; tokensiz → `401`, admin bo'lmagan → `403`).

| Endpoint | Nima uchun |
| --- | --- |
| `GET about-us/` | sahifa kontenti (bitta yozuv) |
| `PATCH about-us/` | o'zgartirish (faqat yuborilgan maydonlar) |

Swagger: `/swagger/admin/` → **about-us**.

> Sayt `/about` sahifasi bitta matn: ro'yxat, yaratish, o'chirish yo'q. Birinchi `GET` bo'sh yozuvni o'zi yaratadi.
> `PUT` / `POST` / `DELETE` → `405`. Admin API'da ruxsat darajasi yo'q: har bir admin (`is_staff`) tahrirlay oladi
> (loyihada `AdminModelPermissions` yo'q — `IsAdmin`).

## Obyekt

```json
{
  "id": 1,
  "description_uz": "<p>Kompaniya haqida ...</p>",
  "description_ru": "<p>О компании ...</p>",
  "meta_title_uz": "Biz haqimizda",
  "meta_title_ru": "О нас",
  "meta_description_uz": null,
  "meta_description_ru": "Описание страницы",
  "updated_at": "2026-12-17T14:00:00"
}
```

| Maydon | Izoh |
| --- | --- |
| `description_ru` | **majburiy** (bo'sh yuborilsa `400`). HTML — saytda shundayligicha chiqadi (rich text muharriri). |
| `description_uz` | bo'sh = `null` → sayt ru matnini ko'rsatadi |
| `meta_title_*` / `meta_description_*` | SEO. Bo'sh = `null`; bo'sh bo'lsa nima ko'rsatilishi saytning ishi (backend xom qiymatni qaytaradi) |

Misol: `PATCH about-us/` `{"description_ru": "<p>...</p>", "description_uz": "<p>...</p>"}` → `200` + yangi obyekt.

## Public endpoint (sayt / ilova)

`GET /api/v1/base/about/` — yo'li o'zgarmadi, `Accept-Language` bo'yicha (uz / ru, uz bo'sh bo'lsa ru).
**Qo'shildi:** `result.meta_title`, `result.meta_description` (avval faqat `id`, `description`). Eski maydonlar o'sha-o'sha.
Rasul: `/ru/about` va `/uz/about` `<title>` / `<meta name="description">` ni shu maydonlardan olishi mumkin (bo'sh bo'lsa hozirgi matn).
