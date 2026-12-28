# BEPUL promokodi (bepul yetkazish) — mobile / sayt uchun

Mijozlarga yuborilgan aksiya: **BEPUL** kodi bilan birinchi buyurtma 500 000 so'mdan boshlab Toshkent shahri ichida bepul yetkaziladi, **31.01.2027 gacha (shu kun ham kiradi)**.

Shartlarni server tekshiradi. Frontda narxni ko'rsatish va xato matnlari o'zgaradi.

## Nima o'zgardi

| Endpoint | Oldin | Hozir | Eski front buziladimi |
| --- | --- | --- | --- |
| `POST base/promocode/checker/` | faqat mijozning o'z kodi; katta harfli kod topilmasdi | o'z kodi **yoki hammaga umumiy kod**, katta-kichik harf farqsiz | yo'q |
| `POST base/promocode/checker/` javobi | `total_price, saved_price, discount_precent, promocode` | + `free_delivery` | yo'q, lekin yetkazish narxi jamiga qo'shilib ko'rinadi (pastda) |
| `POST base/promocode/checker/` so'rovi | `promocode` | + ixtiyoriy `address_id` | yo'q |
| `POST order/` `promocode` | kod aynan yozilganidek qidirilardi; boshqa mijozning kodi ham o'tardi | checker bilan bir xil qidiruv va shartlar; shart bajarilmasa buyurtma **yaratilmaydi** (400) | yo'q, faqat yangi xato kodlari |
| `order/` javoblaridagi `promocode` obyekti | — | + `free_delivery`; `customer` umumiy kodda `null` | yo'q |

## Tekshirish

`POST {{host}}/api/v1/base/promocode/checker/` (token kerak)

```json
{ "promocode": "BEPUL", "address_id": 12 }
```

`address_id` — tanlangan yetkazish manzili. Yuborilmasa mijozning default manzili olinadi. Mijozda manzil hali bo'lmasa, Toshkent sharti bu yerda tekshirilmaydi, `POST order/` da tekshiriladi.

```json
{
  "result": {
    "total_price": 620000.0,
    "saved_price": 0.0,
    "discount_precent": 0,
    "free_delivery": true,
    "promocode": "BEPUL"
  },
  "ok": true
}
```

| Maydon | Izoh |
| --- | --- |
| `total_price` | belgilangan tovarlar summasi koddan keyin, **yetkazishsiz** |
| `saved_price` | tovarlardan tushgan chegirma (`free_delivery` kodida 0) |
| `discount_precent` | foiz; summali kodda `null`, bepul yetkazish kodida `0` |
| `free_delivery` | `true` = buyurtmaning yetkazish narxi 0 |

## Xatolar (`checker` va `POST order/` da bir xil)

| `error_code` | HTTP | Qachon | `detail` (`Accept-Language: uz`) |
| --- | --- | --- | --- |
| 4 | 404 | bunday kod yo'q (**faqat checker**; `POST order/` noma'lum kodni e'tiborsiz qoldiradi) | Promocode does not found |
| 19 | 400 | muddati o'tgan | Promocode expired |
| 54 | 400 | belgilangan tovarlar minimal summadan kam | Promokod 500 000 so'mdan boshlab ishlaydi |
| 55 | 400 | birinchi buyurtma emas | Promokod faqat birinchi buyurtma uchun |
| 56 | 400 | manzil Toshkent shahrida emas | Promokod faqat Toshkent shahri ichida yetkazib berishda ishlaydi |

54–56 da `detail` so'rov tilida (uz / ru) keladi, uni mijozga shundayligicha ko'rsatish mumkin.

Qoidalar:
- Summa = savatdagi belgilangan tovarlarning `total_price` i (mahsulot chegirmasidan keyin, yetkazishsiz).
- «Birinchi buyurtma» = shu telefon raqamida to'langan buyurtma ham, shu kod bilan boshqa buyurtma ham yo'q. Bekor qilingan buyurtma hisoblanmaydi.
- **To'lanmay qolgan BEPUL buyurtmasi ham kodni band qiladi**: mijoz o'sha buyurtmani to'laydi yoki bekor qiladi, shundan keyin kod yana ishlaydi.
- Toshkent manzilning koordinatasi (`latitude` / `longitude`) bo'yicha aniqlanadi. Koordinatasiz manzil o'tmaydi.

## Buyurtma

`POST order/` ga `promocode: "BEPUL"` yuboriladi. `delivery_price` ni avvalgidek yuborsangiz ham server 0 saqlaydi va mijozdan faqat tovarlar summasi olinadi.

## Frontda qilinadigan ishlar

1. `free_delivery: true` bo'lsa yetkazishni **«Bepul»** ko'rsating va jamiga **qo'shmang**. Hozir sayt `promo.total_price + deliveryPrice` hisoblaydi, ya'ni mijoz serverdagidan katta summani ko'radi.
2. `free_delivery: true` da «-0%» belgisi o'rniga «Bepul yetkazib berish» yozing. Buyurtma sahifasidagi promokod qatorida ham shunday.
3. 54, 55, 56 xatolarini ko'rsating: `detail` ni chiqaring yoki tarjima qo'shing. Saytda `errorMessages.54` / `.55` / `.56` tarjimalari yo'q, qo'shilmasa mijoz tushunarli matn ko'rmaydi.
4. Kod qo'llangandan keyin **manzil yoki savat o'zgarsa** checker'ni qayta chaqiring va `address_id` ni yuboring.
5. `POST order/` ham 19 / 54 / 55 / 56 qaytarishi mumkin: xatoni ko'rsating va promokodni olib tashlab qayta urinishga ruxsat bering.
