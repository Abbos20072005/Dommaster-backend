# Aksiya nomi uz / ru — mobile / sayt uchun o'zgarishlar

Aksiya nomi («Большие распродажи») endi ikki tilda saqlanadi. **Javob formati o'zgarmagan**: `name` avvalgidek keladi, faqat endi **`Accept-Language` tilida**:

- `Accept-Language: uz` (yoki `uz-UZ`) → o'zbekcha nom; o'zbekcha nom kiritilmagan bo'lsa — ruscha nom (bo'sh sarlavha chiqmaydi).
- `ru` (yoki boshqa til) → ruscha nom.

| Endpoint | Oldin | Hozir | Eski front buziladimi |
|---|---|---|---|
| `GET /api/v1/sales/` | `name` har doim ruscha | `name` so'rov tilida | Yo'q |
| `GET /api/v1/sales/main/` | `name` har doim ruscha | `name` so'rov tilida | Yo'q |
| `GET /api/v1/sales/{id}/` | `name` har doim ruscha | `name` so'rov tilida | Yo'q |
| `GET /api/v1/home/` (`sale_products` blokidagi `sale`) | `sale.name` ruscha | `sale.name` so'rov tilida | Yo'q |

Yangi maydon yo'q, maydon nomlari o'zgarmagan.

## Nima qilish kerak

1. Aksiya so'rovlarida `Accept-Language` yuborilayotganini tekshiring (sayt: `/uz` sahifalarida `uz`, ilova: tanlangan til).
2. Til almashganda aksiyani (va keshlangan bosh sahifani) qayta so'rang — eski tildagi nom qolib ketmasin.
3. Nomni frontendda qattiq yozilgan bo'lsa (masalan «Большие распродажи») — API dagi `name` ni ko'rsating.
