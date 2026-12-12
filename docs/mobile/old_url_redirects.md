# Eski URL'lar → bitta 301 — sayt uchun

BLD-683 (eski URL'lar Google'da `/ru`, `/uz` ga to'liq o'tishi) va BLD-684 (eski brend sahifalash URL'i).
**Backendda o'zgarish yo'q** — kerakli hamma narsani mavjud API beradi. Ish saytda: `proxy.ts` va bir nechta
sahifa.

## Qoida

Har bir eski manzil **yakuniy sahifaga bitta 301 (yoki 308)** bilan borishi kerak: oraliq manzil yo'q, zanjir
yo'q, 302 / 307 yo'q. Google ikkinchi hopni ko'rsa eski URL'ni kanonik qilib qoldiradi — hozir kliklarning
~99% eski URL'lardan kelyapti (GSC 10.11–07.12).

Hozir ko'p eski manzil avval `proxy.ts` da **til prefiksini** oladi (301 `/x` → `/ru/x`), keyin sahifaning
o'zida `permanentRedirect` **joriy slug**ga ikkinchi marta yo'naltiradi (308). Yechim: proxy **til va joriy
slug'ni birga** aniqlab, bitta 301 qaytarsin.

## Hozirgi holat (curl, 12.12.2026, har hop alohida)

| Eski manzil | Hozir | Kerak |
| --- | --- | --- |
| `/product/571` | 301 → `/ru/product/<slug>-571` → 200 | ✅ shunday qolsin |
| `/category/1/2/3` | 301 → `/ru/catalog/<slug>` → 200 | ✅ |
| `/catalog/santehnika`, `/catalog/...?page=2`, oxiri `/` | 301 → `/ru/catalog/...` → 200 | ✅ |
| `/brand/udda` | 301 → `/ru/brand/udda` → 200 | ✅ |
| `/uz/blogs/11`, `/ru/blogs/11` | 308 → `/<til>/blogs/<slug>-11` → 200 | ✅ (bitta hop) |
| `/product/<eski-slug>-571` | 301 → `/ru/product/<eski-slug>-571` → **308** → `/ru/product/<joriy-slug>-571` | ❌ 2 hop → bitta 301 |
| `/blogs/11` (tilsiz) | 301 → `/ru/blogs/11` → **308** → `/ru/blogs/<slug>-11` | ❌ 2 hop → bitta 301 |
| `http://buildex.uz/product/571`, `https://www.buildex.uz/category/1/2/3`, `http://www.buildex.uz/blogs/11` | nginx 301 → `https://buildex.uz/...` → yana 301 (→ 308) | ❌ 2–3 hop → bitta 301 (pastda §4) |
| `/brand/34?page=9` (o'chgan brend id) | 301 → `/ru/brands?page=9` → 200 (brendlar ro'yxatining 9-sahifasi) | ❌ → `/ru/brands` (`?page` siz) |
| `/brand/14?page=3` (KNAUF, hozir 1 sahifa) | 301 → `/ru/brand/knauf?page=3` → **404** | ❌ → `/ru/brand/knauf` |
| `/brand/awp?page=9` (o'chgan brend slug) | 301 → `/ru/brand/awp?page=9` → **404** | PM qarori: `/ru/brands` ga 301 yoki 410 |

`http://buildex.uz/catalog/...` va `/brand/<slug>` http / www'dan allaqachon bitta 301 (nginx to'g'ridan-to'g'ri
`/ru$request_uri` ga yuboradi) — ular uchun ish yo'q.

## Backend API (o'zgarmagan)

### `GET /api/v1/seo/resolve/?type=<type>&slug=<slug>`

`type`: `product | category | sub_category | item_category | brand | news`. Til — `Accept-Language` (`uz` /
`ru`, boshqasi → `ru`); **javobdagi `slug` shu tildagi slug**, shuning uchun proxy qaysi tilga yo'naltirsa,
o'sha tilni yuborsin.

```json
{ "result": { "status": "moved", "type": "news", "id": 11, "slug": "kak-vybrat-led-lampu-dlya-doma-3000-4000-ili-6500-k-11", "redirect": null }, "ok": true }
```

| `status` | Proxy nima qiladi |
| --- | --- |
| `current` | slug joriy — agar faqat til prefiksi yo'q bo'lsa, `/<til>/...` ga bitta 301; aks holda sahifani ochadi |
| `moved` | `/<til>/<bo'lim>/<result.slug>` ga **bitta 301** |
| `gone` | tovar: `redirect` bo'lsa uning manziliga 301 (`breadcrumbs` dan yig'iladi), `null` → 410; yangilik → 410 |
| `not_found` | 404 |

Slug bilan bir qatorda **faqat id** ham qabul qilinadi:
- `type=product&slug=571` → `moved` + joriy slug (eski `/product/<id>`);
- `type=news&slug=11` → `moved` + joriy slug (eski `/blogs/<id>`);
- `type=product&slug=<istalgan-matn>-571` → oxiridagi id bo'yicha topiladi → `moved`.

Brend va kategoriyada id **resolve bo'lmaydi** (`type=brand&slug=34` → `not_found`) — ular uchun id
endpointlari:

| Eski manzil | Endpoint | Javobdan |
| --- | --- | --- |
| `/brand/<id>` | `GET /api/v1/brands/<id>/` | `result.slug`; **404** = brend o'chgan yoki yashirilgan |
| `/category/N/N/N` | hozir ishlatayotgan endpointingiz (bitta hop ishlayapti) | — |

Brend / kategoriyaning eski (qo'lda o'zgartirilgan) slug'i → `resolve` → `moved`.

Proxy'da `resolve` javobini qisqa muddat keshlash mumkin (masalan 5–10 daqiqa): `moved` javobi faqat admin
slug'ni o'zgartirsa o'zgaradi.

## Saytda qilinadigan ishlar

1. **Tovar: `/[<til>/]product/<segment>`** — proxy'ning o'zida, til prefiksi qo'yilishidan **oldin**:
   `seo/resolve/?type=product&slug=<segment>` (`Accept-Language` = yo'naltiriladigan til, tilsiz manzilda `ru`).
   - `current` va manzilda til bor → o'tkazib yuboriladi (sahifa ochiladi);
   - `current`, lekin til yo'q, yoki `moved` → `/<til>/product/<result.slug>` ga **bitta 301**;
   - `gone` → `redirect` manziliga 301 yoki 410; `not_found` → 404.

   Shunda sahifadagi `permanentRedirect` (308) faqat zaxira bo'lib qoladi va ishga tushmaydi.
2. **Blog: `/[<til>/]blogs/<segment>`** — xuddi shunday, `type=news`. Tilsiz `/blogs/11` →
   `/ru/blogs/<slug>-11` ga **bitta 301** (hozir 301 + 308). `gone` (o'chirilgan) → 410.
3. **Brend va kategoriya eski slug'lari** (`/brand/<eski-slug>`, `/catalog/.../<eski-slug>`) — sahifa ichidagi
   `permanentRedirect` o'rniga ham shu yo'l: tilsiz manzil kelganda proxy `resolve` qilib, joriy slug bilan
   bitta 301 beradi.
4. **`http://` va `www.`** — raqamli va eski slug'li manzillar (`/product/...`, `/category/N/N/N`,
   `/brand/<id>`, `/blogs/<id>`) bugun nginx 301 + proxy 301 = 2 hop. Ikki yo'l bor (DevOps bilan kelishing):
   - (a) nginx `http` / `www` so'rovini redirect qilmasdan Next'ga uzatadi (`Host`, `X-Forwarded-Proto`
     bilan), proxy esa javobni har doim **absolyut** `https://buildex.uz/<til>/...` manzil bilan beradi — bitta 301;
   - (b) nginx faqat shu raqamli / slug'li shablonlarda `https://buildex.uz$request_uri` ga yuboradi va 2 hop
     shu manzillar uchun qabul qilinadi (eng kam ish, lekin acceptance «zanjir 0» bajarilmaydi).
5. **Brend `?page` (BLD-684)**:
   - `/brand/<id>?...` → `brands/<id>/` **404** (brend o'chgan / yashirilgan) → `/<til>/brands` ga 301, **`page`,
     `brand` va boshqa ro'yxat parametrlarini olib tashlab** (hozir `?page=9` qolib, brendlar ro'yxatining
     9-sahifasi chiqyapti).
   - Brend sahifasi `app/[locale]/brand/[id]/page.tsx`: `page > totalPages` (`product/filter` javobidagi
     `totalPages`) bo'lsa `notFound()` o'rniga `/<til>/brand/<slug>` ga **301** (`?page` siz) — taskdagi «sahifa
     mavjud bo'lmasa brendning birinchi sahifasiga» qoidasi. `getInitialProducts` kategoriya sahifalarida ham
     ishlatiladi — ular uchun ham shu qoida (birinchi sahifaga 301) taklif qilinadi, PM bilan tasdiqlang.
   - `/brand/awp` (o'chgan brend, slug bilan; `resolve` → `not_found`) hozir 404. 301 `/<til>/brands` ga yoki
     410 — **PM qarori** (BLD-667: AWP tiklanmaydi). Qaror bo'lguncha 404 qoladi.
6. **Ichki havolalar va sitemap** — faqat joriy `/<til>/...` slug'li manzillar (`/product/<id>`, `/blogs/<id>`,
   tilsiz manzil bo'lmasin). Blog matnidagi eski havolalar — BLD-677.

## Tekshirish

Har bir hopni alohida ko'rish (`-L` siz):

```bash
u="https://buildex.uz/product/eski-nom-571"
for i in 1 2 3 4; do
  r=$(curl -s -o /dev/null -w "%{http_code} %{redirect_url}" "$u"); echo "$r"
  case ${r%% *} in 30*) u=${r#* };; *) break;; esac
done
```

Kutilgan natija: birinchi qator `301 https://buildex.uz/ru/product/<joriy-slug>-571`, ikkinchisi `200`.

Ro'yxat (hammasi bitta 301/308 → 200, yoki taskdagi 404 / 410):

- `/product/571`, `/product/eski-nom-571`, `/ru/product/eski-nom-571`, `/uz/product/571`
- `/blogs/11`, `/ru/blogs/11`, `/uz/blogs/11`
- `/category/1/2/3`, `/catalog/santehnika`, `/catalog/santehnika/`, `/catalog/santehnika?page=2`
- `/brand/udda`, `/brand/14`, `/brand/14?page=3`, `/brand/14?brand=14&page=2`, `/brand/34?page=9`, `/brand/ockean?page=16`
- yuqoridagilarning `http://buildex.uz/...` va `https://www.buildex.uz/...` varianti
