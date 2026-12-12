# Yangilik slug'i va muallifi, filial emaili (BLD-676) — admin panel uchun o'zgarishlar

Base URL: `{{host}}/api/v1/admin/`, token — avvalgidek.

| Endpoint | Oldin | Hozir | Eski front buziladimi |
| --- | --- | --- | --- |
| `news/` ro'yxat | … `image` … | + `slug_uz`, `slug_ru` | yo'q |
| `news/{id}/`, `POST news/`, `PATCH` | … `image` … | + `slug_uz`, `slug_ru`, `author_name_uz`, `author_name_ru`, `author_position_uz`, `author_position_ru` (hammasi ixtiyoriy) | yo'q |
| `branches/`, `branches/{id}/` | … `phone_number` … | + `email` (ixtiyoriy) | yo'q |

## Yangilik

| Maydon | Izoh |
| --- | --- |
| `slug_uz`, `slug_ru` | saytdagi manzil `/<til>/blogs/<slug>`. Bo'sh qoldirilsa (`""` yoki yuborilmasa) sarlavhadan yasaladi: `otkrytie-novogo-filiala-5` (`<sarlavha>-<id>`). Lotin harf, raqam, `-`, `_`; unikal (takror → 400 `{"slug_ru": ["..."]}`). Sarlavha o'zgarsa slug o'zgarmaydi |
| `author_name_uz`, `author_name_ru` | muallif ismi; ikkalasi bo'sh = muallif yo'q. uz bo'sh bo'lsa saytda ru ko'rinadi |
| `author_position_uz`, `author_position_ru` | lavozim |

Slug'ni qo'lda o'zgartirish mumkin; eski manzil (oxirida id bo'lsa) sayt tomonidan yangisiga 301 qilinadi.
Tavsiya: slug oxiridagi `-<id>` ni qoldiring.

## Filial

| Maydon | Izoh |
| --- | --- |
| `email` | do'kon emaili, `""` = yo'q; noto'g'ri format → 400 `{"email": ["..."]}` |

Saytdagi do'kon schema'si (Google / Yandex xaritalari) shu maydonlardan olinadi: `address_uz` / `address_ru`
(to'liq ko'cha manzili), `latitude` / `longitude` (aniq nuqta), `phone_number`, `email`, `schedule`.

> 1C ombor kartasini qayta yuborganda nom va turni qayta yozadi. Manzil (`address_ru`), koordinata va telefonni
> 1C faqat ular bo'sh bo'lsa to'ldiradi — panelda kiritilgan qiymat saqlanadi (11.12). `email`, `schedule`,
> `address_uz`, `landmark_*` ni 1C yubormaydi — ular ham saqlanadi.

## Panelda qilinadigan ishlar

1. Yangilik formasiga: slug uz / ru (bo'sh = avtomatik), muallif ismi va lavozimi uz / ru.
2. Yangiliklar ro'yxatida saytdagi havola: `https://buildex.uz/ru/blogs/<slug_ru>`.
3. Filial formasiga `email`.
