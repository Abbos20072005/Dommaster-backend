# Analitika belgilari (BLD-633) — mobile / sayt uchun

Sayt dataLayer'i uchun backend uchta maydon qaytaradi:

- `user_id` → GA4 `user_id` (BLD-627);
- `is_new_user` → `login` yoki `sign_up` eventi (BLD-627);
- `new_customer` → `purchase.new_customer` (BLD-629).

Faqat **yangi maydonlar qo'shildi**. Eski maydonlar o'zgarmadi, ilova / sayt hech narsa qilmasa ham ishlayveradi.

Base URL: `{{host}}/api/v1/`. Javob shakli odatdagidek: `{"result": ..., "ok": true}`.

## O'zgarishlar

| Endpoint | Oldin | Hozir | Eski front buziladimi |
|---|---|---|---|
| `POST auth/otp/verify/` | `result`: `access_token`, `refresh_token` | + `user_id` (string), `is_new_user` (bool) | Yo'q |
| `POST order/` | `result` (to'lov havolasi), `order_id`, `ok` | + `new_customer` (bool), `order_id` yonida | Yo'q |
| `GET order/<id>/` | buyurtma tafsiloti | + `result.new_customer` (bool) | Yo'q |

Yangi endpoint yo'q.

---

## 1. Login — `POST auth/otp/verify/`

SMS (yoki Telegram) kodini tasdiqlash. So'rov o'zgarmadi:

```json
{
  "otp_key": "3f6c1a0e-8b2d-4c1e-9a55-0f5e2b7d9c11",
  "otp_code": 12345,
  "platform": "site"
}
```

Javob:

```json
{
  "result": {
    "access_token": "eyJhbGciOi...",
    "refresh_token": "eyJhbGciOi...",
    "user_id": "1234",
    "is_new_user": true
  },
  "ok": true
}
```

| Maydon | Tur | Ma'nosi |
|---|---|---|
| `user_id` | string | Mijozning ichki ID'si → dataLayer `user_id`. Telefon raqami **emas**. |
| `is_new_user` | bool | `true` — raqam shu kirishda **birinchi marta tasdiqlandi** (akkaunt yangi) → `sign_up`. `false` — mijoz oldin kod tasdiqlab kirgan → `login`. |

Qoidalar:

- Yangi raqam bilan kirish → `true`. Shu raqam bilan qayta kirish → `false`.
- Raqam kiritilib, kod tasdiqlanmay qolgan bo'lsa (akkaunt yaratilgan, lekin mijoz hech qachon kirmagan) → birinchi muvaffaqiyatli tasdiqlashda `true`.
- Akkaunt o'chirilib, shu raqam bilan qayta kirilsa → yangi akkaunt: yangi `user_id`, `is_new_user: true`.
- `POST auth/phone/` javobidagi eski `is_new` boshqa narsa: u faqat shu so'rovda akkaunt yaratilganini bildiradi. Eventlar uchun `otp/verify/` dagi `is_new_user` olinadi.

### Sahifa qayta yuklanganda `user_id`

Login javobi faqat kirish paytida keladi. Keyin `user_id` mijoz profilidan olinadi: `GET auth/auth/me/` (token bilan) → `result.id`. U yerda **son** keladi, `String(id)` qiling.

```json
{
  "result": { "id": 1234, "full_name": "Ali", "phone_number": "+998901234567", "...": "..." },
  "ok": true
}
```

Login xatolari o'zgarmadi (noto'g'ri kod, muddati o'tgan kod va h.k.).

---

## 2. Buyurtma — `new_customer`

### `POST order/` (buyurtma yaratish)

So'rov o'zgarmadi. Javob (`201`):

```json
{
  "result": null,
  "order_id": 123,
  "new_customer": true,
  "ok": true
}
```

`new_customer` `result` ichida emas, `order_id` kabi **yonida** keladi.

### `GET order/<id>/` (buyurtma tafsiloti, muvaffaqiyat sahifasi)

Token bilan, faqat o'z buyurtmasi. `new_customer` `result` ichida keladi:

```json
{
  "result": {
    "id": 123,
    "status": 0,
    "new_customer": true,
    "total_price": 175000.0,
    "...": "..."
  },
  "ok": true
}
```

| Maydon | Tur | Ma'nosi |
|---|---|---|
| `new_customer` | bool | `true` — mijozning shu buyurtmadan **oldingi** buyurtmalaridan birortasi ham to'lanmagan. Ya'ni bu uning birinchi to'langan buyurtmasi (qaror: Shakhzod, 07.12). |

Oldingi buyurtma qachon «to'langan» hisoblanadi:

- karta bilan pul muzlatilgan yoki yechilgan: `payment_status` `1` (Hold) yoki `2` (Paid);
- eski «qabul qilganda to'lash» buyurtmasi yakunlangan: `status` `5` (Completed).

Hisobga olinmaydigan oldingi buyurtmalar:

- to'lanmaganlari (`payment_status` `0`);
- bekor qilinganlari va puli qaytarilganlari (`payment_status` `3`).

Qoidalar:

- Faqat **oldingi** buyurtmalar qaraladi. Shu buyurtmaning o'zi to'langach ham qiymat o'zgarmaydi, muvaffaqiyat sahifasi yangilansa ham bir xil keladi.
- Mijozning birinchi buyurtmasi → `true`. Ikkinchisi (birinchisi to'langan bo'lsa) → `false`.
- Qiymat bazada saqlanmaydi, har so'rovda hisoblanadi. Oldingi buyurtma keyinroq bekor qilinsa (pul qaytsa), keyingi buyurtmaning qiymati `true` ga o'tishi mumkin. Shuning uchun `purchase`ni `transaction_id` (buyurtma `id`) bo'yicha bir marta yuboring.

Xatolar o'zgarmadi: begona yoki yo'q buyurtma → `404`, `error_code` NOT_FOUND.

---

## Frontda qilinadigan ishlar

1. **Login.** `otp/verify/` javobidan keyin: `is_new_user: true` bo'lsa `sign_up`, `false` bo'lsa `login` eventini yuboring. `user_id`ni dataLayer'ga qo'ying.
2. **Sahifa yuklanganda** (mijoz kirgan bo'lsa) `user_id` = `String(GET auth/auth/me/ → result.id)`. Telefon raqamini `user_id` sifatida ishlatmang.
3. **Purchase.** Muvaffaqiyat sahifasida `new_customer`ni `GET order/<id>/` → `result.new_customer` dan oling (`POST order/` javobidagi qiymat ham bir xil). `transaction_id` = buyurtma `id`.
4. `purchase`ni bitta buyurtma uchun bir marta yuboring (`transaction_id` bo'yicha).
5. Ilova (mobile) uchun majburiy ish yo'q. Analitika kerak bo'lsa, shu maydonlarni o'qish yetadi.
