# Mijoz kasbi «Siz kimsiz?» — mobile / sayt uchun (BLD-787)

Rasul (sayt) va Dilshodbek (ilova) uchun. Mijoz kasbini tanlaydi, bosh sahifada unga kerakli kategoriyalar, bannerlar va bloklar birinchi chiqadi.

| Metod | Endpoint | Token | Nima |
|---|---|---|---|
| GET | `/api/v1/auth/professions/` | yo'q | variantlar ro'yxati (faqat aktivlari, tartib bilan) |
| POST | `/api/v1/auth/customer/profession/` | ha | tanlash / almashtirish |
| DELETE | `/api/v1/auth/customer/profession/` | ha | olib tashlash |
| POST | `/api/v1/auth/customer/profession/skip/` | ha | «O'tkazib yuborish» |
| GET | `/api/v1/auth/auth/me/` | ha | profil: yangi `profession`, `ask_profession`, `marketing_consent` |
| PATCH | `/api/v1/auth/customer/update/` | ha | `marketing_consent` ni yozadi |

Tokensiz so'rov → 401.

## Ro'yxat

`GET /api/v1/auth/professions/` (`Accept-Language: uz`)

```json
{
  "result": [
    { "code": "prorab", "name": "Prorab", "icon": null },
    { "code": "finisher", "name": "Pardozchi", "icon": null },
    { "code": "electrician", "name": "Elektrik", "icon": null },
    { "code": "plumber", "name": "Santexnik", "icon": null },
    { "code": "builder", "name": "Quruvchi", "icon": null },
    { "code": "handyman", "name": "Universal usta", "icon": null },
    { "code": "diy", "name": "O‘zim uchun ta’mirlayapman", "icon": null },
    { "code": "company", "name": "Kompaniya uchun olaman", "icon": null }
  ],
  "ok": true
}
```

Ro'yxatni kodga yozib qo'ymang: admin panelda yangi kasb qo'shiladi, yangi versiyasiz chiqishi kerak. `icon` — rasm URL yoki `null`.

## Tanlash / almashtirish

`POST /api/v1/auth/customer/profession/`

```json
{ "profession": "electrician", "source": "login", "platform": "ios" }
```

| Maydon | Majburiy | Izoh |
|---|---|---|
| `profession` | ha | ro'yxatdagi `code` |
| `source` | ha | `login` = kirgandan keyingi savol, `after_order` = birinchi buyurtmadan keyingi savol, `profile` = profildan |
| `platform` | yo'q | `site` / `ios` / `android`; yuborilmasa `X-Platform` header |

Javob (tanlash, o'chirish va skip — uchalasida bir xil: yangilangan profil):

```json
{
  "result": {
    "id": 15, "full_name": "Ali", "phone_number": "+998901234567", "email": null, "role": "user", "avatar": null,
    "profession": { "code": "electrician", "name": "Elektrik", "icon": null },
    "ask_profession": false,
    "marketing_consent": false
  },
  "ok": true
}
```

- **Prorab = PRO.** `prorab` tanlansa `role` = `prorab` bo'ladi; boshqa kasb tanlansa yoki o'chirilsa `role` = `user`. Teskarisi ham: `POST auth/customer/role/` PRO ni yoqsa kasb `prorab` bo'ladi, o'chirsa kasb `null`. `role` ni doim javobdan oling.
- Birinchi tanlov limitga kirmaydi. Keyin PRO ni yoqadigan / o'chiradigan almashtirish 24 soatda 3 martadan oshsa → 429 / 53. PRO ga tegmaydigan almashtirish (elektrik → santexnik) cheklanmagan.
- O'sha kasbni qayta yuborish xato emas, hech narsa o'zgarmaydi.

| Holat | HTTP | `error_code` |
|---|---|---|
| noma'lum / o'chirilgan `profession`, noto'g'ri `source` | 400 | 5, `detail.profession` / `detail.source` |
| PRO limiti | 429 | 53 |

## Qachon so'rash: `ask_profession`

Server o'zi hisoblaydi, front hech narsa saqlamaydi: `auth/auth/me/` da `ask_profession: true` bo'lsa so'rang.

| Holat | `ask_profession` |
|---|---|
| kirgan, hali javob bermagan | `true` |
| 1 marta o'tkazib yuborgan | `false`, **keyingi buyurtmadan keyin** yana `true` |
| 2 marta o'tkazib yuborgan | doim `false` |
| tanlagan (keyin o'chirgan bo'lsa ham), yoki PRO | `false` |

Matnlar: sarlavha «Siz kimsiz?» / «Кто вы?», izoh «Sizga kerakli tovarlarni birinchi ko‘rsatamiz» / «Покажем нужные товары первыми», tugma «O‘tkazib yuborish» / «Пропустить».

## Bosh sahifa va bannerlar

Token bilan so'ralganda javob mijoz kasbiga qarab tuziladi. Javob shakli o'zgarmagan.

| Endpoint | Kasbi bor mijoz | Mehmon / kasbi yo'q |
|---|---|---|
| `GET main/` | kasb kategoriyalari, banner va reklama bloklari birinchi | avvalgidek |
| `GET home/?platform=` | shu kasbga atalgan bloklar birinchi, `categories` bloki kasb tartibida | avvalgidek |
| `GET categories/?is_main=true&by_profession=true` | kasb kategoriyalari birinchi | avvalgidek |
| `GET base/banner/`, `GET adds/brands/` | shu kasbniki birinchi, keyin umumiylari | faqat umumiylari |

- Biror kasbga atalgan banner / blok boshqa kasbdagi mijozga va mehmonga ko'rinmaydi.
- `by_profession=true` ni faqat bosh sahifadagi kategoriyalarga yuboring, katalog menyusiga emas. Yuborilmasa tartib avvalgidek.
- Token yuborilmasa javob hamma uchun bir xil, ya'ni Google ko'radigan sahifa o'zgarmaydi. Tokenli javobni umumiy (CDN / SSR) keshga qo'ymang.

## Reklama roziligi

`PATCH /api/v1/auth/customer/update/` `{"marketing_consent": true}` → profil. Default `false`. Kasb bo'yicha push **faqat** `marketing_consent: true` mijozlarga boradi, hozir uni hech kim yubormaydi, ya'ni front qo'shmaguncha bunday push hech kimga bormaydi.

## Akkaunt o'chirilganda

Mijoz akkauntini o'chirsa (yoki admin o'chirsa), kasbi, tanlangan joyi / platformasi / sanasi, o'tkazib yuborishlar soni va kasb o'zgarishlari tarixi ham o'chadi. Front alohida so'rov yubormaydi. O'sha raqam bilan qayta kirgan mijoz yangi akkaunt oladi va undan kasb qaytadan so'raladi.

## Frontda qilinadigan ishlar

1. Kirgandan keyin va buyurtma yaratilgandan keyin `auth/auth/me/` ni o'qing; `ask_profession: true` bo'lsa «Siz kimsiz?» oynasini ko'rsating.
2. Tanlasa → `POST .../profession/` (`source`: `login` yoki `after_order`), o'tkazsa yoki yopsa → `.../skip/`.
3. Profilga «Kasbim» qatori: ko'rish, almashtirish (`source: "profile"`), o'chirish.
4. Kasb o'zgargach `role` ni javobdan yangilang va bosh sahifani qayta yuklang.
5. Bosh sahifa so'rovlariga tokenni qo'shing, kategoriyalarga `by_profession=true`.
6. Profil / ro'yxatdan o'tishga reklama roziligi belgisini qo'shing.
