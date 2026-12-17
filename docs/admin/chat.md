# Qo'llab-quvvatlash chati — admin panel uchun

Base URL: `{{host}}/api/v1/admin/`
Token kerak: `Authorization: Bearer <admin_access_token>` (`auth/login/` dan olinadi; tokensiz → `401`).

| Endpoint | Nima uchun |
| --- | --- |
| `GET chats/` | chatlar ro'yxati (paginatsiyali, oxirgi faollik bo'yicha) |
| `GET chats/stats/` | kartochkalar: jami / javobsiz / mehmon / o'qilmagan chatlar |
| `GET chats/{id}/` | bitta chat (oxirgi xabari bilan) |
| `POST chats/` | mijozga chat yaratish |
| `DELETE chats/{id}/` | chatni o'chirish |
| `POST chats/{id}/read/` | operator chatni ochdi → mijoz xabarlari **o'qilgan** |
| `GET messages/?chat={id}` | chatdagi xabarlar |
| `POST messages/` | **javob yozish** (JSON yoki multipart) |
| `GET / PATCH / PUT / DELETE messages/{id}/` | bitta xabar |

Swagger: `/swagger/admin/` → **chats**, **messages**.

> Chat — mijozning qo'llab-quvvatlash yozishmasi. Mijoz ilova / saytdan yozadi (`POST /api/v1/base/chat/` — [mobile hujjati](../mobile/chat.md)) va uning har xabari **xodimlar Telegram guruhiga** tushadi. Admin panelning vazifasi — o'sha yozishmalarni ko'rish va javob berish: javob = `POST messages/`. Chatning o'zida tahrirlanadigan maydon yo'q, shuning uchun `PATCH chats/{id}/` yo'q.

---

## Chat obyekti

```json
{
  "id": 14,
  "customer": { "id": 51, "full_name": "Olim Karimov", "phone_number": "+998901234567" },
  "last_message": {
    "id": 902,
    "message": "Buyurtmam qachon keladi?",
    "image": null,
    "is_answer": false,
    "is_read": false,
    "read_at": null,
    "created_at": "2026-10-22T11:12:03.114820"
  },
  "messages_count": 7,
  "unread_count": 2,
  "created_at": "2026-10-19T08:00:11.004120",
  "updated_at": "2026-10-19T08:00:11.004120"
}
```

| Maydon | Izoh |
| --- | --- |
| `customer` | mijoz qisqa ko'rinishda; **`null` = mehmon chati** (brauzerdagi `chat_token` cookie bilan aniqlanadi, tokenning o'zi API'da ko'rsatilmaydi) |
| `last_message` | oxirgi xabar (`is_answer: false` = mijozdan, `true` = operator javobi); xabar yo'q chatda `null` |
| `messages_count` | chatdagi xabarlar soni |
| `unread_count` | operator hali o'qimagan **mijoz xabarlari** soni (badge) |

Hammasi faqat o'qiladi (`customer` dan boshqasi) — chatda o'zgartiriladigan narsa yo'q.

---

## Ro'yxat

`GET chats/?page=&page_size=` (default 20, max 100)

Default tartib — **oxirgi faollik bo'yicha** (`-last_activity_at`, so'ng `-id`): yangi xabar kelgan chat tepada. `last_activity_at` = oxirgi xabar vaqti, xabar bo'lmasa chat yaratilgan vaqt.

| Filtr | Qiymat | Nima qiladi |
| --- | --- | --- |
| `unanswered` | `true` / `false` | `true` = oxirgi xabar **mijozdan** (javob kutilmoqda) |
| `is_guest` | `true` / `false` | `true` = mijozga bog'lanmagan (mehmon) chatlar |
| `has_unread` | `true` / `false` | `true` = operator o'qimagan mijoz xabari bor |
| `customer` | mijoz id | bitta mijozning chati |
| `from_activity`, `to_activity` | `YYYY-MM-DD` | oxirgi faollik sanasi bo'yicha |

- Qidiruv: `?search=` — mijozning ismi va telefon raqami bo'yicha
- Tartib: `?ordering=` `id`, `created_at`, `last_activity_at`, `messages_count`, `unread_count` (teskari: `-messages_count`)

Ishchi navbat uchun: `GET chats/?unanswered=true` (eng kutib qolgani oxirida — `?ordering=last_activity_at`).

> Xabari umuman yo'q chat **javobsiz hisoblanmaydi** (`unanswered=true` ga tushmaydi): javob kutayotgan mijoz yo'q.

---

## Kartochkalar

`GET chats/stats/` — paginatsiyasiz, **ro'yxatning o'sha filtrlari bilan** ishlaydi (masalan `chats/stats/?is_guest=true`).

```json
{ "total": 128, "unanswered": 6, "guests": 41, "unread": 3, "unread_messages": 5 }
```

| Maydon | Izoh |
| --- | --- |
| `total` | chatlar soni |
| `unanswered` | oxirgi xabari mijozdan bo'lganlari |
| `guests` | mijozga bog'lanmagan (mehmon) chatlar |
| `unread` | operator o'qimagan mijoz xabari bor chatlar |
| `unread_messages` | shu chatlardagi o'qilmagan mijoz xabarlari jami |

---

## Chat yaratish va o'chirish

`POST chats/` — mijozga bo'sh chat ochadi (`201` + obyekt):

```json
{ "customer": 51 }
```

`{"customer": {"id": 51}}` ko'rinishi ham qabul qilinadi.

- `customer` **majburiy** — admin paneldan mehmon chati yaratib bo'lmaydi (mehmon chatini faqat brauzerning o'zi `chat_token` bilan ochadi).
- Bitta mijozga **bitta chat**: mijozda chat bo'lsa → `400`, `{"customer": ["This customer already has a chat."]}`. Sababi: client API mijozning chatini `.first()` bilan o'qiydi, ikkinchi chat ko'rinmay qolardi.
- Amalda chat yaratish kerak bo'lmaydi: mijoz yozgan zahoti chat o'zi paydo bo'ladi. Bu endpoint operator suhbatni birinchi boshlashi uchun.

`DELETE chats/{id}/` → `204`, body yo'q. Chat bilan birga **uning hamma xabari** o'chadi (CASCADE), lekin xabarlarga biriktirilgan **rasm fayllari diskda qoladi** — faylni o'chirish faqat `DELETE messages/{id}/` da bor.

---

## Xabarlar

`GET messages/?chat={id}` — default tartib `-created_at` (yangisi birinchi). Suhbat ko'rinishi uchun `?ordering=created_at`.

```json
{
  "id": 902,
  "chat": { "id": 14 },
  "message": "Buyurtmam qachon keladi?",
  "image": null,
  "is_answer": false,
  "author": null,
  "telegram_message_id": 5120,
  "is_read": true,
  "read_at": "2026-10-22T11:20:41.551002",
  "created_at": "2026-10-22T11:12:03.114820",
  "updated_at": "2026-10-22T11:12:03.114820"
}
```

| Maydon | Izoh |
| --- | --- |
| `chat` * | qaysi chat (`{"id": 14}` yoki `14`); yaratilgandan keyin **o'zgartirilmaydi** |
| `message` | matn |
| `image` | rasm (`POST` / `PATCH` da multipart) |
| `is_answer` | faqat o'qiladi: `true` = operator javobi, `false` = mijozning xabari |
| `platform` | faqat o'qiladi: mijoz xabari qayerdan yozilgan — `site` / `ios` / `android`, `""` = noma'lum (klient yubormagan, eski xabar yoki operator javobi) |
| `author` | faqat o'qiladi: javobni yozgan xodim (`{id, username, full_name}`); Telegram guruhidan yozilgan bo'lsa — `admin`; mijoz xabarida va eski javoblarda `null` |
| `telegram_message_id` | faqat o'qiladi: xodimlar guruhidagi xabar id'si (mijoz xabarida — bot posti, javobda — xodimning reply'i); panelda yozilgan javobda va eski xabarlarda `null` |
| `is_read` | faqat o'qiladi: xabarni **qarshi tomon** o'qiganmi — mijoz xabarini operator, operator javobini mijoz |
| `read_at` | faqat o'qiladi: o'qilgan vaqt (Toshkent), o'qilmagan → `null` |

| Filtr | Qiymat |
| --- | --- |
| `chat` | chat id |
| `is_answer` | `true` = javoblar, `false` = mijoz xabarlari |
| `is_read` | `true` / `false` |
| `from_created`, `to_created` | `YYYY-MM-DD` |

Qidiruv: `?search=` (`message` matni bo'yicha) — hamma chatlar ichidan xabar izlash uchun.

### Javob yozish

`POST messages/` → `201` + obyekt:

```json
{ "chat": 14, "message": "Ertaga kuryer bog'lanadi." }
```

- `is_answer` **avtomatik `true`** bo'ladi — bu endpoint orqali faqat operator javobi yoziladi, yuborilgan `is_answer` e'tiborga olinmaydi.
- `message` yoki `image` dan **kamida bittasi** bo'lishi shart (ikkisi ham bo'sh → `400`).
- Rasm bilan: `multipart/form-data`, `chat=14` + `image=<fayl>` (+ `message=`).

### Tahrirlash va o'chirish

- `PATCH messages/{id}/` — **faqat operator javobini** tahrirlash mumkin; mijozning xabariga → `400` (`{"detail": "Customer messages can't be edited."}`). `chat` ni o'zgartirishga ham `400`.
- `DELETE messages/{id}/` → `204`; biriktirilgan rasm fayli ham diskdan o'chadi.

---

## O'qilgan holati

Har xabarda `is_read` + `read_at`. Xabarni **faqat qarshi tomon** o'qigan deb belgilaydi, hech kim o'z xabarini belgilay olmaydi:

| Xabar | Kim o'qiydi | Qanday belgilanadi |
| --- | --- | --- |
| mijozniki (`is_answer: false`) | operator | `POST chats/{id}/read/` yoki operator shu chatga javob yozganda (`POST messages/`) |
| operator javobi (`is_answer: true`) | mijoz | ilova / sayt `POST /api/v1/base/chat/read/` qiladi yoki mijoz chatga yozganda — [mobile hujjati](../mobile/chat.md) |

Shunday qilib operator javobidagi `is_read: true` = **mijoz javobni ko'rdi** ("ikki galochka"), `read_at` — qachon.

### `POST chats/{id}/read/`

Operator chatni ochganda chaqiring. Body ixtiyoriy:

```json
{ "last_id": 902 }
```

- `last_id` — ekranda ko'rsatilgan oxirgi xabar id'si: faqat **shu id gacha** bo'lgan mijoz xabarlari belgilanadi (ekran chizilgandan keyin kelgan yangi xabar o'qilmagan bo'lib qoladi). Yuborilmasa — hammasi.
- Operatorning o'z javoblariga tegilmaydi.
- Javob `200`: `{"read": 2}` — hozir nechta xabar o'qilgan bo'ldi (oldin o'qilganlar sanalmaydi).
- `is_read` / `read_at` ni `PATCH messages/{id}/` bilan o'zgartirib bo'lmaydi (yuborilsa e'tiborga olinmaydi).
- Deploydan oldingi xabarlar o'qilgan deb belgilangan, ularning `read_at` = `null` (vaqti noma'lum).

### Real vaqt: WebSocket `ws/admin/chats/`

Mijoz javobni o'qiganda belgi sahifani yangilamasdan ✓ → ✓✓ ga o'tishi uchun panel bitta WebSocket ochadi:

```
wss://{{host}}/ws/admin/chats/?token=<admin access token>
```

- Token — oddiy admin access token (`auth/login/` dagi). Yo'q / yaroqsiz / mijoz tokeni / bloklangan xodim → socket **4001** kod bilan yopiladi. Token muddati tugasa ham keyingi eventda 4001 bilan yopiladi — panel tokenni yangilab (`auth/refresh/`) qayta ulanadi.
- Bitta socket **hamma chatlar** uchun (sahifada bitta yetarli); eventda `chat_id` bor, panel o'zi ochiq chatni ajratadi.
- Server → panel:

```json
{
  "type": "read",
  "chat_id": 15,
  "reader": "customer",
  "message_ids": [901, 903],
  "read_at": "2026-12-16T14:30:05.123456"
}
```

| `reader` | Ma'nosi | Panel nima qiladi |
| --- | --- | --- |
| `customer` | mijoz operator javoblarini o'qidi | `message_ids` dagi javoblarda `is_read: true`, `read_at` → ✓✓ |
| `operator` | operator (shu yoki boshqa xodim) mijoz xabarlarini o'qidi | o'sha xabarlar o'qilgan; chat ro'yxatidagi `unread_count` badge'ini kamaytirish / chatni qayta so'rash |

- Event `POST /api/v1/base/chat/read/`, mijozning `POST chat/`, `POST chats/{id}/read/` va `POST messages/` dan keyin keladi — faqat haqiqatan yangi o'qilgan xabar bo'lsa (hech narsa o'zgarmasa event yo'q).
- Panel → server: `{"type": "ping"}` → `{"type": "pong"}` (ulanishni tirik ushlash uchun, ixtiyoriy). Boshqa xabarlar e'tiborga olinmaydi.
- Socket uzilib turgan paytdagi eventlar **qaytarilmaydi**: qayta ulanganda ochiq chatning xabarlarini (`messages/?chat=`) qayta so'rang. Sahifa qayta yuklanganda holat REST'dan (`is_read` / `read_at`) to'g'ri keladi.
- **Yangi xabarlar bu socketga kelmaydi** — faqat o'qilgan holati. Yangi xabarlar uchun ro'yxatni avvalgidek qayta so'rab turing.

---

## Boshqa sahifalar bilan bog'liqligi

| Nima | Qayerda |
| --- | --- |
| "Javobsiz chatlar" kartochkasi | `GET dashboard/` → `unanswered_chats` ([dashboard.md](dashboard.md)) |
| "Bugungi ishlar" diqqat qatori | `GET today/` → `unanswered_chats`, havolasi `chats/?unanswered=true` ([today.md](today.md)) |
| Mijoz akkaunti o'chirilganda | chat ham o'chadi ([mobile/delete_account.md](../mobile/delete_account.md)) |

---

## Xatolar

Oddiy DRF formatida (klient API'dagi `{"ok", "error_code"}` o'rami yo'q). Xabar matnlari tilga bog'liq, shuning uchun matnga emas, HTTP status va maydon nomiga tayaning.

| Holat | HTTP | Body |
| --- | --- | --- |
| Token yo'q yoki yaroqsiz | 401 | `{"detail": "..."}` |
| `POST chats/` — `customer` yuborilmadi | 400 | `{"customer": [...]}` |
| `POST chats/` — mijozda chat bor | 400 | `{"customer": ["This customer already has a chat."]}` |
| `POST messages/` — matn ham, rasm ham yo'q | 400 | `{"message": ["Send a message text or an image."]}` |
| Mijozning xabarini tahrirlash | 400 | `{"detail": "Customer messages can't be edited."}` |
| Xabarning chatini o'zgartirish | 400 | `{"chat": ["Can't be changed after creation."]}` |
| `chats/{id}/read/` — `last_id` 1 dan kichik / son emas | 400 | `{"last_id": [...]}` |
| Mavjud bo'lmagan `id` | 404 | `{"detail": "..."}` |
| `PATCH chats/{id}/` | 405 | chatda tahrirlanadigan maydon yo'q |

---

## Eslatmalar

- **Operator javob berganda mijozga FCM push boradi** (mehmonga — yo'q, uning akkaunti yo'q).
- **Telegram guruhidan ham javob berish mumkin**: mijoz xabariga reply → shu chatda `is_answer: true` xabar paydo bo'ladi — [chat_telegram_reply.md](chat_telegram_reply.md).
- "O'qilmagan" (`has_unread`) va "javobsiz" (`unanswered`) — boshqa-boshqa narsa: operator xabarni o'qib, javob yozmagan bo'lishi mumkin.
- **Realtime faqat o'qilgan holati uchun** (`ws/admin/chats/`, yuqorida): yangi xabarlar va chat ro'yxati uchun panel avvalgidek qayta so'rab turadi.
- **Mehmon chati faqat birinchi xabar bilan paydo bo'ladi** (16.12 dan): oldin saytdagi chat oynasi har ochilganda / har poll'da bo'sh mehmon chat yaratilardi. Eski bo'sh mehmon chatlar `manage.py delete_empty_guest_chats` bilan bir marta o'chiriladi — mijoz chatlari va xabarli mehmon chatlari qoladi.
- **Mehmon chati mijozga ulanmaydi**: mehmon keyin tizimga kirsa, eski (cookie'li) chati alohida qolib ketadi — panelda ikki chat ko'rinadi, biri `customer: null`.
- Chat `customer` ga `SET_NULL` bilan bog'langan: mijoz o'chirilsa chat qolib, mehmon chatiga aylanadi.
