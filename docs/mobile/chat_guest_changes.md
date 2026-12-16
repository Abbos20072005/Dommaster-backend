# Mehmon chati: endi birinchi xabarda yaratiladi — mobile / sayt uchun o'zgarishlar

Base URL: `{{host}}/api/v1/base/`. Faqat **tokensiz (mehmon)** chat o'zgardi; tokenli mijoz uchun hammasi avvalgidek. To'liq hujjat: [chat.md](chat.md).

**Sabab**: oldin `GET chat/` cookie'siz kelgan har chaqiriqda yangi bo'sh chat yaratardi. Cookie qaytarilmagan polling (har ~3 s) admin panelni bo'sh "mehmon" chatlar bilan to'ldirdi (prod 16.12: bir soatda 60 ta).

| Endpoint | Oldin | Hozir | Eski ilova buziladimi |
|---|---|---|---|
| `GET chat/` (mehmon, cookie yo'q / noma'lum) | yangi bo'sh chat yaratib, cookie qo'yardi, `[]` | **`[]`, hech narsa yaratilmaydi, cookie qo'yilmaydi** | Yo'q — javob o'sha `[]` |
| `GET chat/` (mehmon, cookie bor) | xabarlar | xabarlar (o'zgarmadi) | Yo'q |
| `POST chat/` (mehmon, cookie yo'q / noma'lum) | `404`, `error_code` 4 | **`200`: chat yaratiladi, xabar saqlanadi, javobda `chat_token` cookie** | Yo'q — oldin GET'dan keyin POST qilgan ilova ham ishlaydi |
| `POST chat/` (mehmon, cookie bor) | xabar | xabar (o'zgarmadi) | Yo'q |

- Xabar yaroqsiz bo'lsa (`400`) chat yaratilmaydi.
- Cookie'dagi token server tomonidan beriladi: noma'lum cookie (o'chirilgan chat) bilan kelgan xabar yangi token bilan yangi chat ochadi va cookie'ni almashtiradi.

## Ilovada / saytda qilinadigan ishlar

1. Mehmon chat so'rovlarida cookie **albatta** yuborilsin va saqlansin: sayt — `fetch(..., {credentials: "include"})` / axios `withCredentials: true`; so'rov Next.js serveridan (SSR) emas, brauzerdan ketsin. Cookie qaytmasa, har xabar yangi chat ochadi va mehmon oldingi yozishmani ko'rmaydi.
2. Mehmon chatni ochishdan oldin `GET chat/` ni majburiy chaqirish endi shart emas — darhol `POST chat/` qilsa bo'ladi.
3. `GET chat/` mehmonga `[]` qaytarsa — "hali yozishma yo'q" ekranini ko'rsating.
