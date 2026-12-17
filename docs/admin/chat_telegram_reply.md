# Chatga Telegram guruhidan javob berish

Mijozning chat xabari xodimlar guruhiga tushadi. O'sha xabarga **reply** qilinsa, matn mijozga operator javobi bo'lib boradi va admin paneldagi chatda ham ko'rinadi.

| Guruhda nima qilinadi | Natija |
|---|---|
| Bot xabariga reply: matn, rasm yoki rasm + matn | mijozga boradi, bot xabaringizga 👌 qo'yadi |
| Reply `//` bilan boshlansa | mijozga **bormaydi** — xodimlar o'zaro izohi |
| Reply: ovozli xabar, video, stiker, fayl | bormaydi, bot ⚠️ bilan aytadi |
| Reply qilinmagan oddiy xabar | hech narsa bo'lmaydi |

- **👌 chiqmagan bo'lsa**, panelda tekshiring: bot guruhda reaksiya qo'ya olmasligi ham mumkin (javob baribir saqlangan bo'ladi).
- Guruhdagi **har bir a'zo** mijozga javob bera oladi. Panelda muallif doim **`admin`** useri bo'lib ko'rinadi; aslida kim yozgani faqat guruhda bilinadi. (`admin` nomli user bo'lmasa — `author: null`.)
- Telegramda xabarni tahrirlash yoki o'chirish mijozdagi javobni o'zgartirmaydi — buni panelda qiling.
- Panelda yozilgan javob guruhga tushmaydi.
- Mijozga push boradi (mehmonga — yo'q): [mobile/chat_push_changes.md](../mobile/chat_push_changes.md).

## Serverda

- `migrate` kerak (base 0040).
- OTP bot va guruh boti bitta bo'lsa (`TELEGRAM_OTP_BOT_TOKEN` bo'sh yoki bir xil): mavjud webhook yetarli. U o'rnatilmagan bo'lsa — `manage.py set_telegram_otp_webhook <base_url>`.
- Botlar alohida bo'lsa: `manage.py set_telegram_otp_webhook <base_url> --staff-bot`.
- `TELEGRAM_OTP_WEBHOOK_SECRET` bo'sh bo'lsa, reply ishlamaydi (guruh xabarida reply eslatmasi ham chiqmaydi).
- `TELEGRAM_CHANNEL_ID` raqamli id bo'lishi kerak (`-100...`), `@nom` emas.
