# Ilova versiyalari (majburiy / taklif yangilanish) — admin panel uchun

Base URL: `{{host}}/api/v1/admin/`
Token kerak: `Authorization: Bearer <admin_access_token>` (tokensiz → `401`).

| Endpoint | Nima uchun |
| --- | --- |
| `GET app-versions/` | ikkala platforma (massiv, pagination yo'q) |
| `GET app-versions/<platform>/` | bittasi: `ios` / `android` |
| `PATCH app-versions/<platform>/` | o'zgartirish (faqat yuborilgan maydonlar) |

Swagger: `/swagger/admin/` → **app-versions**.

> Doim ikkita yozuv: `android` va `ios`. Yaratish, o'chirish, `PUT` yo'q (`405`). O'zgarish darhol ishlaydi.

Panelda sahifa taklifi: «Sozlamalar → Ilova versiyalari» — ikkita karta (iOS, Android), har birida quyidagi maydonlar.

## Obyekt

```json
{
  "platform": "ios",
  "latest_version": "1.10.0",
  "min_version": "1.5.0",
  "message_uz": "Savat tezlashdi, xatolar tuzatildi",
  "message_ru": "Корзина стала быстрее, исправлены ошибки",
  "store_url": "https://apps.apple.com/app/id0000000000",
  "updated_at": "2026-12-17T12:50:00"
}
```

| Maydon | Izoh |
| --- | --- |
| `platform` | faqat o'qiladi |
| `latest_version` | do'kondagi oxirgi versiya. Bundan eski ilovaga yangilash **taklif** qilinadi («Keyinroq» deb yopsa bo'ladi). `""` = taklif yo'q |
| `min_version` | eng eski ruxsat berilgan versiya. Bundan eski ilova **majburiy** yangilanadi — yangilamasdan ishlatib bo'lmaydi. `""` = majburiy yangilash yo'q |
| `message_uz` / `message_ru` | yangilik matni, oddiy matn, ≤ 1000. Bo'sh uz → ru; ikkalasi bo'sh → ilova o'z matnini ko'rsatadi |
| `store_url` | faqat o'qiladi: `site-info/` dagi `app_store_url` (iOS) / `google_play_url` (Android), shu yerda o'zgartiriladi |
| `updated_at` | faqat o'qiladi |

Versiya formati: `1.4.2` — 1–4 ta son, nuqta bilan (`1.4.2-beta`, `1.4.2+35` qabul qilinmaydi).
Misol: `min_version=1.5.0`, `latest_version=1.10.0` → `1.4.9` majburiy, `1.5.0`–`1.9.x` taklif, `1.10.0` — hech narsa.

## PATCH

```http
PATCH /api/v1/admin/app-versions/ios/
{"latest_version": "1.10.0", "min_version": "1.5.0", "message_ru": "Корзина стала быстрее"}
```

Javob — to'liq obyekt.

## Xatolar

| Status | Qachon |
| --- | --- |
| `400` `{"latest_version": [...]}` | format noto'g'ri, yoki shu platformaning do'kon havolasi `site-info/` da kiritilmagan |
| `400` `{"min_version": [...]}` | format noto'g'ri, yoki `latest_version` dan katta (`latest_version` bo'sh bo'lsa ham) |
| `404` | platforma `ios` / `android` emas |
| `401` / `403` | token yo'q / admin emas |

## Ishlatish tartibi (panelda eslatma sifatida ko'rsatish foydali)

1. Yangi versiya do'konda **chiqqandan keyin** `latest_version` ni o'zgartiring. Tekshiruvdagi (review) versiyani
   yozmang — mijoz do'konga borib yangilanishni topmaydi.
2. `min_version` ni faqat eski versiya haqiqatan ishlamay qolganda ko'taring: undan eski ilovadagi hamma mijoz
   to'siladi. Panelda saqlashdan oldin tasdiqlash oynasi qo'ying.
3. Do'kon havolasi `site-info/` dan o'chirilsa, tekshiruv o'chadi (hech kimga yangilash chiqmaydi).
