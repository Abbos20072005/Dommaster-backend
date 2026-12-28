# Loyiha smetalari — mobile / sayt uchun (BLD-788)

Rasul (sayt) va Dilshodbek (ilova) uchun. Loyiha → bir nechta smeta → tovarlar: nima kerak, nima olindi, nima ishlatildi. Har qanday mijozga ochiq, hammasiga token kerak (yo'q → 401), begona loyiha / smeta → 404.

| Metod | Endpoint (`/api/v1/pro/...`) | Nima |
|---|---|---|
| GET | `projects/<id>/estimates/` | loyiha summalari + smetalar (`?status=active\|completed\|archived`) |
| POST | `projects/<id>/estimates/` | smeta yaratish |
| POST | `projects/<id>/estimate-items/` | loyihaga tovar qo'shish (smeta tanlanmasa ham bo'ladi) |
| GET, PATCH, DELETE | `estimates/<id>/` | smeta: ko'rish, nom / holat / tartib, o'chirish |
| POST | `estimates/<id>/items/` | smetaga tovar qo'shish |
| PATCH, DELETE | `estimates/<id>/items/<product_id>/` | reja sonini o'zgartirish, rejadan olish |
| POST | `estimates/<id>/items/<product_id>/restore/` | olib tashlashni qaytarish |
| POST | `estimates/<id>/items/<product_id>/usages/` | «Ishlatildi» / «Tugadi» |
| GET | `estimates/<id>/usages/` | belgilar tarixi (`?product_id=&page=&page_size=`) |
| DELETE | `estimates/usages/<usage_id>/` | belgini bekor qilish |
| POST | `estimates/<id>/to-cart/` | kerakli tovarlarni savatga |

Javob doim `{"result": ..., "ok": true}`. Pul — 2 xonali string (`"600000.00"`), son — oddiy son (`60`, `2.5`).

## Raqamlar

| Son | Ma'nosi |
|---|---|
| `plan` | reja |
| `bought` | to'langan, bekor qilinmagan buyurtmalardan; qaytarilgani ayrilgan |
| `used` | ishlatildi deb belgilangan |
| `on_site` | obyektda = olindi − ishlatildi (kamida 0) |
| `need` | yana olish kerak = reja − max(olindi, ishlatildi) (kamida 0) |

| Summa (`sums` / `totals`) | Ma'nosi |
|---|---|
| `plan` | reja × **qo'shilgan paytdagi** narx |
| `purchased` | tovar uchun haqiqatda to'langan (chegirma, promokod va qaytarish ayrilgan, yetkazishsiz) |
| `need` | `need` × hozirgi narx; hozir sotib bo'lmaydigan tovar kirmaydi |
| `expected` | `purchased` + `need` |
| `diff` | `expected` − `plan`: musbat = rejadan qimmat |
| `used` | ishlatilgani o'rtacha xarid narxida (faqat Buildex'dan olingani) |
| `leftover` | `purchased` − `used` |

Misol: reja 60 × 10 000 = 600 000. 40 ta olindi = 400 000. Narx 11 000 bo'ldi: yana 20 ta = 220 000, kutilgan 620 000, farq +20 000. 25 tasi ishlatildi = 250 000, obyektda 15 ta = 150 000.

## Loyihaning smetalari

`GET projects/7/estimates/`

```json
{
  "result": {
    "totals": {
      "plan": "600000.00", "purchased": "400000.00", "need": "220000.00", "expected": "620000.00",
      "diff": "20000.00", "used": "250000.00", "leftover": "150000.00",
      "purchased_percent": 64.5, "items_count": 1, "unavailable_count": 0,
      "without_estimate": "15000.00", "without_estimate_count": 1,
      "delivery": "10000.00", "total_purchased": "425000.00"
    },
    "estimates": [
      {
        "id": 3, "project_id": 7, "name": "Birinchi qavat", "position": 1, "status": "active",
        "completed_at": null, "archived_at": null,
        "created_at": "2026-12-28T10:00:00", "updated_at": "2026-12-28T10:00:00",
        "totals": { "plan": "600000.00", "purchased": "400000.00", "...": "loyihadagidek, without_estimate, without_estimate_count, delivery va total_purchased siz" }
      }
    ]
  },
  "ok": true
}
```

- `total_purchased` = smetalar + smetasiz xaridlar + yetkazish. Yetkazish smetalarga bo'linmaydi.
- `totals` doim butun loyihaniki, arxivdagi smetalar ham kiradi; `?status=` faqat ro'yxatni qisqartiradi.
- `unavailable_count` = kerak, lekin hozir sotib bo'lmaydigan tovarlar; `without_estimate_count` = smetasiz xarid qatorlari.
- `purchased_percent` = `purchased` / `expected` × 100.

## Smeta CRUD

- Yaratish: `POST projects/7/estimates/` `{"name": "Tom ishlari"}` → 201, ro'yxatdagi shakl.
- `PATCH estimates/3/` — `name` (100 belgigacha), `position`, `status`. `completed` faqat belgi, smeta ishlayveradi. `archived` — yopiladi (faqat o'qish), `active` qayta ochadi.
- `DELETE estimates/3/` → 204. Xaridi bor smeta o'chmaydi → 409, `error_code` 58: arxivlashni taklif qiling.

## Tovarlar

`GET estimates/3/` → ro'yxatdagi maydonlar + `items` (sahifalanmagan):

```json
{
  "product": { "id": 578, "name": "Sement M400", "slug": "sement-m400-578", "image": "https://api.buildex.uz/media/...", "unit": "pcs" },
  "in_plan": true, "comment": "",
  "plan": 60, "bought": 40, "used": 25, "on_site": 15, "need": 20,
  "plan_price": "10000.00", "current_price": "11000.00", "price_changed": true,
  "available": true, "unavailable_reason": null,
  "sums": { "plan": "600000.00", "purchased": "400000.00", "need": "220000.00", "expected": "620000.00", "diff": "20000.00", "used": "250000.00", "leftover": "150000.00" }
}
```

- `in_plan: false` = rejada yo'q, lekin olingan yoki ishlatilgan (`plan` 0, `plan_price` `null`).
- `unavailable_reason`: `inactive` (sotuvda yo'q), `no_price`, `out_of_stock`, `null`. Bunday tovar ro'yxatda qoladi, faqat `need` summasiga kirmaydi.

**Qo'shish** — `POST estimates/3/items/`:

```json
{ "items": [{ "product_id": 578, "quantity": 60, "comment": "" }], "request_id": "0d9c…" }
```

yoki butun savat: `{"from_cart": true, "request_id": "…"}`. Bittasi yuboriladi, ikkalasi emas; `items` 200 tagacha.

- Smetada bor tovarning soni **qo'shiladi**, narxi birinchi qo'shilgandagicha qoladi.
- `request_id` — har bosishda front yaratadigan id. O'sha id qayta kelsa hech narsa qo'shilmaydi (24 soat).
- `quantity` > 0. `m` va `kg` uchun kasr bo'ladi (3 xonagacha), qolganlarida butun son, aks holda 400.
- Javob: `{"estimate": <smeta to'liq, items bilan>, "skipped": [{"product_id", "name", "reason": "inactive"}]}`. `skipped` faqat `from_cart` da: sotuvdan olingan tovarlar.

**Loyihaga qo'shish** (tovar sahifasi, savat) — `POST projects/7/estimate-items/`: o'sha body + ixtiyoriy `estimate_id`. `estimate_id` siz: loyihada bitta ochiq smeta bo'lsa o'shanga, smeta yo'q bo'lsa «Asosiy smeta» yaratiladi, bir nechta bo'lsa → 400 `detail.estimate_id`, mijoz tanlasin.

**O'zgartirish** — `PATCH estimates/3/items/578/` `{"quantity": 50, "comment": "M500"}` (son almashtiriladi, qo'shilmaydi). **Olib tashlash** — `DELETE`, «Qaytarish» — `POST .../restore/` (soni, narxi, izohi o'sha). Uchalasining javobi:

```json
{ "result": { "item": { "...": "yangilangan qator" }, "totals": { "...": "smeta summalari" } }, "ok": true }
```

`item: null` = tovar smetada qolmadi. Olingan yoki ishlatilgan tovar rejadan olinsa ham `plan` 0 bilan qoladi.

## Ishlatildi / Tugadi

`POST estimates/3/items/578/usages/`

```json
{ "mode": "partial", "quantity": 25, "request_id": "5b1e…", "platform": "android" }
```

| Maydon | Izoh |
|---|---|
| `mode` | `partial` = qisman, `finished` = «Tugadi»: obyektdagi hammasi |
| `quantity` | `partial` da majburiy. `finished` da faqat Buildex'dan olinmagan (`bought` 0) tovar uchun majburiy, yo'q bo'lsa 400 `detail.quantity` → sonini so'rang |
| `request_id` | **majburiy**, har bosishda yangi (UUID). O'sha id qayta kelsa ikkinchi marta hisoblanmaydi |
| `platform` | `site` / `ios` / `android`, yuborilmasa `X-Platform` header |

Javob: `{"item", "totals", "usage"}`:

```json
{ "usage": { "id": 12, "product": { "...": "" }, "mode": "partial", "quantity": 25, "platform": "android", "created_at": "2026-12-28T14:00:00", "canceled_at": null } }
```

`usage: null` = «Tugadi» bosildi, lekin obyektda qolmagan edi. Bekor qilish: `DELETE estimates/usages/12/` → o'sha javob, `canceled_at` to'ladi; tarixda qoladi, hisobga kirmaydi. Tarix `GET estimates/3/usages/?product_id=578` — odatdagi sahifalash (`content`, `totalElements`, ...), yangisi birinchi.

## Savatga

`POST estimates/3/to-cart/` — `{}` = hammasi, `{"product_ids": [578]}` = tanlanganlari.

```json
{
  "added": [{ "product_id": 578, "name": "Sement M400", "quantity": 20, "needed": 20, "partial": false }],
  "skipped": [{ "product_id": 601, "name": "Qum", "reason": "out_of_stock" }]
}
```

- Faqat `need` miqdori qo'yiladi (kasr butunga yaxlitlanadi). Savatda bor tovar kerakli songacha oshiriladi, ustiga qo'shilmaydi, shuning uchun qayta bosish xavfsiz.
- `quantity` = hozir savatdagi son; `partial: true` = omborda kerakligidan kam.
- `reason`: `not_needed`, `inactive`, `no_price`, `out_of_stock`, `not_in_estimate`.

## Buyurtma va eski xaridlar (mavjud endpointlar)

| Endpoint | O'zgarish | Eski front buziladimi |
|---|---|---|
| `POST /api/v1/order/` | ixtiyoriy `estimate_id`; `project_id` siz ham bo'ladi. Begona, arxivdagi yoki boshqa loyihaniki → 400 `detail.estimate_id`, buyurtma yaratilmaydi | yo'q |
| `GET /api/v1/order/<id>/` | `order_items[].estimate` = `{id, name}` / `null` | yo'q |
| `POST pro/orders/<id>/link/` | ixtiyoriy `estimate_id` | yo'q |
| `GET pro/projects/<id>/items/` | qatorda `estimate`; `?estimate=none` = smetasizlar, `?estimate=3` = bittasiniki | yo'q |

Smetasiz eski xaridni smetaga o'tkazish: `POST pro/orders/55/link/`

```json
{ "project_id": 7, "item_ids": [101], "estimate_id": 3 }
```

`estimate_id: null` = smetadan chiqarish; yuborilmasa shu loyihadagi tovar o'z smetasida qoladi. Bir loyiha ichida ko'chirishga `force` kerak emas. Bitta tovar ikki smetada bo'lsa, xarid faqat bog'langaniga hisoblanadi.

## Xatolar

| Holat | HTTP | `error_code` |
|---|---|---|
| begona / yo'q loyiha, smeta, tovar, belgi | 404 | 4 |
| maydon xatosi | 400 | 5, `detail.<maydon>` |
| loyiha arxivda | 400 | 38 |
| smeta arxivda | 400 | 57 |
| xaridi bor smetani o'chirish | 409 | 58 |

## Frontda qilinadigan ishlar

1. Loyiha sahifasi: yuqorida `totals`, pastda smetalar, alohida «Smetasiz» (`projects/<id>/items/?estimate=none`) va «Yetkazish».
2. Smeta sahifasi: `items`, `price_changed` va `available` belgilari, «Ishlatildi», «Tugadi», «Savatga».
3. Tovar sahifasi va savatga «Loyihaga qo'shish»: 400 `detail.estimate_id` bo'lsa smeta tanlash oynasi.
4. Har bosishda yangi `request_id`, tarmoq xatosidan keyin qayta yuborishda **o'sha** id.
5. O'chirilgandan keyin «Qaytarish» → `restore/`.
6. Checkout'da loyihadan keyin smeta tanlovi → `estimate_id`.
