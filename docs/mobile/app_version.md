# Ilova yangilanishi (majburiy / taklif) — mobile uchun

Ilova ochilganda o'z versiyasini serverga yuboradi, server esa nima qilishni aytadi: hech narsa, yangi versiyani
**taklif qilish** yoki **majburiy** yangilash. Versiyalar admin panelda iOS va Android uchun alohida belgilanadi.

| Endpoint | Auth |
| --- | --- |
| `GET /api/v1/base/app-version/?platform=ios&version=1.4.2` | kerak emas |

## So'rov

| Parametr | Izoh |
| --- | --- |
| `platform` * | `ios` / `android` |
| `version` * | o'rnatilgan versiya: `1.4.2`. 1–4 ta son, nuqta bilan. Build raqami qo'shilsa ham bo'ladi (`1.4.2+35`) — u hisobga olinmaydi |

`Accept-Language: uz | ru` — `message` tili.

## Javob

```json
{
  "result": {
    "update": "optional",
    "latest_version": "1.10.0",
    "min_version": "1.5.0",
    "store_url": "https://apps.apple.com/app/id0000000000",
    "message": "Savat tezlashdi, xatolar tuzatildi"
  },
  "ok": true
}
```

| Maydon | Izoh |
| --- | --- |
| `update` | `required` — versiya `min_version` dan eski; `optional` — `latest_version` dan eski; `none` — hech narsa qilinmaydi |
| `latest_version` | do'kondagi oxirgi versiya; `""` = belgilanmagan |
| `min_version` | ishlashga ruxsat berilgan eng eski versiya; `""` = majburiy yangilash yo'q |
| `store_url` | shu platformaning App Store / Google Play havolasi; `null` = kiritilmagan (bunda `update` doim `none`) |
| `message` | yangilik matni (oddiy matn, so'rov tilida; uz bo'sh bo'lsa ru); `null` = ilova o'z matnini ko'rsatadi |

Solishtirish sonlar bo'yicha: `1.10.0` > `1.9.3`, `1.4` = `1.4.0`. Ilova versiyalarni **o'zi solishtirmaydi**,
faqat `update` ga qaraydi.

## Xato

`400`, `error_code: 5` — `platform` / `version` yo'q yoki formati noto'g'ri.

## Ilovada qilinadigan ishlar

1. So'rovni ilova **ochilganda** va fondan qaytganda yuboring (fondan qaytganda — masalan, soatiga 1 martadan ko'p
   emas).
2. `required` → butun ekranni yopadigan oyna, faqat **«Yangilash»** tugmasi (`store_url`). Yopish, orqaga
   qaytish yo'q. Do'kondan yangilamasdan qaytsa, oyna yana turadi (qayta tekshiring).
3. `optional` → **«Yangilash»** va **«Keyinroq»** tugmali oyna. «Keyinroq» bosilsa `latest_version` ni telefonda
   saqlang va shu versiyani bir kun qayta taklif qilmang.
4. `none` → hech narsa ko'rsatilmaydi.
5. **So'rov xato bersa (internet yo'q, timeout, 4xx / 5xx) — ilova odatdagidek ochiladi.** Tekshiruv ilovani
   hech qachon to'sib qo'ymasin; timeout 3–5 soniya. Oldin kelgan `required` ni saqlab, internetsiz ham
   ko'rsatish shart emas.
6. Notanish `update` qiymati kelsa — `none` deb oling.

> Bu tekshiruv yo'q eski versiyalarga hech narsa ko'rinmaydi: majburiy yangilash faqat shu so'rovni yuboradigan
> birinchi versiyadan boshlab ishlaydi. Shuning uchun uni eng yaqin relizga qo'shish kerak.
