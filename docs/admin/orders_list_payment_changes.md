# Buyurtmalar ro'yxati: to'lov usuli — admin panel uchun (BLD-577, 30.11)

Base URL: `{{host}}/api/v1/admin/`, header `Authorization: Bearer <admin access token>`.

## Muammo

«Buyurtmalar» ro'yxatining «To'lov» ustunida Atmos buyurtmalari noto'g'ri yozilyapti. Detail sahifasida esa hammasi to'g'ri. Prod'dagi holat (30.11):

| Buyurtma | `payment_type` | `payment_method` | `hold_id` | `payment_kind` (API) | Ro'yxatda hozir | Kerak |
| --- | --- | --- | --- | --- | --- | --- |
| #406 | 4 | `card` | bor | `atmos` | «Qabulda · karta» | «Onlayn · karta (Atmos)» |
| #407, #408 | 0 | null | bor | `atmos` | «—» | «Onlayn · karta (Atmos)» |
| #409, #410, #411 | 1 | null | bor | `atmos` | «Click» | «Onlayn · karta (Atmos)» |

API `payment_kind` ni ro'yxatda ham to'g'ri qaytaryapti. Xato shundaki, ro'yxat yozuvni `payment_type` raqamidan yasaydi: 1 → Click, 0 → —, 4 → Qabulda.

`payment_type` ga tayanib bo'lmaydi. Unda klient yuborgan qiymat turadi: sayt karta uchun `1` yuboradi, ilova `0` yuboradi, #406 ni sayt 25.11 dan oldin `4` + `card` bilan yaratgan. Click / Payme / Uzum ishlatilmaydi (qaror 24.11).

## O'zgarish

| Endpoint | Oldin | Hozir | Eski front buziladimi |
| --- | --- | --- | --- |
| `GET orders/` | `payment_kind` bor edi, `hold_id` yo'q edi | `hold_id` qo'shildi (read-only, son yoki `null`) | yo'q, maydon qo'shildi |

Detail (`GET orders/<id>/`) o'zgarmadi: unda `payment_kind` ham, `hold_id` ham avvaldan bor.

Ro'yxat qatoridan parcha:

```json
{
  "id": 409,
  "status": 6,
  "payment_status": 3,
  "payment_type": 1,
  "payment_method": null,
  "payment_kind": "atmos",
  "hold_id": 2285568764,
  "delivery_type": 0,
  "total_price": 245000.0,
  "created_at": "2026-11-27T12:09:41"
}
```

| Maydon | Turi | Ma'nosi |
| --- | --- | --- |
| `payment_kind` | `atmos` / `on_delivery` | **to'lov usuli yozuvi shundan olinadi.** Qoida: `hold_id` bor → `atmos`; aks holda `payment_type = 4` → `on_delivery`; qolgan hamma holat → `atmos` |
| `hold_id` | son / `null` | Atmos'da muzlatilgan to'lov ID si. `null` = mijoz karta bilan hali to'lamagan (yoki eski naqd buyurtma) |
| `payment_type` | son / `null` | klient yuborgan eski kod. **Yozuv uchun ishlatmang** |
| `payment_method` | `cash` / `card` / `null` | faqat `payment_kind = on_delivery` da ma'noli: naqd yoki karta |

## Frontda qilinadigan ishlar

1. «To'lov» ustunini detail bilan bir xil qoidaga o'tkazing: `payment_kind = atmos` → «Onlayn · karta (Atmos)» (ru: «Онлайн · карта (Atmos)»), `payment_kind = on_delivery` → «Qabulda · naqd» / «Qabulda · karta» (`payment_method` bo'yicha).
2. `payment_type` raqamidan («Click», «Payme», «Uzum», «—») yozuv yasashni olib tashlang. Ro'yxatda ham, filtrlar yorlig'ida ham.
3. `hold_id` ni ixtiyoriy ishlating, masalan «muzlatilgan / to'lanmagan» belgisi uchun. Usulni aniqlashga `payment_kind` ning o'zi yetadi.

Tekshirish: ro'yxatda #406–#411 «Onlayn · karta (Atmos)» bo'lishi kerak. Eski naqd buyurtmalar (`payment_kind = on_delivery`) o'z yorlig'ida qoladi, ro'yxat va detail bir xil yozuvni ko'rsatadi.
