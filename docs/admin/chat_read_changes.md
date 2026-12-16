# Chat xabarlari: o'qilgan holati — admin panel uchun o'zgarishlar

Base URL: `{{host}}/api/v1/admin/` — `Authorization: Bearer <admin access token>`. To'liq hujjat: [chat.md](chat.md).

Har xabarda endi `is_read` + `read_at` bor. Xabarni **faqat qarshi tomon** o'qigan deb belgilaydi: mijoz xabarini — operator, operator javobini — mijoz. Hech kim o'z xabarini belgilay olmaydi.

| Endpoint | Oldin | Hozir | Eski front buziladimi |
|---|---|---|---|
| `GET chats/`, `GET chats/{id}/` | — | + `unread_count` (operator o'qimagan mijoz xabarlari), `last_message` ichida + `is_read`, `read_at` | Yo'q |
| `GET chats/` filtrlari | `unanswered`, `is_guest`, ... | + `has_unread=true/false`, `?ordering=unread_count` | Yo'q |
| `GET chats/stats/` | `total`, `unanswered`, `guests` | + `unread` (o'qilmagan xabari bor chatlar), `unread_messages` | Yo'q |
| `GET messages/`, `GET messages/{id}/` | — | + `is_read`, `read_at` (faqat o'qiladi), filtr `?is_read=` | Yo'q |
| `POST messages/` (javob yozish) | — | shu chatdagi mijoz xabarlari o'zi **o'qilgan** bo'ladi | Yo'q |
| **`POST chats/{id}/read/`** | yo'q | yangi: mijoz xabarlarini o'qilgan qilish | — |
| **WebSocket `ws/admin/chats/?token=`** | yo'q | yangi: o'qildi eventi real vaqtda (✓ → ✓✓ sahifani yangilamasdan) | — |

## `POST chats/{id}/read/`

```json
{ "last_id": 902 }
```
→ `200 {"read": 2}`

- `last_id` ixtiyoriy — ekrandagi oxirgi xabar id'si; faqat shu id gacha bo'lgan mijoz xabarlari belgilanadi. Yuborilmasa — hammasi.
- `read` = hozir belgilanganlar soni. Operatorning o'z javoblariga tegilmaydi.
- `last_id` noto'g'ri → `400 {"last_id": [...]}`.

## Real vaqt: `ws/admin/chats/`

```
wss://{{host}}/ws/admin/chats/?token=<admin access token>
```

Sahifada bitta socket, hamma chatlar uchun. Kimdir xabarlarni o'qiganda keladi:

```json
{ "type": "read", "chat_id": 15, "reader": "customer", "message_ids": [901, 903], "read_at": "2026-12-16T14:30:05.123456" }
```

- `reader: "customer"` — mijoz operator javoblarini o'qidi → shu `message_ids` da ✓✓.
- `reader: "operator"` — xodim mijoz xabarlarini o'qidi → `unread_count` badge'ini yangilang.
- Yaroqsiz / mijoz tokeni, bloklangan xodim, token muddati tugashi → yopiladi, kod **4001** → tokenni yangilab qayta ulaning.
- `{"type": "ping"}` → `{"type": "pong"}` (ixtiyoriy).
- Uzilib turgan paytdagi eventlar qaytarilmaydi — qayta ulanganda ochiq chat xabarlarini qayta so'rang. Yangi xabarlar bu socketga kelmaydi.

To'liq: [chat.md → Real vaqt](chat.md).

## Javoblar uchun

Operator javobidagi `is_read: true` = **mijoz javobni ko'rdi**, `read_at` — qachon. Buni ilova / sayt belgilaydi.

Deploydan oldingi hamma xabar o'qilgan deb belgilangan (`read_at` = `null`, vaqti noma'lum).

## Frontda qilinadigan ishlar

1. Chat ro'yxatida `unread_count > 0` bo'lsa badge ko'rsating; "O'qilmagan" tab / filtr → `chats/?has_unread=true`, kartochka → `stats.unread`.
2. Operator chatni ochganda `POST chats/{id}/read/` ni `last_id` = ekrandagi oxirgi xabar id'si bilan chaqiring; chat ochiq turib yangi xabar kelsa yana chaqiring.
3. Operator javobi ostida `is_read` bo'yicha "yetkazildi / o'qildi" belgisi, `read_at` — tooltip.
4. Chat sahifasida `ws/admin/chats/` ga ulaning; `read` eventi kelganda `message_ids` dagi xabarlarni o'qilgan qiling (✓✓). 4001 bilan yopilsa — token yangilab qayta ulaning, boshqa uzilishda bir necha soniyadan keyin qayta ulaning.
