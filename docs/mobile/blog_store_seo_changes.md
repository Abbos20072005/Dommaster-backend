# Blog slug va muallifi, do'kon emaili (BLD-676) — sayt / mobile uchun o'zgarishlar

SEO/GEO audit (05.12): blog manzili raqamli (`/ru/blogs/11`), maqolada muallif yo'q, do'kon schema'sida
email yo'q, bosh sahifadagi `Store` schema esa admin'dan emas, sayt kodidan olinadi. Backend tomoni tayyor;
quyidagi ro'yxat — saytda qilinadigan ishlar.

## O'zgarishlar

| Endpoint | Oldin | Hozir | Eski front buziladimi |
| --- | --- | --- | --- |
| `GET base/news/` | `id, title, image, created_at` | + `slug`, `updated_at` | yo'q |
| `GET base/news/<id>/` | `id, title, description, created_at, updated_at` | + `slug`, `image`, `author` | yo'q |
| `GET seo/resolve/` | `type`: product / category / sub_category / item_category / brand | + `type=news` | yo'q |
| `GET base/stores/`, `base/stores/<id>/` | … `phone` … | + `email` | yo'q |

Hammasi `Accept-Language` tilida (`uz` / `ru`).

### Yangilik (blog) detail

```json
{
  "result": {
    "id": 11,
    "title": "Как выбрать цемент",
    "slug": "kak-vybrat-tsement-11",
    "description": "<p>…</p>",
    "image": "https://api.buildex.uz/media/news/cement.jpg",
    "author": {"name": "Бекзод Каримов", "position": "Главный инженер"},
    "created_at": "2026-11-02T10:00:00",
    "updated_at": "2026-12-11T09:30:00"
  },
  "ok": true
}
```

| Maydon | Izoh |
| --- | --- |
| `slug` | so'rov tilidagi slug: `<sarlavha>-<id>` (admin qo'lda boshqasini yozishi mumkin). uz va ru slug'i har xil |
| `image` | endi detail'da ham bor (ro'yxatdan qidirish shart emas) |
| `author` | `{name, position}`; muallif kiritilmagan bo'lsa `null`. `position` bo'lmasa `""` |
| `updated_at` | oxirgi o'zgarish — `Article.dateModified`, sitemap `lastModified`, sahifa `Last-Modified` uchun |

Detail hozircha **id** bilan so'raladi (`base/news/<id>/`); id `seo/resolve` dan olinadi.

### `seo/resolve/?type=news&slug=<slug>`

| `slug` | Javob |
| --- | --- |
| joriy slug | `current`, `id` |
| `11` (eski `/blogs/11`) yoki qo'lda o'zgartirilgan eski `…-11` | `moved`, `slug` = joriy slug → **301** |
| o'chirilgan yangilik (`11` yoki `…-11`) | `gone`, `redirect: null` → **410** |
| boshqa | `not_found` → 404 |

```json
{ "result": { "status": "moved", "type": "news", "id": 11, "slug": "kak-vybrat-tsement-11", "redirect": null }, "ok": true }
```

### Do'kon `email`

`base/stores/` qatorida `email` (yo'q bo'lsa `""`). Manzil (`address`), koordinata (`latitude` /
`longitude`), telefon (`phone`) va ish vaqti (`schedule`) avvaldan bor — ularni kontent jamoasi admin
panelda to'ldiradi.

## Saytda qilinadigan ishlar

1. **Blog sahifasi `/[locale]/blogs/[slug]`**: `seo/resolve/?type=news&slug=<segment>` → `current` bo'lsa
   `base/news/<id>/`; `moved` → `/<locale>/blogs/<result.slug>` ga **301** (eski `/blogs/11` shu yo'l bilan
   bitta 301 oladi); `gone` → 410; `not_found` → 404.
2. Blog ro'yxati, bosh sahifadagi "Foydali" bloki va boshqa havolalar: `/blogs/${item.id}` o'rniga
   `/blogs/${item.slug}`.
3. **Sitemap** (`app/sitemaps/news`): manzil `/blogs/<slug>`; uz va ru slug'i har xil — `languagePair`ga
   ikki tilning slug'ini bering (`base/news/` ni `Accept-Language: uz` va `ru` bilan ikki marta so'rang).
   `lastModified` = `updated_at`.
4. **Article schema**: `author` bo'lsa `{"@type": "Person", "name": author.name, "jobTitle": author.position}`
   (bo'sh `position` bo'lsa `jobTitle` qo'ymang); `author: null` bo'lsa — `Organization` (Buildex).
   `image` = detail'dagi `image`, `dateModified` = `updated_at`.
5. **`/stores` Store schema**: `email` bo'lsa qo'shing; `telephone` = har do'konning o'z `phone`i (hozir
   kodda umumiy telefon yoziladi); `geo` — faqat `latitude` / `longitude` ikkalasi bor bo'lsa.
6. **Bosh sahifadagi Store schema** (`siteJsonLd`): kodga yozilgan manzil / ish vaqti o'rniga
   `base/stores/` dan oling (asosiy do'kon = ro'yxatdagi birinchisi, `sort_order` tartibida) — shunda saytda
   bitta manba (admin) qoladi.
