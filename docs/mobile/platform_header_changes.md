# `X-Platform` header — mobile / sayt uchun o'zgarishlar

Keyinchalik qaysi platformadan (sayt / iOS / Android) nechta odam kirayotgani, qidirayotgani va yozayotganini
hisoblash uchun backend platformani saqlay boshladi. Hozircha **faqat saqlanadi**, hech qayerda qaytarilmaydi.

## Nima qilish kerak

**Har bir so'rovga** header qo'shing (Dio / fetch interceptor'ida bir marta):

```
X-Platform: ios        # ilova, iPhone
X-Platform: android    # ilova, Android
X-Platform: site       # sayt
```

- Flutter: `Platform.isIOS ? "ios" : "android"`.
- Header yuborilmasa yoki boshqa qiymat bo'lsa (`web`, `app` …) — hech narsa buzilmaydi, faqat «noma'lum» bo'lib
  saqlanadi. Server User-Agent'dan taxmin qilmaydi.
- Kichik-katta harf farq qilmaydi (`Site` = `site`).

## Qayerda yoziladi

| Nima | Qachon |
|---|---|
| Kunlik kirish | token bilan har qanday client so'rov (mijoz × kun × platforma, kuniga bir marta) |
| Qidiruv | `POST /api/v1/product/filter/` `q` bilan (token yoki `X-Device-Id` bo'lsa) |
| Tovar ko'rish | `GET /api/v1/products/<id>/` (token yoki `X-Device-Id` bo'lsa) |
| Sharh | `POST /api/v1/comments/` |
| Savol | `POST /api/v1/questions/` |
| Mijoz chati | `POST /api/v1/base/chat/` |
| AI chat | `POST /api/v1/assistant/chat/`, WebSocket `ws/assistant/` |

Chat va AI chat body'sida `platform` maydoni ham bor (`{"message": "Salom", "platform": "android"}`). U yuborilsa
header'dan ustun turadi. Header'ni yuborsangiz, body'dagi `platform` shart emas. WebSocket'da brauzer header
qo'sha olmaydi, shuning uchun u yerda `{"type": "message", ..., "platform": "site"}` yuborilsin.

Javoblar o'zgarmadi. Faqat `POST base/chat/` javobida `platform` qaytadi. Eski ilova buzilmaydi.
