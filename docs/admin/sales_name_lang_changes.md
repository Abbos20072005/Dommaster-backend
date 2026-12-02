# Aksiya nomi uz / ru — admin panel uchun o'zgarishlar

Admin → Kontentlar → Karusellar → **Aksiyalar** formasida «Aksiya nomi» endi ikki tilda. Hozirgi nomlar ruschaga ko'chirildi, o'zbekchasi bo'sh — kontent jamoasi to'ldiradi.

Base URL: `{{host}}/api/v1/admin/` — `Authorization: Bearer <admin access token>`.

| Endpoint | Oldin | Hozir | Eski front buziladimi |
|---|---|---|---|
| `GET sales/`, `GET sales/{id}/` | `name` | `name` + **`name_uz`**, **`name_ru`** (`name` = `name_ru`) | Yo'q |
| `POST sales/` | `name` majburiy | `name_ru` majburiy (yoki eski `name` — u `name_ru` ga yoziladi), `name_uz` ixtiyoriy | Yo'q — `name` yuborilsa ishlaydi |
| `PATCH sales/{id}/` | `name` | `name_uz` / `name_ru` — faqat yuborilgan til o'zgaradi | Yo'q |
| `GET sales/?search=` | `name` | `name_uz` va `name_ru` bo'yicha | Yo'q |

## Maydonlar

| Field | Type | Izoh |
|---|---|---|
| `name_ru` * | string, max 150 | Ruscha nom. Bo'sh qilib bo'lmaydi |
| `name_uz` | string / null, max 150 | O'zbekcha nom. Bo'sh (`""` / `null`) → saytda / ilovada `uz` tilida ruscha nom chiqadi |
| `name` | string | **Deprecated**: o'qishda = `name_ru`; yuborilsa `name_ru` ga yoziladi. Forma ikki maydonga o'tgach yubormang |

```json
PATCH /api/v1/admin/sales/1/
{"name_uz": "Katta chegirmalar"}
```
→ `name_uz` saqlanadi, `name_ru` («Большие распродажи») o'zgarmaydi.

## Xatolar

- `400 {"name_ru": ["The ru name is required."]}` — create'da `name_ru` (va `name`) yo'q, yoki `name_ru` bo'sh yuborildi.

## Frontda qilinadigan ishlar

1. Aksiya formasida «Aksiya nomi» o'rniga ikki maydon: «Aksiya nomi (RU)» → `name_ru` (majburiy), «Aksiya nomi (UZ)» → `name_uz`.
2. Tahrirlashda formani `name_uz` / `name_ru` bilan to'ldiring, saqlashda shu ikkisini yuboring; `name` ni yubormang.
3. Ro'yxatda nom ustuni `name_ru` (yoki `name`) — o'zgarish shart emas.
