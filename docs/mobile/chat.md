# Qo'llab-quvvatlash chati — client (ilova / sayt)

Base URL: `{{host}}/api/v1/base/`
Token: **ixtiyoriy**. Token bo'lsa — mijozning chati; tokensiz — mehmon chati (`chat_token` cookie bilan).

| Endpoint | Nima uchun |
| --- | --- |
| `GET chat/` | chatni ochish / xabarlarni olish |
| `POST chat/` | xabar yuborish (matn va / yoki rasm) |
| `POST chat/read/` | operator javoblarini **o'qilgan** deb belgilash |
| `GET chat/unread-count/` | o'qilmagan operator javoblari soni (badge) |

Swagger: `/swagger/` → **Chat**.

> Chat bitta: mijozga bitta chat, mehmonga `chat_token` cookie bo'yicha bitta chat. Chat id'sini o'zingiz yubormaysiz — server aniqlaydi. Yuborilgan xabar xodimlarning Telegram guruhiga tushadi, operator esa admin paneldan yoki o'sha guruhdan javob yozadi ([admin hujjati](../admin/chat.md)).

---

## Chatni ochish

```
GET /api/v1/base/chat/
```

Javob — xabarlar ro'yxati:

```json
{
  "result": [
    {
      "id": 902,
      "chat": 14,
      "image": null,
      "message": "Buyurtmam qachon keladi?",
      "is_answer": false,
      "is_read": true,
      "read_at": "2026-10-22T11:20:41.551002",
      "created_at": "2026-10-22T11:12:03.114820"
    },
    {
      "id": 903,
      "chat": 14,
      "image": "/media/chat/answer.jpg",
      "message": "Ertaga kuryer bog'lanadi.",
      "is_answer": true,
      "is_read": false,
      "read_at": null,
      "created_at": "2026-10-22T11:40:55.002001"
    }
  ],
  "ok": true
}
```

| Maydon | Izoh |
| --- | --- |
| `is_answer` | `false` = mijozning xabari, **`true` = operator javobi** |
| `message` | matn (`null` bo'lishi mumkin — faqat rasm yuborilgan bo'lsa) |
| `image` | rasm manzili yoki `null` |
| `is_read` | xabarni **qarshi tomon** o'qiganmi: mijoz xabarida — operator o'qidimi ("ikki galochka"), operator javobida — mijoz o'qidimi |
| `read_at` | o'qilgan vaqt (Toshkent), o'qilmagan → `null` |

### Ikki holatni hisobga oling

**1. Tokenli mijozda hali chat bo'lmasa**, birinchi `GET` **massiv emas**, chat obyektini qaytaradi:

```json
{ "result": { "id": 14, "customer": 51 }, "ok": true }
```

Chat shu chaqiriqda yaratiladi, keyingi `GET` oddiy (bo'sh) massiv beradi. Ya'ni `result` ni massiv deb hisoblamang — obyekt kelsa, uni "chat ochildi, xabar yo'q" deb o'qing.

**2. Tokensiz (mehmon)**: server `chat_token` cookie'ni o'qiydi. Cookie yo'q yoki bunday chat yo'q bo'lsa → **`[]`, hech narsa yaratilmaydi** (cookie ham qo'yilmaydi). Mehmon chati **birinchi `POST chat/`** (birinchi xabar) bilan yaratiladi va o'sha javob `chat_token` cookie'ni qo'yadi (`Secure`, `SameSite=None`, `HttpOnly` emas). Ilova / sayt cookie'ni saqlab, keyingi hamma chat so'rovlarida yuborishi kerak (sayt uchun `credentials: "include"` / `withCredentials`) — aks holda har xabar yangi chat ochadi va oldingi yozishma ko'rinmaydi.

> Xabarlar tartibi backendda **kafolatlanmagan** (ro'yxatda `ordering` yo'q) va paginatsiya ham yo'q — hamma xabar bir martada keladi. Ekranda ko'rsatishdan oldin `created_at` bo'yicha o'zingiz saralang.

---

## Xabar yuborish

```
POST /api/v1/base/chat/
```

```json
{ "message": "Buyurtmam qachon keladi?" }
```

Rasm bilan — `multipart/form-data`: `image=<fayl>` (+ ixtiyoriy `message=`).

Javob — **`200`** (`201` emas), yaratilgan xabar:

```json
{ "result": { "id": 902, "chat": 14, "message": "Buyurtmam qachon keladi?", "image": null }, "ok": true }
```

- `chat` ni yuborish **kerak emas** — server o'zi qo'yadi (yuborilgani e'tiborga olinmaydi).
- Mehmonda chat hali yo'q bo'lsa (cookie yo'q yoki eski chat o'chirilgan) — shu xabar chatni yaratadi va javobda yangi `chat_token` cookie keladi. Xabar yaroqsiz bo'lsa (`400`) chat yaratilmaydi.
- `is_answer` javobda qaytmaydi, lekin `false` bo'lib saqlanadi (javoblarni faqat operator yozadi).
- **Bo'sh xabarni backend qaytarmaydi**: `message` ham, `image` ham bo'lmasa ham `200` keladi va bo'sh xabar yaratiladi. Shuning uchun **"yuborish" tugmasini ilovaning o'zi bloklashi kerak**.

---

## Operator javobi

- Javob kelganda tizimga kirgan mijozning qurilmalariga **FCM push** boradi (`type = chat_answer`, `buildex://chat`) — [chat_push_changes.md](chat_push_changes.md). Mehmonga va saytga push yo'q. Chat ekrani ochiq turganda `GET chat/` ni qayta so'rab turing (polling), websocket yo'q.
- "Yangi javob" belgisi uchun — `GET chat/unread-count/` (pastda).
- Operator javobini o'zgartirishi yoki o'chirishi mumkin — ro'yxat qayta so'ralganda xabar o'zgargan yoki yo'q bo'lishi mumkin.

---

## O'qilgan holati

Mijoz faqat **operator javoblarini** o'qilgan deb belgilaydi. O'z xabarlarini belgilay olmaydi — ularni operator admin paneldan o'qiganda `is_read: true` bo'ladi.

### Javoblarni o'qilgan qilish

```
POST /api/v1/base/chat/read/
```

```json
{ "last_id": 903 }
```

Javob:

```json
{ "result": { "read": 1 }, "ok": true }
```

- Chat ekrani ochilganda va yangi javob ekranda ko'ringanda chaqiring.
- `last_id` (ixtiyoriy) — ekrandagi oxirgi xabar id'si: faqat shu id gacha bo'lgan javoblar belgilanadi, keyin kelgani o'qilmagan bo'lib qoladi. Yuborilmasa — hamma javob.
- `read` — hozir nechta javob o'qilgan bo'ldi (oldin o'qilganlar sanalmaydi).
- Mijoz `POST chat/` bilan xabar yozganda ham undan oldingi javoblar o'zi o'qilgan bo'ladi.
- Chat hali yo'q bo'lsa (mehmonda cookie yo'q) → `{"read": 0}`, xato emas, chat yaratilmaydi.

### O'qilmaganlar soni

```
GET /api/v1/base/chat/unread-count/
```

```json
{ "result": { "count": 2 }, "ok": true }
```

`count` = mijoz o'qimagan operator javoblari. Chat yo'q → `0` (chat yaratilmaydi). Badge / "yangi javob" nuqtasi uchun, chat ekrani yopiq turganda ham so'rash mumkin.

Ikkalasi ham tokenli mijoz (token bo'yicha) va mehmon (`chat_token` cookie bo'yicha) uchun ishlaydi.

---

## Xatolar

Xatoda shakl: `{"detail": ..., "ok": false, "result": "", "error_code": N}`.

| Holat | HTTP | `error_code` | Izoh |
| --- | --- | --- | --- |
| Tokenli mijozda chat topilmadi | 404 | 4 | avval `GET chat/` (chatni yaratadi) |
| Yuborilgan ma'lumot yaroqsiz (masalan rasm fayli buzuq) | 400 | 5 (VALIDATION_FAILED) | `detail` ichida maydon xatosi |
| `chat/read/` — `last_id` 1 dan kichik / son emas | 400 | 5 | `detail.last_id` |

---

## Eslatmalar

- Chat endpointlari **ochiq** (`auth_blocker` ro'yxatida yo'q): tokensiz ham ishlaydi.
- Mehmon chati keyin tizimga kirgan mijozga **ulanmaydi** — login qilgandan keyin chat bo'sh ko'rinadi, eski yozishmalar mehmon chatida qoladi. Agar bu kerak bo'lsa, backendda birlashtirish logikasi yozilishi kerak (hozir yo'q).
- Akkaunt o'chirilganda chat ham o'chadi — [delete_account.md](delete_account.md).
