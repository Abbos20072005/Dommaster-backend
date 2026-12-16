# Chat xabarlari: o'qilgan holati — mobile / sayt uchun o'zgarishlar

Base URL: `{{host}}/api/v1/base/`. Token ixtiyoriy (tokensiz — mehmon, `chat_token` cookie bilan), avvalgidek. To'liq hujjat: [chat.md](chat.md).

Har xabarda endi `is_read` + `read_at` bor. Xabarni **faqat qarshi tomon** o'qigan deb belgilaydi: mijoz operator javoblarini, operator mijoz xabarlarini. Mijoz o'z xabarini belgilay olmaydi.

| Endpoint | Oldin | Hozir | Eski ilova buziladimi |
|---|---|---|---|
| `GET chat/` | `id, chat, image, message, is_answer, created_at` | + `is_read`, `read_at` | Yo'q |
| `POST chat/` | — | mijoz yozganda undan oldingi operator javoblari o'zi o'qilgan bo'ladi | Yo'q |
| **`POST chat/read/`** | yo'q | yangi: operator javoblarini o'qilgan qilish | — |
| **`GET chat/unread-count/`** | yo'q | yangi: o'qilmagan javoblar soni | — |

## Maydonlar

| Field | Izoh |
|---|---|
| `is_read` | mijozning xabarida — **operator o'qidimi** ("ikki galochka"); operator javobida — mijoz o'qidimi |
| `read_at` | o'qilgan vaqt (Toshkent) yoki `null` |

## `POST chat/read/`

```json
{ "last_id": 903 }
```
→ `{"result": {"read": 1}, "ok": true}`

- `last_id` ixtiyoriy — ekrandagi oxirgi xabar id'si; faqat shu id gacha bo'lgan javoblar belgilanadi. Yuborilmasa — hammasi.
- Chat yo'q → `{"read": 0}`, chat yaratilmaydi.
- `last_id` noto'g'ri → `400`, `error_code` 5.

## `GET chat/unread-count/`

→ `{"result": {"count": 2}, "ok": true}` — mijoz o'qimagan operator javoblari. Chat yo'q → `0`.

## Ilovada / saytda qilinadigan ishlar

1. Chat ekrani ochilganda va polling yangi javob olib kelganda `POST chat/read/` ni `last_id` = ekrandagi oxirgi xabar id'si bilan chaqiring. Operator panelida ✓✓ shu so'rovdan keyin **darhol** chiqadi (panel websocket orqali oladi), shuning uchun uni javob ekranda ko'ringan paytda yuboring — chat yopilganda emas. Chat oynasi yopiq bo'lsa (sayt ochiq, chat yopiq) chaqirmang: operator ✓ ni ko'rib turishi kerak.
2. Chat tugmasidagi badge uchun `GET chat/unread-count/` ni ishlating (local "oxirgi ko'rilgan id" hisobi endi kerak emas).
3. Mijozning o'z xabari ostida `is_read` bo'yicha bitta / ikkita galochka ko'rsating.
4. Mehmon uchun cookie (`withCredentials`) avvalgidek yuborilsin — yangi endpointlar ham chatni shu cookie bo'yicha topadi.
