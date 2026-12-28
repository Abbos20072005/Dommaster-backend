# Kasblar — admin panel uchun (BLD-787)

Base URL `{{host}}/api/v1/admin/`, `Authorization: Bearer <admin token>`. Swagger: `/swagger/admin/` → `professions`.

| Metod | Endpoint | Nima |
|---|---|---|
| GET, POST | `professions/` | ro'yxat, yaratish |
| GET, PATCH, PUT, DELETE | `professions/<id>/` | bitta kasb |
| POST | `professions/reorder/` | `{"ids": [3, 1, 2]}` → yangi tartib |
| GET | `customers/<id>/profession-history/` | mijoz kasbi tarixi |

## Obyekt

```json
{
  "id": 3, "code": "electrician", "name": "Электрик", "name_uz": "Elektrik", "name_ru": "Электрик",
  "icon": null, "position": 3, "is_active": true,
  "categories": [
    { "id": 12, "name": "Электрика", "is_active": true },
    { "id": 8, "name": "Инструмент", "is_active": true }
  ],
  "customers_count": 41,
  "created_at": "2026-12-28T10:00:00", "updated_at": "2026-12-28T10:00:00"
}
```

| Maydon | Izoh |
|---|---|
| `code` * | lotin harf, raqam, `-`, `_`; faqat yaratishda, keyin o'zgarmaydi |
| `name_uz` *, `name_ru` * | nomi |
| `icon` | rasm; fayl yuborilsa `multipart/form-data` |
| `position` | yuborilmasa oxiriga qo'shiladi |
| `is_active` | `false` = mijozga taklif qilinmaydi va bosh sahifaga ta'sir qilmaydi |
| `categories` | bosh sahifada birinchi chiqadigan 1-daraja kategoriyalar. Yuborilgan ro'yxat hammasini almashtiradi, tartibi = chiqish tartibi. `[{"id": 12}, {"id": 8}]` yoki `[12, 8]` |
| `name`, `customers_count`, `created_at`, `updated_at` | faqat o'qish |

Filter `is_active`, `search` (kod, nom), `ordering`: `id`, `position`, `customers_count`, `created_at`. Sahifalash odatdagidek.

**O'chirish:** `prorab` (= PRO) hech qachon o'chmaydi. Mijoz, tarix, bildirishnoma, banner yoki blokda ishlatilgan kasb ham o'chmaydi → 400 `{"detail": "The profession is in use, deactivate it instead."}`. `is_active: false` qiling.

## Mijozlar

- `customers/?profession=electrician,plumber` — kasb bo'yicha, `none` = tanlamaganlar, birga ham bo'ladi: `?profession=none,diy`. Noma'lum kod → 400.
- Ro'yxat va kartochkada yangi, faqat o'qiladigan maydonlar: `profession` (`{id, code, name}` / `null`), `profession_source` (`login` / `after_order` / `profile` / `admin` / `null`), `profession_platform`, `profession_set_at`, `profession_skips` (0–2), `profession_skipped_at`, `marketing_consent`, `marketing_consent_at`.
- Xodim kasbni o'zgartirmaydi. `POST customers/<id>/role/` PRO bersa kasb `prorab` bo'ladi, PRO olinsa `prorab` o'chadi.

`GET customers/<id>/profession-history/` (yangisi birinchi, sahifalangan):

```json
{
  "id": 9,
  "old_profession": { "id": 3, "code": "electrician", "name": "Электрик" },
  "new_profession": { "id": 1, "code": "prorab", "name": "Прораб" },
  "source": "profile", "by_customer": true, "channel": "android", "changed_by": null,
  "created_at": "2026-12-28T12:30:00"
}
```

`new_profession: null` = olib tashlangan. `by_customer: false` = xodim (`changed_by`) yoki, `source: null` bo'lsa, eski PRO mijozlarga tizim qo'ygan.

## «Qaysi kasblar uchun»

`banners/`, `adds-brands/`, `home-blocks/` da yangi maydon `professions`:

```json
{ "professions": [{ "id": 3, "code": "electrician", "name": "Электрик" }] }
```

Yozishda `[{"id": 3}]` yoki `[3]`, yuborilgan ro'yxat almashtiradi. **`[]` = hammaga** (hozirgilarning hammasi shunday). Kasb belgilansa faqat o'sha kasbdagi, tokeni bor mijozlar ko'radi va ularda umumiylaridan oldin turadi. `home-blocks/` o'zgarishi odatdagidek `home-page/publish/` dan keyin chiqadi.

## Kasb bo'yicha bildirishnoma

- `notifications/` da `segment: "profession"` + `profession: {"id": 3}` (majburiy, bo'lmasa 400 `{"profession"}`). Boshqa segmentda `profession` `null` ga tushadi. Filter `?profession=<id>`.
- `notifications/audience/`: har bir aktiv kasb uchun alohida qator, `segment: "profession"` va `profession: {id, code, name}`; qolgan segmentlarda `profession: null`.
- Faqat reklamaga rozi (`marketing_consent: true`) mijozlarga boradi. Ilova / sayt rozilikni so'rashni boshlamaguncha bu auditoriya **0** bo'ladi.

## Frontda qilinadigan ishlar

1. «Kasblar» sahifasi: CRUD, drag & drop, kategoriya tanlash.
2. Mijozlar: kasb filtri («Tanlanmagan» = `none`), ustun, kartochkada kasb + tarix.
3. Banner, reklama bloki va bosh sahifa bloki formasiga «Qaysi kasblar uchun» (bo'sh = hammaga).
4. Bildirishnoma formasiga «Kasb bo'yicha» segmenti. Auditoriya ro'yxatini `segment` emas, `segment` + `profession.id` bo'yicha kalitlang: `segment` endi takrorlanadi.
