# Loyihalar hamma uchun, mijoz turini o'zi tanlaydi — mobile / sayt uchun (BLD-747)

Rasul (sayt) va Dilshodbek (ilova) uchun. To'liq kontrakt: [pro_projects.md](pro_projects.md), buyurtma: [order_create.md](order_create.md).

## Nima o'zgardi

| Endpoint | Oldin | Hozir | Eski front buziladimi |
|---|---|---|---|
| `/api/v1/pro/*` (loyihalar, dashboard, link / unlink, unlinked) | `role` = `user` → **403**, `error_code` 34 | hamma mijoz uchun ishlaydi, 403 / 34 qaytmaydi | yo'q. 403 ga qarab bo'limni yashirgan front endi uni hamma uchun ko'rsatadi |
| `GET /api/v1/order/<id>/` → `order_items[].project` | PRO bo'lmasa doim `null` | bog'langan bo'lsa `{"id", "name"}`, turidan qat'i nazar | yo'q |
| `POST /api/v1/order/` | — | yangi ixtiyoriy `project_id` | yo'q (yubormasa avvalgidek) |
| `POST /api/v1/auth/customer/role/` | yo'q edi | **yangi**: mijoz o'z turini almashtiradi | — |
| `PATCH /api/v1/auth/customer/update/` | `role` e'tiborga olinmaydi | o'zgarmadi, `role` hali ham e'tiborga olinmaydi | yo'q |

## Yangi: tur almashtirish

`POST /api/v1/auth/customer/role/` (token kerak, yo'q → 401)

```json
{ "role": "prorab", "platform": "ios" }
```

| Maydon | Tur | Majburiy | Izoh |
|---|---|---|---|
| `role` | string | **ha** | `user` = oddiy, `prorab` = PRO |
| `platform` | string | yo'q | `site` / `ios` / `android`. Yuborilmasa `X-Platform` header olinadi. Admin paneldagi tarixda ko'rinadi |

Javob 200:

```json
{
  "result": { "id": 15, "full_name": "Ali", "phone_number": "+998901234567", "email": null, "role": "prorab", "avatar": null },
  "ok": true
}
```

Xatolar:

| Holat | HTTP | `error_code` | `detail` |
|---|---|---|---|
| Token yo'q | 401 | — | — |
| Tur hozirgisi bilan bir xil | 400 | 5 | `{"role": ["Role is already prorab."]}` |
| Noma'lum `role` | 400 | 5 | `{"role": [...]}` |
| 24 soatda 3 martadan ko'p almashtirish | 429 | 53 | The account type can be changed at most 3 times in 24 hours |

- Faqat o'z hisobining turi o'zgaradi: so'rovda mijoz id'si yo'q, boshqa mijozni o'zgartirib bo'lmaydi.
- Tur narx va to'lovga ta'sir qilmaydi. Loyihalar va bog'lanishlar ikkala turda ham saqlanadi.
- Token ichidagi eski `role` almashtirishdan keyin yangilanmaydi. Turni javobdan yoki `auth/auth/me/` dan o'qing.

## Yangi: checkout'da loyiha

`POST /api/v1/order/` ga ixtiyoriy `project_id`:

```json
{ "payment_type": 0, "delivery_type": 0, "delivery_price": "20000", "channel": "ios", "project_id": 7 }
```

- Loyihalar ro'yxati (picker uchun): `GET /api/v1/pro/projects/?status=active` → har birida `id`, `name`.
- Berilsa, buyurtmaning **barcha** tovar qatorlari shu loyihaga bog'lanadi. Keyin `pro/orders/<id>/link/` / `unlink/` orqali o'zgartirsa bo'ladi.
- Boshqa mijozning loyihasi, arxivdagi yoki mavjud bo'lmagan loyiha → 400, `error_code` 5, `detail` = `{"project_id": ["Project not found or archived"]}`. Bunda buyurtma yaratilmaydi, savat o'zgarmaydi.
- Dashboard va loyiha summasiga faqat to'langan va bekor qilinmagan buyurtmalar kiradi (avvalgi qoida).

## Frontda qilinadigan ishlar

1. «Loyihalarim» bo'limini hamma mijozga ko'rsating (`role` ga qarab yashirmang, 403 / 34 ni kutmang).
2. Profilda «Oddiy / PRO» almashtirgichi → `POST auth/customer/role/` (+ `platform`). 429 / 53 bo'lsa «Turni 24 soatda 3 martadan ko'p almashtirib bo'lmaydi» deb ko'rsating.
3. Checkout'da ixtiyoriy «Loyiha» tanlovi: `pro/projects/?status=active` dan ro'yxat. Tanlangan bo'lsa `POST order/` ga `project_id` yuboring. 400 + `detail.project_id` bo'lsa, ro'yxatni yangilang.
4. Buyurtma kartasida `order_items[].project` ni har qanday mijozga ko'rsating.
