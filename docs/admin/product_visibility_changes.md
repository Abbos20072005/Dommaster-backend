# Tovar saytda ko'rinishi: «Nashr etilgan» va «Faol» bitta qoida — admin panel uchun (BLD-663, 09.12)

Base URL: `{{host}}/api/v1/admin/`, header `Authorization: Bearer <admin access token>`.

## Qoida

**Tovar saytda va ilovada ko'rinadi = `publish_status = "published"` va `is_active = true`.**

Bu qoidani endi backend o'zi ushlaydi (tovar modelida), shuning uchun sayt, ilova, feedlar (Google / Yandex), CRM katalogi, AI assistent, filter sahifalari, bosh sahifa — hammasi bitta qoida bilan ishlaydi:

| Holat | `is_active` | Saytda |
| --- | --- | --- |
| `draft` (Qoralama) | har doim `false` | yo'q |
| `review` (Tekshiruvda) | har doim `false` | yo'q |
| `published` (Nashr etilgan) + Faol | `true` | **bor** |
| `published` + Faol emas | `false` | yo'q (vaqtincha yashirilgan) |

«Qoralama, lekin saytda» holati endi bo'lmaydi.

## `PATCH products/<id>/` / `POST products/` — o'zgarish

| Nima yuborilsa | Oldin | Hozir |
| --- | --- | --- |
| `publish_status: "published"` (tovar oldin draft / review edi) | faqat status o'zgarardi, `is_active` o'zicha qolardi | status + **`is_active = true` avtomatik**. Formada `is_active: false` qo'shib yuborilsa ham — nashr qilish = saytga chiqarish |
| `publish_status: "draft"` yoki `"review"` | faqat status | status + **`is_active = false` avtomatik** (formadagi eski `is_active: true` xato bermaydi) |
| `is_active: true` — tovar draft / review da qolsa | saqlanardi, tovar saytda chiqardi | **400** `{"is_active": ["Only a published product can be active: publish it first."]}` |
| `is_active: false` — published tovar | saqlanadi | o'zgarmadi: saqlanadi, tovar saytdan yashirinadi, status «Nashr etilgan» qoladi |
| `POST products/` `publish_status: "published"` bilan | `is_active` yuborilmasa `false` | `is_active = true` (darhol saytda) |
| `POST products/` `is_active: true` + draft | saqlanardi | **400** (yuqoridagi xato) |

Javobdagi `is_active` har doim saqlangan qiymat — formani javobdan yangilang.

Moderatsiya: `moderation/<id>/approve/` tovarni nashr qiladi → `is_active = true`; `reject/` → draft, `is_active = false`.

## Frontda qilinadigan ishlar

1. «Faol» tugmasini faqat «Nashr etilgan» tovarda yoqish mumkin qiling (draft / review da o'chiq yoki yashirin). Bosilsa backend baribir 400 qaytaradi — xabarni ko'rsating.
2. «Nashr qilish» = saytga chiqarish: alohida «Faol» ni yoqish shart emas.
3. «Nashr etilgan» soni saytdagi bilan bir xil bo'lishi uchun (BLD-661): `products/?publish_status=published&is_active=true`. «Saytda ko'rinmaydi» = `publish_status=published&is_active=false`.

## 1C

1C'dan kelgan **yangi** tovar **Qoralama** (`draft`, `is_active = false`) holatida yaratiladi va saytda chiqmaydi — kontent jamoasi tekshirib nashr qiladi. 1C kartani qayta yuborganda draft tovar yoqilmaydi; nashr etilgan tovarning `is_active` ini 1C avvalgidek o'zgartiradi.
