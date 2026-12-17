# Chat: operator javobida push — mobile uchun o'zgarishlar

To'liq hujjat: [chat.md](chat.md). Endpointlar o'zgarmadi, eski ilova buzilmaydi.

Operator javob yozganda (admin paneldan yoki Telegram guruhidan) mijozning **hamma qurilmasiga FCM push** boradi. Qurilma tokeni avvalgidek `PATCH /api/v1/auth/fcm/token/` bilan yuboriladi.

| | Qiymat |
|---|---|
| `title` | `Ответ оператора` / `Operator javob berdi` (mijoz tili bo'yicha) |
| `body` | javob matni (200 belgigacha); faqat rasm bo'lsa — `📷 Фото` / `📷 Rasm` |

`data` (hamma qiymat **string**):

```json
{
  "type": "chat_answer",
  "chat_id": "14",
  "message_id": "903",
  "deeplink": "buildex://chat"
}
```

## Ilovada qilinadigan ish

1. `buildex://chat` deeplink'i (yoki `type = chat_answer`) → chat ekranini ochish.
2. Chat ekrani ochiq turganda push kelsa — bildirishnoma ko'rsatmasdan `GET /api/v1/base/chat/` ni qayta so'rash.
3. Boshqa ekranda push kelsa — badge uchun `GET /api/v1/base/chat/unread-count/`.

## Bormaydi

- **Mehmonga** (tokensiz) — akkaunt yo'q, push yuboriladigan qurilma noma'lum.
- **Saytga** — faqat FCM tokeni bor qurilmalarga; sayt avvalgidek polling qiladi.
- Javob push yuborilguncha o'qib bo'lingan bo'lsa.
- Operator javobini tahrirlaganda.
