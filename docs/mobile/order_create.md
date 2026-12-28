# Buyurtma yaratish (order create) — mobile uchun

> **11.12.2026 (BLD-699):** savatdagi belgilangan tovarlar ≥ `base/info/` `free_delivery_from` (5 000 000) bo'lsa `delivery_price` 0 saqlanadi; olib ketish (`delivery_type=1`) `pickup_enabled=false` da 400. Batafsil: `online_only_changes.md`.

Base URL: `{{host}}/api/v1/`
Token kerak: `Authorization: Bearer <access_token>` (tokensiz → `401`). `Content-Type: application/json`.

```
POST order/
```

- Buyurtma **serverdagi savatdan** yaratiladi — mahsulotlar ro'yxati request'da yuborilmaydi.
- Savatdagi faqat **belgilangan** (`is_checked: true`) mahsulotlar buyurtmaga o'tadi va savatdan o'chadi; belgilanmaganlari savatda qoladi.
- Mijoz tokendan olinadi, ID yuborilmaydi.
- Swagger: `/swagger/` → **Order** → "Create order".

## Umumiy flow

```
1. GET  cart/                              → savat, narxlar (is_checked'larni tekshirish)
2. GET  auth/customer/addresses/           → manzil tanlash (address_id; faqat delivery_type = 0)
3. POST integration/yandex/check-price/    → yetkazish narxi (faqat delivery_type = 0)
   GET  base/stores/                       → do'kon tanlash (faqat delivery_type = 1, branch_id) — stores_pickup.md
4. POST base/promocode/checker/            → promokod bo'lsa, tekshirish (ixtiyoriy)
5. POST order/                             → order_id + to'lov havolasi   ✅
6. To'lov havolasini ochish (Click / Payme / Uzum) yoki karta bilan Atmos (`payment/hold/create/`)
```

---

## Request

| Maydon | Tur | Majburiy | Izoh |
| --- | --- | --- | --- |
| `payment_type` | int | **ha** | `0` hali tanlanmagan (Atmos karta — keyin `payment/hold/create/`), `1` Click, `2` Payme, `3` Uzum Bank. **`4` (qabul qilganda to'lash) 25.11.2026 dan rad etiladi** |
| `payment_method` | string | yo'q | yubormang (faqat eski `payment_type = 4` uchun edi) |
| `delivery_type` | int | yo'q (default `0`) | `0` yetkazib berish, `1` olib ketish (pickup) |
| `address_id` | int | yo'q | mijozning manzili. Yuborilmasa default manzil olinadi |
| `branch_id` | int | `delivery_type = 1` da **ha** | olib ketiladigan do'kon (`GET base/stores/`) — do'kon ham filial, ID'lari bir xil |
| `delivery_price` | string | yo'q | yetkazish narxi (`yandex/check-price/` javobidan). `delivery_type = 0` da umumiy summaga qo'shiladi |
| `promocode` | string (≤ 15) | yo'q | promokod kodi |
| `receiver_name` | string (≤ 255) | yo'q | qabul qiluvchi ismi |
| `receiver_phone` | string (≤ 14) | yo'q | qabul qiluvchi telefoni |
| `is_web` | bool | yo'q | faqat web uchun (to'lovdan keyin saytga qaytarish). Mobile yubormaydi |
| `project_id` | int | yo'q | mijozning **aktiv** loyihasi (`GET pro/projects/?status=active`). Berilsa — buyurtmaning hamma tovarlari shu loyihaga bog'lanadi. Har qanday mijoz (oddiy ham, PRO ham) yuborishi mumkin |
| `estimate_id` | int | yo'q | shu loyihaning smetasi (`GET pro/projects/<id>/estimates/`), arxivda bo'lmagan. `project_id` siz ham yuborsa bo'ladi. To'liq: [estimates.md](estimates.md) |
| `channel` | string | yo'q, lekin **har doim yuboring** | buyurtma qayerdan berilgani: `ios`, `android` (web — `site`). Admin paneldagi savdo tahlili ("Kanallar") shu maydonga tayanadi |

Muhim qoidalar:

- **`payment_type`** — faqat `0`–`3` yuboring. `4` (naqd / karta qabul qilganda) → `400`, `error_code: 5` (launch audit B-03, 25.11.2026: naqd to'lov olib tashlandi — sayt va ilovada faqat karta onlayn). 0–4 dan tashqari qiymat ham `400`.
- **Manzil tafsilotlari** (kvartira, domofon, podyezd, qavat, kuryerga izoh) request'da yuborilmaydi — tanlangan manzildan buyurtmaga nusxa qilinadi (`docs/mobile/customer_addresses.md`). Buyurtmadan oldin ularni `PATCH auth/customer/addresses/<id>/` bilan saqlang.
- **`address_id`** yuborilsa, shu manzil mijozning **default** manzili bo'lib qoladi. Yuborilmasa va default manzil ham bo'lmasa → `404`. **Pickup'da manzil kerak emas** — yuborilsa ham e'tiborga olinmaydi.
- **Pickup (`delivery_type = 1` + `branch_id`)**: yetkazish narxi `0` (yuborilgan `delivery_price` e'tiborga olinmaydi), to'lov ham faqat onlayn (`4` — do'konda to'lash — pickup'da ham rad etiladi). Do'konning nomi, manzili, telefoni va koordinatasi buyurtmaga shu paytdagi holatida saqlanadi.
- **`delivery_price`** — `"25000"`, `"25 000"`, `"25000.50"`, `"25,5"` yoki son (`25000`) qabul qilinadi. Bo'sh string (`""`) → validatsiya xatosi; narx yo'q bo'lsa maydonni umuman yubormang. Pickup'da yubormang.
- **`promocode`** — katta-kichik harf farqsiz. Kod topilmasa xato qaytmaydi — buyurtma promokodsiz, to'liq narxda yaratiladi. Kod bor, lekin sharti bajarilmagan bo'lsa buyurtma yaratilmaydi (400, `error_code` 19 / 54 / 55 / 56). Bepul yetkazish kodida (`free_delivery`) `delivery_price` 0 saqlanadi — `promocode_free_delivery_changes.md`.
- **`branch_id`** ni faqat pickup'da yuboring (`delivery_type = 0` da e'tiborga olinmaydi, buyurtmaga yozilmaydi). Faqat do'kon va showroom turidagi filiallar qabul qilinadi — ombor rad etiladi.
- **`channel`** — faqat `site` / `ios` / `android` (`home/?platform=` dagi qiymatlar). Boshqa qiymat → validatsiya xatosi. Yuborilmasa buyurtma yaratiladi, lekin kanali noma'lum bo'lib qoladi (`is_web: true` bo'lsa — `site`).

Yetkazib berish + Click:

```bash
curl -X POST {{host}}/api/v1/order/ \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{
    "payment_type": 1,
    "channel": "android",
    "delivery_type": 0,
    "address_id": 12,
    "delivery_price": "25000",
    "promocode": "sale10",
    "receiver_name": "Ali Valiyev",
    "receiver_phone": "998901234567"
  }'
```

Do'kondan olib ketish + Payme:

```bash
curl -X POST {{host}}/api/v1/order/ \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{
    "payment_type": 2,
    "channel": "ios",
    "delivery_type": 1,
    "branch_id": 3
  }'
```

---

## Response

Muvaffaqiyatli → `201 Created`. `result` — to'lov havolasi (string) yoki `null`; `order_id` `result` ichida emas, **yonida** keladi.

```json
{
  "result": "https://my.click.uz/services/pay?service_id=...&merchant_id=...&amount=175000.0&transaction_param=123",
  "order_id": 123,
  "new_customer": true,
  "ok": true
}
```

`new_customer` — mijozning oldingi buyurtmalarining birortasi ham to'lanmagan (GA4 `purchase.new_customer`). `GET order/<order_id>/` ham shu qiymatni qaytaradi — `analytics_flags_changes.md`.

| `payment_type` | `result` | Buyurtma holati |
| --- | --- | --- |
| `1` Click | `https://my.click.uz/services/pay?...` | `status: 0` (Pending), to'lov kutilmoqda |
| `2` Payme | `https://checkout.paycom.uz/<base64>` | `status: 0` (Pending), to'lov kutilmoqda |
| `3` Uzum Bank | `https://www.uzumbank.uz/open-service?...` | `status: 0` (Pending), to'lov kutilmoqda |
| `0` tanlanmagan | `null` | `status: 0` (Pending) — keyin Atmos karta (`payment/hold/create/`) |

> `4` (qabul qilganda to'lash) 25.11.2026 dan rad etiladi. Eski buyurtmalarda `payment_type: 4` qolgan — `GET order/<id>/` uni avvalgidek qaytaradi.

- Havolani brauzer / WebView / to'lov ilovasida oching. To'lov natijasini `GET order/<order_id>/` orqali tekshiring.
- To'lov qilinmay qolgan (Pending) buyurtma uchun yangi havola yoki boshqa to'lov turi: `POST order/pay/` (`order_id`, `payment_type`, `payment_method`).
- Buyurtma ma'lumotlari javobda kelmaydi — kerak bo'lsa `GET order/<order_id>/` dan oling.

### Summa qanday hisoblanadi

```
total_price = savat summasi (belgilangan mahsulotlar, chegirma narxi bilan)
              − promokod chegirmasi
              + delivery_price        (faqat delivery_type = 0)
```

- Promokod foizli bo'lsa: `savat × (1 − foiz / 100)`; summali bo'lsa: `savat − summa`.
- Hamma narx serverda hisoblanadi — klient yuborgan yagona summa `delivery_price`.
- Buyurtmadagi `products_total_price` — chegirmasiz summa, `saved_price` — mahsulot chegirmalaridan tejalgan summa.

---

## Xatolar

Xato formati:

```json
{
  "detail": "Customer location not found",
  "ok": false,
  "result": "",
  "error_code": 4
}
```

| Holat | HTTP | `error_code` | `detail` |
| --- | --- | --- | --- |
| Token yo'q yoki yaroqsiz | 401 | — | — (`{"result": "", "error": "Unauthorized access", "ok": false}`) |
| Mijozda savat yo'q | 404 | 4 | Cart not found |
| Validatsiya xatosi | 400 | 5 | obyekt (pastga qarang) |
| `address_id` topilmadi / default manzil yo'q | 404 | 4 | Customer location not found |
| Promokod muddati o'tgan | 400 | 19 | Promocode expired |
| Promokodning minimal summasidan kam | 400 | 54 | so'rov tilidagi matn |
| Promokod faqat birinchi buyurtma uchun | 400 | 55 | so'rov tilidagi matn |
| Promokod faqat Toshkent shahri uchun | 400 | 56 | so'rov tilidagi matn |

Validatsiya (`error_code: 5`) — `detail` maydonlar bo'yicha obyekt:

```json
{
  "detail": { "payment_type": ["Обязательное поле."] },
  "ok": false,
  "result": "",
  "error_code": 5
}
```

| Holat | `detail` |
| --- | --- |
| `payment_type` yuborilmagan | `{"payment_type": ["Обязательное поле."]}` |
| `payment_type = 4` (qabul qilganda to'lash) | `{"payment_type": ["Оплата при получении недоступна, оплатите заказ картой онлайн"]}` |
| `delivery_type = 1`, `branch_id` yo'q | `{"branch_id": ["branch_id is required for pickup delivery"]}` |
| Do'kon topilmadi, aktiv emas yoki ombor | `{"branch_id": ["Store not found or inactive"]}` |
| (eski `branch_id`) filial topilmadi yoki aktiv emas | `{"non_field_errors": ["Market branch not found"]}` |
| `delivery_price` noto'g'ri yoki bo'sh string | `{"delivery_price": ["Некорректная цена доставки"]}` |
| `project_id` boshqa mijozniki, arxivda yoki yo'q | `{"project_id": ["Project not found or archived"]}` |
| `estimate_id` boshqa mijozniki, arxivda, yo'q yoki boshqa loyihaniki | `{"estimate_id": [...]}` |
| `channel` ro'yxatda yo'q qiymat | `{"channel": ["Значения web нет среди допустимых вариантов."]}` |

> Xatoni aniqlashda xabar matniga emas, `error_code` ga tayaning (`detail` matni o'zgarishi mumkin).

---

## Eslatmalar

- So'rovdan oldin savatda kamida bitta belgilangan mahsulot borligini tekshiring — server buni tekshirmaydi, bo'sh buyurtma yaratilib qoladi.
- Muvaffaqiyatli javobdan keyin savatni qayta yuklang (`GET cart/`) — belgilangan mahsulotlar o'chgan bo'ladi.
- Buyurtmani bekor qilish: `POST order/<id>/cancel/` — faqat `status` `0`, `1` yoki `2` bo'lganda.
- Buyurtmalar ro'yxati: `GET order/active/`, `GET order/history/`.
- Holatlar: `status` — `0` Pending (Tushgan), `1` Confirmed (Tasdiqlangan), `2` Collecting (Tayyorlash), `3` Delivering, `4` Ready for pickup (faqat pickup; `stores_pickup.md`), `5` Completed (Yakunlandi), `6` Canceled. Kodlar 02.11.2026 da o'zgardi — `order_status_changes.md`.
