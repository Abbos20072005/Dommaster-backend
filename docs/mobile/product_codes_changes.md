# Mahsulot `gtin` va `mpn` (BLD-692) — sayt / mobile uchun o'zgarishlar

Product JSON-LD (Google Merchant listings) uchun mahsulot kartasiga ikki maydon qo'shildi.

| Endpoint | Oldin | Hozir | Eski front buziladimi |
| --- | --- | --- | --- |
| `GET /api/v1/products/<id>/` | — | + `gtin`, `mpn` | yo'q |

```json
{
  "result": {
    "id": 571,
    "...": "...",
    "gtin": null,
    "mpn": "EPH0100171",
    "updated_at": "2026-12-11T09:30:00"
  },
  "ok": true
}
```

| Maydon | Izoh |
| --- | --- |
| `gtin` | 1C dagi shtrix-kod, **faqat haqiqiy GTIN bo'lsa**: 8 / 12 / 13 / 14 raqam, nazorat raqami to'g'ri. Aks holda `null` (1C kodlarining ko'pi ichki kod) |
| `mpn` | 1C dagi ishlab chiqaruvchi artikuli (`articul_code`), bo'sh bo'lsa `null` |

Qiymatlar yasalmaydi — faqat 1C yuborgan kod. Merchant feed (`feeds/google.xml`) ham xuddi shu qoidadan foydalanadi.

Holat (11.12, prod feed, 7 253 mahsulot): haqiqiy GTIN — 0 ta, `mpn` — 2 436 ta (≈ 34%).

## Saytda qilinadigan ishlar

1. Product JSON-LD: `gtin` bo'lsa `"gtin": gtin`, `mpn` bo'lsa `"mpn": mpn`. `null` bo'lsa maydonni umuman qo'ymang.
