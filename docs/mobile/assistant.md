# AI yordamchi (tovar qidirish va maslahat) — mobile / sayt uchun

AI yordamchi (Google Gemini) bilan chat. Mijoz nima kerakligini o'zbekcha yoki ruscha yozadi («hammom uchun suvga
chidamli kafel», «перфоратор бош подешевле»). Yordamchi katalogdan qidiradi, so'rov noaniq bo'lsa qisqa savol beradi
va matn bilan **tovar kartochkalarini** qaytaradi.

Login shart emas — mehmon ham foydalana oladi. Ikki usulda ishlaydi, javoblar bir xil:

| Endpoint | |
|---|---|
| `POST /api/v1/assistant/chat/` | bitta so'rov → butun javob (2–6 soniya) |
| `ws(s)://<api host>/ws/assistant/` | WebSocket: matn yozilayotgan paytda bo'laklab keladi |
| `GET /api/v1/assistant/conversations/<id>/` | suhbat xabarlari (chat ekranini qayta ochish uchun) |
| `GET /api/v1/base/info/` | operator kontaktlari (mavjud endpoint): `phone_number`, `telegram_support`, `working_hours` |

Hamma joydagidek yuboriladi: `Authorization` (login qilgan bo'lsa), `Accept-Language` (`uz` / `ru`), `cart_token` /
`favourite_token` cookie'lari (kartochkadagi `in_cart` / `is_favourite` uchun), mehmon uchun esa **`X-Device-Id`**.

## Ilova uchun qoidalar

- **Tovar kartochkalari** `products` da keladi: [`products/`](products_list.md) dagi bilan bir xil shakl
  (`ProductSerializer`, joriy narx va qoldiq) + kartochka belgisi uchun **`stock_status`**. Ularni javob matni ostida
  ko'rsating. Ishonish kerak bo'lgan narx matnda emas, kartochkada. Kartochka havolasi = tovar sahifasi
  `/product/<slug>`.
- **Qoldiq belgisi** — `stock_status` bo'yicha (o'zingiz `quantity` dan hisoblamang, chegaralar o'zgarishi mumkin):

  | `stock_status` | Belgi (uz / ru) | Qachon |
  |---|---|---|
  | `in_stock` | «Mavjud» / «В наличии» | qoldiq 11–499 |
  | `low` | «Kam qoldi» / «Мало» | qoldiq 1–10 |
  | `check` | «Mavjudligini tekshiring» / «Уточните наличие» | qoldiq 500 va undan ko'p — 1C'dan kelgan son ishonchsiz (placeholder 1000), yordamchi «bor» deb va'da bermaydi |
  | `out_of_stock` | «Mavjud emas» / «Нет в наличии» | qoldiq 0 |

  Hozir katalogdagi tovarlarning deyarli hammasi `check` bo'lib chiqadi — 1C haqiqiy qoldiqni yubormaguncha shunday.
- **Shartlar bo'yicha savollar** (yetkazib berish, to'lov usullari, qaytarish / almashtirish / kafolat, kontaktlar):
  yordamchi saytdagi tasdiqlangan sahifalar matnidan javob beradi (`/courier-delivery`, `/payment-methods`,
  `/returns`, `/contacts`). Javobda **`sources`** keladi: `[{topic, title, url}]`, ya'ni javob qaysi sahifadan
  olingani. Javob matni ostida «Manba: To'lov usullari» kabi bosiladigan chip qilib ko'rsating, bosilganda `url`
  ochilsin. Tovar haqidagi javobda `sources` bo'sh (`[]`).
- **Operator tugmasi**: `operator: true` → javob ostida «Operator bilan bog'lanish» / «Связаться с оператором»
  tugmasini ko'rsating. Yordamchi uni odam yordami kerak bo'lganda qo'yadi: aniq bir buyurtma (holati, o'zgartirish,
  bekor qilish), noto'g'ri o'tgan to'lov (pul yechildi, buyurtma yo'q), mijoz tovarni hozir qaytarmoqchi, shikoyat,
  ulgurji buyurtma, shartlarda javobi yo'q savol, qidirsa ham tovar topilmasa. Shaxsiy ma'lumot yashirilgan bo'lsa ham
  `true` bo'ladi. Umumiy shartlar savoliga («qanday to'lov usullari bor?») operator kerak emas, `sources` bilan javob
  keladi. Tugma kontakt oynasini ochadi: `GET /api/v1/base/info/` dan qo'ng'iroq (`phone_number`), Telegram
  (`telegram_support`), ish vaqti (`working_hours`). Bunday javob matnida do'kon telefoni (+998 77 240 09 09) ham
  yozilgan bo'lishi mumkin.
- **Shaxsiy ma'lumot**: xabardagi shaxsiy ma'lumot **saqlashdan va AI'ga yuborishdan oldin** belgi bilan
  almashtiriladi (qiymatdan hech narsa qolmaydi):

  | Nima | Qoida | Belgi |
  |---|---|---|
  | Telefon | +998 / 998 va 9 raqam, yoki operator / shahar kodi bilan boshlanadigan 9 raqam (bo'shliq, chiziqcha, qavs bilan ham) | `[TELEFON]` |
  | Karta | 16 raqam (bo'shliq / chiziqcha bilan ham), Luhn tekshiruvidan o'tsa | `[KARTA]` |
  | Email | oddiy shakl | `[EMAIL]` |
  | JShShIR | ketma-ket 14 raqam | `[HUJJAT]` |
  | Pasport / ID karta | 2 lotin harf va 7 raqam (`AA1234567`, `AB 1234567`) | `[HUJJAT]` |
  | SMS kod | «kod / код / sms / смс / parol / пароль / code» yonidagi 4–6 raqam (`SMS kod: 123456`, `4821 kodi`); «artikul / mahsulot / tovar / shtrix» dan keyingi kod emas | `[KOD]` |

  Misol: `kartam 8600 1234 5678 9012, tel +998 90 123-45-67` → `kartam [KARTA], tel [TELEFON]`. Tovar raqamlariga
  tegilmaydi (`600x300x200`, `600 300 200`, 13 xonali shtrix-kod, narxlar, `artikul 12345678`, `mahsulot kodi 12345`);
  shuning uchun operator kodisiz 9 raqam telefon hisoblanmaydi. `question.text` — xabar saqlangan ko'rinishda: mijoz
  pufakchasidagi matnni shu bilan almashtiring. `question.pii_masked: true` → pufakcha ostida ogohlantirish (`pii_warning`
  matni) chiqaring: «Xavfsizlik uchun karta raqami, hujjat va SMS kodni yozmang» / «В целях безопасности не пишите номер
  карты, данные документа и SMS-код». AI'ga faqat xabar matnlari ketadi: mijoz id'si, IP, qurilma id'si, buyurtma
  ma'lumotlari yuborilmaydi.
- Javob matni oddiy matn: markdown yo'q, havola yo'q (sahifa havolasi `sources` da), tovar id'lari va belgilar yo'q.
- **Suhbat**: birinchi javob `conversation_id` qaytaradi — keyingi xabarlar bilan uni yuboring, yordamchi oxirgi 10 ta
  xabarni eslab qoladi. Yangi suhbat = `conversation_id` yubormaslik. Boshqa odamning `conversation_id` si e'tiborga
  olinmaydi (yangi suhbat boshlanadi).
- **Kim yozayotgani**: mijoz (token), bo'lmasa `X-Device-Id`, bo'lmasa `cart_token` cookie, bo'lmasa IP. Mehmonning
  suhbatlari shu device id'ga tegishli — har safar bir xil qiymatni yuboring.
- **Limitlar** (server sozlamasida, o'zgarishi mumkin):

  | Kim | Daqiqada | Kunda |
  |---|---|---|
  | Mehmon (`X-Device-Id`, bo'lmasa `cart_token`, bo'lmasa IP) | 6 → xato `44` | 20 → xato `42` |
  | Mehmonning IP manzili (yangi `X-Device-Id` limitni yangilamaydi) | 20 → `44` | 200 → `42` |
  | Login qilgan mijoz (faqat akkaunt bo'yicha) | 6 → `44` | 60 → `42` |
- **Byudjet**: oylik yoki kunlik AI byudjeti tugasa, yordamchi keyingi oy yoki ertangi kungacha xato `41` qaytaradi —
  «vaqtincha ishlamayapti» ekranini operator kontaktlari bilan ko'rsating.
- Xabar uzunligi: 1–1000 belgi.

## POST assistant/chat/

```json
{ "message": "perforator kerak, 30 mln gacha", "conversation_id": 15, "platform": "android" }
```

| Maydon | |
|---|---|
| `message` * | 1–1000 belgi |
| `conversation_id` | ixtiyoriy, oldingi javobdan |
| `platform` | ixtiyoriy: `site` / `ios` / `android` |

```json
{
  "result": {
    "conversation_id": 15,
    "message_id": 342,
    "question": { "id": 341, "text": "perforator kerak, 30 mln gacha", "pii_masked": false },
    "text": "Uy ishlari uchun Bosch GBH 2-26 mos keladi: 800 Vt, beton uchun yetarli. Arzonroq variant — Makita HR2470.",
    "operator": false,
    "products": [ { "id": 578, "name": "Perforator Bosch GBH 2-26", "price": 1500000.0, "discount_price": 1200000.0, "images": [ ... ], ..., "stock_status": "check" } ],
    "sources": []
  },
  "ok": true
}
```

| Maydon | |
|---|---|
| `conversation_id` | keyingi xabar bilan yuboring |
| `message_id` | javob id'si |
| `question` | `{id, text, pii_masked}` — mijoz xabari saqlangan ko'rinishda (shaxsiy ma'lumot belgi bilan almashtirilgan) |
| `text` | javob, oddiy matn |
| `operator` | `true` → javob ostida operator tugmasi |
| `products` | tovar kartochkalari (`ProductSerializer` + `stock_status`), 0–8 ta |
| `sources` | shartlar sahifalari `[{topic, title, url}]`: `topic` = `delivery` / `payment` / `returns` / `contacts`, `title` so'rov tilida, `url` = `https://buildex.uz/...`; tovar javobida `[]` |

`products` bo'sh bo'lishi mumkin (yordamchi savol bergan yoki hech narsa topilmagan).

Shartlar savoliga javob misoli:

```json
{
  "text": "Buyurtmani Atmos, Click, Payme yoki Uzum orqali karta bilan onlayn to'lashingiz mumkin. Yuridik shaxslar bank o'tkazmasi orqali to'laydi.",
  "operator": false,
  "products": [],
  "sources": [ { "topic": "payment", "title": "To'lov usullari", "url": "https://buildex.uz/payment-methods" } ]
}
```

## WebSocket ws/assistant/

`wss://api.buildex.uz/ws/assistant/?token=<access token>&device_id=<X-Device-Id>&lang=uz`

| Parametr | |
|---|---|
| `token` | ixtiyoriy: login qilgan mijozning access JWT'si. Noto'g'ri yoki eskirgan → socket **4001** kodi bilan yopiladi (tokenni yangilab qayta ulaning) |
| `device_id` | `X-Device-Id` sarlavhasidagi qiymat (mehmon uchun) |
| `lang` | `uz` / `ru`; bo'lmasa ulanishdagi `Accept-Language`, bo'lmasa ru |

Brauzer cookie'larni o'zi yuboradi; ilova `cart_token` bilan `Cookie` sarlavhasini yuborishi mumkin.

Client → server (har savol uchun bitta JSON xabar):

```json
{ "type": "message", "message": "perforator kerak", "conversation_id": 15, "platform": "ios" }
```

Server → client, shu tartibda:

```json
{ "type": "start", "conversation_id": 15, "message_id": 342, "question": { "id": 341, "text": "perforator kerak", "pii_masked": false } }
{ "type": "tool", "name": "search_products" }
{ "type": "delta", "text": "Uy ishlari uchun " }
{ "type": "delta", "text": "Bosch GBH 2-26 mos keladi..." }
{ "type": "done", "conversation_id": 15, "message_id": 342, "question": { ... }, "text": "...", "operator": false, "products": [ ... ], "sources": [] }
```

| Turi | |
|---|---|
| `start` | savol qabul qilindi: `conversation_id` ni saqlang, mijoz pufakchasini `question.text` bilan almashtiring |
| `tool` | yordamchi qidiryapti (0 yoki bir necha marta) — «Qidiryapman…» ko'rsating |
| `delta` | matnning navbatdagi bo'lagi — oxiriga qo'shing |
| `done` | tugadi: kelgan matnni `done.text` bilan **almashtiring** (yakuniy, tozalangan matn), `products` va `sources` ni ko'rsating, `operator` true bo'lsa — operator tugmasini |
| `error` | `{"type": "error", "error_code": 42, "detail": "..."}` — javob tugadi |

Bitta socketda bir vaqtda bitta savol: `done` / `error` kelmasidan oldin yuborilgan `message` ga `5` kodli `error`
keladi. Socket savollar orasida ochiq turadi; tarmoq uzilsa qayta ulaning va `conversation_id` ni yuborishda davom
eting (uzilish paytida yozilayotgan javob baribir saqlanadi va tarixda chiqadi).

## GET assistant/conversations/<id>/

```json
{
  "result": {
    "conversation_id": 15,
    "messages": [
      { "id": 341, "role": "user", "text": "perforator kerak", "pii_masked": false, "operator": false, "from_image": false, "created_at": "2026-11-09T12:00:00", "products": [], "sources": [] },
      { "id": 342, "role": "assistant", "text": "...", "pii_masked": false, "operator": true, "from_image": false, "created_at": "2026-11-09T12:00:04", "products": [ ... ], "sources": [] }
    ]
  },
  "ok": true
}
```

Eskisidan yangisiga qarab, javob berilmagan xabarlarsiz. Boshqa mijoz yoki qurilmaning suhbati → `404`
(`error_code` 4). Tarixni ochganda ham har xabarning `operator` va `pii_masked` maydonlari bo'yicha tugma va
ogohlantirishni ko'rsating. `from_image: true` = chatga yuborilgan rasm bo'yicha qidiruv (pastga qarang): mijoz
xabari rasmning o'rniga «Rasm: <aniqlangan tovar>» matni bilan saqlanadi (rasm saqlanmaydi) — uni foto belgisi bilan
ko'rsating.

## POST assistant/image-search/ (rasm orqali qidiruv)

Qidiruvdagi kamera tugmasi ham, chatga rasm biriktirish ham shu endpoint'ni chaqiradi. AI rasmdagi tovarni
tasvirlaydi (tur, brend, yozuv, o'lcham), keyin katalogdan chatdagi qidiruv bilan izlanadi. Server'da
`ASSISTANT_IMAGE_SEARCH_ENABLED=0` (default) bo'lsa, `41` qaytadi.

**Chatdan yuborilgan rasm** (`source=chat`): natija chat suhbatiga ikki xabar bo'lib yoziladi — mijozniki
(«Rasm: Nam bardoshli gipsokarton Knauf 12,5 mm (Knauf, ГКЛВ). <izoh>», `from_image: true`) va javob (`reply` +
kartochkalar). Javobdagi `conversation_id` bilan keyingi matnli savol (`assistant/chat/`, «shundan 20 ta kerak»)
shu tovar va ko'rsatilgan kartochkalarni biladi. `conversation_id` yuborilmasa yoki boshqa mijozniki bo'lsa — yangi
suhbat ochiladi. Qidiruvdagi kamera tugmasi (`source=search`, default) suhbatga hech narsa yozmaydi.

**Limit**: rasm qidiruvining o'z kunlik hisoblagichi bor — mijoz yoki mehmon uchun kuniga 20 ta (server sozlamasi),
chat limitiga ta'sir qilmaydi va chat ham unga ta'sir qilmaydi. Faqat AI'ga yetib borgan rasm sanaladi (yaroqsiz
fayl sanalmaydi). Mehmonning IP manzili uchun ham kuniga 20 ta (yangi `X-Device-Id` limitni yangilamaydi).
Daqiqalik limit yo'q. Mehmon `X-Device-Id` bo'yicha ajratiladi (chatdagi kabi) — Telegram web app
ham doim bir xil `X-Device-Id` yuborsin.

`multipart/form-data`:

| Maydon | Turi | Majburiy | Izoh |
|---|---|---|---|
| `image` | fayl | ha | JPEG, PNG, WEBP, HEIC, HEIF; ≤ 10 MB; kichik tomoni ≥ 200 px. Turi fayl nomidan emas, ichidagi baytlardan aniqlanadi |
| `ui_language` | `uz-latn` / `uz-cyrl` / `ru` | ha | javob matni tili |
| `channel` | `web` / `app` / `telegram` | ha | |
| `source` | `search` / `chat` | yo'q | default `search` (kamera tugmasi); `chat` = rasm chatga biriktirildi, natija suhbatga yoziladi |
| `conversation_id` | son | yo'q | `source=chat` da — `assistant/chat/` javobidagi `conversation_id` (ТЗ'dagi `session_id` o'rniga, chat bilan bir xil nom) |
| `note` | matn, ≤ 200 belgi | yo'q | mijozning izohi |
| `limit` | 1–12 | yo'q | nechta tovar qaytadi, default 5 (chatda 5, qidiruv sahifasida 12 gacha) |

Rasm hech qayerda saqlanmaydi: server uni xotirada ochadi, EXIF / GPS va boshqa metadata'ni o'chirib, uzun tomoni
1024 px li JPEG qilib qayta kodlaydi va AI'ga faqat shu nusxa ketadi. Telefon rasmi burilgan bo'lsa, server o'zi
to'g'rilaydi — ilovada kichraytirish yoki burish shart emas, lekin trafik uchun yuborishdan oldin uzun tomonini
~2000 px gacha kichraytirish mumkin.

Javob:

```json
{
  "result": {
    "request_id": "img_7f3a0c2d9e1b4a55",
    "status": "ok",
    "recognized": {
      "title": "Nam bardoshli gipsokarton Knauf 12,5 mm",
      "product_type": "nam bardoshli gipsokarton",
      "brand": "Knauf",
      "article_or_model": "ГКЛВ",
      "visible_text": ["KNAUF", "ГКЛВ", "12,5"],
      "attributes": {"qalinlik": "12.5 mm"},
      "confidence": "high"
    },
    "products": [
      { "id": 10873, "name": "...", "price": 89000, "...": "...", "stock_status": "check", "match": "exact" },
      { "id": 7778, "name": "...", "...": "...", "stock_status": "in_stock", "match": "similar" }
    ],
    "reply": "Rasmdagi tovar — Knauf nam bardoshli gipsokarton 12,5 mm. Katalogda bor ...",
    "suggestions": ["9,5 mm", "Oddiy gipsokarton"],
    "handoff": false,
    "conversation_id": 15,
    "message_id": 344
  },
  "ok": true
}
```

- `products` — chatdagi kartochkalar bilan bir xil (`ProductSerializer` + `stock_status`, narx jonli) va `match`:
  `exact` = artikul, yoki rasmdagi brend va model tovarniki bilan bir xil; qolgani `similar`. `confidence: low`
  bo'lsa `exact` hech qachon qo'yilmaydi. Kartochka nomi `ui_language` tilida keladi.
- `confidence: low` bo'lsa, natija ustida «Aniq emas, tekshirib ko'ring» yozing.
- `reply` — kartochkalar ustidagi matn, `suggestions` — bosiladigan qisqa chiplar (bosilganda shu matnni chatga
  yuboring), `handoff: true` — operator tugmasini ko'rsating.
- `conversation_id` / `message_id` — `source=chat` da suhbat va javob xabari (keyingi chat xabarlari bilan
  `conversation_id` ni yuboring); `source=search` da `null`.

| `status` | Qachon | Ekranda |
|---|---|---|
| `ok` | tovar aniqlandi, katalogda kamida bittasi bor | `reply` + kartochkalar |
| `no_match` | tovar aniqlandi, katalogda yo'q | `reply` («... katalogda topilmadi») + `recognized.title` + operator tugmasi (`handoff: true`) |
| `not_product` | rasmda tovar yo'q (odam, hujjat, manzara ...) | `reply`: «Rasmda tovar topilmadi, tovarni yaqindan suratga oling»; `recognized: null` |
| `low_quality` | rasm xira, qorong'i yoki uzoqdan | `reply`: «Rasm aniq emas ...» + qayta suratga olish tugmasi; `recognized: null` |

Javob 3–8 soniya ketadi (ikki AI chaqiruvi): yuklash paytida «Rasmni o'qiyapman…» ko'rsating. Butun javob uchun
server 30 soniya kutadi (AI «band» deb yoki buzuq javob bersa, vaqt yetsa bir marta qayta so'raydi), keyin `52` (504) qaytaradi — so'rovingizning timeout'i bundan uzunroq bo'lsin (masalan
40 s). `request_id` ni xato haqida xabar berganda yuboring: server log'idagi qator shu bilan topiladi.

## Xatolar

Format: `{"detail": "...", "ok": false, "result": "", "error_code": 44}`; WebSocket'da
`{"type": "error", "error_code": 44, "detail": "..."}`.

| `error_code` | HTTP | Qachon / ekranda |
|---|---|---|
| 5 | 400 | noto'g'ri so'rov (bo'sh xabar, juda uzun, socketda ikkinchi xabar) |
| 41 | 503 | yordamchi o'chirilgan yoki byudjeti tugagan — «Yordamchi vaqtincha ishlamayapti» + operator kontaktlari; kirish nuqtasini yashirmang, ertaga yoki keyingi oy qayta ochiladi |
| 42 | 429 | kunlik limit tugadi — «Bugungi limit tugadi, ertaga yozing» |
| 43 | 503 | yordamchi hozir javob bera olmadi (AI xizmati xatosi) — «Qayta urinib ko'ring» |
| 44 | 429 | bir daqiqada juda ko'p xabar — «Biroz kuting va qayta yozing» |
| 48 | 400 | `image-search/`: fayl rasm emas, o'qilmadi yoki kichik tomoni 200 px dan kam — «Rasmni qayta yuklang» |
| 49 | 413 | `image-search/`: rasm 10 MB yoki 40 megapikseldan katta |
| 50 | 415 | `image-search/`: ruxsat berilmagan format (GIF, BMP, TIFF, AVIF ...) — «JPEG, PNG, WEBP yoki HEIC yuklang» |
| 51 | 429 | `image-search/`: rasm qidiruvining bugungi limiti tugadi — «Bugun rasm orqali qidirish limiti tugadi, matn bilan qidiring» (chat ishlashda davom etadi) |
| 52 | 504 | `image-search/`: AI belgilangan vaqtda javob bermadi — chatdagi odatiy xato xabari, «Qayta urinib ko'ring» |

## Ilova / sayt nima qilishi kerak

1. Har so'rovda `Accept-Language`, login bo'lsa `Authorization`, mehmon uchun doim bir xil `X-Device-Id` yuboring (WebSocket'da `token`, `device_id`, `lang` parametrlari).
2. Xabar yuborilgach, javobdagi `conversation_id` ni saqlang va keyingi xabarlar bilan yuboring. «Yangi suhbat» tugmasi = `conversation_id` siz yuborish.
3. Sayt uchun WebSocket'dan foydalaning: `delta` larni ketma-ket qo'shib boring, `tool` kelganda «Qidiryapman…» ko'rsating, `done` da matnni `done.text` bilan almashtiring. WebSocket ishlamasa, `POST assistant/chat/` ga o'ting.
4. Javob kelganda (`chat` javobi yoki WebSocket `start`) mijoz pufakchasidagi matnni `question.text` bilan almashtiring — yashirilgan ma'lumot (`[KARTA]`, `[TELEFON]` ...) ekranda ham ko'rinmasin.
5. `question.pii_masked: true` bo'lsa, pufakcha ostida ogohlantirish chiqaring: «Xavfsizlik uchun karta raqami, hujjat va SMS kodni yozmang».
6. Javob matni ostida `products` kartochkalarini ko'rsating. Kartochka belgisi `stock_status` bo'yicha bo'lsin: `check` holatida «Mavjudligini tekshiring» chiqsin, «Mavjud» emas. Kartochka bosilganda tovar sahifasi `/product/<slug>` ochilsin.
7. `sources` bo'sh bo'lmasa, javob ostida manba chiplarini ko'rsating (`title`, bosilganda `url`). Tarixda ham.
8. `operator: true` bo'lsa, javob ostida operator tugmasini ko'rsating. U `base/info/` ma'lumotlari bilan kontakt oynasini ochadi: qo'ng'iroq, Telegram, ish vaqti.
9. Har xato uchun o'z ekranini chiqaring (jadval yuqorida). `41` da kirish nuqtasini yashirmang — «vaqtincha ishlamayapti» ekrani va operator kontaktlari bo'lsin.
10. Chat ekranini qayta ochganda tarixni `conversations/<id>/` dan yuklang va har xabarning `operator` va `pii_masked` maydonlari bo'yicha tugma va ogohlantirishni ko'rsating. `from_image: true` = chatga yuborilgan rasm bo'yicha qidiruv (pastga qarang): mijoz
xabari rasmning o'rniga «Rasm: <aniqlangan tovar>» matni bilan saqlanadi (rasm saqlanmaydi) — uni foto belgisi bilan
ko'rsating.
