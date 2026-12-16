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

## `POST chats/{id}/read/`

```json
{ "last_id": 902 }
```
→ `200 {"read": 2}`

- `last_id` ixtiyoriy — ekrandagi oxirgi xabar id'si; faqat shu id gacha bo'lgan mijoz xabarlari belgilanadi. Yuborilmasa — hammasi.
- `read` = hozir belgilanganlar soni. Operatorning o'z javoblariga tegilmaydi.
- `last_id` noto'g'ri → `400 {"last_id": [...]}`.

## Javoblar uchun

Operator javobidagi `is_read: true` = **mijoz javobni ko'rdi**, `read_at` — qachon. Buni ilova / sayt belgilaydi.

Deploydan oldingi hamma xabar o'qilgan deb belgilangan (`read_at` = `null`, vaqti noma'lum).

## Frontda qilinadigan ishlar

1. Chat ro'yxatida `unread_count > 0` bo'lsa badge ko'rsating; "O'qilmagan" tab / filtr → `chats/?has_unread=true`, kartochka → `stats.unread`.
2. Operator chatni ochganda `POST chats/{id}/read/` ni `last_id` = ekrandagi oxirgi xabar id'si bilan chaqiring; chat ochiq turib yangi xabar kelsa yana chaqiring.
3. Operator javobi ostida `is_read` bo'yicha "yetkazildi / o'qildi" belgisi, `read_at` — tooltip.
