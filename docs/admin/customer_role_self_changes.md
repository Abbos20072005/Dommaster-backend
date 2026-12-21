# Mijoz turini o'zi almashtiradi — admin panel uchun o'zgarishlar (BLD-747)

Base URL `{{host}}/api/v1/admin/`, token: `Authorization: Bearer <admin access>`. To'liq doc: [pro_customers.md](pro_customers.md).

Endi mijoz ilova / saytda o'z turini o'zi almashtiradi (`user` ↔ `prorab`, 24 soatda ko'pi bilan 3 marta). Loyihalar ikkala turda ham ishlaydi.

| Endpoint | Oldin | Hozir | Eski front buziladimi |
|---|---|---|---|
| `GET customers/<id>/role-history/` | `id, old_value, new_value, changed_by, reason, created_at` | + `by_customer` (bool), `channel` | yo'q (maydonlar faqat qo'shildi). `changed_by` endi `null` bo'lishi mumkin |
| `GET customers/<id>/activity/` | `role_changed` faqat xodimdan | mijozning o'zidan ham: `text` «Mijoz o'zi PRO ga o'tdi» / «Mijoz o'zi oddiy turga o'tdi», `actor` null | yo'q |
| `POST customers/<id>/role/` | `prorab → user` uchun `reason` majburiy | o'zgarmadi | yo'q |
| `GET pro-projects/` | — | o'zgarmadi, endi oddiy mijozlarning loyihalari ham chiqadi | yo'q |

## `role-history/` qatori

```json
{
  "id": 41, "old_value": "user", "new_value": "prorab",
  "by_customer": true, "channel": "ios", "changed_by": null, "reason": "",
  "created_at": "2026-12-21T15:10:00"
}
```

| Maydon | Izoh |
|---|---|
| `by_customer` | `true` = mijozning o'zi, `false` = xodim |
| `channel` | mijozniki: `site` (Sayt) / `ios` / `android` (Ilova) / `null` (platforma yuborilmagan). Xodimniki: `admin`. Eski qatorlar hammasi `admin` |
| `changed_by` | xodim `{id, username, full_name}`; mijozning o'zi bo'lsa `null` |
| `reason` | faqat xodim PRO ni olganda to'ldiriladi |

## Frontda qilinadigan ishlar

1. Mijoz kartochkasidagi tarixda `by_customer` bo'yicha yozing: `true` → «Mijozning o'zi · <Sayt | Ilova> · oddiy → PRO · sana» (`ios` / `android` = Ilova), `false` → xodimning ismi (`changed_by.full_name`).
2. `changed_by` `null` bo'lishini hisobga oling.
